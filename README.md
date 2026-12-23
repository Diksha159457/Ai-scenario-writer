# Scenario Studio — AI Scenario Writer 2.0

[![Live Demo](https://img.shields.io/badge/Live_Demo-Streamlit-FF4B4B)](https://scenario-studio-diksha.streamlit.app/)
[![CI](https://github.com/Diksha159457/Ai-scenario-writer/actions/workflows/ci.yml/badge.svg)](https://github.com/Diksha159457/Ai-scenario-writer/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue) ![Tests](https://img.shields.io/badge/local_tests-42_passed-green)

A bilingual LLM engineering workspace for structured workplace simulations, model evaluation and inference observability. Originally developed for the AI Engineering Challenge (Group 2), and extended with persistent telemetry and controlled model comparisons.

## Features

| Workspace | Capability |
|---|---|
| Scenario Playground | Generate English and Hindi workplace simulations for different learner personas |
| Performance Overview | Inspect latency, validation, retries, token usage and estimated cost; export CSV |
| Model Arena | Compare models on identical inputs |
| Evaluation Lab | Run automated bilingual benchmarks on a ten-case dataset |

Original challenge demo: [Loom](https://loom.com/share/d02e80deb330482588550dbe79527ecb).

## Architecture

```mermaid
flowchart TD
    UI[Streamlit workspace] --> V[Pydantic input validation]
    V --> P[Prompt builder]
    P --> G[Generation orchestrator]
    G --> L[Groq LLM API]
    L --> J[JSON parsing and schema validation]
    J --> Q[Input-aware quality checks]
    J -->|Invalid| R[Corrective feedback and bounded retries]
    Q -->|Quality warning| R
    L -->|Provider error| R
    R -->|Attempts remaining| G
    Q --> O[Structured scenario or warning-bearing result]
    G --> T[Generation report]
    T --> M[Token and cost metrics]
    M --> S[(SQLite telemetry)]
    S --> A[Plotly analytics and CSV export]
```

The generation engine validates strict Pydantic contracts, including strategy identifiers, distinct rubric scores and minimum content requirements. Failed attempts are classified as JSON, schema, quality or provider errors. Corrective feedback and bounded retries improve reliability; provider failures use backoff. Soft quality warnings may remain after retries. Input-aware checks include language-script ratios and specificity heuristics.

## Measured results

Local verification on macOS, Python 3.13.9: **42 tests passed**, 77% statement coverage across `src`, 93% generator coverage, 100% analytics module coverage. Ruff linting passed. CI across Python 3.10–3.12 is configured; verify the release commit's checks separately.

### Live telemetry — 23 December 2026

| Metric | Observed result |
|---|---:|
| Recorded requests | 38 |
| Final schema-valid / warning-free | 38/38 |
| First-attempt success | 36/38 (94.74%) |
| Retried requests recovered | 2/2 |
| p95 end-to-end latency | 9.84 s |
| Recorded tokens | 75,280 (31 complete records) |
| Cost estimates available | 10/38 |

### Latest matched bilingual evaluation

Two English and two Hindi cases per model, one run per case in this batch.

| Metric | GPT-OSS 120B | GPT-OSS 20B |
|---|---:|---:|
| Valid and warning-free | 4/4 | 4/4 |
| Mean latency | 2.721 s | 2.534 s |
| Tokens | 10,424 | 9,455 |
| Estimated USD | $0.005615 | $0.002511 |

The smaller model used approximately 55.3% less estimated inference cost in this batch. Earlier runs showed that retries can reverse the latency advantage. These small, non-independent samples are descriptive, not evidence of universal reliability or semantic accuracy.

Evidence: [generation telemetry](docs/benchmarks/generations.csv), [matched evaluation](docs/benchmarks/evaluation.csv), [arena comparison](docs/benchmarks/arena.csv). Generation IDs and timestamps were removed for publication; the exports overlap and should not be added together. Missing usage and cost are unknown, not zero.

## Quick start

```bash
git clone https://github.com/Diksha159457/Ai-scenario-writer.git
cd Ai-scenario-writer
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[ui,dev]'
```

Set `GROQ_API_KEY` in your local environment using your own provider key. Never commit it. Optional pricing configuration (USD per million tokens, update against current provider pricing):

```bash
export SCENARIO_PRICING_JSON='{"openai/gpt-oss-120b":{"input":0.33,"output":0.71},"openai/gpt-oss-20b":{"input":0.17,"output":0.36}}'
streamlit run app.py
```

Open http://localhost:8501. Pricing is configurable, and estimates are not invoices. The database defaults to `outputs/analytics.sqlite3`; override with `SCENARIO_ANALYTICS_DB`.

## Example input

```json
{"icp_type":"high_wage","milestone_code":"M03","skill_target":"stakeholder_communication","language":"en"}
```

The output includes episode title, scene, characters, opening dialogue, three strategy choices, success criteria, rubric and learning transfer targets. See `tests/fixtures/` for examples.

## Repository structure

```text
app.py                 Streamlit application
analytics_view.py      Analytics charts and tables
studio_pages.py        Model comparison and evaluation UI
src/
  schemas.py           Input/output contracts
  prompt_builder.py    Persona and language-aware prompts
  generator.py         Generation, validation and retries
  quality.py           Automated quality heuristics
  analytics.py         SQLite telemetry
  metrics.py           Cost estimation
  evaluate.py          CLI reliability evaluation
  run_demo.py          CLI demo
  run_batch.py         Batch generation
 tests/                Offline tests, fixtures and sample inputs
 docs/benchmarks/      Exported benchmark evidence
```

## Testing and evaluation

```bash
ruff check .
ruff format --check .
python -m pytest -q --cov=src --cov-report=term-missing
```

Offline tests use scripted completions and do not require an API key. Live evaluation consumes provider quota:

```bash
python -m src.evaluate --models openai/gpt-oss-120b openai/gpt-oss-20b --repeats 2 --out outputs/eval_report.md
```

## Docker and deployment

```bash
docker build -t scenario-studio .
docker run --rm -p 8501:8501 -e GROQ_API_KEY -e SCENARIO_PRICING_JSON -v scenario-data:/app/outputs scenario-studio
```

Docker execution and hosted deployment are not yet verified. Restrict access before exposing live generation; use authentication, quotas and rate limits. Do not expose shared telemetry to untrusted users. Use durable storage for SQLite. The analytics database does not store prompts, generated scenarios or raw provider errors; initialization and input validation failures may not be captured.

## Limitations

- Schema validity and heuristic quality checks do not establish human-rated semantic quality.
- The live sample is small; repeated cases and shared provider conditions limit generalization.
- Missing token metadata from any attempt can make request-level usage incomplete.
- Cost estimates depend on configured rates and do not account for all billing discounts.
- Backend coverage excludes UI interaction coverage; CLI runners remain untested.

## Author

Diksha Shahi · [GitHub](https://github.com/Diksha159457)

---

## Live Application

**[Launch Scenario Studio](https://scenario-studio-diksha.streamlit.app/)**

Deployed on Streamlit Community Cloud.

The application supports bilingual scenario generation,
LLM benchmarking, inference observability, and automated
output validation.

## Application Screenshots

### 1. Performance Analytics

Monitor generation reliability, latency, token consumption,
schema validity, and estimated inference costs.

![Performance Analytics](docs/screenshots/analytics.png)

### 2. Retry and Failure Analysis

Inspect retry recovery, provider failures, schema rejection,
and historical generation telemetry.

![Retry Analysis](docs/screenshots/retry-analysis.png)

### 3. Model Arena

Compare GPT-OSS 120B and GPT-OSS 20B using identical
scenario inputs.

![Model Arena](docs/screenshots/model-arena.png)

![Model Comparison Results](docs/screenshots/arena-details.png)

### 4. Evaluation Lab

Run controlled bilingual evaluations and compare model
reliability, latency, token consumption, and estimated costs.

![Evaluation Lab](docs/screenshots/evaluation-lab.png)

![Evaluation Results](docs/screenshots/evaluation-results.png)

> Screenshots represent recorded development benchmarks.
> Schema validity and automated quality checks do not
> establish human-rated semantic accuracy.

