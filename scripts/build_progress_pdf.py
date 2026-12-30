"""Build the living project report from milestone notes and measured evidence."""

import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image

ROOT = Path(__file__).resolve().parents[1]
NAVY = colors.HexColor("#16324F")
TEAL = colors.HexColor("#007F82")
PALE = colors.HexColor("#EDF5F6")
GRAY = colors.HexColor("#536474")
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="TitleCustom", fontName="Helvetica-Bold", fontSize=30, leading=35, textColor=NAVY, spaceAfter=12))
styles.add(ParagraphStyle(name="SectionCustom", fontName="Helvetica-Bold", fontSize=16, leading=21, textColor=NAVY, spaceBefore=14, spaceAfter=9))
styles.add(ParagraphStyle(name="BodyCustom", fontName="Helvetica", fontSize=10, leading=15, textColor=NAVY, spaceAfter=8))
styles.add(ParagraphStyle(name="SmallCustom", fontName="Helvetica", fontSize=8, leading=11, textColor=GRAY, spaceAfter=6))
styles.add(ParagraphStyle(name="TableCustom", fontName="Helvetica", fontSize=9, leading=13, textColor=NAVY))
styles.add(ParagraphStyle(name="KickerCustom", fontName="Helvetica-Bold", fontSize=10, leading=14, textColor=TEAL, spaceAfter=12))


def p(text, style="BodyCustom"):
    return Paragraph(escape(str(text)), styles[style])


def table(rows, widths):
    result = Table([[p(cell, "TableCustom") for cell in row] for row in rows], colWidths=widths, repeatRows=1, hAlign=TA_LEFT)
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PALE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, 0), 1, TEAL),
        ("LINEBELOW", (0, 1), (-1, -1), .3, colors.HexColor("#D8E1E8")),
    ]))
    return result


