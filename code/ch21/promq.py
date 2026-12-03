"""21장: Prometheus에 PromQL 식 하나를 물어 결과를 한 줄씩 찍는다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - 'redis_aof_enabled' < promq.py
"""
import json
import sys
import urllib.parse
import urllib.request

url = "http://prometheus:9090/api/v1/query?query=" + urllib.parse.quote(sys.argv[1])
for s in json.load(urllib.request.urlopen(url, timeout=10))["data"]["result"]:
    labels = {k: v for k, v in s["metric"].items() if k in ("__name__", "job")}
    print(labels.get("__name__", sys.argv[1]), s["value"][1])
