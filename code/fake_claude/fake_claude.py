"""연습용 가짜 Claude 서버 — 요금 없이 헬피를 띄우고 시험하기 위한 도구.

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
"""
import itertools
import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DELAY = float(os.environ.get("FAKE_DELAY", "1.0"))
PORT = int(os.environ.get("FAKE_PORT", "9000"))
ids = itertools.count(1)


def decide(body):
    """대화 기록을 보고 다음에 할 일을 정한다 → (블록 목록, stop_reason)"""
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
    if asked["name"] == "search_kb":
        args = {"title": question[:20], "detail": question, "priority": "P3"}
        return [tool_use("create_ticket", args)], "tool_use"
    if asked["name"] == "create_ticket" and "티켓" in data:
        return [text_block(f"[연습 모드] 티켓 {data['티켓']}을 만들었습니다. "
                           f"처리 기한은 {data['처리 기한']}입니다.")], "end_turn"
    if asked["name"] == "get_ticket" and "상태" in data:
        return [text_block(f"[연습 모드] {data['티켓']}은 지금 '{data['상태']}' 상태입니다.")], "end_turn"
    return [text_block(f"[연습 모드] 결과: {json.dumps(data, ensure_ascii=False)}")], "end_turn"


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
        time.sleep(DELAY)                                   # Claude가 생각하는 시간 흉내
        blocks, stop = decide(body)
        usage = {"input_tokens": len(json.dumps(body, ensure_ascii=False)) // 3,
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

        head = {**msg, "content": [], "stop_reason": None,
                "usage": {"input_tokens": msg["usage"]["input_tokens"], "output_tokens": 1}}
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
    print(f"가짜 Claude 서버: http://localhost:{PORT} (호출마다 {DELAY}초 대기)", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
