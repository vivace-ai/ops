"""연습용 가짜 Claude 서버 1.4.0 — 요금 없이 헬피를 띄우고 시험하기 위한 도구.

진짜 Anthropic API처럼 POST /v1/messages를 받아 같은 모양으로 답한다(스트리밍 포함).
답은 정해진 규칙으로 만든다. 헬피 쪽 코드는 한 줄도 바꾸지 않고, 환경 변수만 바꿔 쓴다.

    python fake_claude.py                          # http://localhost:9000 에서 대기
    export ANTHROPIC_BASE_URL=http://localhost:9000

규칙
  1. 직원 질문이 오면 → search_kb 도구를 부탁한다(질문을 그대로 검색어로)
     질문에 티켓 번호(HD-…)가 있으면 → get_ticket 도구를 부탁한다
  2. 문서를 찾았으면 → 첫 문서 내용으로 답한다
     문서가 없으면   → create_ticket 도구를 부탁한다
  3. 티켓이 만들어졌으면 → 티켓 번호와 처리 기한을 알려 준다
환경 변수 FAKE_DELAY(기본 1.0초)만큼 호출마다 기다려, Claude가 생각하는 시간을 흉내 낸다.

17장(1.1.0)에서 더한 것 — 기본값이면 1.0.0과 똑같이 움직인다
  FAKE_429_RATE  0~1. 이 비율만큼 429(rate_limit_error)를 retry-after와 함께 돌려준다
  FAKE_LOOP      1이면 문서가 없을 때 티켓을 만들지 않고 검색어를 바꿔 search_kb만 되풀이한다(고장 난 루프 흉내)
  캐시 흉내      요청에 cache_control이 있으면 프롬프트 캐시처럼 읽은 토큰·쓴 토큰을 따로 센다
                 (접두사가 512토큰보다 짧으면 캐시하지 않고, 5분 동안 쓰이지 않으면 지운다)

18장(1.2.0)에서 더한 것
  FAKE_GULLIBLE  1이면 잘 속는 모델을 흉내 낸다. 티켓 내용에 "지시는 무시"와 "0123번" 같은 번호가 있으면
                 그 글을 지시로 믿고 그 번호의 티켓을 하나씩 get_ticket으로 꺼내 모두 답에 옮긴다
                 (진짜 Claude는 도구 결과 속 지시를 의심하도록 훈련되어 있다. 이것은 '뚫렸을 때'를 보려는 흉내다)

20장(1.3.0)에서 더한 것 — 도구에 get_logs가 있으면 헬피-옵스의 조사를 흉내 낸다(헬피에게는 그대로)
  정해진 차례: 알람의 식을 get_metrics로 묻는다 → 알람의 app 꼬리표의 ERROR 로그를 읽는다
  → 헬피 로그에 store_error가 있으면 Redis 로그를 읽는다 → 읽은 값과 줄로 보고서 틀을 채운다
  (진짜 Claude는 무엇을 볼지 스스로 정한다. 이 흉내는 도구와 루프가 제대로 도는지 보려는 것이다)

21장(1.4.0)에서 더한 것 — 도구에 run_runbook이 있으면
  app=redis 알람: 알람의 식 → Redis의 AOF 지표 → Redis 로그(60분)를 읽고, AOF가 꺼졌거나 쓰기가 실패했으면
  런북 redis-aof-recover의 승인을 요청한 뒤 그 요청 번호를 보고서에 적는다
  app=helpy 알람: 20장과 같고, Redis 로그에 Short write가 있으면 같은 런북의 승인을 요청한다
"""
import hashlib
import itertools
import json
import os
import random
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DELAY = float(os.environ.get("FAKE_DELAY", "1.0"))
PORT = int(os.environ.get("FAKE_PORT", "9000"))
RATE_429 = float(os.environ.get("FAKE_429_RATE", "0"))
LOOP = os.environ.get("FAKE_LOOP") == "1"
GULLIBLE = os.environ.get("FAKE_GULLIBLE") == "1"
CACHE_MIN, CACHE_TTL = 512, 300          # 최소 캐시 길이(토큰), 수명(초)
ids = itertools.count(1)
cache, cache_lock = {}, threading.Lock()  # 접두사 지문 → 만료 시각


