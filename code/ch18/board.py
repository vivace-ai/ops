"""17장: 네 가지 숫자 상황판. Prometheus에 물어 헬피의 돈·시간·실패·결말을 정해진 간격으로 한 줄씩 찍는다.
실행: python3 board.py 15 12   (15초마다 12번. 먼저 kubectl port-forward svc/prometheus 9090:9090)
"""
import json
import sys
import time
import urllib.parse
import urllib.request

EVERY, TIMES = int(sys.argv[1]), int(sys.argv[2])


def rate(name, labels=""):
    return f"sum(rate({name}{labels}[1m]))"


QUERIES = {   # 이름: PromQL (최근 1분 동안)
    "초당 답": rate("helpy_answers_total"),
    "시간당$": rate("helpy_claude_cost_total") + " * 3600",
    "캐시%": rate("gen_ai_client_inference_usage_cache_read_input_tokens_total")
            + " / " + rate("gen_ai_client_inference_usage_input_tokens_total") + " * 100",
    "첫 글자": rate("helpy_answer_time_to_first_text_seconds_sum")
              + " / " + rate("helpy_answer_time_to_first_text_seconds_count"),
    "429%": rate("helpy_claude_responses_total", '{http_response_status_code="429"}')
           + " / " + rate("helpy_claude_responses_total") + " * 100",
    "실패%": rate("http_server_request_duration_seconds_count", '{http_route="/chat",http_response_status_code="503"}')
            + " / " + rate("http_server_request_duration_seconds_count", '{http_route="/chat"}') + " * 100",
    "답당호출": rate("gen_ai_invoke_agent_inference_calls_sum")
               + " / " + rate("gen_ai_invoke_agent_inference_calls_count"),
    "포기%": rate("helpy_answers_total", '{outcome!="answered"}')
            + " / " + rate("helpy_answers_total") + " * 100",
}


def ask(promql):
    url = "http://localhost:9090/api/v1/query?" + urllib.parse.urlencode({"query": promql})
    with urllib.request.urlopen(url) as res:
        result = json.load(res)["data"]["result"]
    return float(result[0]["value"][1]) if result else 0.0


def right(text, width):
    """한글은 두 칸을 차지하므로 화면 폭으로 세어 오른쪽에 맞춘다."""
    return " " * (width - sum(2 if ord(c) > 0x1100 else 1 for c in text)) + text


print("시각    " + "".join(right(name, 9) for name in QUERIES))
for _ in range(TIMES):
    values = [ask(q) for q in QUERIES.values()]
    print(time.strftime("%H:%M:%S") + "".join(right(f"{v:.2f}", 9) for v in values), flush=True)
    time.sleep(EVERY)
