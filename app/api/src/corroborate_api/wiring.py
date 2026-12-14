"""Builds the production retriever, reader and parity runner from `module:factory` specs.

A component that cannot be built leaves the service running in a degraded state that
`/api/health` reports, instead of crashing or silently substituting something else.
"""

import importlib
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from bench.dataset import Question, load_medevidence
from bench.types import Prediction, Retrieval, Retriever

from corroborate_api.core import Reader, ReaderVerdict
from corroborate_api.parity import ParityRunner
from corroborate_api.settings import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Services:
    retriever: Retriever | None
    reader: Reader | None
    parity: ParityRunner | None


def _load_factory(spec: str) -> Callable[[], object]:
    module_name, sep, attr = spec.partition(":")
    if not sep or not module_name or not attr:
        raise ValueError(f"factory spec must look like 'module:callable', got {spec!r}")
    factory = getattr(importlib.import_module(module_name), attr)
    if not callable(factory):
        raise TypeError(f"{spec} is not callable")
    return cast(Callable[[], object], factory)


class _BenchReaderAdapter:
    """Accepts the benchmark reader, which returns `bench.types.Prediction`."""

    def __init__(self, inner: object) -> None:
        read = getattr(inner, "read", None)
        if not callable(read):
            raise TypeError("reader object has no read(question, retrieval) method")
        self._read = cast(Callable[[Question, Retrieval], object], read)

    def read(self, question: Question, retrieval: Retrieval) -> ReaderVerdict:
        result = self._read(question, retrieval)
        if isinstance(result, ReaderVerdict):
            return result
        if isinstance(result, Prediction):
            return ReaderVerdict(
                label=result.label,
                cited_study_ids=result.cited_study_ids,
                rationale=result.rationale,
                cost_usd=result.cost_usd,
            )
        raise TypeError(f"reader returned {type(result).__name__}, expected Prediction")


def build_services(settings: Settings) -> Services:
    # Start-up time is a serverless cold start, so each phase is logged.
    started = time.perf_counter()
    retriever: Retriever | None = None
    reader: Reader | None = None
    try:
        built = _load_factory(settings.retriever_factory)()
        if not isinstance(getattr(built, "name", None), str) or not callable(
            getattr(built, "retrieve", None)
        ):
            raise TypeError("retriever factory did not return a bench.types.Retriever")
        retriever = cast(Retriever, built)
    except Exception:  # Logged and surfaced through /api/health as degraded.
        logger.exception("retriever unavailable (%s)", settings.retriever_factory)
    retriever_done = time.perf_counter()
    try:
        reader = _BenchReaderAdapter(_load_factory(settings.reader_factory)())
    except Exception:  # Logged and surfaced through /api/health as degraded.
        logger.exception("reader unavailable (%s)", settings.reader_factory)
    reader_done = time.perf_counter()

    parity: ParityRunner | None = None
    if retriever is not None and reader is not None:
        if not settings.parity_baseline.is_file():
            logger.warning("parity disabled: no baseline at %s", settings.parity_baseline)
        else:
            try:
                questions = load_medevidence(settings.dataset_path).questions
                parity = ParityRunner(questions, settings.parity_baseline, retriever, reader)
            except Exception:  # Logged and surfaced through /api/health as degraded.
                logger.exception("parity disabled: dataset unavailable")
    logger.info(
        "services built in %.1f s (retriever %.1f s, reader %.1f s, parity %.1f s)",
        time.perf_counter() - started,
        retriever_done - started,
        reader_done - retriever_done,
        time.perf_counter() - reader_done,
    )
    return Services(retriever=retriever, reader=reader, parity=parity)
