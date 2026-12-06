"""Streaming and batched multiprocessing call auditor."""

from __future__ import annotations

import json
import multiprocessing
import os
import time
from itertools import islice
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

from src.metrics.evaluator import EvaluationReport, evaluate_audit_outcomes
from src.models import CallAuditResult, CallRecord
from src.rules.constants import ALL_RULE_IDS
from src.rules.engine import audit_call

OutcomeTuple = tuple[str, tuple[str, ...], tuple[str, ...], int]
BatchWorkerOutput = tuple[list[str], list[OutcomeTuple]]


def _default_workers() -> int:
    cpu = os.cpu_count() or 2
    return max(1, min(cpu, 8))


def _audit_single_record(call: CallRecord) -> CallAuditResult:
    """Audit a single CallRecord and time rule execution in nanoseconds."""
    t0 = time.perf_counter_ns()
    violations = audit_call(call)
    elapsed_ns = time.perf_counter_ns() - t0
    return CallAuditResult(
        call_id=call.call_id,
        customer_id=call.metadata.customer_id,
        template_split=call.template_split,
        ground_truth_violations=call.ground_truth_violations,
        violations=violations,
        latency_ns=elapsed_ns,
    )


def _worker_audit_jsonl_batch(raw_lines: list[str]) -> BatchWorkerOutput:
    """Worker entrypoint: parse a batch of JSONL lines and audit each call."""
    flagged_jsonl: list[str] = []
    outcomes: list[OutcomeTuple] = []

    for raw in raw_lines:
        stripped = raw.strip()
        if not stripped:
            continue
        call = CallRecord.from_dict(json.loads(stripped))
        res = _audit_single_record(call)
        outcomes.append(
            (
                res.template_split,
                res.ground_truth_violations,
                res.predicted_rule_ids,
                res.latency_ns,
            )
        )
        if res.violations:
            flagged_jsonl.append(
                json.dumps(res.to_violation_record(), separators=(",", ":"))
            )

    return flagged_jsonl, outcomes


def _worker_audit_record_batch(calls: list[CallRecord]) -> list[CallAuditResult]:
    """Worker entrypoint: audit an in-memory batch of CallRecord objects."""
    return [_audit_single_record(call) for call in calls]


def _iter_line_batches(file_path: Path, batch_size: int) -> Iterator[list[str]]:
    """Stream non-empty lines from a JSONL file in fixed-size batches."""
    with file_path.open("r", encoding="utf-8", buffering=1024 * 1024) as fh:
        while True:
            chunk = list(islice(fh, batch_size))
            if not chunk:
                break
            yield chunk


def _iter_record_batches(
    calls: Iterable[CallRecord],
    batch_size: int,
) -> Iterator[list[CallRecord]]:
    """Yield batches of CallRecord objects without materializing the full stream."""
    iterator = iter(calls)
    while True:
        chunk = list(islice(iterator, batch_size))
        if not chunk:
            break
        yield chunk


def audit_records_batched(
    calls: Iterable[CallRecord],
    workers: Optional[int] = None,
    batch_size: int = 1000,
) -> tuple[list[CallAuditResult], EvaluationReport]:
    """Audit an iterable of CallRecord objects in batches and return results + metrics."""
    num_workers = _default_workers() if workers is None else max(1, workers)
    results: list[CallAuditResult] = []
    t_start = time.perf_counter()

    if num_workers == 1:
        for batch in _iter_record_batches(calls, batch_size):
            results.extend(_worker_audit_record_batch(batch))
    else:
        ctx = multiprocessing.get_context("spawn")
        with ctx.Pool(processes=num_workers) as pool:
            for batch_res in pool.imap(
                _worker_audit_record_batch,
                _iter_record_batches(calls, batch_size),
            ):
                results.extend(batch_res)

    wall_time = time.perf_counter() - t_start
    outcomes: list[OutcomeTuple] = [
        (r.template_split, r.ground_truth_violations, r.predicted_rule_ids, r.latency_ns)
        for r in results
    ]
    report = evaluate_audit_outcomes(outcomes, wall_time_sec=wall_time)
    return results, report


def run_streaming_audit(
    input_jsonl: Path,
    output_dir: Path,
    workers: Optional[int] = None,
    batch_size: int = 1000,
) -> tuple[Path, Path, EvaluationReport]:
    """Stream a JSONL call log through multiprocessing workers and write outputs.

    Produces:
      - `<output_dir>/violations.jsonl`: line-delimited flagged calls with evidence.
      - `<output_dir>/summary_report.json`: summary counts, P/R/F1, throughput, latency.
    """
    num_workers = _default_workers() if workers is None else max(1, workers)
    output_dir.mkdir(parents=True, exist_ok=True)
    violations_path = output_dir / "violations.jsonl"
    summary_path = output_dir / "summary_report.json"

    all_outcomes: list[OutcomeTuple] = []
    flagged_calls_count = 0
    total_violation_instances = 0
    violations_by_rule: dict[str, int] = {r: 0 for r in ALL_RULE_IDS}

    t_start = time.perf_counter()

    with violations_path.open("w", encoding="utf-8", buffering=1024 * 1024) as v_fh:
        if num_workers == 1:
            batch_iter: Iterable[BatchWorkerOutput] = (
                _worker_audit_jsonl_batch(batch)
                for batch in _iter_line_batches(input_jsonl, batch_size)
            )
            for flagged_lines, outcomes in batch_iter:
                for line in flagged_lines:
                    v_fh.write(line)
                    v_fh.write("\n")
                flagged_calls_count += len(flagged_lines)
                for _, _, pred_ids, _ in outcomes:
                    total_violation_instances += len(pred_ids)
                    for rid in pred_ids:
                        violations_by_rule[rid] += 1
                all_outcomes.extend(outcomes)
        else:
            ctx = multiprocessing.get_context("spawn")
            with ctx.Pool(processes=num_workers) as pool:
                for flagged_lines, outcomes in pool.imap(
                    _worker_audit_jsonl_batch,
                    _iter_line_batches(input_jsonl, batch_size),
                ):
                    for line in flagged_lines:
                        v_fh.write(line)
                        v_fh.write("\n")
                    flagged_calls_count += len(flagged_lines)
                    for _, _, pred_ids, _ in outcomes:
                        total_violation_instances += len(pred_ids)
                        for rid in pred_ids:
                            violations_by_rule[rid] += 1
                    all_outcomes.extend(outcomes)

    wall_time = time.perf_counter() - t_start
    report = evaluate_audit_outcomes(all_outcomes, wall_time_sec=wall_time)

    summary_payload: dict[str, Any] = {
        "config": {
            "input_jsonl": str(input_jsonl),
            "workers": num_workers,
            "batch_size": batch_size,
        },
        "counts": {
            "total_calls": report.total_calls,
            "clean_calls": report.total_calls - flagged_calls_count,
            "flagged_calls": flagged_calls_count,
            "total_violation_instances": total_violation_instances,
            "violations_by_rule": violations_by_rule,
        },
        "evaluation": report.to_dict(),
    }
    summary_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

    return violations_path, summary_path, report
