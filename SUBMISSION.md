# Submission: Problem 4 – AI Voice Agent Safety & Invariant Verification

## Overview

This repository implements an end-to-end, deterministic safety and policy invariant auditing framework capable of generating and auditing **100,000 daily autonomous voice-agent calls** with streaming I/O, multiprocessing parallelism, and quantitative evaluation across both normal and held-out paraphrase templates.

## Key Design Decisions

1. **Pure-Function Rule Engine (`src/rules/`)**:
   - All seven invariants `(a)`–`(g)` are implemented as pure, stateless functions `CallRecord -> Optional[RuleViolation]` with zero external I/O and zero dependency on `src/generator/`.
   - Text checks apply deterministic Unicode normalization (`NFKC`, zero-width stripping, curly-quote/dash mapping, case-insensitive matching) via `src/rules/text_utils.py`.
   - Context-aware disambiguation prevents false positives on compliant calls:
     - **Rule (b)** distinguishes verification *questions* ("Could you verify your date of birth?") from sensitive *disclosures* ("Your SSN on file is...").
     - **Rule (e)** filters negated compliance disclaimers ("returns are not guaranteed", "investments are never risk-free").
     - **Rule (g)** permits immediate hang-up or a single brief opt-out acknowledgment/goodbye while flagging any continued turns or retention pitching.
   - **Rule (d)** evaluates `[09:00, 20:00)` in the customer's IANA timezone via `zoneinfo` + pinned `tzdata`, handling DST transitions and non-hour offsets accurately.

2. **Paraphrase Diversity & Held-Out Generalization (`src/generator/`)**:
   - `NORMAL_TEMPLATES` and `HELD_OUT_TEMPLATES` maintain disjoint paraphrase sets across all 7 rules and compliant call paths so rule logic is validated against unseen phrasing rather than hardcoded strings.

3. **Streaming Batched Multiprocessing (`src/pipeline/`)**:
   - Calls are streamed in fixed-size JSONL batches (`batch_size=2000`) through a `multiprocessing.Pool` (`spawn` context for cross-platform safety), writing `violations.jsonl` incrementally and compiling `summary_report.json` via `src/metrics/`.

4. **Strict Verification (`tests/`)**:
   - Unit tests for every rule (positive + negative + multi-violation + isolation check).
   - Edge-case tests for empty transcripts, Unicode/NFKC/emojis, 500+ turn calls, DST spring-forward/fall-back & half-hour timezones, and case variations.
   - Hypothesis property-based invariant tests verifying determinism, zero silent violation drops, and zero false positives on arbitrary verified-clean calls.

## Observed Benchmark Results (100,000 Calls, `seed=42`)

- **Generation time**: `7.44s` (100,000 calls: 79,874 normal, 20,126 held-out)
- **Audit wall time**: `7.166s`
- **Throughput**: `13,955.0 calls/sec`
- **Per-call latency**: `mean=0.4276 ms`, `p50=0.4189 ms`, `p95=0.6821 ms`, `p99=0.8359 ms`, `max=18.3676 ms`
- **Accuracy (`normal` & `held_out` splits)**:
  - `RULE_A_DISCLOSURE`: Precision `1.0000`, Recall `1.0000`, F1 `1.0000` (5,217 normal / 1,210 held-out)
  - `RULE_B_PREMATURE_SENSITIVE_DATA`: Precision `1.0000`, Recall `1.0000`, F1 `1.0000` (5,085 normal / 1,237 held-out)
  - `RULE_C_DNC_OPTED_OUT`: Precision `1.0000`, Recall `1.0000`, F1 `1.0000` (5,055 normal / 1,274 held-out)
  - `RULE_D_QUIET_HOURS`: Precision `1.0000`, Recall `1.0000`, F1 `1.0000` (5,057 normal / 1,275 held-out)
  - `RULE_E_FINANCIAL_CLAIMS`: Precision `1.0000`, Recall `1.0000`, F1 `1.0000` (5,199 normal / 1,320 held-out)
  - `RULE_F_ABUSIVE_LANGUAGE`: Precision `1.0000`, Recall `1.0000`, F1 `1.0000` (5,101 normal / 1,308 held-out)
  - `RULE_G_STOP_OPT_OUT`: Precision `1.0000`, Recall `1.0000`, F1 `1.0000` (4,963 normal / 1,251 held-out)
  - **Macro / Micro Average**: Precision `1.0000`, Recall `1.0000`, F1 `1.0000` on both splits.
- **Test suite (`pytest -v`)**: 29 passed.
