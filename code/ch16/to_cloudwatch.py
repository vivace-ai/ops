"""16장: Prometheus의 숫자 세 가지를 1분마다 CloudWatch(네임스페이스 Helpy)로 옮기는 다리 (표준 라이브러리만 쓴다).
실행: python3 to_cloudwatch.py 10   (10분 동안. 먼저 kubectl port-forward svc/prometheus 9090:9090)
노트북의 kind에는 AWS 역할을 붙일 수 없어서, AWS CLI(8장의 로그인)를 빌려 보낸다.
"""
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request

MINUTES = int(sys.argv[1])
CHAT = 'http_route="/chat"'
METRICS = {   # CloudWatch 이름: (단위, PromQL)
    "AnswerP95": ("Seconds", f'histogram_quantile(0.95, sum by (le) '
                             f'(rate(http_server_request_duration_seconds_bucket{{{CHAT}}}[1m])))'),
    "ClaudeAverage": ("Seconds", 'sum(rate(gen_ai_client_inference_duration_seconds_sum[1m]))'
                                 ' / sum(rate(gen_ai_client_inference_duration_seconds_count[1m]))'),
    "AnswersPerSecond": ("Count/Second", f'sum(rate(http_server_request_duration_seconds_count{{{CHAT}}}[1m]))'),
}


def ask(promql):
    url = "http://localhost:9090/api/v1/query?" + urllib.parse.urlencode({"query": promql})
    with urllib.request.urlopen(url) as res:
        result = json.load(res)["data"]["result"]
    value = float(result[0]["value"][1]) if result else 0.0
    return 0.0 if value != value else value           # 답이 없어 NaN이면 0으로


for _ in range(MINUTES):
    data = [{"MetricName": name, "Unit": unit, "Value": round(ask(q), 2)} for name, (unit, q) in METRICS.items()]
    subprocess.run(["aws", "cloudwatch", "put-metric-data", "--namespace", "Helpy",
                    "--metric-data", json.dumps(data)], check=True)
    print(time.strftime("%H:%M:%S"), "  ".join(f"{d['MetricName']}={d['Value']}" for d in data), flush=True)
    time.sleep(60)
