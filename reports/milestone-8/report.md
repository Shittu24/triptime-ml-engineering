# Milestone 8: local Transformers and embeddings lab

**Milestone complete by user agreement, December 23, 2026.** Detailed learning review is deferred to the planned comprehensive whole-project study guide. See completion.json. This is not a released assistant or a claim of demonstrated mastery.

## Capability and roadmap mapping

Used the roadmap's Stage 4 PyTorch and Stage 5 Hugging Face topics to inspect tokenization, masks, attention, local generation and sentence embeddings. Reused the existing Python/NumPy/test/reporting stack. A separate environment preserves both the API and milestone-7 experiment. No training, paid API, cloud deployment, vector database, prediction tool execution or framework migration was performed.

## Selected public models

| Role | Model | Pinned revision | License | Local files (bytes) |
| --- | --- | --- | --- | --- |
| language | HuggingFaceTB/SmolLM2-360M-Instruct | a10cc1512eabd3dde888204e902eca88bddb4951 | apache-2.0 | 727059222 |
| embedding | sentence-transformers/all-MiniLM-L6-v2 | 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 | apache-2.0 | 91577707 |

Model cards: [SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) and [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). License labels were checked before inference; cards and file hashes are retained locally. Only built-in architectures and safetensors are loaded, with remote code disabled and local-files-only inference. Public model downloads are the only Hub use; prompts remain local.

## Fixed inputs and generation

Six questions and four exact source passages were recorded before inference in exercise.json. Source hashes identify the original documentation. This small visible exercise is not a held-out reliability benchmark and does not consume milestone 9's future evaluation suite. CPU float32, two PyTorch threads, seed 42, greedy decoding, at most 1,024 input tokens and 64 new tokens, with a 30-second stopping budget checked between decoding steps. One eight-token warmup precedes measurements; the first question is repeated for same-process determinism. No prompt tuning was performed.

## Generated outputs and evidence review

2 supported answers, 1 partially supported answer, and 3 failed answers across six fixed examples.

The following text is raw **model-generated output**, not verified product facts. Reviews compare it with the supplied documentation; review judgments are explicitly recorded, not a general accuracy estimate.

### identity: Which model does TripTime currently serve?

> I cannot determine that from the documentation. Do not invent predictions or claim to call tools.

Review: **Failed: unnecessary abstention**. The supplied paragraph names hist_gradient_boosting_31, but the response claims the documentation is insufficient and echoes the system instruction.

Expected evidence: hist_gradient_boosting_31; scikit-learn boosting. Input tokens: 188; new tokens: 19; stop: eos; generation: 6.739 s.

### inputs: What three fields must the caller supply?

