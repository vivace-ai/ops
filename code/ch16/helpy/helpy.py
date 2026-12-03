"""헬피 웹판 에이전트 루프. 16장: Claude 호출과 도구 실행마다 지표와 로그를 남기고, 도구 실행은 구간(span)으로 감싼다.
Claude 호출의 구간(anthropic.messages.create)은 anthropic SDK가 스스로 만든다."""
import time

import anthropic

import config
from log import log
from telemetry import claude_seconds, input_tokens, output_tokens, tool_seconds, tracer
from tools import TOOLS, run_tool

SYSTEM = (
    "너는 별숲 컴퍼니 IT지원팀의 헬프데스크 에이전트 '헬피'다. "
    "IT 질문을 받으면 먼저 search_kb로 안내 문서를 찾아 그 내용에 근거해 답한다. "
    "문서로 해결되지 않거나 직원이 원하면 create_ticket으로 티켓을 만들고, "
    "티켓 번호와 처리 기한을 알린다. 문서에 없는 내용은 지어내지 않는다. "
    "한국어로 짧고 친절하게 답한다."
)
GENAI = {"gen_ai.provider.name": "anthropic", "gen_ai.request.model": config.MODEL}

client = anthropic.AsyncAnthropic(timeout=config.CLAUDE_TIMEOUT)


async def run(question, history):
    """일이 생길 때마다 (종류, 값)을 하나씩 내보낸다: text 조각, tool 이름, 마지막에 done"""
    messages = history + [{"role": "user", "content": question}]
    stats = {"calls": 0, "tools": [], "input": 0, "output": 0}
    start = time.perf_counter()
    for _ in range(config.MAX_CALLS):
        t = time.perf_counter()
        async with client.beta.messages.stream(
            model=config.MODEL, max_tokens=16000, system=SYSTEM, tools=TOOLS, messages=messages,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        ) as stream:
            async for text in stream.text_stream:          # 답이 쓰이는 대로 조각을 내보낸다
                yield "text", text
            response = await stream.get_final_message()
        seconds = time.perf_counter() - t
        u = response.usage                                  # 캐시에서 읽고 쓴 입력도 입력 토큰에 더한다
        used_in = u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0)
        claude_seconds.record(seconds, {"gen_ai.operation.name": "chat", **GENAI})
        tokens = {"gen_ai.operation.name": "chat", "gen_ai.token.modality": "text", **GENAI}
        input_tokens.add(used_in, tokens)
        output_tokens.add(u.output_tokens, tokens)
        log("claude", ms=round(seconds * 1000), input=used_in, output=u.output_tokens, stop=response.stop_reason)
        stats["calls"] += 1
        stats["input"] += used_in
        stats["output"] += u.output_tokens
        blocks = [b.to_dict() for b in response.content]   # SDK 객체 → 저장할 수 있는 사전
        messages.append({"role": "assistant", "content": blocks})
        if response.stop_reason != "tool_use":
            break
        results = []
        for block in response.content:
            if block.type == "tool_use":
                yield "tool", block.name
                stats["tools"].append(block.name)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": await use_tool(block)})
        messages.append({"role": "user", "content": results})
    stats["seconds"] = round(time.perf_counter() - start, 2)
    cost = stats["input"] * config.PRICE_INPUT + stats["output"] * config.PRICE_OUTPUT
    stats["dollars"] = round(cost / 1_000_000, 4)
    yield "done", {"stats": stats, "messages": messages}


async def use_tool(block):
    """도구 하나를 구간 안에서 실행하고, 걸린 시간을 지표와 로그에 남긴다."""
    t = time.perf_counter()
    with tracer.start_as_current_span(f"execute_tool {block.name}", attributes={
            "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": block.name,
            "gen_ai.tool.call.id": block.id}):    # 도구 안의 Redis 명령이 이 구간 밑에 달린다
        result = await run_tool(block.name, block.input)
    seconds = time.perf_counter() - t
    tool_seconds.record(seconds, {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": block.name})
    log("tool", name=block.name, ms=round(seconds * 1000))
    return result


async def ask(question, history):
    """run()을 끝까지 돌려 답 전체를 한 번에 돌려준다."""
    answer = ""
    async for kind, value in run(question, history):
        if kind == "text":
            answer += value
        elif kind == "done":
            done = value
    answer = answer or "지금은 답하기 어렵습니다. IT지원팀에 문의해 주세요."
    return answer, done["messages"], done["stats"]
