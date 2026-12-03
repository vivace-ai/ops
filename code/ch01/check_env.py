import os
import shutil
import sys

ok = sys.version_info >= (3, 12)
print(f"파이썬 {sys.version.split()[0]}:", "준비됨" if ok else "3.12 이상 필요")
key = os.environ.get("ANTHROPIC_API_KEY")
print("API 키:", "설정됨" if key else "아직 없음 → 1.10절")

later = {"docker": "4장", "kubectl": "13장", "kind": "13장", "aws": "8장"}
for tool, chapter in later.items():
    found = shutil.which(tool)
    print(f"{tool:8}", "설치됨" if found else f"아직 없음 → {chapter}에서 설치")
