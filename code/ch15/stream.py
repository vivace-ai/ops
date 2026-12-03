"""15장: 스트리밍 답 하나를 받으며 소식(event)이 도착한 시각을 찍는다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - < stream.py
"""
import json
import time
import urllib.request

body = json.dumps({"question": "VPN이 안 붙어요"}).encode()
req = urllib.request.Request("http://helpy/chat/stream", body, {"Content-Type": "application/json"})
start = time.time()
counts = {}
try:
    with urllib.request.urlopen(req, timeout=300) as res:
        for raw in res:
            line = raw.decode().strip()
            if line.startswith("event:"):
                name = line.split(":", 1)[1].strip()
                counts[name] = counts.get(name, 0) + 1
                if counts[name] == 1:                       # 종류마다 처음 도착한 때만 찍는다
                    print(f"{time.time() - start:5.1f}초  {name}", flush=True)
except Exception as e:
    print(f"{time.time() - start:5.1f}초  끊김: {type(e).__name__}", flush=True)
print(f"{time.time() - start:5.1f}초  끝 · 받은 소식 {counts}", flush=True)
