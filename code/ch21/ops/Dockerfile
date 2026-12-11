# 20장: 헬피-옵스 이미지 설계도 (헬피와 같은 베이스 이미지, 같은 사용자 번호). 21장: 2.0.0
FROM python:3.12-slim
LABEL org.opencontainers.image.title="helpy-ops" \
      org.opencontainers.image.version="2.0.0"

RUN useradd --create-home --uid 10001 ops
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt

COPY . .
USER ops

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
