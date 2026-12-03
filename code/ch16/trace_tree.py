"""16장: Jaeger에서 추적(trace) 하나를 꺼내 구간(span)들을 시간 순서대로 찍는다 (표준 라이브러리만 쓴다).
실행: python3 trace_tree.py 추적번호   (먼저 kubectl port-forward svc/jaeger 16686:16686)
"""
import json
import sys
import urllib.request

URL = f"http://localhost:16686/api/traces/{sys.argv[1]}"
SHOW = {"gen_ai.usage.input_tokens": "입력", "gen_ai.usage.output_tokens": "출력",   # 옆에 붙일 속성과
        "anthropic.message.stop_reason": "멈춤"}                                    # 짧은 이름

with urllib.request.urlopen(URL) as res:
    spans = json.load(res)["data"][0]["spans"]

start = min(s["startTime"] for s in spans)                 # 마이크로초(100만분의 1초) 단위
parent = {s["spanID"]: next((r["spanID"] for r in s["references"] if r["refType"] == "CHILD_OF"), None)
          for s in spans}


def depth(span_id):
    return 0 if parent[span_id] not in parent else 1 + depth(parent[span_id])


print(f"{'시작':>8} {'걸린 시간':>9}  구간")
for s in sorted(spans, key=lambda s: (s["startTime"], depth(s["spanID"]))):
    tags = {t["key"]: t["value"] for t in s["tags"]}
    extra = " ".join(f"{short}={tags[k]}" for k, short in SHOW.items() if k in tags)
    begin, took = (s["startTime"] - start) / 1000, s["duration"] / 1000     # 밀리초로
    print(f"{begin:7.1f}ms {took:7.1f}ms  {'  ' * depth(s['spanID'])}{s['operationName']}  {extra}")
