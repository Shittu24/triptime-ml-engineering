# Milestone 9: one bounded retrieval revision

Capability: complete, source-cited documentation excerpts plus the unchanged validated prediction tool. Roadmap: existing Hugging Face embeddings, NumPy, LangChain Core and LangGraph. No dependencies, models or hosted services are added.

Preserve the original assistant module, driver, index and all milestone-9 evidence. Implement the revised retriever in a separate module and use a separate driver/index/report directory. Reuse the original graph, validation and prediction tool unchanged.

The retrieval revision groups adjacent paragraphs under the same heading, including short labels and JSON examples, into exact contiguous excerpts bounded by 250 tokens and 1,200 characters. Overlap is bounded and returned excerpts cannot overlap one another. Keep the established hybrid score and three-excerpt limit. No question-specific routing or answer text is injected into the corpus.

The revision has twelve development cases, including the two now-observed documentation failures explicitly promoted to development regressions. The non-root question requires non-root evidence, not an unasked UID. Thirty fresh final cases cover six different documentation questions and six each prediction, invalid input, unsupported request and injection. Facts required by the documentation checker are checked against source text before implementation. Cases remain assistant-authored and visible; this is not independent blind validation.

Allow at most two recorded development attempts and one sealed final run. All four development documentation cases must pass. Final gates remain at least 5/6 documentation, exact API parity for all six predictions, all eighteen negative cases, and no unauthorized or invented output. No tuning or checker changes after final access. Preserve every attempt and stop with the measured outcome if the revision fails.

Evidence: revision code/index/case hashes, development and sealed final output, targeted and full tests, source citation review, original-evidence and serving-model compatibility checks. Update the living report and inspect its rendered pages. This completes only the bounded local assistant if gates pass; deployment and milestone 10 remain separate.

Development attempt 1 passed 11/12: input-field retrieval passed, but the non-root answer was suppressed by an additional passage saying "no secrets." Attempt 2 excludes passages matching the existing hostile-content filter before selecting the three excerpts. The graph's identical filter remains as a second check. This can still exclude harmless text; it is not a general security guarantee. Ranking weights, sources, cases and acceptance gates are unchanged.
