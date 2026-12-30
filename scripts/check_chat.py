"""Offline, visible regression prompts. No serving process required."""
import json
import time
from triptime.assistant import ROOT, Assistant, prediction_tool
from triptime.assistant_revision import LocalRetriever
from triptime.chat import Chat, generate, REVISION

folder = ROOT / "reports/milestone-10.6"


def main():
    drafts = []

    def capture(q, p):
        draft = generate(q, p)
        drafts.append(draft)
        return draft

    chat = Chat(Assistant(LocalRetriever.load(), prediction_tool("http://127.0.0.1:8010")), capture)
    cases = json.loads((folder / "cases.json").read_text())
    results = []
    for question, *required in cases:
        drafts.clear()
        start = time.monotonic()
        r = chat.reply(dict(mode="docs", question=question))
        record = dict(question=question, draft=drafts, answer=r["answer"], method=r.get("method",r["status"]),
                      citations=r["citations"], seconds=round(time.monotonic()-start,2),
                      facts=all(s in r["answer"] for s in required))
        print(question, record["method"], record["facts"], str(drafts)[:180],flush=True)
        results.append({**record, "draft":list(drafts)})
    (folder / "checks.json").write_text(json.dumps(dict(revision=REVISION, results=results),indent=2),encoding="utf8")


if __name__ == "__main__":
    main()
