"""대화 기록과 티켓을 Redis에 둔다. 헬피 상자를 지우고 새로 띄워도 그대로 남는다."""
import json

import redis.asyncio as redis

import config

r = redis.from_url(config.REDIS_URL, decode_responses=True)


async def load_session(sid):
    data = await r.get(f"session:{sid}")
    return json.loads(data) if data else []


async def save_session(sid, messages):
    data = json.dumps(messages, ensure_ascii=False)
    await r.set(f"session:{sid}", data, ex=config.SESSION_TTL)   # 보관 시간이 지나면 지워짐
