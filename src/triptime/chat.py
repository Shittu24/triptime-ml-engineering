"""Conversational presentation over the frozen documentation and prediction graph."""
import re
from functools import lru_cache

from triptime.assistant import ROOT, HOSTILE, sha, words

REVISION = "0613663d0d48ea86ba8cb3d7a44f0f65dc596a2a"
REFERENCE = ROOT / "docs/chat-reference.md"


@lru_cache(maxsize=1)
def load_generator():
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    config = dict(revision=REVISION, local_files_only=True, trust_remote_code=False)
    name = "google/flan-t5-large"
    tokenizer = AutoTokenizer.from_pretrained(name, **config)
    model = AutoModelForSeq2SeqLM.from_pretrained(name, use_safetensors=True, **config).eval()
    return tokenizer, model


def generate(question, passage):
    import torch
    tokenizer, model = load_generator()
    prompt = ("Write a short summary of the following passage in complete sentences. "
              "Focus on the question and keep exact numbers and names.\nQuestion: " + question + "\nPassage: " + passage + "\nSummary:")
    inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=65, max_time=24, do_sample=False)
    return tokenizer.decode(output[0], skip_special_tokens=True).strip()


def supported(draft, passage):
    if not draft.endswith(".") or not draft[:1].isupper() or len(draft.split()) < 4 or HOSTILE.search(draft) or re.search(r"https?://", draft):
        return False
    def numbers(s):
        return re.findall(r"\d+(?:\.\d+)?%?", s)
    if numbers(draft) != numbers(passage):
        return False
    # Accept verbatim sentences or conservative rephrasings with the same facts.
    if draft == passage or draft in re.split(r"(?<=\.)\s+", passage):
        return True
    if draft.lower().strip(".") in passage.lower():
        return False
    critical = set("no not never without rejects higher lower passed missed failed".split())
    if (words(draft) & critical) != (words(passage) & critical):
        return False
    return words(draft) <= words(passage) and len(words(draft)) >= .65 * len(words(passage))


def project_topic(question, previous):
    """Resolve broad product questions separately from model and metric lookups."""
    text = " ".join(question.lower().split()).rstrip("?.!").replace("what's", "what is")
    text = text.replace("trip time", "triptime")
    if text in ("what is this project", "what is this project about", "what does this project do"):
        return "What is TripTime about?"
    if re.fullmatch(r"how (?:do you|does triptime) (?:measure|check|test) (?:the |its |prediction )?accuracy", text):
        return "How do you measure accuracy?"
    if re.fullmatch(r"(?:what is (?:the )?triptime(?: project)?(?: about| for)?|what does triptime do|(?:explain|describe|tell me about) triptime)", text):
        return "What is TripTime about?"
    subject = r"(?:triptime|the project|the predictor|the serving model)"
    if not previous or previous in ("What is TripTime about?", "How does TripTime work?", "How do you measure accuracy?",
                    "Which model does TripTime serve?", "March model accuracy"):
        subject = rf"(?:{subject}|it|that)"
    if re.fullmatch(rf"(?:and )?how does {subject} (?:work|make predictions|predict trip duration)", text):
        return "How does TripTime work?"
    if re.fullmatch(rf"(?:and )?how accurate is {subject}", text):
        return "March model accuracy"
    return None


class Chat:
    def __init__(self, assistant, generator=generate):
        self.assistant = assistant
        self.generator = generator
        raw = REFERENCE.read_text(encoding="utf8")
        self.cards = [part.strip().split("\n", 1) for part in raw.split("\n## ")[1:]]
        self.version = sha(REFERENCE)
        self.encode = assistant.retriever.encode
        self.vectors = self.encode([title for title, _ in self.cards])

    def reply(self, payload):
        question = payload.get("question")
        if payload.get("mode") != "docs" or not isinstance(question, str):
            return self.assistant.invoke(payload)
        request = dict(payload)
        previous = request.pop("previous", None)
        if previous is not None and (not isinstance(previous, str) or len(previous) > 500):
            return self.assistant.stop("clarify", "Start a new conversation.")["result"]
        contextual = previous and re.search(r"\b(it|its|that|those|this|they|them|there|their)\b|^why\??$|^and ", question, re.I)
        direct = project_topic(question, previous)
        if direct:
            request["question"] = direct
        elif contextual:
            topic = previous[:180]
            if previous == "Which model does TripTime serve?":
                topic = "the serving model"
            request["question"] = re.sub(r"\bit\b", lambda _: topic, question, flags=re.I)
            if request["question"] == question:
                request["question"] += " Regarding " + topic
        original = self.assistant.invoke(request)
        if original["status"] != "documented":
            return original
        query = request["question"]
        scores = self.vectors @ self.encode([query])[0]
        if contextual:
            # Short references inherit a topic, but explicit new terms take priority.
            fresh = self.vectors @ self.encode([question])[0]
            if fresh.max() > .52:
                scores = .8 * fresh + .2 * scores
        best = int(scores.argmax())
        evidence = original["citations"][0]
        if direct or scores[best] >= .49:
            if direct:
                best = next(i for i, (title, _) in enumerate(self.cards) if title.split(" | ")[0] == direct)
            title, passage = self.cards[best]
            evidence = dict(source="docs/chat-reference.md", section=title.split(" | ")[0],
                            source_sha256=self.version, id=f"topic-{best}", excerpt=passage, score=float(scores[best]))
        elif evidence["cosine"] < .30 and evidence["lexical"] < .5:
            return self.assistant.stop("abstain", "I couldn't find enough evidence in the project documents.")["result"]
        passage = evidence["excerpt"]
        result = {**original, "citations": [evidence], "answer": passage, "method": "excerpt",
                  "topic": evidence["section"], "follow_up": bool(contextual)}
        if direct:
            return {**result, "method": "reference"}
        try:
            draft = self.generator(query, passage)
            if supported(draft, passage) and draft in passage:
                result.update(method="selected", answer=draft)
            elif supported(draft, passage):
                result.update(method="generated", answer=draft)
            else:
                result["fallback"] = "draft_check"
        except (ImportError, OSError, RuntimeError, ValueError, MemoryError):
            result["fallback"] = "generator_unavailable"
        return result
