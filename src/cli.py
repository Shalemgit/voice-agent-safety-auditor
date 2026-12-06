"""Command-line interface for end-to-end synthetic generation and safety auditing."""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path
from typing import Optional, Sequence

from src.generator.synthetic import write_synthetic_jsonl
from src.metrics.evaluator import format_metrics_table
from src.pipeline.auditor import run_streaming_audit


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="AI Voice Agent Safety & Invariant Verification Pipeline",
    )
    parser.add_argument(
        "--num-calls",
        type=int,
        default=100_000,
        help="Number of synthetic calls to generate when --input-jsonl is omitted (default: 100000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed for deterministic synthetic generation (default: 42).",
    )
    parser.add_argument(
        "--held-out-ratio",
        type=float,
        default=0.20,
        help="Fraction of calls generated from held-out paraphrase templates (default: 0.20).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=2000,
        help="Number of calls per multiprocessing batch (default: 2000).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=max(1, min(os.cpu_count() or 2, 8)),
        help="Number of multiprocessing worker processes.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="Directory for violations.jsonl, summary_report.json, and generated calls.",
    )
    parser.add_argument(
        "--input-jsonl",
        type=Path,
        default=None,
        help="Optional path to an existing call JSONL file (skips synthetic generation).",
    )
    parser.add_argument(
        "--keep-calls-jsonl",
        action="store_true",
        help="Retain the generated calls.jsonl file in output-dir after auditing.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Run generation (if needed), streaming multiprocessing audit, and print metrics."""
    parser = build_parser()
    args = parser.parse_args(argv)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    generated_temp = False

    if args.input_jsonl is not None:
        calls_path = args.input_jsonl
    else:
        calls_path = args.output_dir / "calls.jsonl"
        t_gen = time.perf_counter()
        write_synthetic_jsonl(
            output_path=calls_path,
            num_calls=args.num_calls,
            seed=args.seed,
            held_out_ratio=args.held_out_ratio,
        )
        gen_elapsed = time.perf_counter() - t_gen
        print(
            f"Generated {args.num_calls:,} synthetic calls "
            f"(seed={args.seed}, held_out_ratio={args.held_out_ratio:.0%}) "
            f"in {gen_elapsed:.2f}s -> {calls_path}"
        )
        generated_temp = True

    violations_path, summary_path, report = run_streaming_audit(
        input_jsonl=calls_path,
        output_dir=args.output_dir,
        workers=args.workers,
        batch_size=args.batch_size,
    )

    if generated_temp and not args.keep_calls_jsonl and calls_path.exists():
        calls_path.unlink()

    print(format_metrics_table(report))
    print(f"Violations written to: {violations_path}")
    print(f"Summary report written to: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
