"""17장: 스트리밍 창구(/chat/stream)에 질문 하나를 보내고, 소식(이벤트)이 도착한 시각을 찍는다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - "출입 카드가 인식되지 않아요" < stream1.py
"""
import json
import sys
import time
import urllib.request

body = json.dumps({"question": sys.argv[1]}).encode()
req = urllib.request.Request("http://helpy/chat/stream", body, {"Content-Type": "application/json"})
start, event, texts = time.perf_counter(), None, 0
with urllib.request.urlopen(req, timeout=60) as res:
    for raw in res:                                   # 서버가 보내는 줄을 오는 대로 읽는다
        line = raw.decode().strip()
        if line.startswith("event: "):
            event = line[7:]
        elif line.startswith("data: "):
            data = json.loads(line[6:])
            at = time.perf_counter() - start
            if event == "text":
                texts += 1
                if texts > 1:
                    continue                          # 글자 조각은 첫 조각만 찍는다
                data = data + " …"
            if event == "done":
                data = {k: data[k] for k in ("calls", "first_text", "seconds", "dollars")}
            print(f"{at:5.2f}초  {event:<8} {data}")
print(f"글자 조각 {texts}개")
