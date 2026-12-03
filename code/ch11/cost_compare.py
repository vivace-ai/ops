"""11장: 배포 방법별 한 달 요금 어림 (시드니, 2026년 11월 단가). 실행: python3 cost_compare.py

어림값이다. 데이터 전송, 로그, 무료 사용량, 대화 상태를 둘 곳(Redis 등)의 요금은 넣지 않았다.
"""
HOURS = 730                      # 한 달은 약 730시간
DAYS = 20                        # 문의가 들어오는 날 (1장의 어림: 한 달 20일)

# 시드니 단가 (달러). EC2·Lambda·AgentCore는 prices.py로 꺼낸 값, Fargate·ALB·IPv4는 10장의 값
EC2_T4G = 0.0212                 # t4g.small 시간당
FG_VCPU, FG_GB = 0.04856, 0.00532   # Fargate vCPU·메모리 GB 시간당
ALB, IPV4 = 0.0252, 0.005        # 로드밸런서, 공인 IPv4 주소 하나 시간당
LAMBDA_GBS, LAMBDA_REQ = 0.0000166667, 0.0000002   # Lambda GB-초당, 요청 1건당
AC_VCPU, AC_GB = 0.1276, 0.0169  # AgentCore Runtime v2 vCPU·메모리 GB 시간당

# 헬피 요청 하나 (2장의 8.4초, 11.4절에서 잰 CPU·메모리)
SECONDS = 8.4                    # 요청 하나가 끝날 때까지 (대부분 Claude를 기다리는 시간)
CPU_SEC = 0.038                  # 그동안 헬피가 실제로 CPU를 쓴 시간 (11.4절: 38ms)
MEM_GB = 0.128                   # 헬피 메모리 약 98MiB → AgentCore의 최소 청구 128MB로 센다
LAMBDA_MEM_GB = 0.5              # Lambda 함수에 줄 메모리 (512MB)
AC_IDLE = 120                    # AgentCore v2가 쉬는 메모리를 거둬 가기까지 (초)
CLAUDE = 0.0328                  # 문의 1건의 Claude 요금 (2장의 어림)


def pad(s, width):
    """한글은 두 칸을 차지하므로, 보이는 너비를 맞춰 공백을 붙인다."""
    return s + " " * (width - sum(2 if ord(c) > 0x1100 else 1 for c in s))


def monthly(per_day):
    n = per_day * DAYS                                       # 한 달 요청 수
    return {
        "EC2 1대": (EC2_T4G + IPV4) * HOURS,
        "ECS (10장 구성)": (2 * (0.5 * FG_VCPU + 1 * FG_GB) + ALB + 4 * IPV4) * HOURS,
        "ECS Express 기본": ((1 * FG_VCPU + 2 * FG_GB) + ALB + 3 * IPV4) * HOURS,
        "Lambda": n * (SECONDS * LAMBDA_MEM_GB * LAMBDA_GBS + LAMBDA_REQ),
        "AgentCore": n * (CPU_SEC * AC_VCPU + (SECONDS + AC_IDLE) * MEM_GB * AC_GB) / 3600,
        "(Claude 토큰)": n * CLAUDE,
    }


rows = [120, 1_200, 12_000]      # 하루 문의: 별숲 지금, 10배, 100배
print(pad("하루 문의", 18) + "".join(f"{r:>11,}건" for r in rows))
for name in monthly(1):
    print(pad(name, 18) + "".join(f"{monthly(r)[name]:>11.2f}$" for r in rows))
