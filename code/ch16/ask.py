"""13·14장: 클러스터 안에서 대표 내선 번호(Service helpy)로 헬피를 부른다.
실행: kubectl exec -i deploy/fake-claude -- python - < ask.py   (표준 라이브러리만 쓴다)
"""
import json
import urllib.request

URL = "http://helpy/chat"            # Service 이름 helpy, 포트 80


def chat(question, sid=None):
    body = json.dumps({"question": question, "session_id": sid}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


first = chat("사내 메신저 알림이 안 와요")
sid = first["session_id"]
print(f"대화 {sid} 시작 ← {first['host']}")
for i in range(1, 7):
    r = chat("HD-2026-0001 처리됐나요?", sid)
    print(f"{i} {r['host']:24} {r['answer'][:40]}")
