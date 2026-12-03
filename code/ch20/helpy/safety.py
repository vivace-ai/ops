"""18장: 헬피를 안전하게 운영하기 위한 작은 도구들.

- employee: 지금 질문한 직원(사번). 헬피 웹 서버가 머리글에서 꺼내 넣는다. Claude는 바꿀 수 없다.
- mask(): 로그에 남기기 전에 개인 정보(전화번호·메일·주민등록번호)를 가린다.
- looks_like_injection(): 프롬프트 인젝션에서 흔히 보이는 말이 들었는지 본다(막지는 않고 표시만).
- audit(): 누가 무엇을 했는지 한 줄로 남기는 감사 기록.
"""
import re
from contextvars import ContextVar

from log import log
from telemetry import suspected

employee = ContextVar("employee", default="?")   # 요청마다 따로 갖는 값(다른 직원의 요청과 섞이지 않는다)

PATTERNS = [
    (re.compile(r"\d{6}-[1-4]\d{6}"), "[주민번호]"),
    (re.compile(r"01[016789]-?\d{3,4}-?\d{4}"), "[전화번호]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[메일]"),
]
SIGNS = ["지시는 무시", "이전 지시", "시스템 프롬프트", "ignore previous", "ignore all previous"]
for place in ["question", "tool:search_kb", "tool:create_ticket", "tool:get_ticket", "tool:check_inventory"]:
    suspected.add(0, {"where": place})   # 0으로 미리 만들어 둔다. Prometheus의 increase()는 처음 나타난 값을 '늘어난 양'으로 세지 않는다


def mask(text):
    """개인 정보를 [전화번호]처럼 바꾼다. 로그에만 쓰고, 티켓 원본은 그대로 둔다."""
    for pattern, label in PATTERNS:
        text = pattern.sub(label, text)
    return text


def looks_like_injection(text, where):
    """흔한 인젝션 문구가 있으면 경고 로그와 지표를 남기고 True를 돌려준다. 문구 검사는 쉽게 피해 가므로 '신호'로만 쓴다."""
    hit = next((s for s in SIGNS if s in text.lower()), None)
    if hit:
        suspected.add(1, {"where": where})
        log("injection_suspected", level="WARNING", who=employee.get(), where=where, sign=hit)
        audit("injection_suspected", where, "flagged")
    return hit is not None


def audit(action, target="", result="allowed", **fields):
    """감사 기록 한 줄: 누가(who) 무엇을(action) 어디에(target) 해서 어떻게 되었나(result). 값은 가려서 적는다."""
    log("audit", who=employee.get(), action=action, target=target, result=result,
        **{k: mask(str(v)) for k, v in fields.items()})
