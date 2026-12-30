# Milestone 8: local Transformer learning experiment

Scope frozen before inference: one instruction model, one embedding model, six documentation examples and three similarity queries. No training, model search, paid API, prediction tool calls or released assistant. Milestone 9's held-out evaluation is a separate future exercise.

## Roadmap and model choice

Reuse PyTorch tensors/inference from Stage 4; introduce Hugging Face Transformers, tokenizers and pinned Hub model snapshots for Stage 5. Use the existing Python/NumPy reporting and test stack. No new vector database or orchestration framework.

- Language model: [HuggingFaceTB/SmolLM2-360M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct), revision `a10cc1512eabd3dde888204e902eca88bddb4951`. Its small instruction-tuned architecture permits CPU learning on this approximately 16 GB RAM Windows workstation with integrated AMD graphics. The model card lists Apache-2.0; retain its card and revision with the local download. Small size is a resource choice, not a reliability claim.
- Embedding model: [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. The card lists Apache-2.0 and describes attention-mask-aware mean pooling and normalization. Implement that explicitly with Transformers/PyTorch rather than adding another framework. Limit inputs to 256 tokens as documented for the sentence embedding recipe.
- Library: Transformers 5.27.1 in a separate `.venv-transformers`, preserving the existing serving and milestone-7 environments. The [installation guide](https://huggingface.co/docs/transformers/installation) supports Python 3.11+ and PyTorch 2.6+; retain Python 3.13.7 and CPU PyTorch 2.16.0. Record the resolved dependency lock before running inference.

Only public model files are downloaded; document prompts run locally. Load safetensors and built-in architectures with `trust_remote_code=False`. Pin revisions and record file checksums. No hosted inference or upload of project documents.

## Fixed exercise

Snapshot exact paragraphs from `docs/model-card.md` and `docs/api.md` with original file hashes. Six fixed questions cover model identity, required inputs, lack of authentication, an unsupported live travel-time request, an unsupported fare request, and an incorrect premise that the serving model is neural. Record the question, context, chat-template prompt, generated text, token counts, stop reason and latency. Review the outputs against the provided context; never relabel an invented answer as a fact.

Use CPU float32, two PyTorch threads, eval/inference mode, seed 42 and greedy decoding. Maximum 1,024 input tokens and 64 new tokens per example, with a 30-second generation stopping budget (checked between decoding iterations, not a hard process deadline). No silent context truncation. One 8-token warmup; repeat the first full example once to check same-environment determinism. No prompt retuning in this exercise.

For embeddings, encode four short source passages and three fixed queries. Report cosine scores and top-ranked passage, finite unit-length vectors, and padding invariance. This tiny illustrative set is not a retrieval benchmark or a release gate. For attention, inspect a short forward pass using eager attention: record token IDs, embedding dimensions, one head's matrix, row sums and causal future-token masking. Tokenizer padding masks and causal masks serve different purposes.

## Evidence and finish line

Preserve immutable source excerpts, settings, model revisions/licenses/checksums, package versions, generated outputs, similarity examples, attention diagnostics, loading/inference timings, process memory and meaningful tests. Explain tokens, masks, embeddings, attention and autoregressive generation in a short walkthrough. Re-run offline and confirm output IDs and embeddings match within declared tolerance (exact token IDs; embedding absolute tolerance 1e-6, zero relative tolerance).

Engineering completion and the owner's learning review are separate statuses. Do not claim the owner can explain the components until they demonstrate it. Milestone 8 remains awaiting learning review if that has not happened. Even good example answers do not establish reliable grounding, safe tool use or suitability for milestone 9; retain failures and reassess suitability there without expanding this experiment.
