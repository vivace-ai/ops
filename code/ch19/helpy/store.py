"""대화 기록과 티켓을 Redis에 둔다. 헬피 상자를 지우고 새로 띄워도 그대로 남는다.
18장: 대화 기록 열쇠에 사번을 넣어, 남의 대화 번호(session_id)를 알아도 그 대화를 꺼낼 수 없게 했다.
직원 한 명이 1분에 묻는 수를 센다."""
import time

import json

import redis.asyncio as redis

import config

r = redis.from_url(config.REDIS_URL, decode_responses=True)


async def load_session(who, sid):
    data = await r.get(f"session:{who}:{sid}")
    return json.loads(data) if data else []


async def save_session(who, sid, messages):
    data = json.dumps(messages, ensure_ascii=False)
    await r.set(f"session:{who}:{sid}", data, ex=config.SESSION_TTL)   # 보관 시간이 지나면 지워짐


async def count_request(who):
    """이 직원이 이번 1분 동안 몇 번째로 묻는지 돌려준다. 1분이 지나면 열쇠가 저절로 지워진다."""
    key = f"rate:{who}:{int(time.time() // 60)}"
    n = await r.incr(key)
    if n == 1:
        await r.expire(key, 120)
    return n
