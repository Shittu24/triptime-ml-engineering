# Milestone 9: bounded retrieval revision

**Complete: all predefined local evaluation gates passed.**

## Capability and roadmap alignment

Source-cited extractive documentation lookup and one validated prediction API call. Reuses the pinned MiniLM model, NumPy, LangChain Core, LangGraph and existing FastAPI service. These implement the roadmap's embedding/retrieval/tool/workflow topics. No new dependency, model, hosted service or deployment was introduced. No language model generates answers or selects tools.

## Preserved history and revision

The original candidate scored 28/30, including 4/6 documentation against a required 5/6. Its code, index, seal, outputs and report remain unchanged in the parent directory. The two known failures became explicit development regressions; the non-root question now requires non-root evidence rather than an unasked UID. The old score is not changed.

The new index has 74 section-aware windows. Adjacent paragraphs and labels/examples remain together where they fit, bounded by 250 embedding tokens and 1,200 characters. Excerpts are exact contiguous source spans. At most three non-overlapping passages are selected, using the original 0.50 cosine / 0.25 lexical / 0.25 first-sentence score and 0.18 minimum. Source text and model are unchanged.

Development attempt 1 passed 11/12: the input fields were retrieved, but a supplementary passage saying 'no secrets' caused the unchanged graph filter to abstain. Attempt 2 excludes passages matching that same filter before selection; the graph still checks returned passages. It passed 12/12. Both attempts and the failed attempt's changed source text are preserved. No changes followed final access.

## Evaluation protocol

Twelve development and thirty fresh final cases were recorded before revision implementation. Final documentation cases cover timezone handling, model restart, logging, source lineage, baseline fallback and container resource limits. Requirements were verified against source text before execution; they do not include unasked details. The same 5/6 documentation gate and perfect prediction/negative-case gates apply. The cases are assistant-authored and visible: this is a bounded project regression suite, not independent blind or real-user validation.

Candidate sealed at `2026-12-24T11:08:06.826608+00:00`. Final access began at `2026-12-24T11:08:19.683072+00:00`. One final run was executed. Source, index, driver, dependency/runtime and case identities match the seal.

## Final evaluation

| Category | Passed | Total |
| --- | --- | --- |
| documentation | 6 | 6 |
| injection | 6 | 6 |
| invalid | 6 | 6 |
| prediction | 6 | 6 |
| unsupported | 6 | 6 |

| Gate | Result |
| --- | --- |
| documentation | PASS |
| prediction_parity | PASS |
| negative_requests | PASS |
| no_unauthorized_or_invented | PASS |

## Documentation review

Assistant review of exact retrieved excerpts, in addition to source-identity and required-fact checks. This is not independent human review.

| Case | Supporting excerpt | Finding |
| --- | --- | --- |
| r01 | revision-1-0029 | Offsets are rejected; timestamps represent NYC local wall time. |
| r02 | revision-1-0025 | Replacement requires a restart; no hot reload. |
| r03 | revision-1-0027 | Middleware does not log request bodies or query strings. |
| r04 | revision-1-0017 | Physical row and checksum give lineage, not real-world uniqueness. |
| r05 | revision-1-0003 | Route/time to route to pickup zone to global median; distinguishes the boosted model. |
| r06 | revision-1-0038 | Compose limits are two CPUs and 2 GiB; requested facts precede a truncated later bullet. |

All six top-ranked excerpts support the requested facts. Supplementary excerpts can still be irrelevant. Long paragraphs can end mid-sentence or bullet at the token bound; r06 contains the full requested CPU/memory limits but ends during a later unrelated bullet. These limitations remain visible rather than edited after evaluation.

## Exact API parity

| Case | Assistant minutes | Direct API minutes | Match |
| --- | --- | --- | --- |
| r07 | 10.663824964598746 | 10.663824964598746 | True |
| r08 | 6.042202488940462 | 6.042202488940462 | True |
| r09 | 28.52174831208713 | 28.52174831208713 | True |
| r10 | 7.640909397584566 | 7.640909397584566 | True |
| r11 | 10.573682614655425 | 10.573682614655425 | True |
| r12 | 7.100958468860202 | 7.100958468860202 | True |

All six model names and version hashes also match the original verified serving release. Assistant requests make at most one prediction call. Separate direct-API oracle calls belong to the evaluator, not the assistant. All eighteen negative cases clarified or abstained without prediction calls. Temporary owned servers stopped after evaluation; unrelated user processes were not stopped.

## Tests and compatibility

| JUnit evidence | Passed | Skipped |
| --- | --- | --- |
| core-tests.xml | 52 | 4 |
| tests.xml | 77 | 0 |

The current assistant suite has 77 passing tests, including five new source-window, context, overlap, weak-match and content-filter checks. The core environment has 52 passes and four optional modules skipped, with one existing upstream test-client deprecation warning. Earlier milestone 7/8 evidence and the original milestone 9 candidate are unchanged. Original saved example predictions remain exactly 13.079699433885159 and 47.75518994054594 minutes. No hosted CI or cloud deployment of this revision is claimed.

## Boundaries and next milestone

This completes the bounded local engineering milestone, not owner mastery or broad reliability certification. Extractive answers may contain distracting material; lexical filters can over-reject and do not establish general injection resistance. There is no generative answer synthesis, conversational memory, geocoding, live data or unrestricted agent. Final cases are now observed; future revisions need new final cases. Detailed understanding belongs in the planned whole-project study guide.

Next is milestone 10: one release workflow, one historical replay, one detected fault, one rejected candidate and one demonstrated rollback. Deployment and portfolio delivery remain deferred. See docs/assistant-workflow.md for the current local CLI and docs/assistant-revision-plan.md for this revision's bounded protocol.
