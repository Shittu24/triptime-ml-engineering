# Local Transformer lab and learning review

This is milestone 8's bounded learning exercise. It does not replace the prediction service, execute prediction requests, or establish a reliable assistant. See the [fixed plan](transformers-experiment-plan.md). The two pretrained models map to the roadmap's PyTorch and Hugging Face topics; no extra data-engineering course or cloud service is required.

## Reproduce locally

From the `triptime` project directory, using Python 3.13.7 in PowerShell:

```powershell
.\.venv\Scripts\python.exe -E -m venv .venv-transformers
.\.venv-transformers\Scripts\python.exe -E -m pip install -r requirements-transformers.lock
.\.venv-transformers\Scripts\python.exe -E -m pip install --no-deps -e .
.\.venv-transformers\Scripts\python.exe -E -m pip check
.\.venv-transformers\Scripts\python.exe -E -m pytest tests/test_transformer_lab.py -q
```

`-E` excludes the unrelated machine-level Spark PYTHONPATH without changing system settings. Keep `.venv` and `.venv-pytorch` intact. No CUDA, paid API or hosted inference is used. The model cache and environments remain local and ignored by Git.

The exercise snapshot is versioned in `reports/milestone-8/exercise.json`. `prepare` creates it only once from the exact source paragraphs and refuses to overwrite it. A fresh checkout containing that snapshot should skip `prepare`.

```powershell
.\.venv-transformers\Scripts\python.exe -E scripts/transformers_experiment.py download
.\.venv-transformers\Scripts\python.exe -E scripts/transformers_experiment.py run
.\.venv-transformers\Scripts\python.exe -E scripts/transformers_experiment.py replay
```

`download` obtains pinned public model snapshots; it never sends documentation to a hosted model. `run` and `replay` load local files only. `run` saves the initial generated outputs, tokens, prompts, attention diagnostic, embeddings and timings. `replay` runs the same fixed inputs in a fresh process, checks exact generated token IDs and embedding agreement within absolute tolerance 1e-6, and records the result separately. Existing output files are protected from silent overwrite. To reproduce after recorded outputs already exist, preserve them and use a separate working copy; do not delete historical evidence to get a passing rerun. Model files are checked against their recorded hashes.

Downloads can require substantial time and roughly a gigabyte of model storage, plus the separate Python environment. Runtime and memory measurements belong in the measured report, not a hardware guarantee. Generation has both a 64-token ceiling and a 30-second stopping budget checked between decoding steps; this is not a strict process timeout.

## Walk through the implementation

1. **Tokens:** a tokenizer maps text fragments and special chat markers to integer IDs. A token is not necessarily one word. `apply_chat_template` formats the system/user turns and the start of the assistant response. The report preserves the exact formatted prompt and generated IDs.
2. **Token embeddings:** the language model looks up a learned vector for each token. The resulting tensor is `[batch, tokens, hidden_width]`. These vectors are inputs to Transformer layers; they are not the final normalized sentence vectors used for similarity.
3. **Masks:** padding masks prevent padded positions from contributing. Causal attention additionally prevents a generated position from attending to future positions. In the recorded first attention head, entries above the diagonal must be zero and each row sums to approximately one. An encoder used for sentence embeddings can attend bidirectionally.
4. **Attention:** queries and keys determine attention weights over allowed positions; those weights combine value vectors. The recorded head is one diagnostic view, not an explanation of why the model's answer is true. Attention weights do not establish factual grounding.
5. **Sentence embeddings:** the encoder produces contextual token vectors. Multiply by the padding mask, average only valid token positions, then normalize the pooled vector to unit length. Dot products of normalized vectors are cosine similarities. Similarity ranks passages; it does not verify their truth or answer the question.
6. **Generation:** the causal language model predicts the next token, appends it, then predicts again. Greedy decoding chooses the largest next-token score. A fixed output can still be wrong; deterministic output is not factual correctness. Generation stops at an end token, the token ceiling or the time budget.

Follow `src/triptime/transformer_lab.py` for the pooling and generation helpers; `scripts/transformers_experiment.py` handles the fixed local exercise and evidence. The tiny synthetic tests instantiate a small randomly initialized encoder without downloading pretrained models; the real-model run checks the selected assets separately.

## Study-guide review (follow-up)

Use the actual report to answer these in your own words:

- Why is an attention mask needed when sentences in the same batch have different lengths? How is it different from the causal mask?
- What are token embeddings versus the 384-dimensional sentence embeddings, and why normalize the latter?
- Which generated example is unsupported or misleading, and why does repeatability fail to make it reliable?
- Why does this exercise not yet qualify as the milestone-9 grounded assistant?

The user accepted milestone 8 as complete on December 23, 2026 and deferred detailed review to a comprehensive whole-project study guide. These questions remain follow-up learning material, not a completion blocker. No new milestone-9 model search, prompt tuning or held-out evaluation is implied by completing this lab.
