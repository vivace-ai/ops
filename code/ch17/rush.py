"""15장: VPN 대란 흉내. 직원 N명이 동시에 헬피에게 계속 묻는다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - 40 180 < rush.py   (40명이 180초 동안)
17장: 세 번째 값으로 질문을 바꿀 수 있다. 예: … python - 20 300 "출입 카드가 안 찍혀요" < rush.py
"""
import json
import sys
import threading
import time
import urllib.request

WORKERS, SECONDS = int(sys.argv[1]), int(sys.argv[2])
QUESTION = sys.argv[3] if len(sys.argv) > 3 else "VPN이 안 붙어요"
URL = "http://helpy/chat"
done, errors, lock = [], [0], threading.Lock()
start = time.time()


def employee(n):
    while time.time() - start < SECONDS:
        body = json.dumps({"question": f"{QUESTION} ({n})"}).encode()
        req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
        t = time.time()
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                res.read()
            with lock:
                done.append((time.time() - start, time.time() - t))
        except Exception:
            with lock:
                errors[0] += 1


for n in range(WORKERS):
    threading.Thread(target=employee, args=(n,), daemon=True).start()

for tick in range(30, SECONDS + 1, 30):                  # 30초마다 한 줄씩 보고
    time.sleep(max(0, start + tick - time.time()))
    with lock:
        recent = sorted(d for at, d in done if at > tick - 30)
    if recent:
        p50, p95 = recent[len(recent) // 2], recent[int(len(recent) * 0.95)]
        print(f"{tick:4}초  답 {len(recent):4}건  중간 {p50:5.1f}초  느린 5% {p95:5.1f}초  실패 {errors[0]}", flush=True)
