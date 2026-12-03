"""헬피 웹 서버. 실행: uvicorn app:app --port 8000 --no-access-log
16장: OpenTelemetry로 요청마다 추적과 지표를 남기고, 답에 추적 번호(trace_id)를 넣는다.
17장: 바뀐 곳 없음(요금·캐시·첫 글자 시간은 helpy.py가 stats에 담아 준다).
18장: 누가 묻는지(X-Employee 머리글) 확인하고, 직원마다 1분에 물을 수 있는 수를 제한한다."""
import json
import time
import uuid

import anthropic
import redis
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

import config
import helpy
import safety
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


class Refused(Exception):
    """요청을 받지 않을 때 쓰는 예외. 상태 코드와 머리글을 함께 담는다."""
    def __init__(self, status, message, headers=None):
        self.status, self.message, self.headers = status, message, headers or {}


async def who_asks(request: Request):
    """18장: 누가 묻는지 확인하고(X-Employee), 그 직원의 1분 한도를 센다."""
    who = request.headers.get("x-employee", "").strip()
    if not who:
        raise Refused(401, "누가 묻는지 알 수 없습니다. X-Employee 머리글이 필요합니다.")
    n = await store.count_request(who)
    if n > config.RATE_LIMIT:
        telemetry.limited.add(1)
        log("rate_limited", level="WARNING", who=who, count=n)
        raise Refused(429, f"1분에 {config.RATE_LIMIT}번까지 물을 수 있습니다. 잠시 뒤 다시 시도해 주세요.",
                      {"Retry-After": str(60 - int(time.time()) % 60)})   # 다음 1분이 시작될 때까지
    safety.employee.set(who)            # 이 요청 안에서 도구가 꺼내 쓴다. Claude는 이 값을 바꿀 수 없다
    return who


@app.exception_handler(Refused)
async def refused(request: Request, exc: Refused):
    return JSONResponse(status_code=exc.status, content={"error": exc.message}, headers=exc.headers)


@app.get("/health")
async def health():
    return {"status": "ok", "version": config.VERSION, "host": config.HOST}


@app.post("/chat")
async def chat(q: Question, who: str = Depends(who_asks)):
    sid = q.session_id or uuid.uuid4().hex[:8]
    history = await store.load_session(who, sid)         # Redis에서 이 직원의 앞 대화를 꺼낸다
    answer, messages, stats = await helpy.ask(q.question, history)
    await store.save_session(who, sid, messages)         # 이어진 대화를 다시 넣어 둔다
    log("chat", who=who, session=sid, chars=len(q.question), **stats)
    return {"session_id": sid, "answer": answer, "stats": stats, "host": config.HOST,
            "trace_id": telemetry.trace_id()}


@app.post("/chat/stream")
async def chat_stream(q: Question, who: str = Depends(who_asks)):
    sid = q.session_id or uuid.uuid4().hex[:8]
    history = await store.load_session(who, sid)

    async def events():
        yield sse("session", sid)
        try:
            async for kind, value in helpy.run(q.question, history):
                if kind == "done":
                    await store.save_session(who, sid, value["messages"])
                    value = value["stats"]
                    log("chat", who=who, session=sid, chars=len(q.question), stream=True, **value)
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
