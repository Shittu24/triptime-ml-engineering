"""Build the milestone-8 learning report from recorded local evidence."""

import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports/milestone-8"


def read(name):
    return json.loads((REPORTS / name).read_text(encoding="utf-8"))


def table(headers, rows):
    return "\n".join("| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in row) + " |"
                     for row in [headers, ["---"] * len(headers), *rows])


def build():
    results, models, review = read("results.json"), read("models.json"), read("answer-review.json")
    replay = read("replay.json")
    if not replay["passed"] or replay["original_results_sha256"] != hashlib.sha256((REPORTS / "results.json").read_bytes()).hexdigest():
        raise ValueError("Offline replay evidence is missing or changed")
    for name, expected in results["provenance"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Experiment provenance changed: " + name)
    test_rows = []
    for name in ("tests.xml", "core-tests.xml"):
        suite = ET.parse(REPORTS / name).getroot().find("testsuite")
        assert int(suite.get("failures")) == int(suite.get("errors")) == 0
        test_rows.append([name, int(suite.get("tests")) - int(suite.get("skipped")), suite.get("skipped")])
    attention = results["attention"]
    matrix = np.array(attention["first_layer_first_head"])
    fig, ax = plt.subplots(figsize=(8, 6))
    color = ax.imshow(matrix, cmap="Blues", vmin=0, vmax=1)
    # Integer token positions avoid font-dependent tokenizer marker glyphs.
    ax.set_xticks(range(len(matrix)), [str(i) for i in range(len(matrix))])
    ax.set_yticks(range(len(matrix)), [str(i) for i in range(len(matrix))])
    ax.set_xlabel("Key token position")
    ax.set_ylabel("Query token position")
    ax.set_title("Causal attention: first layer, first head\nTripTime estimates trip duration.")
    fig.colorbar(color, ax=ax, label="Attention weight")
    fig.tight_layout()
    fig.savefig(REPORTS / "attention.png", dpi=160)
    plt.close(fig)
    parts = ["# Milestone 8: local Transformers and embeddings lab",
             "**Milestone complete by user agreement, December 23, 2026.** Detailed learning review is deferred to the planned comprehensive whole-project study guide. See completion.json. This is not a released assistant or a claim of demonstrated mastery.",
             "## Capability and roadmap mapping",
             "Used the roadmap's Stage 4 PyTorch and Stage 5 Hugging Face topics to inspect tokenization, masks, attention, local generation and sentence embeddings. "
             "Reused the existing Python/NumPy/test/reporting stack. A separate environment preserves both the API and milestone-7 experiment. "
             "No training, paid API, cloud deployment, vector database, prediction tool execution or framework migration was performed.",
             "## Selected public models",
             table(["Role", "Model", "Pinned revision", "License", "Local files (bytes)"],
                   [[name, v["repo"], v["revision"], v["license"], sum(f["bytes"] for f in v["files"].values())] for name, v in models.items()]),
             "Model cards: [SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) and "
             "[MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). License labels were checked before inference; cards and file hashes are retained locally. "
             "Only built-in architectures and safetensors are loaded, with remote code disabled and local-files-only inference. Public model downloads are the only Hub use; prompts remain local.",
             "## Fixed inputs and generation",
             "Six questions and four exact source passages were recorded before inference in exercise.json. Source hashes identify the original documentation. "
             "This small visible exercise is not a held-out reliability benchmark and does not consume milestone 9's future evaluation suite. "
             "CPU float32, two PyTorch threads, seed 42, greedy decoding, at most 1,024 input tokens and 64 new tokens, with a 30-second stopping budget checked between decoding steps. "
             "One eight-token warmup precedes measurements; the first question is repeated for same-process determinism. No prompt tuning was performed.",
             "## Generated outputs and evidence review", review["summary"],
             "The following text is raw **model-generated output**, not verified product facts. Reviews compare it with the supplied documentation; review judgments are explicitly recorded, not a general accuracy estimate."]
    for example in results["generated_examples"]:
        assessment = review["examples"][example["id"]]
        quote = "\n".join("> " + line for line in example["generated_text"].splitlines())
        parts += [f"### {example['id']}: {example['question']}", quote,
                  f"Review: **{assessment['status']}**. {assessment['reason']}",
                  f"Expected evidence: {example['expected']}. Input tokens: {example['input_tokens']}; new tokens: {example['new_tokens']}; "
                  f"stop: {example['stop_reason']}; generation: {example['elapsed_seconds']:.3f} s."]
    parts += ["## Sentence embeddings and similarity",
              table(["Query", "Expected passage", "Top passage", "Top cosine"],
                    [[r["text"], r["expected"], r["top_passage"], f"{r['scores'][r['top_passage']]:.4f}"] for r in results["similarity"]]),
              f"Embedding tensor shape: `{results['embedding_tensor_shape']}`. Padded token batch: `{results['padded_token_shape']}`. "
              "Mean pooling excludes padded positions and vectors are normalized. Encoding the shortest query alone versus in a padded batch matched within 1e-6 absolute tolerance. "
              "The full score matrix and vectors are retained in results.json. Three hand-selected queries cannot establish retrieval quality or factual support.",
              "## Attention and token diagnostics", "![One causal attention head](attention.png)",
              f"Token IDs: `{attention['token_ids']}`. Token strings: `{attention['tokens']}`. "
              f"Input token embedding tensor: `{attention['token_embedding_shape']}`. Future-token weights are zero; row sums match one within 1e-6. "
              "This one head illustrates the causal mask. Attention weights are not an explanation of factual correctness. Embedding-encoder padding masks serve a different purpose.",
              "## Resource and reproducibility evidence",
              table(["Measurement", "Value"], [[key, f"{value:.3f}"] for key, value in results["timing"].items()] +
                    [[key, value] for key, value in results["memory"].items()]),
              "Loading times include tokenizer/model construction but exclude module imports and downloads. Generation times exclude prompt tokenization and include decoding until stopping; "
              "embedding timing covers tokenization, forward pass and pooling for seven texts. The workstation is shared; the first run overlapped a core regression check, so these are diagnostic timings, not an isolated performance benchmark. "
              "Windows peak working set is process resident-memory high water, not total machine RAM or total installation footprint. Memory may remain allocated after releasing a model object.",
              table(["Package", "Version"], list(results["versions"].items())),
              table(["Suite", "Passed", "Skipped"], test_rows),
              "The offline fresh-process replay reproduced all generated token IDs exactly and all embedding values within 1e-6 absolute tolerance, zero relative tolerance. "
              "Tests use a tiny random encoder and synthetic inputs, requiring no model downloads. They exercise padding isolation, invalid masks, normalization, batching invariance and input bounds. "
              "The full suite also retains API and PyTorch coverage. Original serving/model checks are in compatibility.json. No hosted CI run for this milestone is claimed.",
              "## Decision and remaining work", review["decision"],
              "The user accepted milestone completion and deferred detailed learning review to a comprehensive whole-project study guide. It will cover tokens, masks, embeddings, attention and generation alongside the rest of TripTime. "
              "No mastery or milestone-9 release readiness is inferred from passing software tests. Historical pending-review labels in the frozen evidence remain preserved. "
              "Any next assistant must have its own bounded evaluation, grounded citations, input validation and abstention behavior.",
              "See [workflow and review questions](../../docs/transformers-workflow.md), [fixed plan](../../docs/transformers-experiment-plan.md), "
              "results.json, replay.json and models.json. The manifest hashes aggregate evidence; model binaries and environments remain outside Git."]
    (REPORTS / "report.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    manifest = {"milestone": 8, "outputs": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(REPORTS.iterdir()) if p.is_file() and p.name != "manifest.json"}}
    (REPORTS / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(REPORTS / "report.md")


if __name__ == "__main__":
    build()
