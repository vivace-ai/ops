"""한 줄에 사건 하나를 JSON으로 남기는 로그(헬피의 log.py와 같은 모양, 추적 번호만 뺐다)."""
import json
import logging
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    def format(self, record):
        line = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "level": record.levelname, "event": record.getMessage(),
                **getattr(record, "fields", {})}
        return json.dumps(line, ensure_ascii=False)


logger = logging.getLogger("helpy-ops")
handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
logger.addHandler(handler)
logger.setLevel(logging.INFO)


def log(event, level="INFO", **fields):
    logger.log(getattr(logging, level), event, extra={"fields": fields})
