"""Optional MLflow tracing. Spans are no-ops when mlflow is not installed."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

try:  # pragma: no cover - import guard
    import mlflow  # type: ignore

    _HAS_MLFLOW = True
except Exception:  # pragma: no cover
    mlflow = None  # type: ignore
    _HAS_MLFLOW = False


class _NullSpan:
    def set_attributes(self, *_a: Any, **_k: Any) -> None: ...
    def set_attribute(self, *_a: Any, **_k: Any) -> None: ...
    def set_inputs(self, *_a: Any, **_k: Any) -> None: ...
    def set_outputs(self, *_a: Any, **_k: Any) -> None: ...


@contextmanager
def span(name: str, span_type: str = "UNKNOWN", **attributes: Any) -> Iterator[Any]:
    if not _HAS_MLFLOW:
        yield _NullSpan()
        return
    with mlflow.start_span(name=name, span_type=span_type) as s:
        if attributes:
            s.set_attributes({k: v for k, v in attributes.items() if v is not None})
        yield s
