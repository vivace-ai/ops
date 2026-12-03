# 헬피 1.0.0 이미지 설계도 (7장: 이름표 · 관리자가 아닌 사용자 · 건강 검진)
FROM python:3.12-slim
LABEL org.opencontainers.image.title="helpy" \
      org.opencontainers.image.version="1.0.0"

RUN useradd --create-home --uid 10001 helpy
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt

COPY . .
USER helpy

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
