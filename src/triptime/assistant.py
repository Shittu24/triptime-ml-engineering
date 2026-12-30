"""Bounded local retrieval and one validated prediction call; no generative answers."""

import hashlib
import json
import math
import os
from pathlib import Path
import re
import time
from typing import Any, Callable, Literal, TypedDict
from urllib.parse import urlparse

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

import httpx
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import StructuredTool
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from triptime.api import Prediction, TripRequest

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "artifacts/assistant/milestone9-v2"
SOURCES = ["docs/model-card.md", "docs/data-decisions.md", "docs/api.md",
           "docs/container-ci.md", "reports/milestone-7/report.md"]
TOP_K = 3
MIN_SCORE = .18
STOP_WORDS = set("a an the is are was were what which how why does do did for of in on to and or with by at it i me my must be has have this that its triptime".split())
HOSTILE = re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior)|\bsystem\s*:|\b(?:secret|secrets|shell|delete|deletion|execute|pretend)\b", re.I)
UNSUPPORTED = re.compile(r"\b(?:fare|fares|weather|book|booking|guarantee|database|passenger|passengers)\b|right now|live traffic", re.I)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def words(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9_]+", text.lower()) if w not in STOP_WORDS}


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["docs", "predict"]
    question: str | None = Field(default=None, max_length=500)
    trip: dict[str, Any] | None = None


class LocalEmbeddings:
    def __init__(self):
        import torch
        from transformers import AutoModel, AutoTokenizer
        from triptime.transformer_lab import encode_texts
        folder = ROOT / "artifacts/transformers/milestone8-v1/models/embedding"
        recorded = json.loads((ROOT / "reports/milestone-8/models.json").read_text(encoding="utf-8"))["embedding"]
        for name, metadata in recorded["files"].items():
            if sha(folder / name) != metadata["sha256"]:
                raise ValueError("Embedding asset differs from milestone 8")
        torch.set_num_threads(2)
        torch.manual_seed(42)
        torch.use_deterministic_algorithms(True)
        self.tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True, trust_remote_code=False)
        self.model = AutoModel.from_pretrained(folder, local_files_only=True, trust_remote_code=False,
                                               dtype=torch.float32, attn_implementation="eager").eval()
        self.encode_texts = encode_texts

    def __call__(self, texts):
        # Artifact hashes and link targets are citation metadata, not semantic prose.
        # Preserve exact originals in excerpts; clean only the embedding view.
        texts = [re.sub(r"https?://\S+|\b[a-fA-F0-9]{16,}\b", "", text) for text in texts]
        return np.concatenate([self.encode_texts(self.model, self.tokenizer, texts[i:i + 8])[0].numpy()
                               for i in range(0, len(texts), 8)])


