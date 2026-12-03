# 연습용 가짜 Claude 이미지 (10장: 클라우드에서도 요금 없이 연습하려고 상자에 담았다)
FROM python:3.12-slim
RUN useradd --create-home --uid 10001 fake
COPY fake_claude.py /app/fake_claude.py
USER fake
EXPOSE 9000
CMD ["python", "/app/fake_claude.py"]
