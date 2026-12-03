"""20장: 평소의 직원 문의 흉내. 직원 N명이 저마다 S초에 한 번씩 헬피에게 묻는다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - 6 5 600 < staff.py   (6명이 5초마다, 600초 동안)
30초마다 그동안의 성공·오류 수를 한 줄씩 찍는다. 맨 앞 시각은 Pod의 시계(UTC, 한국 시각은 +9시간)다.
"""
import json
import sys
import threading
import time
import urllib.error
import urllib.request

WORKERS, EVERY, SECONDS = int(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
QUESTIONS = ["VPN이 자꾸 끊겨요", "비밀번호를 여러 번 틀려서 잠겼어요", "3층 프린터에 용지가 걸렸어요"]
counts, lock = {}, threading.Lock()
start = time.time()


def employee(n):
    k = 0
    while time.time() - start < SECONDS:
        body = json.dumps({"question": QUESTIONS[k % len(QUESTIONS)]}).encode()
        req = urllib.request.Request("http://helpy/chat", body, {"Content-Type": "application/json",
                                                                 "X-Employee": f"e2{n:03d}"})
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                res.read()
            result = "성공"
        except urllib.error.HTTPError as e:
            result = str(e.code)
        except Exception as e:
            result = type(e).__name__
        with lock:
            counts[result] = counts.get(result, 0) + 1
        k += 1
        time.sleep(EVERY)


for n in range(WORKERS):
    threading.Thread(target=employee, args=(n,), daemon=True).start()

for tick in range(30, SECONDS + 1, 30):
    time.sleep(max(0, start + tick - time.time()))
    with lock:
        now = dict(counts)
        counts.clear()
    print(time.strftime("%H:%M:%S"), f"{tick:4}초 ", "  ".join(f"{k} {v}" for k, v in sorted(now.items())) or "없음",
          flush=True)
