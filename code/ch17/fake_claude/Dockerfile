# 연습용 가짜 Claude 이미지 1.1.0 (17장: 429·캐시·고장 난 루프 흉내를 더했다. 10장의 1.0.0과 같은 방식으로 만든다)
FROM python:3.12-slim
RUN useradd --create-home --uid 10001 fake
COPY fake_claude.py /app/fake_claude.py
USER fake
EXPOSE 9000
CMD ["python", "/app/fake_claude.py"]