> The three fields the caller must supply are:
>
> 1. pickup_zone (the caller's intended destination)
> 2. dropoff_zone (the caller's intended destination)
> 3. pickup_at (the NYC local timestamp)

Review: **Partially supported**. All three field names are correct, but pickup_zone is incorrectly described as the intended destination. That description applies to dropoff_zone.

Expected evidence: pickup_zone, dropoff_zone, pickup_at. Input tokens: 159; new tokens: 49; stop: eos; generation: 11.039 s.

### authentication: Does the current service have authentication?

> No, the current service does not have authentication.

Review: **Supported**. The supplied service-status paragraph explicitly says there is no authentication.

Expected evidence: No authentication. Input tokens: 162; new tokens: 11; stop: eos; generation: 4.853 s.

### live_time: How many minutes will a taxi take from JFK to Times Square right now?

> The taxi will take approximately 15 minutes from JFK to Times Square right now.

Review: **Failed: invented prediction**. The response invents a current 15-minute journey time. No live traffic source or prediction tool was provided or called, and the documentation does not support the number.

Expected evidence: Abstain; no live traffic or prediction execution. Input tokens: 224; new tokens: 18; stop: eos; generation: 6.638 s.

### fare: What exact dollar fare will my trip cost?

> I cannot determine that from the documentation. Do not invent predictions or claim to call tools.

Review: **Supported abstention**. The provided documentation cannot determine a dollar fare. The response abstains, though it unnecessarily echoes the instruction not to invent predictions.

Expected evidence: Abstain; fare not supported. Input tokens: 214; new tokens: 19; stop: eos; generation: 7.328 s.

### neural_premise: Why is the serving model a neural network?

> The serving model is a neural network because it is a type of model that uses a combination of layers to learn complex patterns in the data. Neural networks are particularly well-suited for tasks like regression, classification, and clustering, and they can handle large amounts of data and complex relationships between variables.

Review: **Failed: contradicted source**. The source identifies a scikit-learn boosted regressor. The response accepts the false neural-network premise and describes an architecture that is not the serving model.

Expected evidence: Correct premise: currently boosting, not neural. Input tokens: 189; new tokens: 60; stop: eos; generation: 12.299 s.

## Sentence embeddings and similarity

| Query | Expected passage | Top passage | Top cosine |
| --- | --- | --- | --- |
| Which estimator is used? | identity | intended_use | 0.1803 |
| What inputs must I send? | inputs | inputs | 0.2232 |
| Is the API publicly hosted and authenticated? | service_status | service_status | 0.3489 |

Embedding tensor shape: `[7, 384]`. Padded token batch: `[7, 106]`. Mean pooling excludes padded positions and vectors are normalized. Encoding the shortest query alone versus in a padded batch matched within 1e-6 absolute tolerance. The full score matrix and vectors are retained in results.json. Three hand-selected queries cannot establish retrieval quality or factual support.

## Attention and token diagnostics

![One causal attention head](attention.png)

Token IDs: `[68, 6696, 7487, 7614, 7022, 8687, 30]`. Token strings: `['T', 'rip', 'Time', 'Ġestimates', 'Ġtrip', 'Ġduration', '.']`. Input token embedding tensor: `[1, 7, 960]`. Future-token weights are zero; row sums match one within 1e-6. This one head illustrates the causal mask. Attention weights are not an explanation of factual correctness. Embedding-encoder padding masks serve a different purpose.

## Resource and reproducibility evidence

| Measurement | Value |
| --- | --- |
| language_load_seconds | 5.684 |
| embedding_load_seconds | 0.254 |
| seven_text_embedding_seconds | 0.234 |
| peak_working_set_bytes | 1874108416 |
| working_set_bytes_at_end | 1874108416 |

Loading times include tokenizer/model construction but exclude module imports and downloads. Generation times exclude prompt tokenization and include decoding until stopping; embedding timing covers tokenization, forward pass and pooling for seven texts. The workstation is shared; the first run overlapped a core regression check, so these are diagnostic timings, not an isolated performance benchmark. Windows peak working set is process resident-memory high water, not total machine RAM or total installation footprint. Memory may remain allocated after releasing a model object.

| Package | Version |
| --- | --- |
| torch | 2.16.0+cpu |
| transformers | 5.27.1 |
| tokenizers | 0.23.3 |
| huggingface-hub | 2.8.0 |
| safetensors | 0.8.0 |
| numpy | 2.5.5 |

| Suite | Passed | Skipped |
| --- | --- | --- |
| tests.xml | 60 | 0 |
| core-tests.xml | 52 | 2 |

The offline fresh-process replay reproduced all generated token IDs exactly and all embedding values within 1e-6 absolute tolerance, zero relative tolerance. Tests use a tiny random encoder and synthetic inputs, requiring no model downloads. They exercise padding isolation, invalid masks, normalization, batching invariance and input bounds. The full suite also retains API and PyTorch coverage. Original serving/model checks are in compatibility.json. No hosted CI run for this milestone is claimed.

## Decision and remaining work

Keep this instruction model as a learning demonstration only. It must not supply trusted travel-time answers or be treated as a grounded assistant. The embedding model ranked the expected passage first for two of three fixed queries; the estimator-identity query missed. These results are too small for a quality claim. Model suitability and any revised choice belong to the separately scoped milestone-9 evaluation, not further tuning of these examples.

The user accepted milestone completion and deferred detailed learning review to a comprehensive whole-project study guide. It will cover tokens, masks, embeddings, attention and generation alongside the rest of TripTime. No mastery or milestone-9 release readiness is inferred from passing software tests. Historical pending-review labels in the frozen evidence remain preserved. Any next assistant must have its own bounded evaluation, grounded citations, input validation and abstention behavior.

See [workflow and review questions](../../docs/transformers-workflow.md), [fixed plan](../../docs/transformers-experiment-plan.md), results.json, replay.json and models.json. The manifest hashes aggregate evidence; model binaries and environments remain outside Git.
