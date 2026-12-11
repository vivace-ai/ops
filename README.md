# AI 에이전트 배포·운영 완전 정복 — 예제 코드

『AI 에이전트 배포·운영 완전 정복』(김영희 지음, 완전 정복 시리즈)의 예제 코드입니다. 부제는 「에이전트 하나로 익히는 도커·쿠버네티스·AWS와 AIOps」입니다.

- 책 전체가 별숲 컴퍼니의 IT 헬프데스크 에이전트 **헬피** 하나를 노트북의 데모(0.9)에서 헬피 5.0까지 키웁니다.
- 책에 실린 '실행 결과'는 모두 저자가 2026년 11월에 이 코드를 그대로 돌려 나온 것입니다.
- 예제의 회사, 사람, 사건은 모두 지어낸 것입니다.

## 받기

- 이 페이지의 초록색 **Code** 단추 → **Download ZIP**을 누른 뒤 압축을 풉니다.
- 또는 `git clone https://github.com/vivace-ai/ops.git`

## 실행하기

책의 명령은 저장소 맨 위 폴더(`ops`)에서 시작해 그 장의 폴더로 들어가 실행합니다. 어느 폴더에서 실행하는지는 각 절의 첫머리에 적혀 있습니다.

```text
cd code/ch03
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

- **연습 모드(요금 없음)** — `code/fake_claude/fake_claude.py`는 진짜 Claude API와 같은 모양으로 답하는 가짜 서버입니다. `ANTHROPIC_BASE_URL`을 이 서버로 두면 API 키와 요금 없이 헬피와 모든 장치가 실제로 돕니다(3장). 17장부터는 장마다 그 장의 가짜 Claude가 `fake_claude/` 폴더에 들어 있습니다.
- **진짜 Claude** — `.env.example`을 `.env`로 복사해 키를 넣고, 연습 모드 주소 줄을 지웁니다. `.env`는 이 저장소에 올라가지 않도록 막아 두었습니다. 키를 코드나 화면에 남기지 마세요.
- **AWS를 쓰는 장(8~11, 15·16·19장)** — 여러분의 AWS 계정에 실제 자원을 만들며, 9·10·15·16·19장은 요금이 나올 수 있습니다. 시작하기 전에 8장의 예산 알람부터 걸고, 장이 끝나면 '치우기'를 꼭 따라 하세요. 책 전체의 비용과 치우기 점검표는 부록 D에 있습니다. 파일 안의 `ap-southeast-2`(시드니)와 `ACCOUNT_ID` 같은 자리는 여러분의 값으로 바꿉니다.
- **19장** — `code/ch19`는 여러분의 GitHub 연습 저장소에 따로 올려 쓰는 폴더입니다. 이 저장소 안에서는 워크플로가 돌지 않습니다.

## 준비할 도구

책은 맥(애플 실리콘)을 기준으로 하며, 도구는 처음 필요한 장에서 설치합니다. 저자가 쓴 판과 윈도(WSL2)에서 준비하는 방법은 책의 부록 C에 있습니다.

| 도구 | 처음 쓰는 장 |
|---|---|
| 파이썬 3.12 | 1장 |
| Docker Desktop | 4장 |
| AWS CLI | 8장 |
| kind, kubectl | 13장 |
| cloud-provider-kind | 14장 |
| eksctl | 15장 |
| gh, Node.js(CDK 명령 도구) | 19장 |

## 장별 예제

| 장 | 제목 | 주요 파일 |
|---|---|---|
| 1 | 노트북에서는 되는데요? | `monday_queue.py`, `check_env.py` |
| 2 | 헬피 다시 만나기 | `hello_claude.py`, `try_tools.py`, `chat.py`, `cost_check.py` |
| 3 | 에이전트를 웹 서비스로 | `app.py`(FastAPI), `load_test.py`, `.env.example` |
| 4 | 컨테이너란 무엇인가 | `where_am_i.py` |
| 5 | Dockerfile로 헬피 포장하기 | `Dockerfile`, `.dockerignore` |
| 6 | compose로 함께 띄우기 | `compose.yaml`, `store.py`(Redis) |
| 7 | 좋은 이미지 만들기 | `Dockerfile`, `Dockerfile.multistage` |
| 8 | 클라우드 시작하기 | `budget.json`, `notifications.json` |
| 9 | IAM: 사원증과 출입 권한 | `trust-ecs-tasks.json`, `read-helpy-secret.json` |
| 10 | 헬피의 첫 주소 | `task-definition.json`, `Dockerfile` |
| 11 | 배포 방법 고르기 | `prices.py`, `cost_compare.py` |
| 12 | 왜 쿠버네티스인가 | `keeper.py`, `desired.json` |
| 13 | 내 노트북에 지원 센터 차리기 | `kind-config.yaml`, `k8s/`, `ask.py` |
| 14 | 설정·비밀·건강 검진 | `k8s/`(ConfigMap·Secret·probe·Gateway), `oops/` |
| 15 | 늘리고 바꾸고 되돌리기 | `k8s/hpa.yaml`, `rush.py`, `stream.py`, `eks/cluster.yaml` |
| 16 | 보이게 만들기: 로그·지표·추적 | `helpy/telemetry.py`, `k8s/observe/`, `board.py`, `to_cloudwatch.py` |
| 17 | LLM 운영의 네 가지 숫자 | `eval.py`, `alerts.py`, `fake_claude/` |
| 18 | 안전하게 운영하기 | `helpy/safety.py`, `k8s/` |
| 19 | 자동으로 배포하기: CI/CD | `.github/workflows/ci.yml`, `tests/`, `aws/`, `cdk/`, `docs/` |
| 20 | 헬피-옵스: 알람을 읽는 에이전트 | `ops/`(헬피-옵스 1.0.0), `k8s/observe/alertmanager.yaml`, `staff.py` |
| 21 | 승인받고 조치하기, 그리고 완성 | `runbook/`(런북 실행기), `ops/`(헬피-옵스 2.0.0), `promq.py` |

`fake_claude/`는 3~16장에서 쓰는 연습용 가짜 Claude 서버입니다. 13장부터 장의 폴더 안의 `k8s/`는 쿠버네티스 문서, `helpy/`는 그 장의 헬피 코드입니다.
