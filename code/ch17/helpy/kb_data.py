"""안내 문서와 장비 재고를 파일(kb/kb.json)에서 읽는다.

2장에서는 파이썬 파일 안에 적어 두었지만, 6장부터는 코드 밖의 파일로 꺼냈다.
IT지원팀이 문서를 고쳐도 이미지를 다시 만들 필요가 없다(compose에서 폴더째 빌려준다).
"""
import json

import config

with open(config.KB_PATH, encoding="utf-8") as f:
    data = json.load(f)

KB = data["documents"]
INVENTORY = data["inventory"]
