"""지금 이 프로그램이 어떤 실행 환경 위에서 돌고 있는지 알려 준다."""
import importlib.util
import os
import platform

print("파이썬    :", platform.python_version())
print("운영 체제 :", platform.system(), platform.release())
print("CPU 종류  :", platform.machine())
print("프로세스  :", os.getpid(), "번")
print("관리자?   :", "예 (root)" if os.getuid() == 0 else "아니오")
print("fastapi   :", "설치됨" if importlib.util.find_spec("fastapi") else "없음")
print("API 키    :", "설정됨" if os.environ.get("ANTHROPIC_API_KEY") else "없음")