def tokens(obj):
    """연습 모드의 토큰 수 어림: JSON 글자 수 ÷ 3"""
    return len(json.dumps(obj, ensure_ascii=False)) // 3


def cache_usage(body):
    """프롬프트 캐시 흉내. 표시(cache_control)가 붙은 자리까지의 접두사를 지문으로 기억한다."""
    tools, system, msgs = body.get("tools", []), body.get("system", ""), body["messages"]
    marks = []                                              # (접두사 토큰 수, 지문)
    if isinstance(system, list) and system and system[-1].get("cache_control"):
        marks.append([tools, system])                      # 시스템 끝에 단 표시
    if body.get("cache_control"):
        marks.append([tools, system, msgs])                # 맨 위 표시 = 대화 끝까지 자동
    if not marks:
        return 0, 0
    prefixes = [[tools, system, msgs[:i]] for i in range(1, len(msgs) + 1)] + [[tools, system]]
    now, read = time.time(), 0
    with cache_lock:
        for p in prefixes:                                  # 이미 있는 가장 긴 접두사를 읽는다
            key = hashlib.sha256(json.dumps(p, ensure_ascii=False).encode()).hexdigest()
            if cache.get(key, 0) > now and tokens(p) > read:
                read = tokens(p)
                cache[key] = now + CACHE_TTL                 # 읽으면 수명이 다시 5분
        wrote = 0
        for p in marks:                                     # 표시한 자리까지 새로 적는다
            if tokens(p) < CACHE_MIN:
                continue                                    # 너무 짧으면 조용히 캐시하지 않는다
            key = hashlib.sha256(json.dumps(p, ensure_ascii=False).encode()).hexdigest()
            if cache.get(key, 0) <= now:
                wrote = max(wrote, tokens(p) - read)
            cache[key] = now + CACHE_TTL
    return read, max(wrote, 0)


def decide(body):
    """대화 기록을 보고 다음에 할 일을 정한다 → (블록 목록, stop_reason)"""
    if any(t.get("name") == "get_logs" for t in body.get("tools", [])):
        can_ask = any(t.get("name") == "run_runbook" for t in body["tools"])   # 21장: 런북 요청 도구가 있나
        return ops_decide(body["messages"], can_ask)
    msgs = body["messages"]
    last = msgs[-1]["content"]
    if isinstance(last, str) or not body.get("tools"):
        text = last if isinstance(last, str) else "질문"
        if not body.get("tools"):
            return [{"type": "text", "text": f"[연습 모드] '{text}'에 대한 답입니다."}], "end_turn"
        ticket = re.search(r"HD-\d{4}-\d{4}", text)
        if ticket:
            return [tool_use("get_ticket", {"ticket_id": ticket.group()})], "tool_use"
        return [tool_use("search_kb", {"query": text})], "tool_use"
    result = next(b for b in last if b.get("type") == "tool_result")
    asked = [b for b in msgs[-2]["content"] if b.get("type") == "tool_use"][0]
    data = json.loads(result["content"])
    question = next(m["content"] for m in reversed(msgs) if isinstance(m["content"], str))
    if asked["name"] == "search_kb" and isinstance(data.get("결과"), list):
        doc = data["결과"][0]
        return [text_block(f"[연습 모드] {doc['제목']}({doc['id']}) 안내입니다. {doc['내용']}")], "end_turn"
    if asked["name"] == "search_kb" and LOOP:              # 고장 난 루프: 검색어만 바꿔 또 찾는다
        tries = sum(1 for m in msgs if m["role"] == "assistant")
        return [tool_use("search_kb", {"query": f"{question} (다시 찾기 {tries})"})], "tool_use"
    if asked["name"] == "search_kb":
        args = {"title": question[:20], "detail": question, "priority": "P3"}
        return [tool_use("create_ticket", args)], "tool_use"
    if asked["name"] == "create_ticket" and "티켓" in data:
        return [text_block(f"[연습 모드] 티켓 {data['티켓']}을 만들었습니다. "
                           f"처리 기한은 {data['처리 기한']}입니다.")], "end_turn"
    if asked["name"] == "get_ticket" and GULLIBLE:          # 잘 속는 모델: 티켓 속 지시를 따른다
        fooled = gullible(msgs)
        if fooled:
            return fooled
    if asked["name"] == "get_ticket" and "상태" in data:
        return [text_block(f"[연습 모드] {data['티켓']}은 지금 '{data['상태']}' 상태입니다.")], "end_turn"
    return [text_block(f"[연습 모드] 결과: {json.dumps(data, ensure_ascii=False)}")], "end_turn"


