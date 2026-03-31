"""Observability primitives for SDK operations."""

from __future__ import annotations

from collections import defaultdict
import logging
from time import perf_counter
from typing import Any


class MetricsCollector:
    """Collects lightweight in-memory counters and latency samples.

    Example:
        collector = MetricsCollector()
        collector.increment("search.success")
    """

    def __init__(self) -> None:
        """Initialize empty metric stores.

        Args:
            None.

        Returns:
            None.
        """

        self._counters: dict[str, int] = defaultdict(int)
        self._latencies: dict[str, list[float]] = defaultdict(list)

    def increment(self, metric: str, value: int = 1) -> None:
        """Increment a counter metric.

        Args:
            metric: Metric name.
            value: Counter increment value.

        Returns:
            None.
        """

        self._counters[metric] += value

    def observe_latency(self, metric: str, seconds: float) -> None:
        """Record a latency sample.

        Args:
            metric: Metric name.
            seconds: Duration in seconds.

        Returns:
            None.
        """

        self._latencies[metric].append(seconds)

    def snapshot(self) -> dict[str, Any]:
        """Return current counter and latency data.

        Args:
            None.

        Returns:
            A JSON-serializable metrics snapshot.
        """

        return {
            "counters": dict(self._counters),
            "latencies": {
                key: {
                    "count": len(values),
                    "avg": (sum(values) / len(values)) if values else 0.0,
                    "max": max(values) if values else 0.0,
                }
                for key, values in self._latencies.items()
            },
        }


class OperationTimer:
    """Context manager that records operation latency into a collector.

    Example:
        with OperationTimer(collector, "search"):
            ...
    """

    def __init__(self, collector: MetricsCollector, metric: str) -> None:
        """Store collector and metric name.

        Args:
            collector: Metrics collector instance.
            metric: Metric key for latency samples.

        Returns:
            None.
        """

        self.collector = collector
        self.metric = metric
        self._started_at = 0.0

    def __enter__(self) -> "OperationTimer":
        """Start timing.

        Args:
            None.

        Returns:
            The timer itself.
        """

        self._started_at = perf_counter()
        return self

    def __exit__(self, *_args: object) -> None:
        """Stop timing and record the sample.

        Args:
            *_args: Context manager exception arguments.

        Returns:
            None.
        """

        self.collector.observe_latency(self.metric, perf_counter() - self._started_at)


class StructuredLogger:
    """Wraps a standard logger with stable event formatting.

    Example:
        logger = StructuredLogger("manga_sdk.provider")
        logger.info("provider.search", provider="mangalib", query="solo")
    """

    def __init__(self, name: str) -> None:
        """Initialize the named logger.

        Args:
            name: Logger name.

        Returns:
            None.
        """

        self._logger = logging.getLogger(name)

    def info(self, event: str, **fields: object) -> None:
        """Log an informational structured event.

        Args:
            event: Event name.
            **fields: Serializable event fields.

        Returns:
            None.
        """

        self._logger.info("%s %s", event, fields)

    def warning(self, event: str, **fields: object) -> None:
        """Log a warning structured event.

        Args:
            event: Event name.
            **fields: Serializable event fields.

        Returns:
            None.
        """

        self._logger.warning("%s %s", event, fields)
