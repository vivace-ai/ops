"""20장: 헬피-옵스 웹 서버. Alertmanager가 알람을 POST /alert로 보내면 조사를 시작하고, 보고서를 남긴다.
보고서는 로그(report 줄)와 GET /reports/latest에서 본다. 이 서버는 아무것도 고치지 않는다.
21장(2.0.0): 조사 중에 런북의 승인을 요청할 수 있다(tools.py의 run_runbook). 실행은 사람이 승인한 뒤 실행기가 한다."""
import asyncio
from urllib.parse import parse_qs, urlparse

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

from log import log
from ops import investigate

VERSION = "2.0.0"
app = FastAPI(title="헬피-옵스", version=VERSION)
reports, seen, tasks = [], set(), set()   # 보고서(최근 20개), 이미 조사한 알람(지문 + 시작 시각), 도는 조사
log("startup", version=VERSION)


@app.get("/health")
async def health():
    return {"status": "ok", "version": VERSION}


@app.post("/alert")
async def alert(request: Request):
    """Alertmanager의 웹훅. 한 번에 알람 여러 개가 올 수 있다."""
    payload = await request.json()
    for a in payload.get("alerts", []):
        name = a["labels"].get("alertname")
        if a["status"] == "resolved":
            log("resolved", alert=name, ends=a.get("endsAt"))
            continue
        key = (a["fingerprint"], a["startsAt"])
        if key in seen:                                  # 같은 알람을 다시 보내 와도 조사는 한 번
            continue
        seen.add(key)
        url = urlparse(a.get("generatorURL", ""))         # Prometheus가 적어 준 주소에 알람의 식이 들어 있다
        a["expr"] = parse_qs(url.query).get("g0.expr", [""])[0]
        log("alert", alert=name, starts=a["startsAt"])
        task = asyncio.create_task(work(a))               # 조사는 뒤에서. Alertmanager에는 바로 답한다
        tasks.add(task)                                   # 끝나기 전에 사라지지 않게 붙잡아 둔다
        task.add_done_callback(tasks.discard)
    return {"받음": len(payload.get("alerts", []))}


async def work(a):
    report, stats = await investigate(a)
    reports.append({"alert": a["labels"].get("alertname"), "report": report, "stats": stats})
    del reports[:-20]
    log("report", alert=a["labels"].get("alertname"), calls=stats["calls"], tools=stats["tools"],
        seconds=stats["seconds"], dollars=stats["dollars"], outcome=stats["outcome"])


@app.get("/reports/latest", response_class=PlainTextResponse)
async def latest():
    if not reports:
        return "아직 보고서가 없습니다."
    r, s = reports[-1], reports[-1]["stats"]
    return (f"{r['report']}\n\n---\nClaude {s['calls']}번 · 도구 {len(s['tools'])}번 · {s['seconds']}초 · "
            f"약 {s['dollars']}달러\n도구: " + " → ".join(s["tools"]))
