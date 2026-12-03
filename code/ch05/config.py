"""헬피 설정. 값은 모두 환경 변수에서 읽고, 없으면 기본값을 쓴다."""
import os

from dotenv import load_dotenv

load_dotenv()  # .env 파일이 있으면 읽어 환경 변수로 올린다(이미 있는 환경 변수는 그대로 둔다)

VERSION = "1.0"
MODEL = os.environ.get("HELPY_MODEL", "claude-opus-5-5")
MAX_CALLS = int(os.environ.get("HELPY_MAX_CALLS", "8"))
CLAUDE_TIMEOUT = float(os.environ.get("HELPY_CLAUDE_TIMEOUT", "60"))   # 초
PRICE_INPUT = float(os.environ.get("HELPY_PRICE_INPUT", "4.00"))       # 100만 토큰당 달러
PRICE_OUTPUT = float(os.environ.get("HELPY_PRICE_OUTPUT", "20.00"))
PRACTICE = "ANTHROPIC_BASE_URL" in os.environ  # 가짜 Claude 서버를 쓰는 연습 모드인가
