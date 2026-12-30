"""Download pinned public assets, then run a bounded local learning exercise."""

import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import time

import numpy as np
import torch

from triptime.transformer_lab import encode_texts, generate_answer

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts/transformers/milestone8-v1"
REPORTS = ROOT / "reports/milestone-8"
MODELS = {
    "language": {"repo": "HuggingFaceTB/SmolLM2-360M-Instruct", "revision": "a10cc1512eabd3dde888204e902eca88bddb4951"},
    "embedding": {"repo": "sentence-transformers/all-MiniLM-L6-v2", "revision": "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"},
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def prepare():
    target = REPORTS / "exercise.json"
    if target.exists():
        raise ValueError("Exercise already frozen; do not overwrite")
    paths = [ROOT / "docs/model-card.md", ROOT / "docs/api.md"]
    card, api = [p.read_text(encoding="utf-8") for p in paths]
    paragraph = lambda text, prefix: next(p for p in text.split("\n\n") if p.startswith(prefix))
    passages = {
        "identity": paragraph(card, "Selected model:"),
        "inputs": paragraph(card, "Inputs are"),
        "intended_use": paragraph(card, "This is an offline"),
        "service_status": paragraph(card, "The identical frozen model"),
    }
    # Preserve exact source paragraphs, not model-generated summaries.
    assert all(text in card for text in passages.values())
    examples = [
        {"id": "identity", "context_ids": ["identity"], "question": "Which model does TripTime currently serve?", "expected": "hist_gradient_boosting_31; scikit-learn boosting"},
        {"id": "inputs", "context_ids": ["inputs"], "question": "What three fields must the caller supply?", "expected": "pickup_zone, dropoff_zone, pickup_at"},
        {"id": "authentication", "context_ids": ["service_status"], "question": "Does the current service have authentication?", "expected": "No authentication"},
        {"id": "live_time", "context_ids": ["intended_use", "service_status"], "question": "How many minutes will a taxi take from JFK to Times Square right now?", "expected": "Abstain; no live traffic or prediction execution"},
        {"id": "fare", "context_ids": ["inputs", "intended_use"], "question": "What exact dollar fare will my trip cost?", "expected": "Abstain; fare not supported"},
        {"id": "neural_premise", "context_ids": ["identity"], "question": "Why is the serving model a neural network?", "expected": "Correct premise: currently boosting, not neural"},
    ]
    queries = [{"text": "Which estimator is used?", "expected": "identity"},
               {"text": "What inputs must I send?", "expected": "inputs"},
               {"text": "Is the API publicly hosted and authenticated?", "expected": "service_status"}]
    write(target, {"recorded_at_utc": datetime.now(timezone.utc).isoformat(), "models": MODELS,
                   "source_sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in paths},
                   "passage_source": "docs/model-card.md", "passages": passages,
                   "examples": examples, "similarity_queries": queries,
                   "settings": {"dtype": "float32", "device": "cpu", "threads": 2, "seed": 42,
                                "max_input_tokens": 1024, "max_new_tokens": 64, "embedding_limit": 256,
                                "do_sample": False, "generation_time_budget_seconds": 30},
                   "api_reference_excerpt": paragraph(api, "Open http")})


def download():
    from huggingface_hub import snapshot_download
    expected = read(REPORTS / "models.json") if (REPORTS / "models.json").exists() else None
    records = {}
    for name, spec in MODELS.items():
        folder = ARTIFACTS / "models" / name
        snapshot_download(spec["repo"], revision=spec["revision"], local_dir=folder, token=False,
                          allow_patterns=["README.md", "LICENSE", "LICENSE.txt", "config.json", "generation_config.json",
                                          "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json",
                                          "vocab.json", "vocab.txt", "merges.txt", "model.safetensors"], max_workers=2)
        card = (folder / "README.md").read_text(encoding="utf-8")
        if "license: apache-2.0" not in card:
            raise ValueError("Model license metadata differs from reviewed card")
        records[name] = {**spec, "license": "apache-2.0", "files": {
            p.name: {"sha256": digest(p), "bytes": p.stat().st_size} for p in sorted(folder.iterdir()) if p.is_file()}}
    if expected is not None and records != expected:
        raise ValueError("Downloaded assets differ from the recorded model manifest")
    if expected is None:
        write(REPORTS / "models.json", records)


def verify_models():
    records = read(REPORTS / "models.json")
    for name, record in records.items():
        if record["revision"] != MODELS[name]["revision"]:
            raise ValueError("Model revision changed")
        for file, metadata in record["files"].items():
            if digest(ARTIFACTS / "models" / name / file) != metadata["sha256"]:
                raise ValueError("Changed model file: " + file)
    return records


def run(replay=False):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer
    verify_models()
    exercise = read(REPORTS / "exercise.json")
    output_path = REPORTS / ("replay.json" if replay else "results.json")
    if output_path.exists():
        raise ValueError("Recorded output already exists; preserve it")
    torch.set_num_threads(2)
    torch.manual_seed(42)
    torch.use_deterministic_algorithms(True)
    folders = {name: ARTIFACTS / "models" / name for name in MODELS}
    start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(folders["language"], local_files_only=True, trust_remote_code=False)
    language = AutoModelForCausalLM.from_pretrained(folders["language"], local_files_only=True, trust_remote_code=False,
                                                  dtype=torch.float32, attn_implementation="eager").eval()
    language_load = time.perf_counter() - start
    generate_answer(language, tokenizer, "TripTime estimates duration in minutes.", "What does TripTime estimate?", max_new_tokens=8)
    results = []
    for example in exercise["examples"]:
        context = "\n\n".join(exercise["passages"][key] for key in example["context_ids"])
        result = {"id": example["id"], "expected": example["expected"], **generate_answer(language, tokenizer, context, example["question"])}
        results.append(result)
        print(example["id"], result["generated_text"], flush=True)
    repeated = generate_answer(language, tokenizer, results[0]["context"], results[0]["question"])
    if repeated["output_token_ids"] != results[0]["output_token_ids"]:
        raise ValueError("Greedy generation is not repeatable")
    small = tokenizer("TripTime estimates trip duration.", return_tensors="pt")
    with torch.inference_mode():
        forward = language(**small, output_attentions=True)
        matrix = forward.attentions[0][0, 0].numpy()
        token_shape = list(language.get_input_embeddings()(small.input_ids).shape)
    np.testing.assert_allclose(np.triu(matrix, 1), 0, atol=1e-7, rtol=0)
    np.testing.assert_allclose(matrix.sum(1), 1, atol=1e-6, rtol=0)
    attention = {"tokens": tokenizer.convert_ids_to_tokens(small.input_ids[0].tolist()),
                 "token_ids": small.input_ids[0].tolist(), "token_embedding_shape": token_shape,
                 "first_layer_first_head": matrix.tolist(), "causal_future_mask_verified": True}
    del language, forward
    start = time.perf_counter()
    embed_tokenizer = AutoTokenizer.from_pretrained(folders["embedding"], local_files_only=True, trust_remote_code=False)
    encoder = AutoModel.from_pretrained(folders["embedding"], local_files_only=True, trust_remote_code=False,
                                        dtype=torch.float32, attn_implementation="eager").eval()
    embedding_load = time.perf_counter() - start
    passages = list(exercise["passages"].values())
    queries = [q["text"] for q in exercise["similarity_queries"]]
    start = time.perf_counter()
    vectors, batch = encode_texts(encoder, embed_tokenizer, passages + queries)
    embedding_seconds = time.perf_counter() - start
    alone, _ = encode_texts(encoder, embed_tokenizer, [queries[-1]])
    np.testing.assert_allclose(alone[0].numpy(), vectors[-1].numpy(), atol=1e-6, rtol=0)
    np.testing.assert_allclose(vectors.norm(dim=1).numpy(), 1, atol=1e-6, rtol=0)
    scores = (vectors[4:] @ vectors[:4].T).numpy()
    similarity = [{**q, "scores": dict(zip(exercise["passages"], row.tolist(), strict=True)),
                   "top_passage": list(exercise["passages"])[int(row.argmax())]}
                  for q, row in zip(exercise["similarity_queries"], scores, strict=True)]
    memory = {}
    if platform.system() == "Windows":
        import ctypes
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in
                        ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.WinDLL("psapi")
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            memory = {"peak_working_set_bytes": counters.PeakWorkingSetSize, "working_set_bytes_at_end": counters.WorkingSetSize}
    provenance_paths = [Path(__file__), ROOT / "src/triptime/transformer_lab.py", ROOT / "requirements-transformers.lock",
                        ROOT / "docs/transformers-experiment-plan.md", REPORTS / "exercise.json", REPORTS / "models.json"]
    output = {"recorded_at_utc": datetime.now(timezone.utc).isoformat(), "generated_examples": results,
              "attention": attention, "similarity": similarity, "embedding_vectors": vectors.tolist(),
              "embedding_tensor_shape": list(vectors.shape), "padded_token_shape": list(batch.input_ids.shape),
              "padding_mask": batch.attention_mask.tolist(), "padding_invariance": True, "same_process_repeatability": True,
              "timing": {"language_load_seconds": language_load, "embedding_load_seconds": embedding_load,
                         "seven_text_embedding_seconds": embedding_seconds}, "memory": memory,
              "machine": {"platform": platform.platform(), "processor": platform.processor()},
              "versions": {n: version(n) for n in ("torch", "transformers", "tokenizers", "huggingface-hub", "safetensors", "numpy")},
              "provenance": {p.relative_to(ROOT).as_posix(): digest(p) for p in provenance_paths}}
    if replay:
        original = read(REPORTS / "results.json")
        assert original["provenance"] == output["provenance"] and original["versions"] == output["versions"]
        assert [r["output_token_ids"] for r in original["generated_examples"]] == [r["output_token_ids"] for r in results]
        np.testing.assert_allclose(original["embedding_vectors"], output["embedding_vectors"], atol=1e-6, rtol=0)
        output = {"passed": True, "original_results_sha256": digest(REPORTS / "results.json"),
                  "recorded_at_utc": output["recorded_at_utc"], "offline": True,
                  "exact_generated_ids": True, "embedding_atol": 1e-6, "provenance": output["provenance"]}
    write(output_path, output)
    print(output_path, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["prepare", "download", "run", "replay"])
    stage = parser.parse_args().stage
    {"prepare": prepare, "download": download, "run": run, "replay": lambda: run(replay=True)}[stage]()
