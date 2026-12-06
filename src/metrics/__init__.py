"""Metrics evaluation package for rule accuracy, throughput, and latency."""

from src.metrics.evaluator import (
    EvaluationReport,
    LatencyStats,
    RuleMetrics,
    SplitMetrics,
    compute_latency_stats,
    compute_percentile,
    compute_split_metrics,
    evaluate_audit_outcomes,
    evaluate_results,
    format_metrics_table,
)

__all__ = [
    "EvaluationReport",
    "LatencyStats",
    "RuleMetrics",
    "SplitMetrics",
    "compute_latency_stats",
    "compute_percentile",
    "compute_split_metrics",
    "evaluate_audit_outcomes",
    "evaluate_results",
    "format_metrics_table",
]
