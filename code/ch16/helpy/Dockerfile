# 헬피 3.1.0 이미지 설계도 (16장: 13장과 같다. OpenTelemetry 패키지가 requirements.txt에 늘었다)
FROM python:3.12-slim
LABEL org.opencontainers.image.title="helpy" \
      org.opencontainers.image.version="3.1.0"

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
