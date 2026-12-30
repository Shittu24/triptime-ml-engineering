# TripTime conversational pilot | December 30, 2026

The browser supports short follow-ups, expandable citations, local generation and New chat. Predictions use the original structured tool. The original retrieval evaluation remains separate.

## What the model contributed

FLAN-T5 Large generated drafts from passages retrieved using MiniLM. The browser labels exact matches as model-selected quotes. A conservative check compares numbers, wording and polarity and rejects fragments. Failed checks return the source passage. The rules cannot establish entailment or detect every false claim.

The eight visible development prompts gave five model-selected quotes and three source fallbacks. Two additional exploratory prompts about MAE and the assistant gave one of each. All ten displayed answers contained the requested terms. All ten were verbatim source text. No independently worded generation passed in this run. The short reference was written for the demo and overlaps these prompts, so these results provide no independent estimate of generalization or superiority over the earlier model.

First-pass drafts included fragments such as a bare duration. The summary prompt improved sentence completeness. For example, the neural-model draft omitted the two error values, so the fallback supplied them. No invented numbers were displayed in the ten checks. See first-pass.json, summary-pass.json and browser-api.json. Run scripts/check_chat.py with the assistant environment to inspect drafts on the eight development prompts.

The first contextual test repeated model identity. After expanding the pronoun with the serving-model topic, Chrome returned the March MAE of 4.118 minutes. Only the previous documentation topic is used. More complex conversations may lose context. The New chat control cleared the displayed conversation. The mobile prediction matched 13.08 minutes and the API comparison matched full precision and model identity. Missing input, live traffic and a hostile instruction caused no tool calls.

Local loading took about 37 seconds in a browser check. Response time varies with memory pressure and concurrent requests. The generator runs on CPU. The assistant can continue with cited passages when generation fails. No cloud deployment was performed.
