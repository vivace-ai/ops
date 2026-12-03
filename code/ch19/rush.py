"""15장: VPN 대란 흉내. 직원 N명이 동시에 헬피에게 계속 묻는다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - 40 180 < rush.py   (40명이 180초 동안)
17장: 세 번째 값으로 질문을 바꿀 수 있다. 예: … python - 20 300 "출입 카드가 안 찍혀요" < rush.py
18장: 네 번째 값을 주면 모두 그 사번으로 묻는다(스크립트 하나가 여러 줄로 묻는 경우). 없으면 직원마다 다른 사번.
      헬피가 429(1분 한도)로 돌려보내면 Retry-After 초만큼 쉬었다가 다시 묻고, 그 수를 '한도'로 따로 센다.
"""
import json
import sys
import threading
import time
import urllib.error
import urllib.request

WORKERS, SECONDS = int(sys.argv[1]), int(sys.argv[2])
QUESTION = sys.argv[3] if len(sys.argv) > 3 else "VPN이 안 붙어요"
WHO = sys.argv[4] if len(sys.argv) > 4 else None
URL = "http://helpy/chat"
done, errors, limited, lock = [], [0], [0], threading.Lock()
start = time.time()


def employee(n):
    while time.time() - start < SECONDS:
        body = json.dumps({"question": f"{QUESTION} ({n})"}).encode()
        req = urllib.request.Request(URL, body, {"Content-Type": "application/json",
                                                 "X-Employee": WHO or f"rush{n:03d}"})
        t = time.time()
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                res.read()
            with lock:
                done.append((time.time() - start, time.time() - t))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                with lock:
                    errors[0] += 1
                continue
            with lock:
                limited[0] += 1
            time.sleep(int(e.headers.get("Retry-After", "1")))   # 헬피가 알려 준 만큼 쉰다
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
        print(f"{tick:4}초  답 {len(recent):4}건  중간 {p50:5.1f}초  느린 5% {p95:5.1f}초  실패 {errors[0]}  한도 {limited[0]}",
              flush=True)
    else:
        print(f"{tick:4}초  답    0건  실패 {errors[0]}  한도 {limited[0]}", flush=True)
