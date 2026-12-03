PRICE = {"input": 4.00, "output": 20.00}      # Claude Opus 5.5, 100만 토큰당 달러
calls = [(1900, 60), (2300, 90), (2500, 150)]  # 문의 하나에 Claude 3번: (입력, 출력) 토큰
WON = 1400                                     # 1달러를 1,400원으로 어림

inp = sum(i for i, o in calls)
out = sum(o for i, o in calls)
cost_in = inp * PRICE["input"] / 1_000_000
cost_out = out * PRICE["output"] / 1_000_000
one = cost_in + cost_out
print(f"문의 1건: 입력 {inp:,} + 출력 {out:,} 토큰")
print(f"  ${cost_in:.4f} + ${cost_out:.4f} = ${one:.4f} (약 {one * WON:.0f}원)")
print(f"  요금의 {cost_in / one:.0%}가 입력 토큰에서 나온다")
for label, n in [("하루 120건", 120), ("한 달 2,400건", 2400)]:
    print(f"{label}: ${one * n:,.2f} (약 {one * n * WON:,.0f}원)")
