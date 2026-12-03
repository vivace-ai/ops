"""16장: 헬피에게 질문 하나를 보내고 답과 추적 번호(trace_id)를 찍는다 (표준 라이브러리만 쓴다).
18장: 두 번째 값으로 묻는 직원(사번)을 정한다. 헬피가 거절하면 상태 코드와 까닭을 찍는다.
실행: kubectl exec -i deploy/fake-claude -- python - "사내 메신저 알림이 안 와요" e1001 < ask1.py
"""
import json
import sys
import urllib.error
import urllib.request

who = sys.argv[2] if len(sys.argv) > 2 else ""
body = json.dumps({"question": sys.argv[1]}).encode()
headers = {"Content-Type": "application/json", **({"X-Employee": who} if who else {})}
req = urllib.request.Request("http://helpy/chat", body, headers)
try:
    with urllib.request.urlopen(req, timeout=60) as res:
        r = json.load(res)
except urllib.error.HTTPError as e:                     # 401·429처럼 헬피가 받지 않은 경우
    print("거절    :", e.code, json.load(e)["error"])
    sys.exit()
print("답      :", r["answer"])
print("걸린 시간:", r["stats"]["seconds"], "초 · Claude", r["stats"]["calls"], "번 · 도구", r["stats"]["tools"])
print("헬피    :", r["host"])
print("추적 번호:", r["trace_id"])