def footer(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(TEAL)
    canvas.line(48, 751, 564, 751)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRAY)
    canvas.drawString(48, 31, "TRIPTIME  /  PROJECT PROGRESS")
    canvas.drawRightString(564, 31, str(document.page))
    canvas.restoreState()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def build():
    progress = load_json(ROOT / "docs/progress.json")
    completed = [item for item in progress["milestones"] if item["status"] == "Complete"]
    story = [p("ML ENGINEERING CAPSTONE", "KickerCustom"), p("TripTime", "TitleCustom"),
             p("Project progress report", "SectionCustom"),
             p(f"Updated {progress['updated']}  |  {progress['audience']}", "SmallCustom"),
             Spacer(1, 10), p(progress["summary"]), p("Current position", "SectionCustom"),
             p(progress["current_scope"]),
             p(f"{len(completed)} of {len(progress['milestones'])} milestones complete. Milestones vary in scope.", "KickerCustom"),
             p("Engineering evidence so far", "SectionCustom"),
             p("Reproducible pipelines, versioned model evidence, explicit evaluation rules, a tested prediction API, container packaging, automated checks, a PyTorch comparison, a grounded assistant and a verified local rollback. These provide concrete examples for entry-level ML engineering interviews."),
             PageBreak(), p("PROJECT MAP", "KickerCustom"), p("Milestones and sequence", "TitleCustom"),
             table([["Milestone", "Status"]] + [[f"{m['number']}. {m['title']}", m["status"]] for m in progress["milestones"]], [414, 102]),
             p("Extension order: " + " -> ".join(map(str, progress["execution_order"])) + ". Historical numbers remain stable. Follow the incomplete milestones in this order. The repository audit precedes local Kubernetes and the temporary AWS demonstration.")]

    for milestone in [m for m in progress["milestones"] if m.get("work")]:
        milestone_date = milestone.get("completed", milestone.get("implemented", progress["updated"]))
        story += [PageBreak(), p(f"MILESTONE {milestone['number']}  /  {milestone['status'].upper()} {milestone_date}", "KickerCustom"),
                  p(milestone["title"], "TitleCustom"), p("Implemented work", "SectionCustom")]
        for index, item in enumerate(milestone["work"], 1):
            story.append(p(f"{index}. {item}"))
        story += [p("Validation", "SectionCustom"), p(milestone["validation"]),
                  p("Scope and limitations", "SectionCustom"), p(milestone["limitations"])]
        if milestone["number"] == 1:
            story += [p("Evaluation decisions", "SectionCustom"),
                      p("January is training; February is validation. Drop-offs crossing a split boundary are excluded so all training outcomes are available before validation begins. Actual distance, fare, and drop-off time are excluded from candidate features."),
                      p("Quality rules reject missing timestamps, pickups outside the named month, late labels, DST transition dates, unknown zones, and durations outside 1-120 minutes. Each rejected row is counted under its first failing rule."),
                      p("Accepted rows are sampled by a stable hash of seed 42 and physical source row. The median and route-frequency groups are derived from training data only.")]

        if milestone.get("metrics") and milestone["number"] == 1:
            metrics_path = ROOT / milestone["metrics"]
            manifest = load_json(ROOT / milestone["manifest"])
            if hashlib.sha256(metrics_path.read_bytes()).hexdigest() != manifest["outputs"]["metrics.json"]:
                raise ValueError("Metrics no longer match the recorded manifest")
            metrics = load_json(metrics_path)
            story += [PageBreak(), p("MILESTONE 1  /  MEASURED RESULTS", "KickerCustom"),
                      p("The first benchmark", "TitleCustom"),
                      p(f"The global-median baseline predicts {metrics['prediction_minutes']:.3f} minutes for every trip. It sets a simple reference that future feature-based models must beat."),
                      table([["February validation metric", "Minutes"],
                             ["Mean absolute error", f"{metrics['validation']['mae_minutes']:.3f}"],
                             ["Median absolute error", f"{metrics['validation']['median_absolute_error_minutes']:.3f}"],
                             ["90th-percentile absolute error", f"{metrics['validation']['p90_absolute_error_minutes']:.3f}"]], [390, 126]),
                      p("Data coverage", "SectionCustom")]
            rows = [["Split", "Raw records", "Accepted", "Sample"]]
            for name, split in manifest["splits"].items():
                rows.append([f"{name.title()} ({split['month']})", f"{split['raw_rows']:,}",
                             f"{split['quality_counts']['accepted']:,}", f"{split['sample_rows']:,}"])
            story += [table(rows, [174, 114, 114, 114]), p("Where the baseline struggles", "SectionCustom")]
            labels = {"frequent_20_plus": "Frequent (20+ training trips)", "rare_1_to_19": "Rare (1-19 training trips)", "unseen": "Unseen in training sample"}
            story.append(table([["Route group", "Validation trips", "MAE (min)"]] +
                               [[labels[row["route_frequency"]], f"{row['rows']:,}", f"{row['mae_minutes']:.3f}"]
                                for row in metrics["by_training_route_frequency"]], [276, 130, 110]))
            story += [Spacer(1, 10), p("Unseen routes have substantially higher error. This motivates explicit fallback behavior and slice-level evaluation in the next milestone. The baseline itself uses no route features; these groups describe its errors."),
                      p(f"Evidence: {milestone['metrics']} and {milestone['manifest']}", "SmallCustom"),
                      p(f"Run ID: {manifest['run_id']} | Python {manifest['provenance']['runtime']['python']} | DuckDB {manifest['provenance']['runtime']['duckdb']}", "SmallCustom")]

        if milestone["number"] == 2 and milestone.get("metrics"):
            snapshot_root = ROOT / Path(milestone["metrics"]).parent
            snapshot_manifest = load_json(snapshot_root / "manifest.json")
            for name, digest in snapshot_manifest["outputs"].items():
                if hashlib.sha256((snapshot_root / name).read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Milestone 2 evidence mismatch: {name}")
            validation = load_json(ROOT / milestone["metrics"])
            test = load_json(ROOT / milestone["test_metrics"])
            labels = {"global_median": "Global median", "route_time_median": "Route/time median",
                      "hist_gradient_boosting_15": "Gradient boosting: 15 leaves", "hist_gradient_boosting_31": "Gradient boosting: 31 leaves"}
            story += [PageBreak(), p("MILESTONE 2  /  MEASURED RESULTS", "KickerCustom"),
                      p("From comparison to holdout", "SectionCustom"),
                      p("All candidates use the same 100,000 January training trips and 100,000 February validation trips. Lowest February MAE determines the winner."),
                      table([["Candidate", "February MAE", "P90 error"]] +
                            [[labels[name], f"{item['overall']['mae_minutes']:.3f}", f"{item['overall']['p90_absolute_error_minutes']:.3f}"]
                             for name, item in validation.items()], [286, 115, 115]),
                      p("Frozen March test", "SectionCustom"),
                      p("The 31-leaf model was frozen before March access and was not refitted on February. All error values below are in minutes."),
                      table([["Model", "MAE", "Median AE", "P90 AE"]] +
                            [[label, f"{test[key]['overall']['mae_minutes']:.3f}",
                              f"{test[key]['overall']['median_absolute_error_minutes']:.3f}",
                              f"{test[key]['overall']['p90_absolute_error_minutes']:.3f}"]
                             for label, key in (("Selected boosted model", "selected"), ("Global median", "global_median"))], [240, 92, 92, 92]),
                      p(f"{test['relative_mae_improvement']:.1%} reduction in March MAE against the global baseline.", "KickerCustom"),
                      p(f"March: {test['split']['raw_rows']:,} raw rows; {test['split']['quality_counts']['accepted']:,} accepted ({test['split']['accepted_fraction']:.2%}); {test['split']['sample_rows']:,} evaluated. The DST transition-date rule excluded 106,527 rows.", "SmallCustom"),
                      p("Remaining weakness: unfamiliar routes", "SectionCustom"),
                      table([["Training-route frequency", "March trips", "MAE"]] +
                            [[row["route_frequency"], f"{row['rows']:,}", f"{row['mae_minutes']:.3f}"]
                             for row in test["selected"]["by_training_route_frequency"]], [286, 115, 115]),
                      Spacer(1, 8), p("March is now observed. New tuning requires a new untouched final holdout. These filtered, offline measurements are not production accuracy or latency guarantees.", "SmallCustom"),
                      p("Evidence: reports/milestone-2/validation.json, test.json, selection.json, and manifest.json.", "SmallCustom")]

        if milestone["number"] == 3 and milestone.get("metrics"):
            evidence = ROOT / Path(milestone["metrics"]).parent
            manifest = load_json(evidence / "manifest.json")
            for name, digest in manifest["outputs"].items():
                if hashlib.sha256((evidence / name).read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Milestone 3 evidence mismatch: {name}")
            benchmark = load_json(ROOT / milestone["metrics"])
            rows = benchmark["results"]
            summary = [["Workload", "p95 latency (ms)", "Requests/s"]]
            for endpoint, concurrency, label in (("/predict", 1, "Single trip, 1 client"),
                                                 ("/predict", 4, "Single trip, 4 clients"),
                                                 ("/predict/batch", 1, "32-trip batch, 1 client")):
                group = [row for row in rows if row["endpoint"] == endpoint and row["concurrency"] == concurrency]
                p95s = [row["latency_ms"]["p95"] for row in group]
                rates = [row["successful_requests_per_second"] for row in group]
                summary.append([label, f"{min(p95s):.1f} - {max(p95s):.1f}", f"{min(rates):.1f} - {max(rates):.1f}"])
            story += [PageBreak(), p("MILESTONE 3  /  LOCAL HTTP BENCHMARK", "KickerCustom"),
                      p("Measured service behavior", "TitleCustom"),
                      p("The frozen model's single and batch HTTP predictions matched direct artifact inference within 1e-12. No retraining or March accuracy tuning occurred."),
                      p(f"All {sum(row['requests'] for row in rows):,} measured HTTP requests succeeded.", "KickerCustom"),
                      table(summary, [256, 140, 120]),
                      Spacer(1, 9), p("Ranges show three repetitions per workload, not confidence intervals. Each repetition excluded 10 warmup requests. Request latency was measured end-to-end by the client over loopback HTTP/1.1.", "SmallCustom"),
                      p("Benchmark setup", "SectionCustom"),
                      p("One Uvicorn worker, one inference worker, two native computation threads, and up to four outstanding requests. Repeated synthetic examples; 100 single-client requests, 200 four-client requests, and 50 batch requests per repetition."),
                      p(f"Machine: {benchmark['machine']['platform']}; {benchmark['machine']['processor']}; {benchmark['machine']['logical_cpus']} logical CPUs.", "SmallCustom"),
                      p("Runtime: " + ", ".join(f"{key} {value}" for key, value in benchmark["runtime"].items()), "SmallCustom"),
                      p(f"Observed startup-to-ready: {benchmark['startup_to_ready_seconds']:.2f} seconds, including imports, artifact verification, warmup, and readiness polling. This is one observation.", "SmallCustom"),
                      p("Failure handling", "SectionCustom"),
                      p("Invalid inputs receive 422; oversized bodies receive 413. A failed model load leaves liveness available but readiness unavailable. Excess inference requests receive 503 with Retry-After. Unexpected prediction errors mark the model unavailable."),
                      p("Interpretation", "SectionCustom"),
                      p("Concurrent single requests queue behind the inference worker. Batching improves trips processed per request, but may delay individual requests. These workstation measurements are not production capacity or latency guarantees."),
                      p("The temporary benchmark server was stopped. No authentication, TLS, public deployment, sustained-load study, or live traffic integration is claimed. See docs/api.md to start the local service.", "SmallCustom"),
                      p("Evidence: reports/milestone-3/benchmark.json, tests.xml, openapi.json, and manifest.json.", "SmallCustom")]

        if milestone["number"] == 4 and milestone.get("manifest"):
            evidence = ROOT / Path(milestone["manifest"]).parent
            manifest = load_json(evidence / "manifest.json")
            for name, digest in manifest["outputs"].items():
                if hashlib.sha256((evidence / name).read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Milestone 4 evidence mismatch: {name}")
            real = load_json(evidence / "real-model-container.json")
            ci = load_json(evidence / "ci-run.json")
            story += [PageBreak(), p("MILESTONE 4  /  DELIVERY CHECKS", "KickerCustom"),
                      p("Verified beyond the workstation", "TitleCustom"),
                      table([["Check", "Observed result"],
                             ["Windows and Linux test suites", "52 passed on each platform"],
                             ["Intentional failing test", "Shared CI gate returned exit code 1"],
                             ["Frozen model in Linux container", "Predictions match saved Windows examples"],
                             ["Runtime identity and filesystem", "UID 10001; read-only root and model"],
                             ["Missing or corrupt model", "Health 200; readiness and prediction 503"],
                             ["GitHub Actions fresh checkout", ci["conclusion"]]], [256, 260]),
                      p("Model parity", "SectionCustom"),
                      p("The two saved example predictions were " + ", ".join(f"{value:.6f}" for value in real["valid_artifact"]["batch_predictions"]) + " minutes. The container smoke check compares them within 1e-10 minutes; the model was not retrained."),
                      p("Hosted verification", "SectionCustom"),
                      p("GitHub Actions builds both images, checks lint and tests, proves failure detection in an isolated copy, and exercises synthetic inference. It needs no taxi downloads, model binary, credentials, or cloud account."),
                      p("Run: " + ci["html_url"], "SmallCustom"),
                      p("Verified source commit: " + ci["head_sha"], "SmallCustom"),
                      p("Reproduction and boundaries", "SectionCustom"),
                      p("See docs/container-ci.md for Compose startup and clean-checkout checks. The real trained artifact stays outside Git and the image. Synthetic CI checks demonstrate packaging, not model accuracy. Local monitoring and rollback now belong to milestone 10; cloud hosting remains milestone 5."),
                      p("Evidence: reports/milestone-4/manifest.json, ci-run.json, test XML, rejection proofs, and container JSON reports.", "SmallCustom")]

        if milestone["number"] == 7 and milestone.get("manifest"):
            evidence = ROOT / Path(milestone["manifest"]).parent
            manifest = load_json(evidence / "manifest.json")
            for name, digest in manifest["outputs"].items():
                if hashlib.sha256((evidence / name).read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Milestone 7 evidence mismatch: {name}")
            test = load_json(evidence / "test.json")
            selection = load_json(evidence / "train.json")
            benchmark = load_json(evidence / "benchmark.json")
            labels = {"global_median": "Global median", "hist_gradient_boosting_31": "Refitted boosting", "neural": "Selected PyTorch MLP"}
            story += [PageBreak(), p("MILESTONE 7  /  FROZEN JUNE TEST", "KickerCustom"),
                      p("An evidence-based model decision", "TitleCustom"),
                      p("April training, May selection, June final test: 100,000 accepted trips per month. Identical rows and semantic inputs for both model families. June was accessed only after selection was sealed; no May refit."),
                      p("Selected neural configuration: " + selection["selected_config"] + "; fixed seed 42.", "SmallCustom"),
                      table([["Model", "MAE", "Median AE", "P90 AE"]] +
                            [[labels[name], f"{item['overall']['mae_minutes']:.3f}",
                              f"{item['overall']['median_absolute_error_minutes']:.3f}",
                              f"{item['overall']['p90_absolute_error_minutes']:.3f}"]
                             for name, item in test["results"].items()], [240, 92, 92, 92]),
                      p("All error values are minutes. These June results are a separate experiment from the original March benchmark.", "SmallCustom"),
                      p("Predefined proposal gates", "SectionCustom"),
                      table([["Gate", "Result"]] + [[name.replace("_", " "), "PASS" if passed else "FAIL"]
                            for name, passed in benchmark["gates"].items()], [390, 126]),
                      p("The original serving artifact remains unchanged. Passing numerical gates would only support a later release proposal; it would not automatically replace the API model."),
                      p("Latency: preprocessing plus direct CPU inference, with two threads; 10 warmups and 100 measurements for each of three repetitions at batch sizes 1 and 32. This is not an HTTP or production benchmark.", "SmallCustom"),
                      p("June is now observed. Further model tuning needs a new untouched test window. Evidence: reports/milestone-7/report.md and manifest.json.", "SmallCustom"),
                      PageBreak(), p("MILESTONE 7  /  LEARNING CURVES", "KickerCustom"),
                      p("Eight bounded neural runs", "TitleCustom"),
                      Image(str(evidence / "learning-curves.png"), width=516, height=344),
                      p("Solid lines: May validation MAE. Dashed lines: training MAE measured during updates. Each panel shows one configuration and both fixed seeds. Early stopping restores the best validation checkpoint; final-test results never select an epoch.", "SmallCustom"),
                      p("Learning checkpoint", "SectionCustom"),
                      p("Trace a batch through embeddings, forward prediction, MAE loss, backward gradients and Adam. Explain dropout, unknown-zone behavior, early stopping and why the measured gates lead to the documented decision. See docs/pytorch-workflow.md. Owner review remains a learning task; completed engineering evidence does not establish mastery.")]

        if milestone["number"] == 8 and milestone.get("manifest"):
            evidence = ROOT / Path(milestone["manifest"]).parent
            manifest = load_json(evidence / "manifest.json")
            for name, expected in manifest["outputs"].items():
                if hashlib.sha256((evidence / name).read_bytes()).hexdigest() != expected:
                    raise ValueError(f"Milestone 8 evidence mismatch: {name}")
            result = load_json(evidence / "results.json")
            review = load_json(evidence / "answer-review.json")
            latency = [r["elapsed_seconds"] for r in result["generated_examples"]]
            story += [PageBreak(), p("MILESTONE 8  /  LOCAL TRANSFORMER DIAGNOSTICS", "KickerCustom"),
                      p("Repeatable does not mean correct", "TitleCustom"),
                      table([["Measurement", "Observed result"],
                             ["Generated examples", "Six fixed documentation questions; greedy decoding"],
                             ["Generation latency", f"{min(latency):.2f}-{max(latency):.2f} seconds per example"],
                             ["Embedding output", str(result["embedding_tensor_shape"]) + "; normalized vectors"],
                             ["Offline replay", "Exact generated token IDs; embeddings within 1e-6"],
                             ["Answer review", review["summary"]]], [190, 326]),
                      p("Causal attention: one layer, one head", "SectionCustom"),
                      Image(str(evidence / "attention.png"), width=360, height=270),
                      p("Rows attend only to current and preceding tokens; future-token weights are zero. This diagnostic verifies masking, not factual support. Full generated answers, source excerpts, similarity scores and limitations are in reports/milestone-8/report.md.", "SmallCustom"),
                      p("Milestone 8 is complete by user agreement. Detailed understanding of masks, embeddings and generation will be covered in the planned whole-project study guide; no demonstrated mastery is claimed.", "SmallCustom")]

        if milestone["number"] == 9 and milestone.get("manifest"):
            evidence = ROOT / Path(milestone["manifest"]).parent
            manifest = load_json(evidence / "manifest.json")
            for name, expected in manifest["outputs"].items():
                if hashlib.sha256((evidence / name).read_bytes()).hexdigest() != expected:
                    raise ValueError(f"Milestone 9 evidence mismatch: {name}")
            result = load_json(evidence / "holdout-results.json")
            predictions = [r for r in result["observations"] if r["category"] == "prediction"]
            story += [PageBreak(), p("MILESTONE 9  /  SEALED FINAL EVALUATION", "KickerCustom"),
                      p("Cited excerpts and validated tools", "TitleCustom"),
                      p("Revision 1: twelve development cases preceded one fresh thirty-case final evaluation. Documentation answers are verbatim cited excerpts; numeric estimates come directly from the existing API. No language model generates an answer or chooses a tool."),
                      table([["Category", "Passed", "Total"]] + [[name.title(), str(v["passed"]), str(v["total"])]
                            for name, v in result["counts"].items()], [300, 108, 108]),
                      p("Predefined gates", "SectionCustom"),
                      table([["Gate", "Result"]] + [[name.replace("_", " "), "PASS" if value else "FAIL"]
                            for name, value in result["gates"].items()], [390, 126]),
                      p("Exact API comparison", "SectionCustom"),
                      p(f"{sum(r['check']['passed'] for r in predictions)} of {len(predictions)} prediction cases matched the direct API numeric result and model identity. Each assistant request makes at most one prediction call. Separate evaluator oracle calls do not expand that budget."),
                      p("The cases are assistant-authored project regressions, not independent real-user testing. Citation checks verify source/excerpt identity and required facts, not general semantic correctness. Conservative filters can over-reject; no general prompt-injection defense is claimed.", "SmallCustom"),
                      p("Original candidate: 28/30 with documentation 4/6, below the 5/6 gate; preserved unchanged. Revision development: 11/12 then 12/12. Revision final: 30/30, including documentation 6/6. Final cases are now observed; future tuning needs new cases. Owned temporary servers stopped. Evidence: reports/milestone-9/revision-1/report.md and manifest.json.", "SmallCustom")]

    story += [PageBreak(), p("NEXT STEPS AND REPRODUCIBILITY", "KickerCustom"), p("Continue the learning sequence", "TitleCustom")]
    if progress.get("demo"):
        demo = progress["demo"]
        story += [p(demo["title"] + " / " + demo["status"], "SectionCustom"), p(demo["summary"])]
    if progress.get("chat"):
        story += [p(progress["chat"]["title"], "SectionCustom"), p(progress["chat"]["summary"])]
    for follow_up in progress.get("follow_up_work", []):
        story += [p(follow_up["title"], "SectionCustom"), p(follow_up["scope"])]
    milestones_by_number = {m["number"]: m for m in progress["milestones"]}
    for number in progress.get("execution_order", milestones_by_number):
        milestone = milestones_by_number[number]
        if milestone["status"] != "Complete":
            if number == 5:
                story += [PageBreak(), p("INFRASTRUCTURE AND DELIVERY", "KickerCustom"), p("Deployment and portfolio", "TitleCustom")]
            story += [p(f"{milestone['number']}. {milestone['title']}", "SectionCustom"), p(milestone.get("next", "See the milestone plan."))]
    story += [p("Reproduce the current baseline", "SectionCustom"),
              p("From the project directory, using the installed virtual environment:", "SmallCustom"),
              p(r".\.venv\Scripts\python.exe -m triptime baseline", "SmallCustom"),
              p(r".\.venv\Scripts\python.exe -m pytest -q", "SmallCustom"),
              p("For model training, frozen-test evaluation, CLI prediction, and the local MLflow UI, see docs/model-workflow.md. The selected model's limitations are in docs/model-card.md.", "SmallCustom"),
              p("For local API startup, endpoint examples, failure behavior, and HTTP benchmarking, see docs/api.md. The server is started explicitly and is not left running by the benchmark.", "SmallCustom"),
              p("For Docker Compose, clean-checkout CI checks, and frozen-model container verification, see docs/container-ci.md.", "SmallCustom"),
              p("For the separate CPU PyTorch environment, staged experiment and learning exercises, see docs/pytorch-workflow.md. Completed stages verify and reuse their evidence.", "SmallCustom"),
              p("Source and reporting notes", "SectionCustom"),
              Paragraph('Data: <link href="https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page" color="#007F82">NYC TLC trip records</link>, accessed December 17 and 22, 2026. Vendor-supplied data has accuracy limitations. TripTime is independent of NYC/TLC. Trip-level data is kept local; this report contains aggregate results.', styles["SmallCustom"]),
              p("This living report is regenerated from docs/progress.json and milestone evidence when each milestone is completed. Earlier results remain preserved. See docs/data-decisions.md and docs/milestones.md for the detailed policies and acceptance criteria.", "SmallCustom")]
    output = ROOT / "output/pdf/triptime-progress.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    document = SimpleDocTemplate(str(output), pagesize=(612, 792), leftMargin=48, rightMargin=48,
                                 topMargin=58, bottomMargin=52, title="TripTime - Project Progress",
                                 author="TripTime Project", subject="ML engineering capstone milestone progress")
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    print(output)


if __name__ == "__main__":
    build()
