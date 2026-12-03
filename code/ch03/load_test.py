"""헬피에게 질문 N개를 '동시에' 보내고 각각 걸린 시간을 잰다. 실행: python load_test.py 5"""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

URL = "http://localhost:8000/chat"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 5


def ask(i):
    body = json.dumps({"question": f"VPN이 안 붙어요 ({i}번 직원)"}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    start = time.perf_counter()
    with urllib.request.urlopen(req, timeout=120) as res:
        json.load(res)
    return time.perf_counter() - start


start = time.perf_counter()
with ThreadPoolExecutor(max_workers=N) as pool:     # N명이 같은 순간에 질문한다
    times = list(pool.map(ask, range(1, N + 1)))
for i, t in enumerate(times, 1):
    print(f"{i}번 직원: {t:.1f}초")
print(f"모두 끝날 때까지: {time.perf_counter() - start:.1f}초")
