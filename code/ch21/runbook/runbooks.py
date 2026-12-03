"""21장: 런북 — 사람이 미리 쓰고 검토해 둔 조치 절차. 실행기는 여기 적힌 명령만, 적힌 차례대로 실행한다.
단계마다 (이름, 명령, 확인)을 적는다. 확인이 있으면 그 단계의 출력이 확인을 통과해야 다음 단계로 간다.
헬피-옵스(Claude)는 런북의 이름만 고를 수 있다. 명령을 고치거나 더할 수는 없다."""

REDIS = ["kubectl", "exec", "deploy/redis", "--"]          # Redis Pod 안에서 실행한다
STATUS = "redis-cli info persistence | grep -E '^aof_enabled|aof_rewrite_in_progress|aof_last_bgrewrite_status|aof_last_write_status|aof_current_size'"

RUNBOOKS = {
    "redis-aof-recover": {
        "title": "Redis AOF 되살리기 (디스크 가득 참 뒤)",
        "when": "Redis의 AOF 쓰기가 실패했거나(디스크 가득 참) 응급 처치로 꺼 두었을 때",
        "risk": "중간 — 낡은 AOF 파일을 지운다. 지운 뒤 새로 쓰기 전까지는 디스크에 기록이 없다(몇 초)",
        "steps": [
            ("지금 상태 기록", REDIS + ["sh", "-c", f"df -h /data; {STATUS}"], None),
            ("AOF 끄기 (이미 꺼져 있어도 된다)", REDIS + ["redis-cli", "config", "set", "appendonly", "no"],
             lambda out: out.strip() == "OK"),
            ("AOF가 꺼졌는지 확인 — 아니면 여기서 멈춘다", REDIS + ["redis-cli", "config", "get", "appendonly"],
             lambda out: out.split()[-1:] == ["no"]),
            ("낡은 AOF 파일 지우기", REDIS + ["sh", "-c", "rm -f /data/appendonlydir/* && df -h /data"], None),
            ("다시 쓰기 비율을 기본값 100으로", REDIS + ["redis-cli", "config", "set", "auto-aof-rewrite-percentage", "100"],
             lambda out: out.strip() == "OK"),
            ("AOF 다시 켜기 (지금 메모리의 내용으로 새로 쓴다)", REDIS + ["redis-cli", "config", "set", "appendonly", "yes"],
             lambda out: out.strip() == "OK"),
            ("새로 쓰기가 끝나기를 기다려 확인",
             REDIS + ["sh", "-c", "sleep 1; for i in $(seq 30); do redis-cli info persistence | grep -q "
                      "aof_rewrite_in_progress:0 && break; sleep 1; done; " + STATUS + "; df -h /data"],
             lambda out: "aof_enabled:1" in out and "aof_rewrite_in_progress:0" in out
             and "aof_last_bgrewrite_status:ok" in out and "aof_last_write_status:ok" in out),
        ],
    },
}
