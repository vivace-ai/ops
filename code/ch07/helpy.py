"""헬피 1.0: 웹판 에이전트 루프. 6장부터 대화 기록을 JSON으로 바꿔 Redis에 저장할 수 있게 했다."""
import time

import anthropic

import config
from tools import TOOLS, run_tool

SYSTEM = (
    "너는 별숲 컴퍼니 IT지원팀의 헬프데스크 에이전트 '헬피'다. "
    "IT 질문을 받으면 먼저 search_kb로 안내 문서를 찾아 그 내용에 근거해 답한다. "
    "문서로 해결되지 않거나 직원이 원하면 create_ticket으로 티켓을 만들고, "
    "티켓 번호와 처리 기한을 알린다. 문서에 없는 내용은 지어내지 않는다. "
    "한국어로 짧고 친절하게 답한다."
)

client = anthropic.AsyncAnthropic(timeout=config.CLAUDE_TIMEOUT)


async def run(question, history):
    """일이 생길 때마다 (종류, 값)을 하나씩 내보낸다: text 조각, tool 이름, 마지막에 done"""
    messages = history + [{"role": "user", "content": question}]
    stats = {"calls": 0, "tools": [], "input": 0, "output": 0}
    start = time.perf_counter()
    for _ in range(config.MAX_CALLS):
        async with client.beta.messages.stream(
            model=config.MODEL, max_tokens=16000, system=SYSTEM, tools=TOOLS, messages=messages,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        ) as stream:
            async for text in stream.text_stream:          # 답이 쓰이는 대로 조각을 내보낸다
                yield "text", text
            response = await stream.get_final_message()
        stats["calls"] += 1
        stats["input"] += response.usage.input_tokens
        stats["output"] += response.usage.output_tokens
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
                                "content": await run_tool(block.name, block.input)})
        messages.append({"role": "user", "content": results})
    stats["seconds"] = round(time.perf_counter() - start, 2)
    cost = stats["input"] * config.PRICE_INPUT + stats["output"] * config.PRICE_OUTPUT
    stats["dollars"] = round(cost / 1_000_000, 4)
    yield "done", {"stats": stats, "messages": messages}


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
