"""TripTime local browser demo. Run with the assistant environment."""
import csv
import json
from threading import Lock

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

from triptime.api import create_app
from triptime.chat import Chat
from triptime.assistant import Assistant, ROOT, prediction_tool
from triptime.assistant_revision import LocalRetriever

PORT = 8010
app = create_app(ROOT / 'artifacts/experiments/213cefaae46efd68')
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost', '127.0.0.1'])
web = ROOT / 'web'
app.mount('/assets', StaticFiles(directory=web), name='assets')
lock = Lock()
assistant = None
chat = None


@app.get('/')
def home():
    return FileResponse(web / 'index.html')


@app.get('/progress.pdf')
def progress():
    return FileResponse(ROOT / 'output/pdf/triptime-progress.pdf', media_type='application/pdf')


@app.get('/dashboard')
def dashboard():
    def report(name):
        return json.loads((ROOT / 'reports' / name).read_text(encoding='utf8'))

    march = report('milestone-2/test.json')
    june = report('milestone-7/test.json')['results']
    ops = report('milestone-10/results.json')
    with (web / 'zones.csv').open(encoding='utf8') as data:
        zones = sorted([[row['Zone'], row['Borough'], int(row['LocationID'])]
                        for row in csv.DictReader(data) if 1 <= int(row['LocationID']) <= 263])
    return dict(zones=zones, march={k: march[k] for k in ('selected', 'global_median')},
                june={k: v['overall'] for k, v in june.items()},
                phases=ops['phases'], alerts=ops['alerts'], rejection=report('milestone-10/rejection.json')['measurements'],
                recovery=report('milestone-10/rollback.json')['recovery_seconds'],
                assistant=report('milestone-9/revision-1/holdout-results.json')['counts'])


@app.get('/curves.png')
def curves():
    return FileResponse(ROOT / 'reports/milestone-7/learning-curves.png')


@app.post('/assistant')
def ask(payload: dict, request: Request):
    global assistant, chat
    if request.headers.get('origin') not in (None, f'http://127.0.0.1:{PORT}', f'http://localhost:{PORT}'):
        raise HTTPException(403, 'Local requests only')
    with lock:
        try:
            if assistant is None:
                assistant = Assistant(LocalRetriever.load(), prediction_tool(f'http://127.0.0.1:{PORT}'))
            if payload.get("mode") == "docs":
                if chat is None:
                    chat = Chat(assistant)
                return chat.reply(payload)
            return assistant.invoke(payload)
        except (OSError, ValueError, RuntimeError) as exc:
            raise HTTPException(503, 'Check the local assistant index and embedding assets.') from exc


if __name__ == '__main__':
    uvicorn.run(app, host='127.0.0.1', port=PORT, access_log=False)
