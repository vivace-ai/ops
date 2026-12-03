from helpy import MODEL, ask

print(f"헬피 0.9 ({MODEL}) · 끝내려면 아무것도 쓰지 않고 Enter")
history = []
while True:
    question = input("\n나> ").strip()
    if not question:
        break
    answer, history, s = ask(question, history)
    print(f"\n헬피> {answer}")
    print(f"  └ Claude {s['calls']}번 · 도구 {', '.join(s['tools']) or '없음'}"
          f" · 토큰 {s['input']:,}+{s['output']:,} · {s['seconds']:.1f}초 · ${s['dollars']:.4f}")
