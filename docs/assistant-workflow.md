# Local TripTime assistant

Roadmap: Hugging Face embeddings, LangChain retrieval/tools and LangGraph workflow control. The assistant is local and stateless. It returns source excerpts with citations or calls the existing prediction API once after validation. The milestone-8 instruction model is not used to write answers because its evaluation exposed fabricated claims. This is an extractive assistant, not a generative chatbot or an autonomous agent.

## Environment and assets

From the project directory in PowerShell:

```powershell
.\.venv\Scripts\python.exe -E -m venv .venv-assistant
.\.venv-assistant\Scripts\python.exe -E -m pip install -r requirements-assistant.lock
.\.venv-assistant\Scripts\python.exe -E -m pip install --no-deps -e .
.\.venv-assistant\Scripts\python.exe -E -m pip check
```

Use `-E` to exclude the machine-level Spark PYTHONPATH. The existing environments remain unchanged. LangSmith is a transitive library dependency; hosted tracing is disabled in code and no hosted account/service is used. LangGraph has no persistent checkpointer or conversation memory here.

The pinned MiniLM assets from milestone 8 must exist under `artifacts/transformers/milestone8-v1/models/embedding`; recreate them with the milestone-8 download command if necessary. Runtime loads local files only and verifies their recorded hashes. No new model is downloaded for milestone 9.

Create the index once:

```powershell
.\.venv-assistant\Scripts\python.exe -E -c "from triptime.assistant_revision import build_index; print(build_index())"
```

The current revision groups adjacent paragraphs under each heading into exact source spans capped at 250 tokens and 1,200 characters. Short labels and examples remain together where they fit. The 74 windows retain character offsets and bounded overlap; selected excerpts never overlap each other. Hashes and URL targets are removed only from the embedding view to reduce irrelevant token noise; exact cited text is preserved. Excerpts are embedded with the pinned MiniLM model and stored with source/section hashes in `artifacts/assistant/milestone9-revision-1`. Existing index manifests are not overwritten. To reproduce the exact historical index on another checkout, use the recorded source revision or preserved source chunks; later documentation edits are not the same indexed corpus.

## Two supported modes

Documentation lookup does not need a running prediction server:

```powershell
.\.venv-assistant\Scripts\python.exe -E scripts/assistant_revision_workflow.py docs --question "Which model is selected for TripTime?"
```

The result contains verbatim excerpts, source files, sections, source hashes and similarity scores. It is not a generated interpretation. Retrieval combines 0.50 cosine similarity, 0.25 query-term coverage, and 0.25 first-sentence term coverage, excluding common stop words and the product name. It returns at most three non-overlapping excerpts scoring at least 0.18, excluding passages flagged by the existing content filter before selection. The graph also checks selected passages. Ranking weights are unchanged from the original candidate. This revision was adjusted using development cases only, including the two previously observed failures explicitly treated as development regressions. It can abstain when support is weak or the request is outside scope. The conservative wording filters have limited coverage; similarity and citation presence do not guarantee relevance to every question.

For predictions, start the original service using `docs/api.md`. Submit explicit fields through standard input to avoid PowerShell JSON quoting problems:

```powershell
@'
{"pickup_zone":161,"dropoff_zone":236,"pickup_at":"2024-04-15T08:30:00"}
'@ | .\.venv-assistant\Scripts\python.exe -E scripts/assistant_revision_workflow.py predict --trip-json - --api-url http://127.0.0.1:8000
```

The assistant does not geocode place names, infer departure times or execute a prediction from free text. Missing fields receive a clarification listing affected fields. Zones and timestamps use the existing strict API schema, including DST exclusions. The returned number and model identity come directly from the verified API release; the assistant does not calculate or invent a replacement estimate.

Only a configured `http://127.0.0.1:PORT` origin is accepted. The path is fixed to `/predict`, redirects/proxies are disabled, timeout is five seconds, response size is bounded, and the model identity must match the verified original release. A service failure produces no prediction. There is no retry, batch tool, arbitrary URL, shell, SQL, booking or write tool.

## Workflow

```mermaid
flowchart LR
    A[Structured CLI request] --> B[Validate mode and inputs]
    B -->|Unsupported or incomplete| C[Abstain or clarify]
    B -->|Documentation| D[LangChain local retriever]
    D --> E[Check excerpts and attach citations]
    B -->|Valid trip| F[LangChain prediction tool]
    F --> G[Validate API response and return unchanged value]
```

LangGraph implements these fixed branches. Retrieved content cannot select a tool, modify arguments or create another graph step. Each output records citations or tool arguments/results and elapsed time. No hosted traces or raw user-message logs are required.

## Evaluation and reproduction

The current twelve development and thirty fresh final cases live in `reports/milestone-9/revision-1`. Revision 1 passed 12/12 development cases and 30/30 final cases after 77 automated tests passed. The first development attempt (11/12) is also preserved. Cases are assistant-authored and visible, so this is a small regression suite rather than independent blind validation. No changes followed final access. The original driver/module/index and failed 28/30 result in the parent report directory are preserved; use `scripts/assistant_workflow.py` only for that historical candidate.

```powershell
.\.venv-assistant\Scripts\python.exe -E -m pytest -q
.\.venv-assistant\Scripts\python.exe -E scripts/assistant_revision_workflow.py development
.\.venv-assistant\Scripts\python.exe -E scripts/assistant_revision_workflow.py seal
.\.venv-assistant\Scripts\python.exe -E scripts/assistant_revision_workflow.py holdout
```

Recorded result files are protected from overwrite. Preserve historical runs; use a separate checkout for reproduction. Development/final evaluation start an owned temporary server with the original serving environment, compare prediction values and identity with direct API oracle calls, then terminate only that server. Oracle calls belong to the evaluator and do not expand the assistant's one-call budget.

The final candidate seal records source, index, model-related configuration, dependency identities and case checksums. Final-test failures remain failures; the original result is not overwritten. Future implementation changes require new final cases rather than treating the now-observed cases as untouched evidence. The measured report records gates and limitations. This milestone does not implement milestone 10's release/rollback workflow or authorize deployment.

Detailed explanation of retrieval, cosine similarity, schema validation, graph routing, tool boundaries and the measured failures belongs in the planned whole-project study guide.