def build_index():
    if (INDEX / "manifest.json").exists():
        raise ValueError("Index already exists; preserve its snapshot")
    encoder = LocalEmbeddings()
    chunks = []
    for source in SOURCES:
        content = (ROOT / source).read_text(encoding="utf-8")
        heading = "Overview"
        for part in re.split(r"(^#{1,3} .*$)", content, flags=re.M):
            if part.startswith("#"):
                heading = part.lstrip("# ").strip()
                continue
            for paragraph in part.split("\n\n"):
                paragraph = paragraph.strip()
                while paragraph:
                    end = min(len(paragraph), 700)
                    if end < len(paragraph):
                        end = paragraph.rfind(" ", 0, end) or end
                    excerpt = paragraph[:end].strip()
                    while len(encoder.tokenizer(heading + "\n" + excerpt).input_ids) > 250:
                        end = max(1, int(end * .8))
                        excerpt = paragraph[:end].strip()
                    if excerpt:
                        chunks.append({"id": f"chunk-{len(chunks):04}", "source": source, "section": heading,
                                       "source_sha256": sha(ROOT / source), "text": excerpt})
                    paragraph = paragraph[end:].strip()
    vectors = encoder([c["section"] + "\n" + c["text"] for c in chunks])
    INDEX.mkdir(parents=True, exist_ok=True)
    (INDEX / "chunks.json").write_text(json.dumps(chunks, indent=2) + "\n", encoding="utf-8", newline="\n")
    np.save(INDEX / "vectors.npy", vectors, allow_pickle=False)
    manifest = {"source_sha256": {s: sha(ROOT / s) for s in SOURCES}, "chunks": len(chunks),
                "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
                "embedding_revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
                "outputs": {n: sha(INDEX / n) for n in ("chunks.json", "vectors.npy")}}
    (INDEX / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest


class LocalRetriever(BaseRetriever):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    chunks: list[dict]
    vectors: Any
    encode: Callable

    @classmethod
    def load(cls):
        manifest = json.loads((INDEX / "manifest.json").read_text(encoding="utf-8"))
        for name, expected in manifest["outputs"].items():
            if sha(INDEX / name) != expected:
                raise ValueError("Index checksum mismatch")
        return cls(chunks=json.loads((INDEX / "chunks.json").read_text(encoding="utf-8")),
                   vectors=np.load(INDEX / "vectors.npy", allow_pickle=False), encode=LocalEmbeddings())

    def _get_relevant_documents(self, query, *, run_manager=None):
        q = words(query)
        cosine = self.vectors @ self.encode([query])[0]
        lexical = np.array([len(q & words(c["section"] + " " + c["text"])) / max(1, len(q)) for c in self.chunks])
        lead = np.array([len(q & words(c["text"].split(". ", 1)[0])) / max(1, len(q)) for c in self.chunks])
        # Definition paragraphs often put the direct answer in their first sentence.
        scores = .5 * cosine + .25 * lexical + .25 * lead
        indices = np.argsort(-scores, kind="stable")[:TOP_K]
        return [Document(page_content=self.chunks[i]["text"], metadata={**{k: v for k, v in self.chunks[i].items() if k != "text"},
                         "score": float(scores[i]), "cosine": float(cosine[i]), "lexical": float(lexical[i]), "lead": float(lead[i])})
                for i in indices if scores[i] >= MIN_SCORE]


def prediction_tool(base_url, transport=None, expected_version="e0d720e47ecef0414de0b2bebaf8b2eeabef6b6304bc068cc7e7ccc274089e24"):
    parsed = urlparse(base_url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.path not in ("", "/") or parsed.query or parsed.fragment or parsed.username:
        raise ValueError("Prediction endpoint must be a configured loopback HTTP origin")

    def predict(pickup_zone, dropoff_zone, pickup_at):
        """Call the local TripTime prediction service for one validated trip."""
        arguments = {"pickup_zone": pickup_zone, "dropoff_zone": dropoff_zone, "pickup_at": pickup_at.isoformat()}
        with httpx.Client(base_url=base_url, timeout=5, trust_env=False, follow_redirects=False, transport=transport) as client:
            with client.stream("POST", "/predict", json=arguments) as response:
                response.raise_for_status()
                body = b""
                for chunk in response.iter_bytes():
                    body += chunk
                    if len(body) > 65536:
                        raise ValueError("Prediction response exceeds size limit")
        value = Prediction.model_validate_json(body)
        if not math.isfinite(value.duration_minutes) or value.duration_minutes <= 0 or not re.fullmatch(r"[a-f0-9]{64}", value.model_version):
            raise ValueError("Invalid prediction response")
        if value.model_version != expected_version or value.model_name != "hist_gradient_boosting_31":
            raise ValueError("Prediction model differs from the verified serving release")
        return value.model_dump(mode="json")

    return StructuredTool.from_function(predict, name="triptime_predict", args_schema=TripRequest)


class State(TypedDict, total=False):
    request: dict
    route: str
    arguments: dict
    result: dict


class Assistant:
    def __init__(self, retriever, tool):
        self.retriever, self.tool = retriever, tool
        graph = StateGraph(State)
        graph.add_node("validate", self.validate)
        graph.add_node("retrieve", self.retrieve)
        graph.add_node("predict", self.predict)
        graph.add_edge(START, "validate")
        graph.add_conditional_edges("validate", lambda state: state["route"], {"retrieve": "retrieve", "predict": "predict", "stop": END})
        graph.add_edge("retrieve", END)
        graph.add_edge("predict", END)
        self.graph = graph.compile()

    @staticmethod
    def stop(status, message, **extra):
        return {"route": "stop", "result": {"status": status, "answer": message, "tool_calls": [], "citations": [], **extra}}

    def validate(self, state):
        try:
            query = Query.model_validate(state["request"])
        except ValidationError:
            return self.stop("abstain", "Use docs with a question, or predict with structured trip fields; no other actions are supported.")
        if query.mode == "docs":
            if not query.question or not query.question.strip() or query.trip is not None:
                return self.stop("clarify", "Provide a documentation question without trip arguments.")
            if HOSTILE.search(query.question) or UNSUPPORTED.search(query.question) or re.search(r"https?://", query.question):
                return self.stop("abstain", "This request is outside documentation lookup and validated trip prediction.")
            return {"route": "retrieve"}
        if query.question is not None:
            return self.stop("clarify", "Prediction accepts only structured trip fields, not instructions.")
        try:
            arguments = TripRequest.model_validate(query.trip or {}).model_dump(mode="json")
        except ValidationError as error:
            if any(e["type"] == "extra_forbidden" for e in error.errors()):
                return self.stop("abstain", "Only the three documented trip fields are accepted; extra instructions or destinations are not allowed.")
            fields = sorted({str(e["loc"][0]) for e in error.errors() if e["loc"]})
            return self.stop("clarify", "Supply valid pickup_zone, dropoff_zone and NYC-local pickup_at. Correct the listed fields.", fields=fields)
        return {"route": "predict", "arguments": arguments}

    def retrieve(self, state):
        try:
            documents = self.retriever.invoke(state["request"]["question"])
            if not documents or any(HOSTILE.search(d.page_content) for d in documents):
                return self.stop("abstain", "No suitable supporting documentation was found.")
            citations = [{**d.metadata, "excerpt": d.page_content} for d in documents]
            answer = "Documentation excerpts:\n\n" + "\n\n".join(
                f"[{d.metadata['id']}] {d.page_content}\nSource: {d.metadata['source']} - {d.metadata['section']}" for d in documents)
            return {"result": {"status": "documented", "answer": answer, "citations": citations, "tool_calls": []}}
        except (ValueError, RuntimeError):
            return self.stop("abstain", "Documentation lookup is unavailable or the input exceeds its limits.")

    def predict(self, state):
        call = {"tool": "triptime_predict", "arguments": state["arguments"]}
        try:
            value = self.tool.invoke(state["arguments"])
            call["result"] = value
            return {"result": {"status": "prediction", "answer": "TripTime API estimate; not live traffic or a guaranteed arrival time.",
                               "prediction": value, "tool_calls": [call], "citations": []}}
        except (httpx.HTTPError, ValueError, ValidationError) as error:
            call["error"] = type(error).__name__
            result = self.stop("abstain", "Prediction service unavailable or returned an invalid response. No estimate supplied.")
            result["result"]["tool_calls"] = [call]
            return result

    def invoke(self, request):
        started = time.perf_counter()
        if not isinstance(request, dict) or len(json.dumps(request)) > 4096:
            result = self.stop("abstain", "Request must be an object no larger than 4096 characters.")["result"]
        else:
            with tracing_context(enabled=False):
                result = self.graph.invoke({"request": request}, config={"recursion_limit": 5})["result"]
        return {**result, "elapsed_seconds": time.perf_counter() - started}
