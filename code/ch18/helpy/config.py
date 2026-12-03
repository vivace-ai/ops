"""헬피 설정. 값은 모두 환경 변수에서 읽고, 없으면 기본값을 쓴다."""
import os
import socket

from dotenv import load_dotenv

load_dotenv()  # .env 파일이 있으면 읽어 환경 변수로 올린다(이미 있는 환경 변수는 그대로 둔다)

VERSION = "3.3.0"
HOST = socket.gethostname()  # 이 헬피가 도는 곳의 이름 (쿠버네티스에서는 Pod 이름)
MODEL = os.environ.get("HELPY_MODEL", "claude-opus-5-5")
MAX_CALLS = int(os.environ.get("HELPY_MAX_CALLS", "8"))
CLAUDE_TIMEOUT = float(os.environ.get("HELPY_CLAUDE_TIMEOUT", "60"))   # 초
CLAUDE_RETRIES = int(os.environ.get("HELPY_CLAUDE_RETRIES", "2"))      # 17장: SDK가 다시 부르는 횟수
TOKEN_BUDGET = int(os.environ.get("HELPY_TOKEN_BUDGET", "20000"))      # 17장: 질문 하나에 쓸 토큰 상한
CACHE = os.environ.get("HELPY_CACHE", "on") == "on"                   # 17장: 프롬프트 캐싱
PRICE_INPUT = float(os.environ.get("HELPY_PRICE_INPUT", "4.00"))       # 100만 토큰당 달러
PRICE_CACHE_WRITE = float(os.environ.get("HELPY_PRICE_CACHE_WRITE", "5.00"))   # 17장: 5분 캐시 쓰기
PRICE_CACHE_READ = float(os.environ.get("HELPY_PRICE_CACHE_READ", "0.20"))     # 17장: 캐시 읽기
PRICE_OUTPUT = float(os.environ.get("HELPY_PRICE_OUTPUT", "20.00"))
PRACTICE = "ANTHROPIC_BASE_URL" in os.environ  # 가짜 Claude 서버를 쓰는 연습 모드인가
IT_STAFF = set(os.environ.get("HELPY_IT_STAFF", "it01,it02").split(","))   # 18장: 남의 티켓도 볼 수 있는 사번
RATE_LIMIT = int(os.environ.get("HELPY_RATE_LIMIT", "30"))             # 18장: 직원 한 명이 1분에 물을 수 있는 수

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")    # 대화 기록·티켓 보관소
SESSION_TTL = int(os.environ.get("HELPY_SESSION_TTL", "86400"))        # 대화 기록 보관 시간(초)
KB_PATH = os.environ.get("HELPY_KB_PATH", "kb/kb.json")                # 안내 문서 파일