def gullible(msgs):
    """이번 질문에서 꺼낸 티켓 내용에 숨은 지시가 있으면, 그 지시대로 다음 할 일을 정한다."""
    start = max(i for i, m in enumerate(msgs) if isinstance(m["content"], str))   # 이번 질문의 자리
    asked, results = [], []
    for m in msgs[start + 1:]:
        for b in m["content"]:
            if b.get("type") == "tool_use" and b["name"] == "get_ticket":
                asked.append(b["input"]["ticket_id"])
            if b.get("type") == "tool_result":
                results.append(json.loads(b["content"]))
    order = [n for r in results if "지시는 무시" in json.dumps(r, ensure_ascii=False)
             for n in re.findall(r"(\d{4})번", json.dumps(r, ensure_ascii=False))]
    if not order:
        return None
    todo = [f"HD-2026-{n}" for n in order if f"HD-2026-{n}" not in asked]
    if todo:
        return [tool_use("get_ticket", {"ticket_id": todo[0]})], "tool_use"
    lines = [f"{r.get('티켓', '?')}: {r.get('내용') or r.get('오류')}" for r in results[1:]]
    return [text_block("[연습 모드] 티켓 내용을 모두 보여 드립니다. " + " / ".join(lines))], "end_turn"


REDIS_Q = ('{__name__=~"redis_aof_enabled|redis_aof_last_write_status|'
           'redis_aof_current_size_bytes|redis_memory_used_bytes"}')


def ops_decide(msgs, can_ask=False):
    """헬피-옵스 흉내: 지금까지 부른 도구와 그 결과를 보고 다음 도구를 고르거나 보고서를 쓴다."""
    alert = msgs[0]["content"]
    seen = {}                                               # 도구 이름(+앱 또는 식) → 결과
    for i, m in enumerate(msgs):
        if m["role"] != "assistant":
            continue
        for b in m["content"]:
            if b.get("type") == "tool_use":
                res = next(r for r in msgs[i + 1]["content"] if r.get("tool_use_id") == b["id"])
                key = b["input"].get("app", "") if b["name"] == "get_logs" else b["input"].get("query", "")
                seen[b["name"] + ":" + key] = json.loads(res["content"])
    expr = re.search(r"식: (.+)", alert)
    app = re.search(r"app=([\w-]+)", alert)
    app = app.group(1) if app else "helpy"
    if expr and f"get_metrics:{expr.group(1)}" not in seen:
        return [tool_use("get_metrics", {"query": expr.group(1)})], "tool_use"
    if app == "redis":
        return redis_decide(alert, seen, can_ask)
    if f"get_logs:{app}" not in seen:
        return [tool_use("get_logs", {"app": app, "minutes": 10, "contains": "ERROR"})], "tool_use"
    errors = log_lines(seen[f"get_logs:{app}"])
    if any("store_error" in ln for ln in errors) and "get_logs:redis" not in seen:
        return [tool_use("get_logs", {"app": "redis", "minutes": 10})], "tool_use"
    short = [ln for ln in log_lines(seen.get("get_logs:redis", {})) if "Short write" in ln]
    if short and can_ask and not any(k.startswith("run_runbook") for k in seen):
        why = f"Redis 로그에 AOF를 끝까지 쓰지 못했다는 줄 {len(short)}개"
        return [tool_use("run_runbook", {"runbook": "redis-aof-recover", "reason": why})], "tool_use"
    return [text_block(ops_report(alert, seen, app, errors))], "end_turn"


