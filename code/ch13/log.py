"""한 줄에 사건 하나를 JSON으로 남기는 로그."""
import json
import logging
import os
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    def format(self, record):
        line = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "level": record.levelname, "event": record.getMessage(),
                **getattr(record, "fields", {})}
        return json.dumps(line, ensure_ascii=False)


logger = logging.getLogger("helpy")
handler = logging.StreamHandler(sys.stdout)       # 파일이 아니라 화면(표준 출력)으로 낸다
handler.setFormatter(JsonFormatter())
logger.addHandler(handler)
logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))


def log(event, level="INFO", **fields):
    logger.log(getattr(logging, level), event, extra={"fields": fields})
