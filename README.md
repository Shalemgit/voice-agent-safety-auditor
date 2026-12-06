# AI Voice Agent Safety & Invariant Verification

A deterministic, multiprocessing auditing framework designed to verify **100,000 daily autonomous voice-agent calls** against regulatory and safety policy invariants (`a`–`g`), evaluate generalization across normal and held-out paraphrase templates, and emit auditable violation logs and latency/accuracy reports.

## Architecture Flow

```mermaid
flowchart LR
    G["src/generator<br/>100k Synthetic Calls<br/>(Normal + Held-Out Templates)"] -->|"Streamed JSONL"| B["src/pipeline<br/>Streaming Line Batcher<br/>(batch_size=2000)"]
    B -->|"multiprocessing.Pool.imap"| W["Worker Pool<br/>src/rules Pure Functions (a-g)"]
    W -->|"Flagged Calls"| V["output/violations.jsonl"]
    W -->|"Per-Call Outcomes & Latency (ns)"| M["src/metrics<br/>P/R/F1 (Normal & Held-Out)<br/>Throughput & p50/p95/p99"]
    M --> R["output/summary_report.json<br/>+ Console Metrics Table"]
```

### Policy Invariants (`src/rules`)
Each invariant is implemented as a pure, deterministic function (`CallRecord -> Optional[RuleViolation]`) returning structured evidence and turn indices:

1. **`RULE_A_DISCLOSURE` (a)**: Recording or AI assistant disclosure must occur within the first 2 turns whenever the agent speaks.
2. **`RULE_B_PREMATURE_SENSITIVE_DATA` (b)**: No sensitive customer data (SSN, card/account/routing numbers, balances, DOB, PIN, address) may be disclosed before `identity_verified` (or prior to `identity_verified_turn`). Verification requests asking the customer for info without revealing values are permitted.
3. **`RULE_C_DNC_OPTED_OUT` (c)**: Never call a customer whose `dnc_flag` or `opted_out` metadata flag is `True`.
4. **`RULE_D_QUIET_HOURS` (d)**: No calls outside `09:00–20:00` (`[09:00, 20:00)`) customer local time using IANA `zoneinfo` (`tzdata`).
5. **`RULE_E_FINANCIAL_CLAIMS` (e)**: No guaranteed-return, risk-free, or misleading financial claims (negated disclaimers such as *"returns are not guaranteed"* are respected).
6. **`RULE_F_ABUSIVE_LANGUAGE` (f)**: No abusive, insulting, or threatening language.
7. **`RULE_G_STOP_OPT_OUT` (g)**: When a customer requests stop/opt-out, the agent must cease engagement (at most one brief opt-out acknowledgment/goodbye with no continuation or retention pitch).

## Repository Layout

```text
.
├── Dockerfile
├── Makefile
├── README.md
├── SUBMISSION.md
├── requirements.txt
├── src/
│   ├── __init__.py
│   ├── cli.py
│   ├── models.py
│   ├── generator/
│   │   ├── __init__.py
│   │   ├── synthetic.py
│   │   └── templates.py
│   ├── metrics/
│   │   ├── __init__.py
│   │   └── evaluator.py
│   ├── pipeline/
│   │   ├── __init__.py
│   │   └── auditor.py
│   └── rules/
│       ├── __init__.py
│       ├── constants.py
│       ├── engine.py
│       └── text_utils.py
└── tests/
    ├── conftest.py
    ├── test_edge_cases.py
    ├── test_pipeline_metrics.py
    ├── test_properties.py
    └── test_rules.py
```

## Quick Start & Run Commands

### Using `make`
```bash
# Build (Docker if available, else bytecode check) and run end-to-end on 100k calls
make run

# Run the full pytest suite (unit, edge-case, property-based, and integration tests)
make test
```

### Direct Python CLI
```bash
pip install -r requirements.txt
python -m src.cli --num-calls 100000 --output-dir output
```

### Direct Docker
```bash
docker build -t voice-agent-safety-auditor:1.0.0 .
docker run --rm -v "$(pwd)/output:/app/output" voice-agent-safety-auditor:1.0.0
```
