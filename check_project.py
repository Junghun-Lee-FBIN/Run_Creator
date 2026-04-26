import urllib3
from dotenv import load_dotenv

load_dotenv()
urllib3.disable_warnings()

# ✅ config_loader에서 공통 설정 임포트
from config_loader import api_get, BASE_URL, PROJECT_ID

def print_divider(title: str):
    print(f"\n{'='*50}")
    print(f"  {title}")
    print('='*50)

# ── 현재 연결 정보 출력 ──────────────────────────
print("\n" + "="*50)
print("  🔌 TestRail 연결 정보")
print("="*50)
print(f"  URL        : {BASE_URL}")
print(f"  PROJECT_ID : {PROJECT_ID}")

# ── 1. Suites ──────────────────────────────────────
print_divider("📁 Test Suites")
response = api_get(f"get_suites/{PROJECT_ID}")
suites   = response.get("suites", [])
if suites:
    for s in suites:
        print(f"  [{s['id']}] {s['name']}")
else:
    print("  데이터 없음")

# ── 2. Milestones ───────────────────────────────────
print_divider("🏁 Milestones")
milestones = api_get(f"get_milestones/{PROJECT_ID}")
ms_list    = milestones.get("milestones", [])
if ms_list:
    for m in ms_list:
        status = '✅' if m.get('is_completed') else '🔄'
        print(f"  [{m['id']}] {m['name']}  (완료: {status})")
        for sub in m.get("milestones", []):
            print(f"    └── [{sub['id']}] {sub['name']}")
else:
    print("  데이터 없음")

# ── 3. Configurations ───────────────────────────────
print_divider("⚙️ Configurations")
configs = api_get(f"get_configs/{PROJECT_ID}")
if isinstance(configs, list) and configs:
    for g in configs:
        print(f"  [Group] {g['name']}  (ID: {g['id']})")
        for c in g["configs"]:
            print(f"    ├── {c['name']}  (ID: {c['id']})")
else:
    print("  데이터 없음")

# ── 4. Test Plans ───────────────────────────────────
print_divider("📋 Test Plans (최근 20개)")
plans     = api_get(f"get_plans/{PROJECT_ID}&limit=20")
plan_list = plans.get("plans", [])
if plan_list:
    for p in plan_list:
        passed   = p.get("passed_count",   0)
        failed   = p.get("failed_count",   0)
        blocked  = p.get("blocked_count",  0)
        untested = p.get("untested_count", 0)
        total    = passed + failed + blocked + untested
        print(f"  [{p['id']}] {p['name']}  (총 {total}개)")
        print(f"         ✅ {passed}  ❌ {failed}  ⛔ {blocked}  ⬜ {untested}")
else:
    print("  데이터 없음")

# ── 5. Users ────────────────────────────────────────
print_divider("👤 Users")
user_res  = api_get(f"get_users/{PROJECT_ID}")
all_users = user_res.get("users", [])
if all_users:
    for u in all_users:
        active = "✅" if u.get("is_active") else "❌"
        print(f"  [{u['id']}] {u['name']:<20} {u['email']:<35} {active}")
else:
    print("  데이터 없음")

print("\n✅ 조회 완료")