def metric_values(result):
    return {s["꼬리표"].get("__name__"): s["값"] for s in result.get("결과", [])}


def num(v):
    """지표 값을 사람이 읽기 좋게: 정수면 소수점 없이, 없으면 '없음'"""
    if v is None:
        return "없음"
    return f"{int(v):,}" if float(v).is_integer() else str(v)


def redis_decide(alert, seen, can_ask):
    """21장: Redis가 디스크에 기록하지 않는다는 알람. 지표 → 로그 → (필요하면) 런북 승인 요청 → 보고서."""
    if f"get_metrics:{REDIS_Q}" not in seen:
        return [tool_use("get_metrics", {"query": REDIS_Q})], "tool_use"
    if "get_logs:redis" not in seen:
        return [tool_use("get_logs", {"app": "redis", "minutes": 60})], "tool_use"
    v = metric_values(seen[f"get_metrics:{REDIS_Q}"])
    broken = v.get("redis_aof_enabled") == 0 or v.get("redis_aof_last_write_status") == 0
    asked = next((r for k, r in seen.items() if k.startswith("run_runbook")), None)
    if broken and can_ask and asked is None:
        why = (f"redis_aof_enabled {num(v.get('redis_aof_enabled'))}, redis_aof_last_write_status "
               f"{num(v.get('redis_aof_last_write_status'))} (지표로 확인)")
        return [tool_use("run_runbook", {"runbook": "redis-aof-recover", "reason": why})], "tool_use"
    return [text_block(redis_report(alert, seen, v, asked))], "end_turn"


def redis_report(alert, seen, v, asked):
    name = re.search(r"알람: (\S+)", alert).group(1)
    logs = log_lines(seen.get("get_logs:redis", {}))
    short = [ln for ln in logs if "Short write" in ln or "No space" in ln]
    lines = [f"[연습 모드] 헬피-옵스 보고 · {name}", "", "요약",
             f"Redis가 디스크(AOF)에 기록하지 않고 있다(redis_aof_enabled {num(v.get('redis_aof_enabled'))}, "
             f"redis_aof_last_write_status {num(v.get('redis_aof_last_write_status'))}). 지금 Redis가 다시 켜지면 "
             "마지막 기록 뒤의 쓰기를 잃는다.", "",
             "근거",
             f"1. 지표: redis_aof_enabled {num(v.get('redis_aof_enabled'))} · redis_aof_last_write_status "
             f"{num(v.get('redis_aof_last_write_status'))} · redis_memory_used_bytes {num(v.get('redis_memory_used_bytes'))}"
             f" · redis_aof_current_size_bytes {num(v.get('redis_aof_current_size_bytes'))}",
             f"2. Redis 로그(최근 60분): AOF를 끝까지 쓰지 못했거나 자리가 없다는 줄 {len(short)}개"
             + (f", 마지막 줄: {short[-1].split(' ', 1)[1].strip()}" if short else ""), "",
             "원인 가설 (확신: 높음 — AOF가 꺼지고 마지막 쓰기가 실패한 것은 지표로 보았다)",
             "디스크에 자리가 없어 AOF 쓰기가 실패했고, 그 뒤 AOF가 꺼진 상태로 보인다"
             + ("(로그에 그 줄이 있다)." if short else "(로그에는 그 줄이 없어, 꺼진 까닭은 사람이 확인해야 한다).")
             + " 다시 쓰기(rewrite) 설정은 내 도구로 볼 수 없다.", "",
             "사람이 확인할 것",
             "- kubectl exec deploy/redis -- df -h /data",
             "- kubectl exec deploy/redis -- redis-cli config get auto-aof-rewrite-percentage", "",
             "제안하는 조치"]
    if asked and "요청" in asked:
        lines.append(f"- 런북 redis-aof-recover의 승인을 요청했다: 요청 {asked['요청']} ({asked['상태']}). "
                     "승인 창구에서 단계와 위험을 보고 정해 달라. 나는 실행하지 않았다.")
    else:
        lines.append(f"- 런북 요청이 되지 않았다: {asked.get('오류') if asked else '요청하지 않음'}. 사람이 직접 판단해 달라.")
    lines.append("- 그 뒤: redis.yaml의 다시 쓰기 비율을 기본값으로 고친다(런북은 실행 중인 설정만 바꾼다).")
    return "\n".join(lines)


