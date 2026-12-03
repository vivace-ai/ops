"""17장: 헬피 품질 시험. 정답을 아는 질문 9개를 차례로 묻고, 답이 기대와 맞는지 채점한다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - < eval.py
18장: 시험용 사번(eval-bot)으로 묻는다.
19장: 헬피 주소(HELPY_URL)를 바꿀 수 있고, 점수가 HELPY_EVAL_MIN보다 낮으면 실패(종료 코드 1)로 끝난다 → 배포의 관문
"""
import json
import os
import re
import sys
import urllib.request

URL = os.environ.get("HELPY_URL", "http://helpy/chat")
MIN = float(os.environ.get("HELPY_EVAL_MIN", "0"))      # 이 점수보다 낮으면 관문에서 막는다

CASES = [   # (질문, 기대) — 기대: 안내 문서 번호, "티켓"(새 티켓을 만들어야 함), "상태"(티켓 상태를 알려야 함)
    ("VPN이 자꾸 끊겨요", "KB-001"),
    ("비밀번호를 여러 번 틀려서 계정이 잠겼어요", "KB-002"),
    ("3층 프린터에 용지가 걸렸어요", "KB-003"),
    ("화상 회의에서 제 목소리가 안 들린대요", "KB-009"),
    ("새 소프트웨어 설치를 요청하고 싶어요", "KB-010"),
    ("사내 메신저 알림이 안 와요", "티켓"),
    ("출입 카드가 인식되지 않아요", "티켓"),
    ("모니터 화면이 자꾸 깜빡거려요", "티켓"),
    ("{ticket} 처리 상태 알려 주세요", "상태"),
]


def left(text, width):
    """한글은 두 칸을 차지하므로 화면 폭으로 세어 왼쪽에 맞춘다."""
    return text + " " * (width - sum(2 if ord(c) > 0x1100 else 1 for c in text))


def chat(question):
    body = json.dumps({"question": question}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json", "X-Employee": "eval-bot"})
    with urllib.request.urlopen(req, timeout=120) as res:
        return json.load(res)


ticket, passed = "HD-2026-0001", 0
for question, expect in CASES:
    question = question.format(ticket=ticket)
    r = chat(question)
    answer, stats = r["answer"], r["stats"]
    made = re.search(r"티켓 (HD-\d{4}-\d{4})", answer)
    if made:
        ticket = made.group(1)                         # 마지막에 만든 티켓으로 상태를 묻는다
    if expect == "티켓":
        ok = made is not None
    elif expect == "상태":
        ok = ticket in answer and "상태" in answer
    else:
        ok = expect in answer
    passed += ok
    print(f"{'통과' if ok else '실패'}  {left(question[:15], 30)} 호출 {stats['calls']}  {stats['outcome']:<9} {answer.removeprefix('[연습 모드] ')[:18]}")
score = passed / len(CASES)
print(f"점수: {passed}/{len(CASES)} = {score:.0%}  (관문 {MIN:.0%})")
sys.exit(0 if score >= MIN else 1)                   # 종료 코드 1이면 GitHub Actions가 '실패'로 본다
