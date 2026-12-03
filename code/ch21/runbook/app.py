"""21장: 런북 실행기와 승인 창구. 헬피-옵스가 런북을 '요청'하면, 사람이 이 웹 페이지에서 승인해야만 실행한다.
승인에는 승인 암호가 필요하다. 암호는 사람만 꺼낼 수 있는 금고(runbook-approver)에 있고, 헬피-옵스에게는 없다.
모든 요청·승인·거절·단계 결과를 감사 기록(audit 줄)으로 남긴다."""
import asyncio
import hmac
import html
import os
import subprocess
import time
from datetime import datetime, timezone
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from log import log
from runbooks import RUNBOOKS

VERSION = "1.0.0"
TOKEN = os.environ["APPROVER_TOKEN"]                      # 승인 암호(금고에서 환경 변수로)
app = FastAPI(title="헬피 런북 실행기", version=VERSION)
requests, tasks = {}, set()                               # 요청 번호 → 요청, 도는 실행
log("startup", version=VERSION, runbooks=sorted(RUNBOOKS))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@app.get("/health")
async def health():
    return {"status": "ok", "version": VERSION}


@app.post("/proposals")
async def propose(request: Request):
    """헬피-옵스가 부른다. 런북을 실행하지 않고, 승인을 기다리는 요청만 만든다."""
    body = await request.json()
    name = body.get("runbook")
    if name not in RUNBOOKS:                              # 목록에 없는 조치는 요청조차 받지 않는다
        log("audit", action="proposal_refused", runbook=name, by=body.get("by"))
        return JSONResponse(status_code=400, content={"오류": f"없는 런북: {name}", "런북": sorted(RUNBOOKS)})
    for r in requests.values():                           # 같은 런북이 승인을 기다리거나 실행 중이면 그 번호를 돌려준다
        if r["runbook"] == name and r["status"] in ("승인 대기", "실행 중"):
            return {"요청": r["id"], "상태": r["status"], "이미 있던 요청": True}
    rid = f"R-{len(requests) + 1:04d}"
    requests[rid] = {"id": rid, "runbook": name, "reason": body.get("reason", ""), "by": body.get("by", "?"),
                     "status": "승인 대기", "proposed": now(), "decided_by": None, "results": []}
    log("audit", action="proposed", request=rid, runbook=name, by=requests[rid]["by"])
    return {"요청": rid, "상태": "승인 대기", "승인 창구": "/approvals"}


@app.get("/approvals", response_class=HTMLResponse)
async def page():
    """사람이 보는 승인 창구. 요청마다 런북의 단계와 위험을 보여 주고, 승인·거절 단추를 단다."""
    cards = "".join(card(r) for r in reversed(list(requests.values()))) or "<p>요청이 없습니다.</p>"
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>헬피 승인 창구</title>
<style>body{{font-family:sans-serif;max-width:760px;margin:24px auto;color:#1E2430}}
.card{{border:1px solid #C9CED8;border-radius:10px;padding:14px 18px;margin:14px 0}}
.st{{font-weight:bold}} code{{background:#F1F3F6;padding:1px 4px}} li{{margin:3px 0}}</style></head>
<body><h1>헬피 승인 창구</h1>{cards}</body></html>"""


def card(r):
    rb = RUNBOOKS[r["runbook"]]
    steps = "".join(f"<li>{html.escape(s[0])}</li>" for s in rb["steps"])
    done = "".join(f"<li>{'통과' if x['ok'] else '멈춤'} · {html.escape(x['step'])}</li>" for x in r["results"])
    form = ""
    if r["status"] == "승인 대기":
        form = f"""<form method="post" action="/approvals/{r['id']}">
승인자 <input name="who" required> 승인 암호 <input name="token" type="password" required>
<button name="decision" value="approve">승인하고 실행</button> <button name="decision" value="reject">거절</button></form>"""
    return f"""<div class="card"><h2>{r['id']} · {html.escape(rb['title'])}</h2>
<p class="st">상태: {html.escape(r['status'])}{' (' + html.escape(r['decided_by']) + ')' if r['decided_by'] else ''}</p>
<p>요청한 이: {html.escape(r['by'])} · {r['proposed']}<br>까닭: {html.escape(r['reason'])}</p>
<p>언제 쓰나: {html.escape(rb['when'])}<br>위험: {html.escape(rb['risk'])}</p>
<p>단계</p><ol>{steps}</ol>{'<p>결과</p><ol>' + done + '</ol>' if done else ''}{form}</div>"""


@app.post("/approvals/{rid}")
async def decide(rid: str, request: Request):
    form = {k: v[0] for k, v in parse_qs((await request.body()).decode()).items()}
    r = requests.get(rid)
    if r is None:
        return JSONResponse(status_code=404, content={"오류": "없는 요청"})
    if not hmac.compare_digest(form.get("token", "").encode(), TOKEN.encode()):   # 비교 시간으로 암호를 짐작하지 못하게
        log("audit", action="bad_token", request=rid, who=form.get("who"))
        return JSONResponse(status_code=403, content={"오류": "승인 암호가 맞지 않습니다"})
    if r["status"] != "승인 대기":
        return JSONResponse(status_code=409, content={"오류": f"이미 {r['status']}"})
    r["decided_by"] = form.get("who", "?")
    if form.get("decision") != "approve":
        r["status"] = "거절"
        log("audit", action="rejected", request=rid, who=r["decided_by"])
        return HTMLResponse(f"<p>{rid} 거절했습니다. <a href='/approvals'>돌아가기</a></p>")
    r["status"] = "실행 중"
    log("audit", action="approved", request=rid, runbook=r["runbook"], who=r["decided_by"])
    task = asyncio.create_task(asyncio.to_thread(run, r))  # 실행은 뒤에서. 페이지에는 바로 답한다
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    return HTMLResponse(f"<p>{rid} 승인했습니다. 실행을 시작합니다. <a href='/approvals'>돌아가기</a></p>")


def run(r):
    """런북의 단계를 차례로 실행한다. 확인을 통과하지 못하면 그 자리에서 멈춘다."""
    for name, cmd, check in RUNBOOKS[r["runbook"]]["steps"]:
        t = time.perf_counter()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            out, rc = (p.stdout + p.stderr).strip(), p.returncode
            ok = rc == 0 and (check is None or check(p.stdout))
        except Exception as e:                            # 시간 초과·kubectl 없음 등도 '멈춤'으로 남긴다
            out, rc, ok = f"{type(e).__name__}: {e}", None, False
        r["results"].append({"step": name, "ok": ok, "seconds": round(time.perf_counter() - t, 2), "out": out[-600:]})
        log("audit", action="step", request=r["id"], step=name, ok=ok, rc=rc)
        if not ok:
            r["status"] = f"멈춤: {name}"
            break
    else:
        r["status"] = "완료"
    log("audit", action="finished", request=r["id"], status=r["status"])


@app.get("/requests/{rid}")
async def detail(rid: str):
    return requests.get(rid) or JSONResponse(status_code=404, content={"오류": "없는 요청"})