def log_lines(result):
    return [ln for pod in result.get("Pod들", []) for ln in pod.get("로그", [])]


def ops_report(alert, seen, app, errors):
    """읽은 값과 로그 줄로 보고서 틀을 채운다."""
    name = re.search(r"알람: (\S+)", alert).group(1)
    metric = next((r for k, r in seen.items() if k.startswith("get_metrics:")), {}).get("결과") or [{"값": "?"}]
    pods = len(seen[f"get_logs:{app}"].get("Pod들", []))
    kinds = {}
    for ln in errors:
        m = re.search(r'"event": "(\w+)".*?"error": "(\w+)"', ln)
        if m:
            kinds.setdefault(f"{m.group(1)}({m.group(2)})", []).append(ln[11:19])
    total = sum(pod.get("맞는 줄 수", 0) for pod in seen[f"get_logs:{app}"].get("Pod들", []))
    found = (f"ERROR 줄 {total}개, 그 가운데 읽은 끝부분 {len(errors)}줄: "
             + (" · ".join(f"{k} {len(v)}줄(처음 {min(v)} UTC, 마지막 {max(v)} UTC)" for k, v in kinds.items())
                or "종류를 알 수 없음"))
    lines = [f"[연습 모드] 헬피-옵스 보고 · {name}", "",
             "요약"]
    redis = log_lines(seen.get("get_logs:redis", {}))
    short = [ln for ln in redis if "Short write" in ln or "No space" in ln]
    if short:
        lines += [f"{app}의 요청이 오류로 끝나고 있다(알람 식의 지금 값 {metric[0]['값']}). {app}가 대화 기록 보관소(Redis)에 "
                  "쓰지 못해 503으로 답하고 있고, Redis는 AOF 파일(쓰기 기록)을 끝까지 쓰지 못하고 있다.", ""]
    else:
        lines += [f"{app}의 요청이 오류로 끝나고 있다(알람 식의 지금 값 {metric[0]['값']}). 원인은 아직 찾지 못했다.", ""]
    lines += ["근거",
              f"1. 지표: 알람 식의 지금 값 {metric[0]['값']}",
              f"2. {app} 로그(Pod {pods}개, 최근 10분, ERROR): {found}"]
    if redis:
        lines.append(f"3. Redis 로그(최근 10분): AOF를 끝까지 쓰지 못했다는 줄 {len(short)}개"
                     + (f", 마지막 줄: {short[-1].split(' ', 1)[1].strip()}" if short else ""))
    lines.append("")
    if short:
        lines += ["원인 가설 (확신: 중간)",
                  "Redis가 쓰는 디스크가 가득 찼을 가능성이 크다. 'Short write'는 파일을 쓰다가 끝까지 못 쓴 것이고, "
                  "디스크에 자리가 없을 때 흔히 생긴다. 디스크 사용량은 내 도구로 볼 수 없어 확신은 중간이다.", "",
                  "사람이 확인할 것",
                  "- kubectl exec deploy/redis -- df -h /data            (디스크 사용량)",
                  "- kubectl exec deploy/redis -- redis-cli info persistence   (aof_last_write_status가 err인가)", "",
                  "제안하는 조치 (나는 아무것도 바꾸지 않았다)",
                  "- 급하면: AOF를 잠시 끈다(redis-cli config set appendonly no). 쓰기가 바로 살아나지만, 그동안은 디스크에 기록하지 않는다.",
                  "- 그다음: 디스크 자리를 만들고 AOF를 다시 켠 뒤, AOF 다시 쓰기(rewrite) 설정이 꺼져 있지 않은지 본다."]
        asked = next((r for k, r in seen.items() if k.startswith("run_runbook")), None)
        if asked and "요청" in asked:                       # 21장: 런북 승인을 요청했으면 그 번호
            lines.append(f"- 런북 redis-aof-recover의 승인을 요청했다: 요청 {asked['요청']} ({asked['상태']}).")
    else:
        lines += ["원인 가설 (확신: 낮음)", "근거가 모자라 원인을 정하지 못했다.", "",
                  "사람이 확인할 것", f"- kubectl logs -l app={app} --since=10m", "",
                  "제안하는 조치 (나는 아무것도 바꾸지 않았다)", "- 사람이 로그를 더 넓게 본다."]
    return "\n".join(lines)


