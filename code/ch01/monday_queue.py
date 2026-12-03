ANSWER_SEC = 6                            # 헬피가 문의 하나에 답하는 데 걸리는 시간(초)
arrivals = [i * 1.5 for i in range(40)]   # 월요일 9시부터 1.5초마다 문의 하나, 모두 40건

def simulate(helpers):
    free_at = [0.0] * helpers             # 헬피마다 손이 비는 시각
    waits = []
    for t in arrivals:
        k = free_at.index(min(free_at))   # 가장 먼저 손이 비는 헬피에게 배정
        start = max(t, free_at[k])
        waits.append(start - t)
        free_at[k] = start + ANSWER_SEC
    return waits

for n in (1, 2, 4):
    w = simulate(n)
    print(f"헬피 {n}명: 평균 대기 {sum(w) / len(w):5.1f}초 · 가장 긴 대기 {max(w):5.1f}초")
