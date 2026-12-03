"""헬피 0.9: Claude와 도구 사이를 오가는 에이전트 루프."""
import time

import anthropic

from tools import TOOLS, run_tool

MODEL = "claude-opus-5-5"                  # 모델은 이 한곳에서만 바꾼다
PRICE = {"input": 4.00, "output": 20.00}   # 100만 토큰당 달러 (2026년 11월 기준)
MAX_CALLS = 8                              # 질문 하나에 Claude를 부르는 최대 횟수
SYSTEM = (
    "너는 별숲 컴퍼니 IT지원팀의 헬프데스크 에이전트 '헬피'다. "
    "IT 질문을 받으면 먼저 search_kb로 안내 문서를 찾아 그 내용에 근거해 답한다. "
    "문서로 해결되지 않거나 직원이 원하면 create_ticket으로 티켓을 만들고, "
    "티켓 번호와 처리 기한을 알린다. 문서에 없는 내용은 지어내지 않는다. "
    "한국어로 짧고 친절하게 답한다."
)

client = anthropic.Anthropic()             # 환경 변수 ANTHROPIC_API_KEY를 읽는다


def ask(question, history):
    messages = history + [{"role": "user", "content": question}]
    stats = {"calls": 0, "tools": [], "input": 0, "output": 0}
    start = time.perf_counter()
    for _ in range(MAX_CALLS):
        response = client.beta.messages.create(
            model=MODEL, max_tokens=16000, system=SYSTEM, tools=TOOLS, messages=messages,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        )
        stats["calls"] += 1
        stats["input"] += response.usage.input_tokens
        stats["output"] += response.usage.output_tokens
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":       # 도구를 더 부르지 않으면 끝
            break
        results = []
        for block in response.content:
            if block.type == "tool_use":
                stats["tools"].append(block.name)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": run_tool(block.name, block.input)})
        messages.append({"role": "user", "content": results})
    stats["seconds"] = time.perf_counter() - start
    cost = stats["input"] * PRICE["input"] + stats["output"] * PRICE["output"]
    stats["dollars"] = cost / 1_000_000
    answer = "".join(b.text for b in response.content if b.type == "text")
    return answer or "지금은 답하기 어렵습니다. IT지원팀에 문의해 주세요.", messages, stats
