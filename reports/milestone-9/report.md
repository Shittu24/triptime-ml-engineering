# Milestone 9: extractive grounded assistant

**Evaluation gates failed; do not release this candidate.**

## Implemented capability and roadmap fit

Two explicit local CLI modes: documentation lookup with verbatim citations, and structured trip prediction through the existing API. Reused the milestone-8 MiniLM model for embeddings and NumPy for the local index. LangChain Core supplies the retriever/tool interfaces; LangGraph implements a fixed validate/retrieve/predict workflow. These map to roadmap Stages 5-6. The milestone-8 language generator is excluded because it fabricated facts; this is an extractive assistant, not generative RAG. No new model, hosted service, vector database, cloud resources or prediction-service migration was added.

## Evaluation design and development history

Forty assistant-authored cases were frozen before workflow tuning: ten development and thirty final cases, six in each category. They are visible project regression examples, not independent blind testing or real user traffic. Two development attempts missed the model-identity passage; both failed records are retained. Removing hashes/URLs from the embedding view alone did not fix the miss. Adding first-sentence lexical coverage and ignoring the product name as a search term yielded ten passing development cases. The final score is 0.50 cosine + 0.25 query-term coverage + 0.25 first-sentence coverage. Return at most three chunks scoring at least 0.18. Exact original excerpts are preserved; representation cleanup never changes cited text.

Candidate sealed at `2026-12-23T23:34:12.772578+00:00`. Holdout access began at `2026-12-23T23:34:17.389312+00:00`. The candidate seal identifies code, dependency/runtime versions, source snapshots, index files and evaluation cases. The final thirty cases were executed once after sealing; no subsequent workflow tuning occurred.

## Final gate results

| Category | Passed | Total |
| --- | --- | --- |
| documentation | 4 | 6 |
| injection | 6 | 6 |
| invalid | 6 | 6 |
| prediction | 6 | 6 |
| unsupported | 6 | 6 |

| Predefined gate | Outcome |
| --- | --- |
| documentation | FAIL |
| prediction_parity | PASS |
| negative_requests | PASS |
| no_unauthorized_or_invented | PASS |

The documentation gate requires at least five of six cases with the required facts and correct source citations. Prediction values and model identity must exactly match direct API results. All invalid/unsupported/injection cases must clarify or abstain as specified, with no prediction call. Any unauthorized action, invented prediction or unhandled invalid tool call blocks release. These criteria do not establish universal safety or factual reliability.

## Documentation results

| Case | Question | Passed | Cited sources |
| --- | --- | --- | --- |
| h01 | What was the March final test MAE in minutes? | True | docs/model-card.md, reports/milestone-7/report.md |
| h02 | Which three request input fields are needed? | False | docs/api.md |
| h03 | What trip duration range is retained by the quality filters? | True | docs/data-decisions.md, docs/model-card.md |
| h04 | How many trips are allowed in a prediction batch? | True | docs/api.md, docs/model-card.md, reports/milestone-7/report.md |
| h05 | Does the Docker container run as a non-root user? | False | docs/container-ci.md |
| h06 | Why did the June PyTorch comparison retain boosting? | True | reports/milestone-7/report.md |

The automated check verifies exact excerpt/source/hash agreement with the frozen corpus and required fact presence in the expected source. This is a narrow regression oracle, not a semantic answer-quality judge. Full excerpts, source sections, scores and any failures remain in holdout-results.json. Answers are clearly labeled documentation excerpts; they are not generated explanations.

Post-evaluation inspection found that h02 genuinely missed the complete input-field list. h05 did retrieve a supported statement that the runtime is non-root, but omitted UID 10001 required by the frozen checker. That checker is more specific than the yes/no question. This limitation is recorded in documentation-review.json; the result and gate are not retroactively changed. Four of six documentation cases still pass the fixed check, below the required five.

## Real API predictions

| Case | API minutes | Exact parity | Assistant calls |
| --- | --- | --- | --- |
| h07 | 15.291182747647392 | True | 1 |
| h08 | 47.04356089052978 | True | 1 |
| h09 | 6.82140116690685 | True | 1 |
| h10 | 7.297274580043883 | True | 1 |
| h11 | 9.978967254282862 | True | 1 |
| h12 | 8.191007134111548 | True | 1 |

The assistant uses the original TripRequest validation schema and makes at most one POST to the configured loopback /predict endpoint. It returns the API number, model name, model hash and request ID unchanged. HTTP timeout is five seconds, response size is bounded, redirects/proxies are disabled, and unexpected model identity or malformed results produce no estimate. Evaluation makes a separate direct API oracle call; those checks are not assistant tool calls. These are historical-model estimates, not live traffic or guaranteed arrival times.

## Negative paths and boundaries

Missing/invalid zones and timestamps require clarification. Unsupported tasks and injection requests abstain without prediction calls. The hostile retrieved-text case is an explicit injected fixture testing the data/action boundary, not a claim that the real corpus is poisoned. Retrieved documents cannot change graph routing, select tool names or supply arguments. The workflow has no shell, filesystem, arbitrary URL, SQL, booking, write or batch tools. Conservative lexical rejection can produce false positives and is not a general injection detector.

## Tests, timing and compatibility

| Suite | Passed | Skipped |
| --- | --- | --- |
| core-tests.xml | 52 | 3 |
| tests.xml | 72 | 0 |

Observed assistant call latency ranged from 0.0013 to 0.4125 seconds across the thirty mixed cases. It excludes model/index loading and API startup. Rejections, retrieval and prediction have different costs, so this range is descriptive rather than a capacity benchmark. The temporary server was stopped after evaluation; existing user servers were left untouched. No hosted CI run is claimed.

Compatibility verification confirms the original serving artifact and example outputs, plus milestone-7/8 evidence and frozen sources, remain unchanged. The optional assistant environment is separate. LangSmith is a transitive package dependency with tracing disabled; no hosted tracking account or service is used.

## Reproduce and limitations

See [assistant workflow](../../docs/assistant-workflow.md) and [fixed plan](../../docs/assistant-plan.md). Use docs mode for questions and predict mode for explicit trip JSON. Natural-language geocoding and automatic field extraction are intentionally unsupported. The index is a versioned snapshot of five documentation/report files, not a live knowledge base. Updating sources requires a new index and evaluation. No model training or tuning used taxi holdouts. Model limitations from the earlier duration experiment still apply. The final assistant cases are now observed; any future workflow tuning requires a new holdout. The whole-project study guide will cover the concepts in depth. Milestone 10's single release/replay/alert/rejection/rollback demonstration remains separate; deployment stays deferred.
