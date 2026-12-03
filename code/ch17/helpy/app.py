"""헬피 웹 서버. 실행: uvicorn app:app --port 8000 --no-access-log
16장: OpenTelemetry로 요청마다 추적과 지표를 남기고, 답에 추적 번호(trace_id)를 넣는다.
17장: 바뀐 곳 없음(요금·캐시·첫 글자 시간은 helpy.py가 stats에 담아 준다)."""
import json
import time
import uuid

import anthropic
import redis
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

import config
import helpy
import store
import telemetry
from log import log

app = FastAPI(title="헬피", version=config.VERSION)
telemetry.instrument(app)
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
    return {"status": "ok", "version": config.VERSION, "host": config.HOST}


@app.post("/chat")
async def chat(q: Question):
    sid = q.session_id or uuid.uuid4().hex[:8]
    history = await store.load_session(sid)              # Redis에서 앞의 대화를 꺼낸다
    answer, messages, stats = await helpy.ask(q.question, history)
    await store.save_session(sid, messages)              # 이어진 대화를 다시 넣어 둔다
    log("chat", session=sid, chars=len(q.question), **stats)
    return {"session_id": sid, "answer": answer, "stats": stats, "host": config.HOST,
            "trace_id": telemetry.trace_id()}


@app.post("/chat/stream")
async def chat_stream(q: Question):
    sid = q.session_id or uuid.uuid4().hex[:8]
    history = await store.load_session(sid)

    async def events():
        yield sse("session", sid)
        try:
            async for kind, value in helpy.run(q.question, history):
                if kind == "done":
                    await store.save_session(sid, value["messages"])
                    value = value["stats"]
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


@app.exception_handler(redis.RedisError)
async def store_failed(request: Request, exc: redis.RedisError):
    log("store_error", level="ERROR", path=request.url.path, error=type(exc).__name__)
    return JSONResponse(status_code=503,
                        content={"error": "대화 기록 보관소에 닿지 못했습니다. 잠시 뒤 다시 시도해 주세요."})
