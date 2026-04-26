import urllib3
from dotenv import load_dotenv
__author__ = "junghun.lee"
load_dotenv()
urllib3.disable_warnings()

# ✅ config_loader에서 공통 설정 임포트
from config_loader import api_get, BASE_URL, PROJECT_ID

# ══════════════════════════════════════════════
# 프로젝트 사용자 목록 조회
# ══════════════════════════════════════════════
print("\n" + "="*50)
print("  👤 TestRail 사용자 목록 조회")
print("="*50)
print(f"\n  URL        : {BASE_URL}")
print(f"  PROJECT_ID : {PROJECT_ID}")
print()

data  = api_get(f"get_users/{PROJECT_ID}")
users = data.get("users", [])

if users:
    print(f"  총 {len(users)}명\n")
    print(f"  {'ID':<6} {'이름':<25} {'이메일':<40} {'활성'}")
    print('─'*75)
    for u in users:
        active = "✅" if u.get("is_active") else "❌"
        print(f"  [{u['id']}]  {u['name']:<25} {u['email']:<40} {active}")
else:
    print("  ⚠️ 데이터 없음 또는 오류:")
    print(f"  {data}")

print("\n✅ 조회 완료")