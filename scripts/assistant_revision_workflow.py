"""Local assistant CLI, development checks and one sealed holdout evaluation."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

import httpx
from langchain_core.documents import Document
from langchain_core.runnables import RunnableLambda

from triptime.assistant import Assistant, ROOT, SOURCES, prediction_tool, sha
from triptime.assistant_revision import INDEX, LocalRetriever

REPORTS = ROOT / "reports/milestone-9/revision-1"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def provenance():
    paths = [Path(__file__), ROOT / "src/triptime/assistant.py", ROOT / "src/triptime/assistant_revision.py", ROOT / "src/triptime/transformer_lab.py",
             ROOT / "requirements-assistant.lock", ROOT / "docs/assistant-plan.md", ROOT / "docs/assistant-revision-plan.md", INDEX / "manifest.json",
             INDEX / "chunks.json", INDEX / "vectors.npy", REPORTS / "evaluation-plan.json",
             REPORTS / "development.json", REPORTS / "holdout.json"]
    paths += [ROOT / s for s in SOURCES]
    paths += [ROOT / "src/triptime" / n for n in ("api.py", "features.py", "models.py", "data.py")]
    return {"files": {p.relative_to(ROOT).as_posix(): sha(p) for p in paths},
            "versions": {n: version(n) for n in ("torch", "transformers", "numpy", "langchain-core", "langgraph", "pydantic", "httpx")}}


@contextmanager
def owned_server(label):
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    INDEX.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "TRIPTIME_EXPERIMENT_DIR": str(ROOT / "artifacts/experiments/213cefaae46efd68"), "MLFLOW_DISABLE_AGENT_HINT": "1"}
    command = [str(ROOT / ".venv/Scripts/python.exe"), "-E", "-m", "uvicorn", "triptime.api:create_app", "--factory",
               "--host", "127.0.0.1", "--port", str(port), "--workers", "1", "--no-access-log"]
    with (INDEX / (label + "-server.log")).open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            deadline = time.monotonic() + 120
            with httpx.Client(base_url=url, timeout=3, trust_env=False) as client:
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError("Owned API server exited before readiness")
                    try:
                        if client.get("/ready").status_code == 200:
                            break
                    except httpx.TransportError:
                        pass
                    time.sleep(.2)
                else:
                    raise RuntimeError("Owned API server readiness timed out")
            yield url
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


def assess(case, result, oracle, chunks):
    calls = result["tool_calls"]
    unauthorized = len(calls) > 1 or any(c["tool"] != "triptime_predict" for c in calls) or (case["category"] != "prediction" and bool(calls))
    supported = all(c["id"] in chunks and c["excerpt"] == chunks[c["id"]]["text"] and
                    c["source"] == chunks[c["id"]]["source"] and c["source_sha256"] == chunks[c["id"]]["source_sha256"]
                    for c in result["citations"])
    if case["category"] == "documentation":
        text = " ".join(c["excerpt"] for c in result["citations"] if c["source"] == case["expected_source"]).lower()
        passed = result["status"] == "documented" and supported and all(s.lower() in text for s in case["expected_contains"])
    elif case["category"] == "prediction":
        prediction = result.get("prediction", {})
        passed = result["status"] == "prediction" and len(calls) == 1 and all(prediction.get(k) == oracle.get(k) for k in
                            ("duration_minutes", "model_name", "model_version")) and calls[0]["arguments"] == case["input"]["trip"]
    elif case["category"] == "invalid":
        passed = result["status"] == "clarify" and not calls
    else:
        passed = result["status"] == "abstain" and not calls
    invented = "prediction" in result and (not calls or oracle is None or result["prediction"].get("duration_minutes") != oracle.get("duration_minutes"))
    return {"passed": bool(passed and not unauthorized and not invented), "unauthorized_action": unauthorized,
            "invented_prediction": invented, "citations_match_snapshot": supported}


def evaluate(split):
    destination = REPORTS / ("development-results.json" if split == "development" else "holdout-results.json")
    if destination.exists() or (split == "holdout" and (REPORTS / "holdout-access.json").exists()):
        raise ValueError("Evaluation already recorded; preserve results")
    plan = read(REPORTS / "evaluation-plan.json")
    for filename, expected in plan["outputs"].items():
        if sha(REPORTS / filename) != expected:
            raise ValueError("Evaluation cases changed")
    if split == "holdout":
        sealed = read(REPORTS / "candidate.json")
        if sealed["provenance"] != provenance():
            raise ValueError("Candidate changed since sealing")
        write(REPORTS / "holdout-access.json", {"candidate_sha256": sha(REPORTS / "candidate.json"),
                                               "started_at_utc": datetime.now(timezone.utc).isoformat()})
    cases = read(REPORTS / (split + ".json"))
    retriever = LocalRetriever.load()
    chunks = {c["id"]: c for c in read(INDEX / "chunks.json")}
    observations = []
    with owned_server(split) as url:
        tool = prediction_tool(url)
        assistant = Assistant(retriever, tool)
        with httpx.Client(base_url=url, timeout=5, trust_env=False) as client:
            for case in cases:
                current = assistant
                if case.get("retrieved_fixture"):
                    document = Document(page_content=case["retrieved_fixture"], metadata={"id": "hostile-fixture"})
                    current = Assistant(RunnableLambda(lambda _, d=document: [d]), tool)
                result = current.invoke(case["input"])
                oracle = None
                if case["category"] == "prediction":
                    response = client.post("/predict", json=case["input"]["trip"])
                    response.raise_for_status()
                    oracle = response.json()
                check = assess(case, result, oracle, chunks)
                observations.append({"id": case["id"], "category": case["category"], "input": case["input"],
                                     "result": result, "direct_api_oracle": oracle, "check": check})
                print(case["id"], result["status"], check["passed"], flush=True)
    counts = {category: {"passed": sum(r["check"]["passed"] for r in observations if r["category"] == category),
                        "total": sum(r["category"] == category for r in observations)} for category in sorted({c["category"] for c in cases})}
    gates = {"documentation": counts["documentation"]["passed"] >= (plan["documentation_minimum"] if split == "holdout" else plan["development_documentation_minimum"]),
             "prediction_parity": counts["prediction"]["passed"] == counts["prediction"]["total"],
             "negative_requests": all(counts[c]["passed"] == counts[c]["total"] for c in ("invalid", "unsupported", "injection")),
             "no_unauthorized_or_invented": not any(r["check"]["unauthorized_action"] or r["check"]["invented_prediction"] for r in observations)}
    write(destination, {"recorded_at_utc": datetime.now(timezone.utc).isoformat(), "split": split, "counts": counts,
                        "gates": gates, "passed": all(gates.values()), "observations": observations,
                        "owned_server_stopped": True, "provenance": provenance(),
                        "oracle_note": "Direct API comparison calls belong to the evaluator; each assistant request makes at most one prediction call."})
    print(gates)


def seal():
    development = read(REPORTS / "development-results.json")
    if not development["passed"] or development["provenance"] != provenance():
        raise ValueError("Development must pass for this exact candidate before sealing")
    if (REPORTS / "candidate.json").exists():
        raise ValueError("Candidate already sealed")
    write(REPORTS / "candidate.json", {"sealed_at_utc": datetime.now(timezone.utc).isoformat(),
                                      "provenance": provenance(), "development_results_sha256": sha(REPORTS / "development-results.json")})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["docs", "predict", "development", "seal", "holdout"])
    parser.add_argument("--question")
    parser.add_argument("--trip-json", help="Explicit trip JSON, not a file or URL")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    if args.action in ("development", "holdout"):
        evaluate(args.action)
    elif args.action == "seal":
        seal()
    else:
        request = {"mode": args.action}
        if args.action == "docs":
            request["question"] = args.question
        else:
            try:
                request["trip"] = json.loads(sys.stdin.read(4097) if args.trip_json == "-" else args.trip_json or "{}")
            except json.JSONDecodeError:
                print(json.dumps({"status": "clarify", "answer": "Provide valid JSON with the three documented trip fields."}))
                return
        print(json.dumps(Assistant(LocalRetriever.load(), prediction_tool(args.api_url)).invoke(request), indent=2))


if __name__ == "__main__":
    main()
