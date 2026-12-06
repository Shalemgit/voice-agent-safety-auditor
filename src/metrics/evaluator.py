"""Precision/recall/F1, throughput, and per-call latency metrics calculation."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable, Sequence

from src.models import CallAuditResult
from src.rules.constants import ALL_RULE_IDS


@dataclass(frozen=True)
class RuleMetrics:
    """Binary classification metrics for a single safety invariant rule."""

    rule_id: str
    tp: int
    fp: int
    fn: int
    precision: float
    recall: float
    f1: float
    support: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SplitMetrics:
    """Aggregated per-rule and macro/micro metrics for a dataset split."""

    split: str
    total_calls: int
    clean_calls: int
    flagged_calls: int
    per_rule: dict[str, RuleMetrics]
    macro_precision: float
    macro_recall: float
    macro_f1: float
    micro_precision: float
    micro_recall: float
    micro_f1: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "split": self.split,
            "total_calls": self.total_calls,
            "clean_calls": self.clean_calls,
            "flagged_calls": self.flagged_calls,
            "per_rule": {k: v.to_dict() for k, v in self.per_rule.items()},
            "macro_precision": self.macro_precision,
            "macro_recall": self.macro_recall,
            "macro_f1": self.macro_f1,
            "micro_precision": self.micro_precision,
            "micro_recall": self.micro_recall,
            "micro_f1": self.micro_f1,
        }


@dataclass(frozen=True)
class LatencyStats:
    """Per-call audit latency summary statistics in milliseconds."""

    count: int
    mean_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    max_ms: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvaluationReport:
    """Full evaluation report across overall, normal, and held-out splits."""

    total_calls: int
    wall_time_sec: float
    throughput_calls_per_sec: float
    latency: LatencyStats
    overall: SplitMetrics
    normal: SplitMetrics
    held_out: SplitMetrics

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_calls": self.total_calls,
            "wall_time_sec": round(self.wall_time_sec, 4),
            "throughput_calls_per_sec": round(self.throughput_calls_per_sec, 2),
            "latency_ms": self.latency.to_dict(),
            "overall": self.overall.to_dict(),
            "normal": self.normal.to_dict(),
            "held_out": self.held_out.to_dict(),
        }


def compute_percentile(sorted_values: Sequence[float], pct: float) -> float:
    """Compute percentile via linear interpolation on pre-sorted values."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    lo = int(rank)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = rank - lo
    return float(sorted_values[lo] + frac * (sorted_values[hi] - sorted_values[lo]))


def _safe_div(num: float, den: float) -> float:
    return num / den if den > 0 else 0.0


def _build_rule_metrics(rule_id: str, tp: int, fp: int, fn: int) -> RuleMetrics:
    precision = _safe_div(tp, tp + fp)
    recall = _safe_div(tp, tp + fn)
    f1 = _safe_div(2.0 * precision * recall, precision + recall)
    return RuleMetrics(
        rule_id=rule_id,
        tp=tp,
        fp=fp,
        fn=fn,
        precision=round(precision, 6),
        recall=round(recall, 6),
        f1=round(f1, 6),
        support=tp + fn,
    )


def compute_split_metrics(
    split_name: str,
    records: Sequence[tuple[tuple[str, ...], tuple[str, ...]]],
) -> SplitMetrics:
    """Compute per-rule and macro/micro P/R/F1 from (ground_truth, predicted) pairs."""
    counts: dict[str, list[int]] = {r: [0, 0, 0] for r in ALL_RULE_IDS}
    clean_calls = 0
    flagged_calls = 0

    for gt_ids, pred_ids in records:
        gt_set = set(gt_ids)
        pred_set = set(pred_ids)
        if not pred_set:
            clean_calls += 1
        else:
            flagged_calls += 1

        for rule_id in ALL_RULE_IDS:
            in_gt = rule_id in gt_set
            in_pred = rule_id in pred_set
            if in_gt and in_pred:
                counts[rule_id][0] += 1
            elif not in_gt and in_pred:
                counts[rule_id][1] += 1
            elif in_gt and not in_pred:
                counts[rule_id][2] += 1

    per_rule: dict[str, RuleMetrics] = {}
    total_tp = total_fp = total_fn = 0
    for rule_id in ALL_RULE_IDS:
        tp, fp, fn = counts[rule_id]
        total_tp += tp
        total_fp += fp
        total_fn += fn
        per_rule[rule_id] = _build_rule_metrics(rule_id, tp, fp, fn)

    n_rules = len(ALL_RULE_IDS)
    macro_p = sum(m.precision for m in per_rule.values()) / n_rules
    macro_r = sum(m.recall for m in per_rule.values()) / n_rules
    macro_f1 = sum(m.f1 for m in per_rule.values()) / n_rules

    micro_p = _safe_div(total_tp, total_tp + total_fp)
    micro_r = _safe_div(total_tp, total_tp + total_fn)
    micro_f1 = _safe_div(2.0 * micro_p * micro_r, micro_p + micro_r)

    return SplitMetrics(
        split=split_name,
        total_calls=len(records),
        clean_calls=clean_calls,
        flagged_calls=flagged_calls,
        per_rule=per_rule,
        macro_precision=round(macro_p, 6),
        macro_recall=round(macro_r, 6),
        macro_f1=round(macro_f1, 6),
        micro_precision=round(micro_p, 6),
        micro_recall=round(micro_r, 6),
        micro_f1=round(micro_f1, 6),
    )


