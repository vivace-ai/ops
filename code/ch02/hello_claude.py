import anthropic

client = anthropic.Anthropic()          # 환경 변수 ANTHROPIC_API_KEY를 알아서 읽는다
response = client.messages.create(
    model="claude-opus-5-5",
    max_tokens=1024,
    messages=[{"role": "user", "content": "VPN이 안 붙을 때 먼저 확인할 것 세 가지만 알려 줘."}],
)
for block in response.content:
    print(f"[{block.type}]", block.text if block.type == "text" else "")
print("stop_reason:", response.stop_reason)
print("토큰:", response.usage.input_tokens, "입력 /", response.usage.output_tokens, "출력")
