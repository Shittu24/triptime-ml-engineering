"""Publish recorded revision evidence without rerunning final evaluation."""

import hashlib
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from build_assistant_report import table

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports/milestone-9/revision-1"


def read(name):
    return json.loads((REPORTS / name).read_text(encoding="utf-8"))


def build():
    result, candidate, development = (read(n) for n in ("holdout-results.json", "candidate.json", "development-results.json"))
    assert result["provenance"] == candidate["provenance"] == development["provenance"]
    for name, expected in candidate["provenance"]["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
    assert read("compatibility.json")["passed"]
    for source, target in (("manifest.json", "source-index.json"), ("chunks.json", "source-chunks.json")):
        shutil.copy2(ROOT / "artifacts/assistant/milestone9-revision-1" / source, REPORTS / target)
    tests = []
    for name in ("core-tests.xml", "tests.xml"):
        suite = ET.parse(REPORTS / name).getroot().find("testsuite")
        assert int(suite.get("failures")) == int(suite.get("errors")) == 0
        tests.append([name, int(suite.get("tests")) - int(suite.get("skipped")), int(suite.get("skipped"))])
    predictions = [o for o in result["observations"] if o["category"] == "prediction"]
    review = read("documentation-review.json")
    parts = ["# Milestone 9: bounded retrieval revision",
             "**" + ("Complete: all predefined local evaluation gates passed." if result["passed"] else "Needs revision: predefined evaluation gates failed.") + "**",
             "## Capability and roadmap alignment",
             "Source-cited extractive documentation lookup and one validated prediction API call. Reuses the pinned MiniLM model, NumPy, LangChain Core, LangGraph and existing FastAPI service. These implement the roadmap's embedding/retrieval/tool/workflow topics. No new dependency, model, hosted service or deployment was introduced. No language model generates answers or selects tools.",
             "## Preserved history and revision",
             "The original candidate scored 28/30, including 4/6 documentation against a required 5/6. Its code, index, seal, outputs and report remain unchanged in the parent directory. The two known failures became explicit development regressions; the non-root question now requires non-root evidence rather than an unasked UID. The old score is not changed.",
             "The new index has 74 section-aware windows. Adjacent paragraphs and labels/examples remain together where they fit, bounded by 250 embedding tokens and 1,200 characters. Excerpts are exact contiguous source spans. At most three non-overlapping passages are selected, using the original 0.50 cosine / 0.25 lexical / 0.25 first-sentence score and 0.18 minimum. Source text and model are unchanged.",
             "Development attempt 1 passed 11/12: the input fields were retrieved, but a supplementary passage saying 'no secrets' caused the unchanged graph filter to abstain. Attempt 2 excludes passages matching that same filter before selection; the graph still checks returned passages. It passed 12/12. Both attempts and the failed attempt's changed source text are preserved. No changes followed final access.",
             "## Evaluation protocol",
             "Twelve development and thirty fresh final cases were recorded before revision implementation. Final documentation cases cover timezone handling, model restart, logging, source lineage, baseline fallback and container resource limits. Requirements were verified against source text before execution; they do not include unasked details. The same 5/6 documentation gate and perfect prediction/negative-case gates apply. The cases are assistant-authored and visible: this is a bounded project regression suite, not independent blind or real-user validation.",
             f"Candidate sealed at `{candidate['sealed_at_utc']}`. Final access began at `{read('holdout-access.json')['started_at_utc']}`. One final run was executed. Source, index, driver, dependency/runtime and case identities match the seal.",
             "## Final evaluation",
             table(["Category", "Passed", "Total"], [[n, v["passed"], v["total"]] for n, v in result["counts"].items()]),
             table(["Gate", "Result"], [[n, "PASS" if v else "FAIL"] for n, v in result["gates"].items()]),
             "## Documentation review",
             "Assistant review of exact retrieved excerpts, in addition to source-identity and required-fact checks. This is not independent human review.",
             table(["Case", "Supporting excerpt", "Finding"], [[r["id"], r["supporting_chunk"], r["finding"]] for r in review["cases"]]),
             "All six top-ranked excerpts support the requested facts. Supplementary excerpts can still be irrelevant. Long paragraphs can end mid-sentence or bullet at the token bound; r06 contains the full requested CPU/memory limits but ends during a later unrelated bullet. These limitations remain visible rather than edited after evaluation.",
             "## Exact API parity",
             table(["Case", "Assistant minutes", "Direct API minutes", "Match"],
                   [[o["id"], o["result"]["prediction"]["duration_minutes"], o["direct_api_oracle"]["duration_minutes"], o["check"]["passed"]] for o in predictions]),
             "All six model names and version hashes also match the original verified serving release. Assistant requests make at most one prediction call. Separate direct-API oracle calls belong to the evaluator, not the assistant. All eighteen negative cases clarified or abstained without prediction calls. Temporary owned servers stopped after evaluation; unrelated user processes were not stopped.",
             "## Tests and compatibility",
             table(["JUnit evidence", "Passed", "Skipped"], tests),
             "The current assistant suite has 77 passing tests, including five new source-window, context, overlap, weak-match and content-filter checks. The core environment has 52 passes and four optional modules skipped, with one existing upstream test-client deprecation warning. Earlier milestone 7/8 evidence and the original milestone 9 candidate are unchanged. Original saved example predictions remain exactly 13.079699433885159 and 47.75518994054594 minutes. No hosted CI or cloud deployment of this revision is claimed.",
             "## Boundaries and next milestone",
             "This completes the bounded local engineering milestone, not owner mastery or broad reliability certification. Extractive answers may contain distracting material; lexical filters can over-reject and do not establish general injection resistance. There is no generative answer synthesis, conversational memory, geocoding, live data or unrestricted agent. Final cases are now observed; future revisions need new final cases. Detailed understanding belongs in the planned whole-project study guide.",
             "Next is milestone 10: one release workflow, one historical replay, one detected fault, one rejected candidate and one demonstrated rollback. Deployment and portfolio delivery remain deferred. See docs/assistant-workflow.md for the current local CLI and docs/assistant-revision-plan.md for this revision's bounded protocol."]
    (REPORTS / "report.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    outputs = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(REPORTS.iterdir()) if p.is_file() and p.name != "manifest.json"}
    (REPORTS / "manifest.json").write_text(json.dumps({"milestone": 9, "revision": 1, "outputs": outputs}, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(REPORTS / "report.md")


if __name__ == "__main__":
    build()