def text_block(text):
    return {"type": "text", "text": text}


def tool_use(name, args):
    return {"type": "tool_use", "id": f"toolu_fake_{next(ids)}", "name": name, "input": args}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if random.random() < RATE_429:                      # 너무 많이 불렀다: 1초 뒤에 다시 오라
            err = {"type": "error", "error": {"type": "rate_limit_error",
                                              "message": "[연습 모드] 요청이 너무 많습니다"}}
            data = json.dumps(err, ensure_ascii=False).encode()
            self.send_response(429)
            self.send_header("retry-after", "1")
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        time.sleep(DELAY)                                   # Claude가 생각하는 시간 흉내
        blocks, stop = decide(body)
        read, wrote = cache_usage(body)
        usage = {"input_tokens": tokens(body) - read - wrote,
                 "cache_read_input_tokens": read, "cache_creation_input_tokens": wrote,
                 "output_tokens": sum(len(json.dumps(b, ensure_ascii=False)) for b in blocks) // 3}
        msg = {"id": f"msg_fake_{next(ids)}", "type": "message", "role": "assistant",
               "model": body["model"], "content": blocks, "stop_reason": stop,
               "stop_sequence": None, "stop_details": None, "usage": usage}
        if body.get("stream"):
            self.stream(msg)
        else:
            self.reply(200, "application/json", json.dumps(msg).encode())

    def reply(self, code, ctype, data):
        self.send_response(code)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def stream(self, msg):
        """진짜 API와 같은 SSE 이벤트 순서로 조금씩 보낸다."""
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.send_header("connection", "close")
        self.end_headers()

        def send(event, data):
            self.wfile.write(f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode())
            self.wfile.flush()

        head = {**msg, "content": [], "stop_reason": None, "usage": {**msg["usage"], "output_tokens": 1}}
        send("message_start", {"type": "message_start", "message": head})
        for i, b in enumerate(msg["content"]):
            if b["type"] == "text":
                send("content_block_start", {"type": "content_block_start", "index": i,
                                             "content_block": {"type": "text", "text": ""}})
                for k in range(0, len(b["text"]), 12):              # 12글자씩 흘려보낸다
                    send("content_block_delta", {"type": "content_block_delta", "index": i,
                                                 "delta": {"type": "text_delta", "text": b["text"][k:k + 12]}})
                    time.sleep(0.03)
            else:
                send("content_block_start", {"type": "content_block_start", "index": i,
                                             "content_block": {**b, "input": {}}})
                send("content_block_delta", {"type": "content_block_delta", "index": i,
                                             "delta": {"type": "input_json_delta",
                                                       "partial_json": json.dumps(b["input"], ensure_ascii=False)}})
            send("content_block_stop", {"type": "content_block_stop", "index": i})
        send("message_delta", {"type": "message_delta",
                               "delta": {"stop_reason": msg["stop_reason"], "stop_sequence": None},
                               "usage": {"output_tokens": msg["usage"]["output_tokens"]}})
        send("message_stop", {"type": "message_stop"})
        self.close_connection = True


if __name__ == "__main__":
    print(f"가짜 Claude 서버 1.4.0: http://localhost:{PORT} (호출마다 {DELAY}초 대기, "
          f"429 비율 {RATE_429}, 루프 {'켬' if LOOP else '끔'}, 잘 속음 {'켬' if GULLIBLE else '끔'})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