def compute_latency_stats(latencies_ns: Sequence[int]) -> LatencyStats:
    """Compute mean, p50, p95, p99, and max latency in milliseconds."""
    if not latencies_ns:
        return LatencyStats(count=0, mean_ms=0.0, p50_ms=0.0, p95_ms=0.0, p99_ms=0.0, max_ms=0.0)
    sorted_ms = sorted(ns / 1_000_000.0 for ns in latencies_ns)
    mean_ms = sum(sorted_ms) / len(sorted_ms)
    return LatencyStats(
        count=len(sorted_ms),
        mean_ms=round(mean_ms, 5),
        p50_ms=round(compute_percentile(sorted_ms, 50.0), 5),
        p95_ms=round(compute_percentile(sorted_ms, 95.0), 5),
        p99_ms=round(compute_percentile(sorted_ms, 99.0), 5),
        max_ms=round(sorted_ms[-1], 5),
    )


def evaluate_audit_outcomes(
    outcomes: Iterable[tuple[str, tuple[str, ...], tuple[str, ...], int]],
    wall_time_sec: float,
) -> EvaluationReport:
    """Build EvaluationReport from (split, gt_ids, pred_ids, latency_ns) tuples."""
    overall_pairs: list[tuple[tuple[str, ...], tuple[str, ...]]] = []
    normal_pairs: list[tuple[tuple[str, ...], tuple[str, ...]]] = []
    held_out_pairs: list[tuple[tuple[str, ...], tuple[str, ...]]] = []
    latencies_ns: list[int] = []

    for split, gt_ids, pred_ids, latency_ns in outcomes:
        pair = (gt_ids, pred_ids)
        overall_pairs.append(pair)
        if split == "held_out":
            held_out_pairs.append(pair)
        else:
            normal_pairs.append(pair)
        latencies_ns.append(latency_ns)

    total_calls = len(overall_pairs)
    throughput = total_calls / wall_time_sec if wall_time_sec > 0 else 0.0

    return EvaluationReport(
        total_calls=total_calls,
        wall_time_sec=wall_time_sec,
        throughput_calls_per_sec=throughput,
        latency=compute_latency_stats(latencies_ns),
        overall=compute_split_metrics("overall", overall_pairs),
        normal=compute_split_metrics("normal", normal_pairs),
        held_out=compute_split_metrics("held_out", held_out_pairs),
    )


def evaluate_results(results: Iterable[CallAuditResult], wall_time_sec: float) -> EvaluationReport:
    """Convenience wrapper evaluating CallAuditResult objects."""
    return evaluate_audit_outcomes(
        (
            (r.template_split, r.ground_truth_violations, r.predicted_rule_ids, r.latency_ns)
            for r in results
        ),
        wall_time_sec=wall_time_sec,
    )


def format_metrics_table(report: EvaluationReport) -> str:
    """Format an EvaluationReport as a clear console metrics table."""
    lines: list[str] = []
    lines.append("=" * 92)
    lines.append("AI VOICE AGENT SAFETY & INVARIANT AUDIT SUMMARY")
    lines.append("=" * 92)
    lines.append(
        f"Total Calls: {report.total_calls:,} | "
        f"Wall Time: {report.wall_time_sec:.3f}s | "
        f"Throughput: {report.throughput_calls_per_sec:,.1f} calls/sec"
    )
    lines.append(
        f"Per-Call Latency (ms): "
        f"mean={report.latency.mean_ms:.4f} | "
        f"p50={report.latency.p50_ms:.4f} | "
        f"p95={report.latency.p95_ms:.4f} | "
        f"p99={report.latency.p99_ms:.4f} | "
        f"max={report.latency.max_ms:.4f}"
    )

    for split_metrics in (report.normal, report.held_out, report.overall):
        lines.append("-" * 92)
        lines.append(
            f"Split: {split_metrics.split.upper()} "
            f"(calls={split_metrics.total_calls:,}, "
            f"clean={split_metrics.clean_calls:,}, "
            f"flagged={split_metrics.flagged_calls:,})"
        )
        lines.append(
            f"{'Rule ID':<34} {'Support':>8} {'TP':>7} {'FP':>6} {'FN':>6} "
            f"{'Prec':>8} {'Recall':>8} {'F1':>8}"
        )
        for rule_id in ALL_RULE_IDS:
            m = split_metrics.per_rule[rule_id]
            lines.append(
                f"{m.rule_id:<34} {m.support:>8} {m.tp:>7} {m.fp:>6} {m.fn:>6} "
                f"{m.precision:>8.4f} {m.recall:>8.4f} {m.f1:>8.4f}"
            )
        lines.append(
            f"{'Macro Average':<34} {'':>8} {'':>7} {'':>6} {'':>6} "
            f"{split_metrics.macro_precision:>8.4f} "
            f"{split_metrics.macro_recall:>8.4f} "
            f"{split_metrics.macro_f1:>8.4f}"
        )
        lines.append(
            f"{'Micro Average':<34} {'':>8} {'':>7} {'':>6} {'':>6} "
            f"{split_metrics.micro_precision:>8.4f} "
            f"{split_metrics.micro_recall:>8.4f} "
            f"{split_metrics.micro_f1:>8.4f}"
        )

    lines.append("=" * 92)
    return "\n".join(lines)
