"""17장: Prometheus의 알람 상태를 찍는다 (표준 라이브러리만 쓴다). 18장: 이름이 긴 규칙이 늘어 칸을 넓혔다.
실행: python3 alerts.py   (먼저 kubectl port-forward svc/prometheus 9090:9090)
"""
import json
import urllib.request
from datetime import datetime

with urllib.request.urlopen("http://localhost:9090/api/v1/rules?type=alert") as res:
    groups = json.load(res)["data"]["groups"]

for group in groups:
    for rule in group["rules"]:
        since = min((datetime.fromisoformat(a["activeAt"][:19] + "+00:00").astimezone().strftime("%H:%M:%S")
                     for a in rule["alerts"]), default="")      # 처음 기준을 넘은 시각(내 컴퓨터의 시각으로)
        print(f"{rule['name']:<24} {rule['state']:<9} {since:>8}  {rule['annotations']['summary']}")
