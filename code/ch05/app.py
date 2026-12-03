"""헬피 웹 서버. 실행: uvicorn app:app --port 8000 --no-access-log"""
import json
import time
import uuid

import anthropic
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

import config
import helpy
from log import log

app = FastAPI(title="헬피", version=config.VERSION)
SESSIONS = {}  # 대화 기록 보관함. 서버를 끄면 사라진다(6장에서 Redis로 옮긴다)
log("startup", version=config.VERSION, model=config.MODEL, practice=config.PRACTICE)


@app.middleware("http")
async def access_log(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)          # 실제 처리는 아래 함수들이 한다
    log("request", method=request.method, path=request.url.path,
        status=response.status_code, ms=round((time.perf_counter() - start) * 1000))
    return response


class Question(BaseModel):
    question: str
    session_id: str | None = None      # 없으면 새 대화를 시작한다


@app.get("/health")
async def health():
    return {"status": "ok", "version": config.VERSION}


@app.post("/chat")
async def chat(q: Question):
    sid = q.session_id or uuid.uuid4().hex[:8]
    answer, SESSIONS[sid], stats = await helpy.ask(q.question, SESSIONS.get(sid, []))
    log("chat", session=sid, chars=len(q.question), **stats)
    return {"session_id": sid, "answer": answer, "stats": stats}


@app.post("/chat/stream")
async def chat_stream(q: Question):
    sid = q.session_id or uuid.uuid4().hex[:8]

    async def events():
        yield sse("session", sid)
        try:
            async for kind, value in helpy.run(q.question, SESSIONS.get(sid, [])):
                if kind == "done":
                    SESSIONS[sid], value = value["messages"], value["stats"]
                    log("chat", session=sid, chars=len(q.question), stream=True, **value)
                yield sse(kind, value)
        except anthropic.APIError as exc:   # 이미 보내는 중이라 오류도 이벤트로
            log("claude_error", level="ERROR", path="/chat/stream", error=type(exc).__name__)
            yield sse("error", "지금 Claude를 부를 수 없습니다. 잠시 뒤 다시 시도해 주세요.")

    return StreamingResponse(events(), media_type="text/event-stream")


def sse(event, data):
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.exception_handler(anthropic.APIError)
async def claude_failed(request: Request, exc: anthropic.APIError):
    log("claude_error", level="ERROR", path=request.url.path, error=type(exc).__name__)
    return JSONResponse(status_code=503,
                        content={"error": "지금 Claude를 부를 수 없습니다. 잠시 뒤 다시 시도해 주세요."})
