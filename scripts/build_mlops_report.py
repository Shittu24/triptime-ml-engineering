"""Verify the recorded local release demonstration without restarting services."""
import json
from xml.etree import ElementTree
from triptime.release_ops import ROOT, read, sha, verify_outputs, digest

folder = ROOT / "reports/milestone-10"


def check(condition):
    if not condition:
        raise ValueError("Release evidence inconsistent")


def build():
    manifest = folder / "manifest.json"
    if manifest.exists():
        verify_outputs(folder, read(manifest)["outputs"])
    start = read(folder / "demo-start.json")
    check(start["plan_sha256"] == sha(folder / "plan.json"))
    verify_outputs(ROOT, start["code"])
    verify_outputs(ROOT, start["previous_manifests"])
    result = read(folder / "results.json")
    rollback = read(folder / "rollback.json")
    rejection = read(folder / "rejection.json")
    events = [json.loads(line)["event"] for line in (folder / "events.jsonl").read_text().splitlines()]
    for name in ("candidate_rejected", "fault_injected", "alert", "rollback_verified"):
        check(events.count(name) == 1)
    check(result["passed"] and result["all_owned_servers_stopped"] and read(folder / "compatibility.json")["passed"])
    check(not rejection["eligible"] and rejection["active_unchanged"] and not rejection["candidate_served"])
    check(rejection["gates"] == read(ROOT / "reports/milestone-7/benchmark.json")["gates"])
    check(read(folder / "alert.json")["consecutive_failures"] == 2)
    check(result["phases"]["fault_B"]["prediction_statuses"] == [503, 503])
    for phase in ("healthy_B", "restored_A"):
        data = result["phases"][phase]
        check(data["successful"] == 10 and data["exact_prediction_parity"])
    for name, key in (("A", "to_release"), ("B", "from_release")):
        release = read(folder / f"release-{name}.json")
        check(release.pop("release_id") == digest(release) == rollback[key])
    check(rollback["passed"] and rollback["verification"] == result["service_checks"]["A"])
    check(rollback["to_release"] == rollback["active_state"]["active"] != rollback["from_release"])
    counts = []
    for name in ("core-tests", "assistant-environment-tests", "release-tests"):
        attrs = ElementTree.parse(folder / (name + ".xml")).find("testsuite").attrib
        check(attrs["failures"] == attrs["errors"] == "0")
        counts.append(int(attrs["tests"]) - int(attrs["skipped"]))
    seconds = rollback["recovery_seconds"]
    report = f"""# Milestone 10 | Local release and recovery

On December 24, the local workflow rejected one model, raised one alert during a simulated February replay and restored release A. The restart and verification took {seconds:.2f} seconds on this workstation.

## Release decision

The workflow reapplied the original Milestone 7 rules to recorded June results. The neural model lost to the April-fitted boosting comparator on MAE (4.467 vs 4.395 minutes) and P90 error (9.560 vs 9.491). It met the latency limit. The active release stayed unchanged and the neural model was never served.

## Recovery evidence

| Stage | Observed outcome |
| --- | --- |
| Verified B | 10/10 predictions matched the frozen model |
| Corrupted disposable copy | Liveness stayed available. Two consecutive prediction and readiness checks returned HTTP 503 and triggered one alert. |
| Restored A | Readiness returned HTTP 200. Both saved examples and all ten historical predictions matched exactly. |

Both releases used the same January-trained pipeline. Rollback restored the intact artifact and the outstanding request limit from two to four. All four temporary processes stopped. This simulation covers local restart recovery only. Historical rows remain local.

The core suite passed {counts[0]} tests and the assistant environment passed {counts[1]}. These suites overlap and include the {counts[2]} release tests. See the [workflow](../../docs/mlops-workflow.md) and [frozen plan](../../docs/mlops-plan.md).
"""
    (folder / "report.md").write_text(report, encoding="utf-8", newline="\n")
    outputs = {p.name: sha(p) for p in sorted(folder.iterdir()) if p.is_file() and p != manifest}
    manifest.write_text(json.dumps({"milestone": 10, "outputs": outputs}, indent=2) + "\n", encoding="utf-8")
    print(counts, seconds)


if __name__ == "__main__":
    build()
