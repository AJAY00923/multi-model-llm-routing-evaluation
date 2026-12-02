# Multi-Model LLM Routing and Evaluation Framework

Offline-first engineering laboratory for capability-aware routing, structured responses, failure handling and reproducible evaluation of supply-chain tasks. No credentials required for the default workflow. Companion project to the Autonomous Supply Chain Agent.

## Business problem

Different models may vary in cost, supported tasks, latency and quality. A routing policy should filter ineligible models before ranking candidates, expose its reasoning and evaluate decisions against known expectations.

## Architecture

```mermaid
flowchart TD
 A[Request] --> B[Task and budget filters]
 B --> C[Routing strategy]
 C --> D[Provider interface]
 D --> E[Mock parser]
 E --> F[Schema validation]
 F -->|Invalid| C
 F -->|Valid| G[Result and trace]
 H[Versioned fixtures] --> A
 G --> I[Evaluation metrics and reports]
```

## Quick start

Python 3.12, uv and macOS/Linux are supported by the intended setup. From repository root:

```bash
uv sync --python 3.12 --extra dev --no-editable
uv run --no-sync python -m pytest -q
uv run --no-sync python -m llm_router.evaluate
uv run --no-sync python -m uvicorn llm_router.api:app --host 127.0.0.1 --port 8001
```

Swagger: http://127.0.0.1:8001/docs

```bash
curl -X POST http://127.0.0.1:8001/route -H 'Content-Type: application/json' -d '{"task":"extract","text":"SKU-001 quantity: 25","strategy":"cheapest"}'
```

## Routing strategies

Fixed baseline (mock-general), cheapest, fastest, highest configured quality, balanced, budget and capability. All candidates must support the task and fit the configured per-request budget. Scores and latency hints are explicitly illustrative, not measured model performance. All default mocks have zero configured price and share the same deterministic parser. The balanced score minimizes `0.5*(1-quality_hint)+0.5*latency_hint/10+price_per_request`. Failures move to the next eligible candidate. A fixed baseline has no alternative.

## Evaluation

30 synthetic fixtures cover extraction, shipment classification and replenishment threshold decisions. Three strategies × two prompt versions = 180 executed offline cases. Exact match compares dictionaries; field precision/recall/F1 compare correct key-value pairs. Schema validity requires task-specific validation. Timings measure local Python execution. Reports in `reports/offline/` contain actual executed results. The mock parser ignores prompt text, so the prompt-hash comparison demonstrates regression infrastructure only, not prompt effectiveness. The simple fixtures are not evidence of real LLM performance. There are no live model benchmark results or measured cost savings.

## API

GET `/health`, `/models`, `/benchmarks`, `/metrics`, `/traces`; POST `/route`, `/evaluate`. Metrics and traces read the last CLI-generated reports; `/evaluate` computes fresh summary metrics without overwriting those reports. API is unauthenticated and intended for local demonstrations.

## Optional live OpenRouter smoke test

No live call is needed for the offline demo. The separate opt-in adapter is protocol-tested with simulated HTTP responses; real inference has not been verified. Obtain a key at https://openrouter.ai/keys and choose a currently available model with a `:free` suffix. Free quotas and availability may change. No paid model identifier is accepted by this smoke-test CLI. This is not a hard spending guarantee. Never commit credentials.

```bash
# zsh
read -s 'OPENROUTER_API_KEY?API key: '
export OPENROUTER_API_KEY
uv run --no-sync python -m llm_router.openrouter --model 'REPLACE_WITH_FREE_MODEL:free' --task extract --text 'SKU-001 quantity: 25'
unset OPENROUTER_API_KEY
```

Protocol reference: https://openrouter.ai/docs/api/api-reference/chat/send-chat-completion-request

## Docker

```bash
docker build -t llm-router .
docker run --rm -p 127.0.0.1:8001:8000 llm-router
```

Container build and GitHub Actions have not been independently executed during creation.

## Layout

- `src/llm_router/core.py`: schemas, registry, routing and mock execution
- `src/llm_router/evaluate.py`: benchmark and report writer
- `src/llm_router/api.py`: local REST interface
- `src/llm_router/openrouter.py`: optional standalone live smoke test
- `evaluations/tasks.json`: synthetic expected outcomes
- `tests/`: policy, validation, fallback and API tests
- `reports/offline/`: generated benchmark artifacts

## Limitations and next steps

This is an MVP, not a production multi-provider gateway. OpenAI and Anthropic adapters exist in the companion project, not this repository. Gemini, local Hugging Face, actual live routing, persistent registry, measured-quality routing, retry/backoff, token-budget enforcement, real pricing, live prompt regression, authentication and advanced supply-chain tasks are future work. Mock fallback tests simulate failures; the live smoke test fails explicitly rather than switching to a mock. No production claims are made.
