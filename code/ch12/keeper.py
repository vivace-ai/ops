"""12장: 아주 작은 관리자. 원하는 상태(desired.json)를 읽고, 실제 상태를 보고, 차이를 메운다.
실행: python3 keeper.py   (멈출 때는 Ctrl+C)
"""
import json
import subprocess
import time

LABEL = "app=helpy"                      # 이 이름표가 붙은 컨테이너만 돌본다
ENV = ["-e", "REDIS_URL=redis://k12-redis:6379/0",          # 헬피 모두가 Redis 하나를 함께 쓴다
       "-e", "ANTHROPIC_BASE_URL=http://k12-fake:9000", "-e", "ANTHROPIC_API_KEY=practice"]


def docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True).stdout.split()


def observe():
    """실제 상태: 지금 돌고 있는 헬피 컨테이너 이름들"""
    return set(docker("ps", "--filter", f"label={LABEL}", "--format", "{{.Names}}"))


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


while True:
    want = json.load(open("desired.json"))                   # 원하는 상태
    names = {f"helpy-{i}" for i in range(1, want["replicas"] + 1)}
    have = observe()
    for name in sorted(names - have):                        # 모자라면 띄운다
        port = 8020 + int(name.split("-")[1])
        docker("rm", "-f", name)                             # 쓰러진 채 남은 컨테이너를 치운다
        docker("run", "-d", "--name", name, "--label", LABEL, "--network", "k12",
               "-p", f"{port}:8000", *ENV, want["image"])
        log(f"원하는 {len(names)} · 실제 {len(have)} → {name} 띄움 (:{port})")
    for name in sorted(have - names):                        # 남으면 내린다
        docker("rm", "-f", name)
        log(f"원하는 {len(names)} · 실제 {len(have)} → {name} 내림")
    time.sleep(2)                                            # 2초마다 다시 본다
