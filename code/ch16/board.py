"""16장: 터미널 상황판. Prometheus에 물어 헬피의 숫자 여섯 가지를 정해진 간격으로 한 줄씩 찍는다.
실행: python3 board.py 15 12   (15초마다 12번. 먼저 kubectl port-forward svc/prometheus 9090:9090)
"""
import json
import sys
import time
import urllib.parse
import urllib.request

EVERY, TIMES = int(sys.argv[1]), int(sys.argv[2])
CHAT = 'http_route="/chat"'
QUERIES = {   # 이름: PromQL (최근 1분 동안)
    "초당 답": f'sum(rate(http_server_request_duration_seconds_count{{{CHAT}}}[1m]))',
    "헬피당 요청": 'avg(sum by (instance) (http_server_active_requests{http_request_method="POST"}))',
    "답 평균": f'sum(rate(http_server_request_duration_seconds_sum{{{CHAT}}}[1m]))'
              f' / sum(rate(http_server_request_duration_seconds_count{{{CHAT}}}[1m]))',
    "답 느린5%": f'histogram_quantile(0.95, sum by (le) (rate(http_server_request_duration_seconds_bucket{{{CHAT}}}[1m])))',
    "Claude 평균": 'sum(rate(gen_ai_client_inference_duration_seconds_sum[1m]))'
                   ' / sum(rate(gen_ai_client_inference_duration_seconds_count[1m]))',
    "분당 토큰": 'sum(rate(gen_ai_client_inference_usage_input_tokens_total[1m])'
                 ' + rate(gen_ai_client_inference_usage_output_tokens_total[1m])) * 60',
}


def ask(promql):
    url = "http://localhost:9090/api/v1/query?" + urllib.parse.urlencode({"query": promql})
    with urllib.request.urlopen(url) as res:
        result = json.load(res)["data"]["result"]
    return float(result[0]["value"][1]) if result else 0.0


def right(text, width):
    """한글은 두 칸을 차지하므로 화면 폭으로 세어 오른쪽에 맞춘다."""
    return " " * (width - sum(2 if ord(c) > 0x1100 else 1 for c in text)) + text


print("시각    " + "".join(right(name, 12) for name in QUERIES))
for _ in range(TIMES):
    values = [ask(q) for q in QUERIES.values()]
    print(time.strftime("%H:%M:%S") + "".join(right(f"{v:.1f}", 12) for v in values), flush=True)
    time.sleep(EVERY)
