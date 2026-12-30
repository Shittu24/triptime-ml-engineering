# Local conversational pilot

Use roadmap stages 5 and 6. The existing MiniLM retriever and LangGraph workflow supply evidence and validated prediction calls. One cached Hugging Face FLAN-T5 Large model drafts short answers on CPU. A small project reference supplements the frozen index with definitions and newer results. Keep only the previous successful topic in the browser tab for follow-ups. Never pass a conversation to the prediction tool.

The eight visible prompts in reports/milestone-10.6/cases.json are a development check. Score required facts in the displayed answer, inspect source support and count actual model answers separately from fallbacks. Also check one contextual follow-up, unsupported requests, injection, missing input and exact prediction parity. Review generated drafts for unsupported claims. Preserve the original assistant and its evaluation. This is a local demonstration with no independent accuracy claim.
