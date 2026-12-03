import textwrap

from tools import TOOLS, run_tool

print("도구:", ", ".join(t["name"] for t in TOOLS))
tests = [
    ("search_kb", {"query": "VPN이 안 붙어요"}),
    ("create_ticket", {"title": "VPN 접속 실패", "detail": "앱을 업데이트해도 안 됨",
                       "priority": "P2"}),
    ("get_ticket", {"ticket_id": "HD-2026-0001"}),
    ("check_inventory", {"item": "태블릿"}),
]
for name, args in tests:
    result = run_tool(name, args)                 # Claude가 받게 될 글자(JSON) 그대로
    print(f"\n▶ {name}")
    for line in textwrap.wrap(result, 40):
        print("  " + line)
