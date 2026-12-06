"""End-to-end integration tests for streaming pipeline and metrics evaluation."""

from __future__ import annotations

import json
from pathlib import Path

from src.generator import write_synthetic_jsonl
from src.metrics import format_metrics_table
from src.pipeline import audit_records_batched, run_streaming_audit
from src.rules import ALL_RULE_IDS


def test_streaming_pipeline_and_metrics_end_to_end(tmp_path: Path) -> None:
    calls_path = tmp_path / "calls.jsonl"
    out_dir = tmp_path / "output"

    write_synthetic_jsonl(
        output_path=calls_path,
        num_calls=400,
        seed=123,
        held_out_ratio=0.25,
    )

    violations_path, summary_path, report = run_streaming_audit(
        input_jsonl=calls_path,
        output_dir=out_dir,
        workers=2,
        batch_size=100,
    )

    assert violations_path.exists()
    assert summary_path.exists()
    assert report.total_calls == 400
    assert report.normal.total_calls + report.held_out.total_calls == 400
    assert report.throughput_calls_per_sec > 0
    assert 0.0 <= report.latency.p50_ms <= report.latency.p95_ms <= report.latency.p99_ms

    for split_metrics in (report.normal, report.held_out, report.overall):
        for rule_id in ALL_RULE_IDS:
            rm = split_metrics.per_rule[rule_id]
            if rm.support > 0:
                assert rm.precision == 1.0
                assert rm.recall == 1.0
                assert rm.f1 == 1.0

    # Verify JSONL structure
    flagged_lines = [
        json.loads(line)
        for line in violations_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    summary_data = json.loads(summary_path.read_text(encoding="utf-8"))
    assert len(flagged_lines) == summary_data["counts"]["flagged_calls"]
    assert summary_data["counts"]["total_calls"] == 400

    table = format_metrics_table(report)
    assert "NORMAL" in table
    assert "HELD_OUT" in table
    assert "p50=" in table


def test_multiprocessing_matches_single_process(tmp_path: Path) -> None:
    calls_path = tmp_path / "calls.jsonl"
    write_synthetic_jsonl(output_path=calls_path, num_calls=120, seed=99)

    _, _, report_single = run_streaming_audit(
        input_jsonl=calls_path,
        output_dir=tmp_path / "single",
        workers=1,
        batch_size=30,
    )
    _, _, report_multi = run_streaming_audit(
        input_jsonl=calls_path,
        output_dir=tmp_path / "multi",
        workers=2,
        batch_size=30,
    )

    assert report_single.overall.flagged_calls == report_multi.overall.flagged_calls
    assert report_single.overall.micro_f1 == report_multi.overall.micro_f1

    # Also test in-memory batched auditor
    from src.generator import iter_synthetic_calls

    calls = list(iter_synthetic_calls(num_calls=40, seed=7))
    res1, _ = audit_records_batched(calls, workers=1, batch_size=10)
    res2, _ = audit_records_batched(calls, workers=2, batch_size=10)
    assert [r.predicted_rule_ids for r in res1] == [r.predicted_rule_ids for r in res2]
