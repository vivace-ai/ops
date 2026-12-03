"""11장: AWS 가격 API에서 배포 방법별 단가를 꺼낸다 (조회만, 요금 없음).
실행: python3 prices.py   (AWS CLI 로그인 필요. 가격 API는 us-east-1 주소로 묻는다)
"""
import json
import subprocess

REGION = "ap-southeast-2"          # 단가를 알고 싶은 리전 (이 책은 시드니)

# (보여 줄 이름, 서비스 코드, 거를 조건, 고를 사용량 이름에 들어간 글자)
ITEMS = [
    ("EC2 t4g.small (arm64)", "AmazonEC2",
     {"instanceType": "t4g.small", "operatingSystem": "Linux", "tenancy": "Shared",
      "preInstalledSw": "NA", "capacitystatus": "Used"}, ""),
    ("EC2 t3.small (amd64)", "AmazonEC2",
     {"instanceType": "t3.small", "operatingSystem": "Linux", "tenancy": "Shared",
      "preInstalledSw": "NA", "capacitystatus": "Used"}, ""),
    ("Lambda 실행 (GB-초)", "AWSLambda", {"group": "AWS-Lambda-Duration"}, "Tier-1"),
    ("Lambda 요청 (1건)", "AWSLambda", {"group": "AWS-Lambda-Requests"}, ""),
    ("AgentCore vCPU (v2)", "AmazonBedrockAgentCore", {}, "Consumption-based:vCPU-v2"),
    ("AgentCore 메모리 (v2)", "AmazonBedrockAgentCore", {}, "Consumption-based:Memory-v2"),
]


def pad(s, width):
    """한글은 두 칸을 차지하므로, 보이는 너비를 맞춰 공백을 붙인다."""
    return s + " " * (width - sum(2 if ord(c) > 0x1100 else 1 for c in s))


def ask(code, filters):
    """가격 API에 묻고, 상품 목록(JSON)을 돌려준다."""
    cmd = ["aws", "pricing", "get-products", "--region", "us-east-1",
           "--service-code", code, "--output", "json", "--filters",
           f"Type=TERM_MATCH,Field=regionCode,Value={REGION}"]
    cmd += [f"Type=TERM_MATCH,Field={k},Value={v}" for k, v in filters.items()]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    return [json.loads(p) for p in json.loads(out)["PriceList"]]


for label, code, filters, pick in ITEMS:
    for product in ask(code, filters):
        for term in product["terms"].get("OnDemand", {}).values():
            for dim in term["priceDimensions"].values():
                if pick in dim["description"] or pick in product["product"]["attributes"].get("usagetype", ""):
                    usd = float(dim["pricePerUnit"]["USD"])
                    print(f"{pad(label, 22)} {usd:>12.10f} 달러 / {dim['unit']}")
