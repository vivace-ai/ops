# 21장: 헬피 런북 실행기 1.0.0 이미지 설계도. 런북의 명령을 실행하려고 kubectl을 함께 넣는다
FROM python:3.12-slim
LABEL org.opencontainers.image.title="helpy-runbook" \
      org.opencontainers.image.version="1.0.0"

COPY --from=registry.k8s.io/kubectl:v1.37.1 /bin/kubectl /usr/local/bin/kubectl
RUN useradd --create-home --uid 10001 runbook
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --root-user-action=ignore -r requirements.txt

COPY . .
USER runbook

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
