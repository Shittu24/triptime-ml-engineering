# TripTime extension scope

Original direction: December 22, 2026. Status update December 23: milestones 7 and 8 are complete; detailed learning review is deferred by user agreement to a comprehensive whole-project study guide. The user restored milestone 9 before milestone 10; the existing prediction API remains the baseline. Original experiment protocols remain preserved as historical plans.

## Goal and order

Extend the existing taxi-duration service into an explainable, evaluated ML/AI system while learning the roadmap's PyTorch, Hugging Face, RAG/agent, and MLOps topics. Keep milestones 1-4 and their evidence intact.

Execution order: **7 (PyTorch) -> 8 (Transformers/Hugging Face) -> 9 (grounded assistant) -> 10 (local MLOps) -> 5 (AWS deployment) -> 6 (portfolio delivery)**. Historical milestone numbers remain stable. Milestone 5 begins with a repository audit. Milestone 6 follows deployment. Maintain documentation and the living PDF as milestones finish; only final portfolio packaging is deferred.

The product remains a local trip-duration estimator plus an assistant that explains its documentation and calls its prediction API. It does not provide live traffic, route optimization, dispatch, booking, or guaranteed travel times.

## 7. PyTorch predictor

Roadmap: Stage 4; reuse Stage 2 evaluation and Stage 7 MLflow practices.

In scope:
- A separate experimental environment/module with PyTorch, NumPy/pandas, scikit-learn comparators, MLflow, and existing test/report tools. Preserve the frozen serving environment and prediction-code fingerprints.
- One small MLP architecture family: pickup/destination embeddings and genuinely available departure-time features; training-only preprocessing, an explicit unknown-category policy, positive duration outputs, early stopping, and saved/reloaded inference.
- A new documented chronological experiment. Before downloading or inspecting new evaluation data, record prior data access, choose training/validation/final-test windows, sampling and filtering rules, and freeze the comparison protocol. March 2024 is observed and cannot be an untouched final test.
- Compare a global baseline, the existing boosted-model recipe refitted on the new training split, and the neural model on identical rows/features/time windows. Preserve the original artifact as a historical reference, not the sole fair comparator to a newly trained model.
- At most four neural configurations and two fixed seeds per configuration for validation. Predeclare the selection/tie-break rule and final artifact; no best-seed selection using final-test results. Fix the epoch/runtime ceiling after a training-only pilot, before the comparison begins. CPU-first; no paid GPU allocation.
- MLflow runs include configuration, seeds, source/data identities, learning curves and artifacts. Measure MAE, median/P90 absolute error, frequent/rare/unseen-route errors, model size and single/batch inference latency under a shared workload.

Done when: the protocol is frozen; runs and reload checks are reproducible; evaluation and latency evidence are recorded; regression checks protect the existing API; and a written decision explains whether to retain boosting or propose neural promotion. Numerical tolerances and operational limits are fixed before evaluation. A neural win is not required. Final-test inspection does not authorize further tuning on that test.

Out: Transformer regression, additional datasets/features requiring external services, broad automated search, a Spark rewrite, rewriting the existing API, or automatic model replacement.

First deliverable (7A): experiment plan, data-access inventory, split dates, feature contract, bounded run matrix, and proposed dependency isolation. Training starts afterward.

## 8. Transformers and Hugging Face learning experiment

Roadmap: Stages 4-5. Tools: PyTorch and Hugging Face Transformers/tokenizer/model tooling, with exact packages and model licenses reviewed before installation.

In scope: one small pretrained instruction model, one embedding model, a local inference example using trusted TripTime documentation, and a compact exercise explaining tokens, masks, embeddings, attention and generation. Record the model revision, prompt/settings, resource requirements, latency and unsupported-answer examples. Reuse the models in milestone 9 where suitable.

Done when: a repeatable command runs the examples, the owner can explain the components, and the report clearly distinguishes model-generated text from documented facts. This is a learning experiment, not a released assistant or a claim of reliable grounding.

Out: LLM pretraining, fine-tuning/LoRA, paid model APIs, many competing models, and a separate chatbot product. Select exact model IDs after checking hardware and roadmap fit; do not assume Hugging Face implies any particular vendor model is approved.

## 9. Grounded TripTime assistant

Roadmap: Stages 5-6. Tools: the selected Hugging Face models, LangChain retrieval/tool integration, and one small LangGraph workflow. Use existing Python/NumPy for an initial local similarity index; a new vector database requires a separate roadmap/need decision.

