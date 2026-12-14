"""HTTP surface: `/api/check`, `/api/parity`, `/api/health`."""

import logging
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from corroborate_api.core import ClaimChecker
from corroborate_api.parity import Mismatch, ParityReport
from corroborate_api.ratelimit import SlidingWindowLimiter
from corroborate_api.schemas import CheckRequest, CheckResponse, ErrorResponse, HealthResponse
from corroborate_api.settings import Settings
from corroborate_api.wiring import Services

logger = logging.getLogger(__name__)

# A parity run replays all 284 questions, so reruns are throttled for everyone, not per client.
PARITY_RERUN_INTERVAL_S = 600
# On Vercel an instance is paused once no request is in flight, so a replay only advances while one
# is open; `wait` holds the request until the run ends. Bounded below the 300 s function limit.
PARITY_MAX_WAIT_S = 280


class MismatchOut(BaseModel):
    question_id: str
    retrieval_match: bool
    verdict_match: bool
    error: str | None


class ParityResponse(BaseModel):
    status: Literal["idle", "running", "done", "failed"]
    total: int
    completed: int
    retrieval_matches: int
    verdict_matches: int
    both_match: int
    errors: int
    missing_from_baseline: int
    mismatches: list[MismatchOut]
    baseline_file: str
    retriever: str
    started_at: str | None
    finished_at: str | None
    duration_ms: float | None
    failure: str | None

    @classmethod
    def from_report(cls, report: ParityReport) -> "ParityResponse":
        fields = {k: v for k, v in report.__dict__.items() if k != "mismatches"}
        return cls(mismatches=[_mismatch_out(m) for m in report.mismatches], **fields)


def _mismatch_out(m: Mismatch) -> MismatchOut:
    return MismatchOut(
        question_id=m.question_id,
        retrieval_match=m.retrieval_match,
        verdict_match=m.verdict_match,
        error=m.error,
    )


def _error(
    status: int, error: str, detail: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content=ErrorResponse(error=error, detail=detail).model_dump(),
        headers=headers,
    )


class _SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response


def create_app(settings: Settings, services: Services) -> FastAPI:
    app = FastAPI(
        title="Corroborate API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.add_middleware(_SecurityHeaders)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.web_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        max_age=600,
    )
    limiter = SlidingWindowLimiter(settings.rate_limit, settings.rate_window_s)
    parity_limiter = SlidingWindowLimiter(1, PARITY_RERUN_INTERVAL_S)
    checker = (
        ClaimChecker(services.retriever, services.reader)
        if services.retriever is not None and services.reader is not None
        else None
    )

    def client_key(request: Request) -> str:
        if settings.trust_proxy:
            forwarded = request.headers.get("x-forwarded-for", "")
            first = forwarded.split(",", 1)[0].strip()
            if first:
                return first
        return request.client.host if request.client else "unknown"

    def rate_limited(request: Request) -> JSONResponse | None:
        retry_after = limiter.acquire(client_key(request))
        if retry_after is None:
            return None
        seconds = max(1, int(retry_after + 0.999))
        return _error(
            429,
            "rate_limited",
            f"Too many requests. Try again in {seconds} s.",
            {"Retry-After": str(seconds)},
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        problems = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'][1:]) or 'body'}: {e['msg']}" for e in exc.errors()
        )
        return _error(422, "invalid_request", problems)

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled error", exc_info=exc)
        return _error(500, "internal_error", "The server hit an unexpected error.")

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok" if checker is not None else "degraded",
            retriever=services.retriever.name if services.retriever is not None else None,
            reader=services.reader is not None,
            parity=services.parity is not None,
        )

    @app.post(
        "/api/check",
        response_model=CheckResponse,
        responses={422: {"model": ErrorResponse}, 429: {"model": ErrorResponse}},
    )
    def check(body: CheckRequest, request: Request) -> CheckResponse | JSONResponse:
        if (limited := rate_limited(request)) is not None:
            return limited
        if checker is None:
            return _error(503, "unavailable", "The evidence graph is not connected.")
        try:
            result = checker.check(body.claim, body.as_of)
        except Exception:  # Upstream store or model failure; details go to logs, not clients.
            logger.exception("check failed")
            return _error(502, "upstream_failed", "Retrieval or reading failed. Try again.")
        return CheckResponse.from_result(result, body.as_of)

    @app.get("/api/parity", response_model=ParityResponse)
    def parity(
        request: Request,
        rerun: Annotated[bool, Query()] = False,
        wait: Annotated[float, Query(ge=0, le=PARITY_MAX_WAIT_S)] = 0,
    ) -> ParityResponse | JSONResponse:
        if (limited := rate_limited(request)) is not None:
            return limited
        if services.parity is None:
            return _error(
                503,
                "unavailable",
                "Parity needs the live retriever, the reader, the dataset and a committed "
                "results file. At least one is missing.",
            )
        report = services.parity.report()
        wants_run = report.status == "idle" or (rerun and report.status != "running")
        if wants_run and parity_limiter.acquire("parity") is None:
            report = services.parity.start()
        if wait > 0 and report.status == "running":
            services.parity.join(wait)
            report = services.parity.report()
        return ParityResponse.from_report(report)

    return app
