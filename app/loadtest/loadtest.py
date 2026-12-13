# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx>=0.28"]
# ///
"""Load test for POST /api/check: N requests at fixed concurrency, latency percentiles to JSON.

Run against a live API (with its rate limit raised for the test, e.g. CORROBORATE_RATE_LIMIT=1000):
    uv run app/loadtest/loadtest.py --base-url http://localhost:8000
"""

import argparse
import asyncio
import itertools
import json
import math
import time
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]

# Real MedEvidence questions, so every request exercises a full retrieve-and-read path.
CLAIMS = (
    "Is the long-term rate of overall lymphocyst formation higher, lower, or the same when "
    "comparing retroperitoneal drainage to no drainage?",
    "Is total polyp detection higher, lower, or the same when comparing chromoscopy to "
    "conventional endoscopy?",
    "Is stroke prevention higher, lower, or the same when comparing Transcatheter Device Closure "
    "(TDC) to medical therapy?",
    "Is the length of hospital stay higher, lower, or the same when comparing "
    "Pancreatojejunostomy (PJ) to Pancreatogastrostomy (PG)?",
)


@dataclass(frozen=True)
class Outcome:
    latency_ms: float
    status: int | None
    error: str | None


def percentile(sorted_values: list[float], pct: float) -> float:
    """Nearest-rank percentile; `sorted_values` must be ascending and non-empty."""
    if not sorted_values:
        raise ValueError("no values")
    rank = max(1, math.ceil(pct / 100 * len(sorted_values)))
    return sorted_values[rank - 1]


def summarize(
    outcomes: list[Outcome], *, target: str, concurrency: int, duration_s: float
) -> dict[str, object]:
    ok = [o for o in outcomes if o.status == 200]
    errors = Counter(
        o.error if o.error else f"http_{o.status}" for o in outcomes if o.status != 200
    )
    latencies = sorted(o.latency_ms for o in ok)
    latency: dict[str, float] | None = None
    if latencies:
        latency = {
            "p50": round(percentile(latencies, 50), 1),
            "p95": round(percentile(latencies, 95), 1),
            "p99": round(percentile(latencies, 99), 1),
            "mean": round(sum(latencies) / len(latencies), 1),
            "max": round(latencies[-1], 1),
        }
    return {
        "target": target,
        "requests": len(outcomes),
        "concurrency": concurrency,
        "ok": len(ok),
        "errors": sum(errors.values()),
        "error_breakdown": dict(sorted(errors.items())),
        "latency_ms_successful": latency,
        "duration_s": round(duration_s, 2),
        "throughput_rps": round(len(outcomes) / duration_s, 2) if duration_s > 0 else None,
        "finished_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


async def _one(client: httpx.AsyncClient, url: str, claim: str) -> Outcome:
    started = time.perf_counter()
    try:
        response = await client.post(url, json={"claim": claim})
    except httpx.HTTPError as exc:
        return Outcome((time.perf_counter() - started) * 1000, None, type(exc).__name__)
    return Outcome((time.perf_counter() - started) * 1000, response.status_code, None)


async def run(base_url: str, requests: int, concurrency: int, timeout_s: float) -> dict[str, object]:
    url = f"{base_url.rstrip('/')}/api/check"
    claims = itertools.cycle(CLAIMS)
    gate = asyncio.Semaphore(concurrency)

    async def bounded(claim: str) -> Outcome:
        async with gate:
            return await _one(client, url, claim)

    limits = httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency)
    async with httpx.AsyncClient(timeout=timeout_s, limits=limits) as client:
        started = time.perf_counter()
        outcomes = await asyncio.gather(*(bounded(next(claims)) for _ in range(requests)))
        duration = time.perf_counter() - started
    return summarize(list(outcomes), target=url, concurrency=concurrency, duration_s=duration)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--requests", type=int, default=300)
    parser.add_argument("--concurrency", type=int, default=20)
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "results" / "loadtest.json")
    args = parser.parse_args()
    if args.requests < 1 or args.concurrency < 1:
        parser.error("--requests and --concurrency must be >= 1")
    report = asyncio.run(run(args.base_url, args.requests, args.concurrency, args.timeout))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
