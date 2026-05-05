# promptops

A reference implementation for treating prompts as versioned, governed data assets — registry, validator, runtime examples, behavioral evaluation, CI gate, and AWS deployment. Companion code for the article series:

- **[PromptOps: The DataOps Playbook for Prompts](https://raguvind.com/writing/promptops-dataops-playbook-for-prompts)** — the architectural argument
- **Building a PromptOps Pipeline: From Git to Deployment** — the implementation walkthrough *(coming next)*

## What this demonstrates

The article argues that prompts are data assets and should be governed with the same discipline as data — versioning, lineage, validation, observability. This repo is the working slice of that discipline:

- **`prompts/`** — versioned prompt files in YAML. Source of truth.
- **`promptops_core/`** — shared Python module with the loader (`registry.py`), schema validator (`validator.py`), and structured event emitter (`observability.py`). Same import path in every runtime.
- **`examples/`** — Lambda + Glue jobs consuming the registry. Same import statement, different packaging.
- **`scripts/`** — `validate_prompts.py` (schema gate), `eval_prompts.py` (behavioral eval), and `build_artifacts.py` (Lambda Layer + Glue ZIP builder).
- **`tests/eval/`** — sample test cases per prompt for behavioral evaluation.
- **`.github/workflows/validate.yml`** — CI workflow blocking merges on schema or eval failure.
- **`serverless-compose.yml` + `*/serverless.yml`** — deploys Lambda Layer + Lambda function + Glue Job to AWS.

## Directory layout

```
promptops/
├── README.md
├── pyproject.toml                            # Python project config
├── package.json                              # Serverless Framework deps
├── serverless-compose.yml                    # Multi-service deploy orchestration
├── .gitignore
│
├── prompts/                                  # Versioned prompt library
│   └── customer_support/
│       └── intent_classifier.yaml            # Example prompt (v2)
│
├── promptops_core/                           # Shared loader + validator + observability
│   ├── __init__.py
│   ├── registry.py                           # load_prompt(id) → Prompt
│   ├── validator.py                          # Schema + content checks
│   ├── observability.py                      # log_prompt_event() helper
│   └── serverless.yml                        # Publishes Lambda Layer
│
├── examples/
│   ├── serverless.yml                        # Lambda + Glue deploy config
│   ├── lambda/
│   │   └── hello_world_lambda.py             # Lambda consuming registry via Layer
│   └── glue/
│       └── hello_world_data_extractor.py     # Glue consuming registry via --extra-py-files
│
├── scripts/
│   ├── validate_prompts.py                   # Schema validator (CI step 1)
│   ├── eval_prompts.py                       # Behavioral eval (CI step 2)
│   └── build_artifacts.py                    # Builds Lambda Layer + Glue ZIP
│
├── tests/
│   └── eval/                                 # Eval test cases per prompt
│       └── customer_support/
│           └── intent_classifier.yaml
│
└── .github/
    └── workflows/
        └── validate.yml                      # CI workflow
```

## Prompt schema (required fields)

| Field | Type | Purpose |
|---|---|---|
| `id` | string | Stable identifier, dot-namespaced |
| `version` | integer | Monotonically increasing per prompt |
| `owner` | string | Team accountable for the prompt |
| `model` | string | Target model (e.g. `claude-3-5-sonnet`) |
| `template` | string (multiline) | The prompt body |
| `tags` | list of strings | Searchable categorization |
| `parent` | integer (optional) | Lineage — version this one derives from |
| `metrics` | object (optional) | `baseline_accuracy`, `cost_per_call_usd`, etc. |
| `created`, `updated` | date | Lifecycle metadata |

## Quick start

```bash
# Install package (editable) + dev deps
pip install -e ".[dev]"

# 1. Validate prompt schema
python scripts/validate_prompts.py

# 2. Run behavioral evaluation (uses stub model, exits 1 if accuracy < baseline)
python scripts/eval_prompts.py --verbose

# 3. Build deployable artifacts
python scripts/build_artifacts.py

# Load a prompt in Python
python -c "from promptops_core.registry import load_prompt; p = load_prompt('customer-support.intent-classifier'); print(f'{p.id} v{p.version} (owner: {p.owner})')"
```

## CI — what runs on every PR

`.github/workflows/validate.yml` runs:

1. **Schema validation** (`scripts/validate_prompts.py`) — blocks merge if any prompt is missing required metadata, has a path/id mismatch, or has an empty template.
2. **Behavioral evaluation** (`scripts/eval_prompts.py`) — runs each prompt against its test cases, computes accuracy, fails the build if accuracy drops below `baseline_accuracy` declared in the prompt's metadata.

Both gates run on every PR to `main`. No prompt reaches production without passing.

## Examples — same import, two runtimes

Both files below use the identical import:

```python
from promptops_core.registry import load_prompt
from promptops_core.observability import log_prompt_event, EVENT_INVOKED, EVENT_COMPLETED

prompt = load_prompt("customer-support.intent-classifier")
log_prompt_event(EVENT_INVOKED, prompt, request_id="...")
```

What changes is **how the registry gets to the runtime**:

| Runtime | File | Packaging |
|---|---|---|
| **Lambda** | [`examples/lambda/hello_world_lambda.py`](examples/lambda/hello_world_lambda.py) | Lambda Layer (`/opt/python/promptops_core/`) |
| **Glue** | [`examples/glue/hello_world_data_extractor.py`](examples/glue/hello_world_data_extractor.py) | `--extra-py-files` ZIP on S3 |

Each invocation emits a structured `prompt_invoked` / `prompt_completed` event with `prompt_id` + `prompt_version` so observability can attribute any model output back to the exact prompt that produced it.

## Building deployable artifacts

```bash
python scripts/build_artifacts.py
```

Produces (in `dist/`):

- **`promptops_layer.zip`** — Lambda Layer ZIP. Upload as a Layer, attach to Lambda functions.
- **`promptops_glue.zip`** — Glue library ZIP. Upload to S3, reference in Glue job's `DefaultArguments` as `--extra-py-files`.

Both ZIPs contain the same source (`promptops_core/` + `prompts/` + `pyyaml`) packaged differently per runtime convention.

## Deploying to AWS

Set required environment variables before deploying:

```bash
export PROMPTOPS_BUCKET="<your-deployment-bucket>"
export PROMPTOPS_DEPLOY_ROLE="arn:aws:iam::<account>:role/<deploy-role>"
export PROMPTOPS_REGION="us-east-1"
```

Then:

```bash
npm install
npm run deploy:dev
```

This runs `serverless deploy` via Serverless Compose, which:

1. **`promptops-core`** service — runs `build_artifacts.py`, publishes the Lambda Layer, uploads `promptops_glue.zip` to `s3://<bucket>/glue-libraries/`.
2. **`promptops-examples`** service (depends on `promptops-core`) — uploads the Glue script to S3, deploys the `hello-world` Lambda function (attached to the Layer ARN exported by `promptops-core`), and registers the `hello-world-data-extractor` Glue Job referencing `promptops_glue.zip` via `--extra-py-files`.

To remove:

```bash
npm run remove:dev
```

## What's deferred (intentionally)

Phase 4 (next session + article #4):

- **Drift detection** — compare live invocation metrics (latency, cost, output distribution) against baselines in prompt metadata; alert on regressions
- **CloudWatch dashboards** — pre-built dashboards consuming the structured events
- **Behavioral eval against real models** — replace the stub classifier with a Bedrock / Anthropic / OpenAI client

## License

MIT