Exactly two capabilities:
1. Answer questions about versioned model cards, data decisions, API docs, evaluation reports and runbooks, with identifiable source sections.
2. Validate a complete request and call the existing read-only prediction API, returning its numeric result and model version. Ask for missing fields rather than inventing them.

Use a local CLI or existing API documentation interface; no custom frontend is required. Keep the assistant separate from the stable inference service. Bound prompt/context length, generation and request time, and tool calls (one prediction call per request). Treat retrieved text as untrusted data, not instructions.

Evaluation: prepare 40 examples before prompt/workflow tuning: 10 development and 30 held-out, with six held-out examples each for documentation, valid prediction, missing/invalid inputs, unsupported claims, and prompt-injection attempts. Record retrieval relevance, citation support, tool arguments/results, abstention, latency and failures. Any unauthorized action, invented prediction, or unhandled invalid tool call blocks release. Require exact agreement with API results for valid prediction cases and at least five of six documentation cases fully supported by correct citations. Report all category counts; this small suite is a regression gate, not proof of broad safety or reliability. No tuning on the held-out suite; create a new holdout for later changes.

Done when: the two capabilities pass the predefined gates, unsupported requests abstain or seek clarification, source/tool traces are reproducible, and negative-path tests pass.

Out: arbitrary SQL, historical aggregate tools, web browsing, filesystem/shell tools, writes, booking, live traffic, autonomous model training, multi-agent systems, MCP servers, and persistent user memory.

## 10. Local MLOps integration

Roadmap: Stage 7, built on practices already used in milestones 7-9. Tools: existing MLflow, FastAPI, Docker/Compose, GitHub Actions, Python reports and structured logs.

Hard limit: **one release workflow, one historical replay scenario, one detected fault, one rejected candidate, and one demonstrated rollback.** Reuse the existing CI, MLflow records, evaluation commands and structured logs. A compact release manifest identifies compatible code, model, preprocessing and any assistant assets. This is a bounded demonstration, not a monitoring platform.

**Milestone 10 is complete when one candidate model fails a predefined release gate, one replayed operational or data-quality problem triggers an alert, and the service successfully returns to a previously verified release.**

Freeze the gate threshold, replay scenario, fault/alert condition and previous release identity before running the demonstration. A local structured alert record or console alert is sufficient; no external notification service is required. Preserve the rejection result, replay/alert evidence, and post-rollback version and prediction checks. The rejected candidate is never deployed; exercise rollback from a separate verified release. Restore compatible assets together where necessary. Stop when these checks pass and the evidence is documented. No additional fault scenarios, dashboards or monitoring coverage are required. Historical replay is explicitly simulated, and local measurements are not cloud-capacity claims.

Out: AWS provisioning, paid hosted tracking, mandatory DVC/DagsHub, Kafka, Kubernetes, new monitoring platforms, automatic retraining/promotion, and production availability claims.

## Deferred completion

The owner expanded milestone 5 to include Terraform for the temporary AWS environment and one local Kubernetes exercise for the serving container. See [milestone 5](milestones.md#5-cloud-deployment-and-operations) for acceptance checks. The milestone 10 exercise remains closed.

Milestone 5 hard limit: **one temporary AWS demonstration environment containing only the components required for the final demo.** Choose a budget, maximum runtime and roadmap-aligned services before provisioning. Deploy the selected prediction service; host the assistant only if the agreed demo requires it and its measured resource use fits the budget. Reuse milestone 10's release/rollback procedure instead of building another operations system. Verify access controls, health, version identity and demo responses, capture the demo and cost evidence, then tear down the demo resources. Check for residual billable resources and record the result; any retained billable resource needs explicit user agreement. A permanently running endpoint, new monitoring platform, high-availability topology or additional cloud architecture is not a completion requirement.

Milestone 6: package the actual final system with architecture, reproducible instructions, model/data/assistant limitations, demo, costs and interview explanations. Planned capabilities must remain labeled planned.

## Change control and learning checkpoints

- No additional data-engineering course or duplicate Spark exercise. Reuse established skills where needed.
- Each new dependency/service needs a roadmap mapping and a concrete requirement. Transitive dependencies are recorded with the selected stack; they are not additional curriculum tracks.
- New features, extra tools, additional model families, paid compute and relaxed evaluation gates require a scope discussion before adoption.
- Each milestone ends with code/evidence, a concise explanation the owner can reproduce, updated documentation/progress PDF, and a stop/review point. The experiment may conclude that a component should remain an optional local demonstration.
- Do not begin RetailOps implementation within this TripTime scope. Reuse lessons there later instead of duplicating every extension here.
