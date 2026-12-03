"""20장: 헬피-옵스가 쓴 마지막 보고서를 가져와 찍는다 (표준 라이브러리만 쓴다).
실행: kubectl exec -i deploy/fake-claude -- python - < report.py
"""
import urllib.request

print(urllib.request.urlopen("http://helpy-ops/reports/latest", timeout=10).read().decode())
