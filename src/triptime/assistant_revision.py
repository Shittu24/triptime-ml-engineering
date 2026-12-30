"""Section-aware retrieval revision; original graph and serving tools are reused."""

import json
import re

from langchain_core.documents import Document
import numpy as np

from triptime.assistant import LocalEmbeddings, LocalRetriever as OriginalRetriever, ROOT, SOURCES, MIN_SCORE, TOP_K, HOSTILE, sha, words

INDEX = ROOT / "artifacts/assistant/milestone9-revision-1"
MAX_CHARS = 1200
MAX_TOKENS = 250


def section_chunks(content, tokenizer):
    """Exact source spans; adjacent paragraphs stay together when they fit."""
    headings = list(re.finditer(r"^#{1,3} (.+)$", content, flags=re.M))
    sections = [("Overview", 0, headings[0].start() if headings else len(content))]
    sections += [(h.group(1).strip(), h.end(), headings[i + 1].start() if i + 1 < len(headings) else len(content))
                 for i, h in enumerate(headings)]
    for heading, begin, limit in sections:
        start = begin
        while start < limit:
            while start < limit and content[start].isspace():
                start += 1
            if start == limit:
                break
            end = min(start + MAX_CHARS, limit)
            while len(tokenizer(heading + "\n" + content[start:end]).input_ids) > MAX_TOKENS:
                end = start + int((end - start) * .9)
                if end <= start:
                    raise ValueError("Heading cannot fit embedding token budget")
            if end < limit:
                # Prefer a complete paragraph, then a complete word, over truncation.
                boundary = content.rfind("\n\n", start, end)
                if boundary <= start:
                    boundary = content.rfind(" ", start, end)
                if boundary > start:
                    end = boundary
            while end > start and content[end - 1].isspace():
                end -= 1
            if end <= start:
                raise ValueError("Unable to form bounded source excerpt")
            yield {"section": heading, "text": content[start:end], "source_start": start, "source_end": end}
            # One paragraph of overlap retains context at section-window boundaries.
            overlap = content.rfind("\n\n", start, end)
            start = overlap + 2 if overlap > start else end


def build_index():
    if (INDEX / "manifest.json").exists():
        raise ValueError("Index already exists; preserve its snapshot")
    encoder = LocalEmbeddings()
    chunks = []
    for source in SOURCES:
        for chunk in section_chunks((ROOT / source).read_text(encoding="utf-8"), encoder.tokenizer):
            chunks.append({"id": f"revision-1-{len(chunks):04}", "source": source,
                           "source_sha256": sha(ROOT / source), **chunk})
    vectors = encoder([c["section"] + "\n" + c["text"] for c in chunks])
    INDEX.mkdir(parents=True, exist_ok=True)
    (INDEX / "chunks.json").write_text(json.dumps(chunks, indent=2) + "\n", encoding="utf-8", newline="\n")
    np.save(INDEX / "vectors.npy", vectors, allow_pickle=False)
    manifest = {"source_sha256": {s: sha(ROOT / s) for s in SOURCES}, "chunks": len(chunks),
                "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
                "embedding_revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
                "max_chars": MAX_CHARS, "max_tokens": MAX_TOKENS,
                "outputs": {n: sha(INDEX / n) for n in ("chunks.json", "vectors.npy")}}
    (INDEX / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest


class LocalRetriever(OriginalRetriever):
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
        scores = .5 * cosine + .25 * lexical + .25 * lead
        selected = []
        for i in np.argsort(-scores, kind="stable"):
            if scores[i] < MIN_SCORE:
                break
            c = self.chunks[i]
            # Apply the existing content policy before selecting supplementary
            # passages; one excluded passage need not suppress unrelated evidence.
            if HOSTILE.search(c["text"]):
                continue
            if any(c["source"] == d["source"] and c["source_start"] < d["source_end"] and
                   d["source_start"] < c["source_end"] for d in selected):
                continue
            selected.append({**c, "score": float(scores[i]), "cosine": float(cosine[i]),
                             "lexical": float(lexical[i]), "lead": float(lead[i])})
            if len(selected) == TOP_K:
                break
        return [Document(page_content=c["text"], metadata={k: v for k, v in c.items() if k != "text"}) for c in selected]
