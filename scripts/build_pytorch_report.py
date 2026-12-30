"""Render aggregate milestone-7 evidence without running or tuning models."""

import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "reports/milestone-7"


def read(name):
    return json.loads((EVIDENCE / name).read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def markdown_table(headers, rows):
    return "\n".join("| " + " | ".join(map(str, row)) + " |" for row in
                     [headers, ["---"] * len(headers), *rows])


def test_summary(name):
    suites = ET.parse(EVIDENCE / name).getroot().findall("testsuite")
    counts = {key: sum(int(s.get(key, 0)) for s in suites) for key in ("tests", "failures", "errors", "skipped")}
    if counts["failures"] or counts["errors"] or not counts["tests"]:
        raise ValueError("Tests did not pass: " + name)
    return f"{counts['tests'] - counts['skipped']} passed, {counts['skipped']} skipped"


def build():
    selection, validation, test = read("train.json"), read("validation.json"), read("test.json")
    benchmark, verification = read("benchmark.json"), read("verification.json")
    if not verification["passed"]:
        raise ValueError("Evidence verification did not pass")
    for stage, digest in verification["verified_stage_sha256"].items():
        if hashlib.sha256((EVIDENCE / (stage + ".json")).read_bytes()).hexdigest() != digest:
            raise ValueError("Snapshot differs from verified stage: " + stage)
    core, isolated = test_summary("core-tests.xml"), test_summary("isolated-tests.xml")
    ceiling = read("pilot.json")["epochs"]
    at_ceiling = sum(len(v["training"]["history"]) == ceiling for v in validation.values() if "training" in v)
    selected = selection["selected_config"]
    names = [row[2] for row in selection["ranking"]]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharey=True)
    for ax, name in zip(axes.flat, names, strict=True):
        for seed, color in ((42, "#007F82"), (43, "#B85C38")):
            training = validation[f"{name}_seed{seed}"]["training"]
            history = training["history"]
            epochs = [r["epoch"] for r in history]
            ax.plot(epochs, [r["validation_mae"] for r in history], color=color, label=f"May, seed {seed}")
            ax.plot(epochs, [r["train_mae"] for r in history], color=color, linestyle="--", alpha=.65, label=f"Train, seed {seed}")
        ax.set_title(name.replace("mlp_", "").replace("_", " ") + (" (selected)" if name == selected else ""))
        ax.set_xlabel("Epoch")
        ax.set_ylabel("MAE (minutes)")
        ax.grid(alpha=.2)
        ax.legend(fontsize=8)
    fig.suptitle("April training / May validation - fixed configurations and seeds", fontsize=14)
    fig.tight_layout()
    fig.savefig(EVIDENCE / "learning-curves.png", dpi=180)
    plt.close(fig)

    metrics = test["results"]
    neural, boosting = metrics["neural"]["overall"], metrics["hist_gradient_boosting_31"]["overall"]
    decision = ("Propose the neural model for a later reviewed release; no automatic promotion."
                if benchmark["numerical_gate_pass"] else
                "Retain boosting. The selected neural model does not meet every predefined proposal gate.")
    mae_change = (neural["mae_minutes"] / boosting["mae_minutes"] - 1) * 100
    latency_rows = []
    for name in ("global_median", "hist_gradient_boosting_31", "neural"):
        for size in (1, 32):
            rows = [r for r in benchmark["results"] if r["model"] == name and r["batch_size"] == size]
            latency_rows.append([name, size, f"{min(r['p50_ms'] for r in rows):.3f}-{max(r['p50_ms'] for r in rows):.3f}",
                                 f"{min(r['p95_ms'] for r in rows):.3f}-{max(r['p95_ms'] for r in rows):.3f}"])
    split_rows = []
    for label, split in (("April training", read("prepare-train.json")["split"]),
                         ("May validation", selection["validation_metadata"]["split"]),
                         ("June final test", test["metadata"]["split"])):
        split_rows.append([label, f"{split['raw_rows']:,}", f"{split['quality_counts']['accepted']:,}", f"{split['sample_rows']:,}"])
    run_rows = []
    for name, result in validation.items():
        training = result.get("training")
        run_rows.append([name, f"{result['overall']['mae_minutes']:.4f}",
                         training["best_epoch"] if training else "n/a",
                         len(training["history"]) if training else "n/a",
                         f"{training['elapsed_seconds'] if training else result['fit_seconds']:.1f}"])
    route_rows, zone_rows = [], []
    for name, result in metrics.items():
        route_rows += [[name, r["route_frequency"], r["rows"], f"{r['mae_minutes']:.3f}"]
                       for r in result["by_training_route_frequency"]]
        zone_rows += [[name, r["group"], r["rows"], f"{r['mae_minutes']:.3f}"]
                      for r in result["by_individual_zone_coverage"]]
    sections = ["# Milestone 7: bounded PyTorch experiment", "Completed December 22, 2026 (local date).",
                "## Decision", decision,
                f"June MAE: neural **{neural['mae_minutes']:.3f} min**, refitted boosting **{boosting['mae_minutes']:.3f} min**. "
                f"Neural MAE changed by {mae_change:+.1f}% relative to boosting. The original January-trained API artifact is unchanged.",
                "## Capability and roadmap fit",
                "Built a CPU PyTorch regression training loop with zone embeddings, autograd/Adam, early stopping, deterministic seeds and portable checkpoints. "
                "This maps to roadmap Stage 4, reuses Stage 2 evaluation, prior DuckDB/SQL skills, and existing Stage 7 MLflow/testing practices. "
                "No additional data-engineering curriculum or cloud service was introduced.",
                "## Frozen protocol and access order",
                "The user confirmed no prior exploration outside this workspace. The April-May-June protocol and implementation were fixed before April access; "
                "the April preparation record captures their hashes. A 10,000-row April-only two-epoch pilot fixed the common 50-epoch ceiling before May access. Four configurations, two seeds each; "
                "30 minutes per run and four hours total maximum. All eight runs completed within limits. No extra configurations were tried.",
                f"Selection sealed: `{selection['recorded_at_utc']}`. June access began: `{read('test-access.json')['access_started_at_utc']}`. "
                "Selection used mean May MAE across seeds, then parameter count and name for ties; the primary neural checkpoint always uses seed 42. "
                "Weights and vocabularies use April only. June was evaluated once after selection; it is now observed and cannot be reused for tuning.",
                markdown_table(["Split", "Raw rows", "Accepted", "Sample"], split_rows),
                "Existing quality rules and deterministic sampling seed 42 are unchanged. Four semantic inputs: pickup zone, destination zone, departure hour and weekday. "
                "The comparison refits the original boosted recipe on April, so training rows/features are shared. The original March results are historical evidence, not a direct benchmark against June.",
                "## May validation and learning curves",
                markdown_table(["Candidate", "May MAE (min)", "Best epoch", "Epochs run", "Fit seconds"], run_rows),
                "Classical fit timing includes validation evaluation; neural fit timing includes training and epoch validation. These timings are descriptive, not a speed comparison gate.",
                markdown_table(["Configuration", "Mean May MAE", "Parameters"], [[r[2], f"{r[0]:.4f}", r[1]] for r in selection["ranking"]]),
                f"Selected configuration: **{selected}**, fixed seed **42**. No refit on May.",
                "![Training and validation learning curves](learning-curves.png)",
                "Solid curves are May MAE; dashed curves are training MAE accumulated during weight updates with dropout active where configured. "
                "They are not identical measurement conditions. The minimum actual validation MAE checkpoint is restored; a 0.001-minute improvement threshold governs five-epoch patience.",
                "## Frozen June comparison",
                markdown_table(["Model", "MAE (min)", "Median AE (min)", "P90 AE (min)"],
                               [[n, *[f"{v['overall'][key]:.3f}" for key in ("mae_minutes", "median_absolute_error_minutes", "p90_absolute_error_minutes")]] for n, v in metrics.items()]),
                "### Route frequency slices", markdown_table(["Model", "April route group", "June rows", "MAE (min)"], route_rows),
                "### Individual-zone coverage", markdown_table(["Model", "April zone coverage", "June rows", "MAE (min)"], zone_rows),
                "An unseen route is a new pickup/destination combination; an unseen individual zone lacks a training vocabulary entry. These are different cases. "
                "Full departure-hour metrics and slice P90/median errors are retained in test.json; small slices are descriptive and uncertain.",
                "## Direct CPU inference and artifact size",
                markdown_table(["Model", "Batch size", "p50 range (ms)", "p95 range (ms)"], latency_rows),
                "Three repetitions per workload, 10 warmups and 100 measured calls each. Fixed April requests, two threads, preprocessing plus inference; "
                "ranges are not confidence intervals. The gate uses the worst p95 repetition at both sizes. This is not the previous HTTP benchmark or a production capacity estimate.",
                f"Machine: {benchmark['machine']['platform']}; {benchmark['machine']['processor']}.",
                markdown_table(["Artifact", "Bytes"], [[n, b] for n, b in benchmark["artifact_bytes"].items()]),
                "Checkpoint sizes include preprocessing metadata. They exclude the installed runtime; compare sizes cautiously because serialization formats differ.",
                "## Predefined gates", markdown_table(["Gate", "Result"], [[n, "PASS" if v else "FAIL"] for n, v in benchmark["gates"].items()]),
                "All contract checks must also pass. A gate failure is a valid experiment outcome; it does not trigger more tuning. This comparison is not milestone 10's release/rollback demonstration.",
                "## Verification and tracking",
                f"Core serving environment: **{core}**. Isolated PyTorch environment: **{isolated}**. Ruff passed. "
                "Tests cover training-only vocabulary, unknown valid zones, invalid input, deterministic fitting, positive finite output, reload/single-batch parity, timeout rejection and staged holdout access. "
                "The original API regression tests remain included. One upstream test-client deprecation warning remains.",
                f"Verified {len(verification['mlflow_runs'])} finished MLflow runs: ten validation comparisons and three final-test records. "
                "Parameters, data/source identities, epoch metrics and checkpoints remain in separate local tracking. "
                "The selected checkpoint downloaded from MLflow matches its frozen local checksum. Completed stage reuse verified all provenance and output hashes.",
                "The original serving artifact checksum and saved example predictions still match. No API replacement, cloud deployment, model publication or new hosted CI run is claimed for this milestone.",
                "## Limitations and learning review",
                "Results cover samples of accepted April-June 2024 trips lasting 1-120 minutes, not all trips, all seasons or live traffic. "
                "Historical drop-off zone proxies intended destination; actual distance/fare/drop-off time are excluded. Unknown-zone groups can be very small. "
                "CPU determinism was checked in this Windows environment; cross-platform PyTorch reproducibility is not established. Neural tests are optional and skipped by core CI without PyTorch.",
                f"{at_ceiling} of eight runs reached the fixed {ceiling}-epoch ceiling. This is a bounded comparison of the declared recipes, "
                "not proof that all neural architectures or longer training would lose. The ceiling is not increased after observing validation or test results.",
                "The learning walkthrough covers tensor shapes, embedding lookup, forward/loss/backward/update, train/eval behavior and the model decision. "
                "The owner should work through it before milestone 8; engineering completion does not claim that the owner has demonstrated mastery.",
                "## Reproduce and inspect",
                "See [workflow and learning guide](../../docs/pytorch-workflow.md), [frozen protocol](../../docs/pytorch-experiment-plan.md), "
                "and [bounded extension scope](../../docs/extension-scope.md). `scripts/build_pytorch_report.py` renders these aggregate results without training. "
                "`manifest.json` checksums this evidence snapshot. Raw trips, model binaries and tracking databases stay local and ignored by Git."]
    (EVIDENCE / "report.md").write_text("\n\n".join(sections) + "\n", encoding="utf-8", newline="\n")
    write_json(EVIDENCE / "manifest.json", {"milestone": 7, "outputs": {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(EVIDENCE.iterdir())
        if p.is_file() and p.name != "manifest.json"}})
    print(EVIDENCE / "report.md")


if __name__ == "__main__":
    build()
