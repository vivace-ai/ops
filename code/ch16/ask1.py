"""16장: 헬피에게 질문 하나를 보내고 답과 추적 번호(trace_id)를 찍는다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - "사내 메신저 알림이 안 와요" < ask1.py
"""
import json
import sys
import urllib.request

body = json.dumps({"question": sys.argv[1]}).encode()
req = urllib.request.Request("http://helpy/chat", body, {"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=60) as res:
    r = json.load(res)
print("답      :", r["answer"])
print("걸린 시간:", r["stats"]["seconds"], "초 · Claude", r["stats"]["calls"], "번 · 도구", r["stats"]["tools"])
print("헬피    :", r["host"])
print("추적 번호:", r["trace_id"])
