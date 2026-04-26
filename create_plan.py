import requests
import os
import urllib3
from dotenv import load_dotenv

__author__ = "junghun.lee"

load_dotenv()
urllib3.disable_warnings()

from config_loader import (
    load_configurations,
    load_field_map_auto,
    load_target_users,
    api_get,
    BASE_URL,
    AUTH,
    PROJECT_ID
)

# ══════════════════════════════════════════════
# Assign To 대상 이메일 목록
# ══════════════════════════════════════════════
TARGET_EMAILS = [
    "Ahjin.Choi@fbin.com",
    "danny.lee@fbin.com",
    "hyunjae.lee@fbin.com",
    "jacky.shim@fbin.com",
    "junghun.lee@fbin.com",
    "tran.phan@august.com",
    "vu.thanhtrinh@august.com",
]

def api_post(endpoint, payload):
    res = requests.post(
        f"{BASE_URL}/index.php?/api/v2/{endpoint}",
        auth=AUTH, verify=False, json=payload
    )
    return res.json()

def select_items(items, id_key, name_key, label):
    print(f"\n{'─'*40}")
    print(f"  {label} 목록")
    print('─'*40)
    for i, item in enumerate(items):
        print(f"  [{i+1}] {item[name_key]}  (ID: {item[id_key]})")
    print("\n  선택 방법: 번호를 쉼표로 구분 입력 (예: 1,2,3)")
    print("  전체 선택: all")
    user_input = input("  선택 >> ").strip()

    if user_input.lower() == "all":
        return items

    selected = []
    for idx in user_input.split(","):
        idx = idx.strip()
        if idx.isdigit() and 1 <= int(idx) <= len(items):
            selected.append(items[int(idx) - 1])
    return selected

def select_filter(mapping: dict, label: str):
    print(f"\n{'─'*40}")
    print(f"  {label} 선택")
    print('─'*40)

    if not mapping:
        print("  ⚠️ 옵션 목록 없음 → 자동으로 skip 처리")
        return None

    items = list(mapping.items())
    for i, (k, v) in enumerate(items):
        print(f"  [{i+1}] {v}  (ID: {k})")
    print("\n  선택 방법: 번호를 쉼표로 구분 입력 (예: 1,3)")
    print("  전체 선택: all  /  필터 없음: skip")
    user_input = input("  선택 >> ").strip().lower()

    if user_input == "all":
        return list(mapping.keys())
    if user_input == "skip":
        return None

    selected_ids = []
    for idx in user_input.split(","):
        idx = idx.strip()
        if idx.isdigit() and 1 <= int(idx) <= len(items):
            selected_ids.append(items[int(idx) - 1][0])
    return selected_ids if selected_ids else None

# ══════════════════════════════════════════════
# 시작 — 동적 데이터 로딩
# ══════════════════════════════════════════════
print("\n" + "="*50)
print("  🚀 TestRail Test Plan 관리기")
print("="*50)
print("\n  ⏳ 프로젝트 설정 로딩 중...")

MODEL_MAP, model_sname = load_field_map_auto("model")
TYPE_MAP,  type_sname  = load_field_map_auto("lock")
if not TYPE_MAP:
    TYPE_MAP, type_sname = load_field_map_auto("type")

MODE_MAP,  mode_sname  = load_field_map_auto("operating")
if not MODE_MAP:
    MODE_MAP, mode_sname = load_field_map_auto("mode")

target_users = load_target_users(TARGET_EMAILS)

print("  ✅ 로딩 완료")
print(f"     Model         : {list(MODEL_MAP.values()) if MODEL_MAP else '⚠️ 없음'}")
print(f"     LockType      : {list(TYPE_MAP.values())  if TYPE_MAP  else '⚠️ 없음'}")
print(f"     OperatingMode : {list(MODE_MAP.values())  if MODE_MAP  else '⚠️ 없음'}")

# ══════════════════════════════════════════════
# STEP 0. Milestone 선택
# ══════════════════════════════════════════════
ms_data     = api_get(f"get_milestones/{PROJECT_ID}")
ms_list     = ms_data.get("milestones", [])
selected_ms = select_items(ms_list, "id", "name", "🏁 Milestone")

if not selected_ms:
    print("  ⚠️ Milestone을 선택하지 않았습니다. 종료합니다.")
    exit()

parent_ms      = selected_ms[0]
milestone_id   = parent_ms["id"]
milestone_name = parent_ms["name"]
print(f"\n  ✅ 선택된 Milestone: [{milestone_id}] {milestone_name}")

# ── Sub-Milestone 확인 ──────────────────────────
sub_milestones = parent_ms.get("milestones", [])

if sub_milestones:
    print(f"\n{'─'*40}")
    print("  Sub-Milestone 선택")
    print('─'*40)
    for i, sub in enumerate(sub_milestones):
        status = '✅' if sub.get('is_completed') else '🔄'
        print(f"  [{i+1}] {sub['name']}  (ID: {sub['id']})  {status}")
    print(f"  [{len(sub_milestones)+1}] Sub-Milestone 없이 진행")

    print("\n  선택 방법: 번호 1개만 입력")
    sub_input = input("  선택 >> ").strip()

    if sub_input.isdigit() and 1 <= int(sub_input) <= len(sub_milestones):
        selected_sub   = sub_milestones[int(sub_input) - 1]
        milestone_id   = selected_sub["id"]
        milestone_name = selected_sub["name"]
        print(f"\n  ✅ 선택된 Sub-Milestone: [{milestone_id}] {milestone_name}")
    else:
        print(f"\n  ✅ Sub-Milestone 없이 진행 — [{parent_ms['id']}] {parent_ms['name']}")
else:
    print("  ℹ️ Sub-Milestone 없음 — 최상위 Milestone으로 진행")

# ══════════════════════════════════════════════
# STEP 1. 실행 모드 선택 + Plan 생성 또는 기존 Plan 사용
# ══════════════════════════════════════════════
print(f"\n{'─'*40}")
print("  실행 모드를 선택하세요:")
print("  [1] 새 Test Plan 생성")
print("  [2] 기존 Test Plan에 Run 추가")

mode_input = input("\n  선택 >> ").strip()
if mode_input not in ["1", "2"]:
    print("  ⚠️ 잘못된 입력입니다. 종료합니다.")
    exit()

MODE = "create" if mode_input == "1" else "append"
print(f"\n  ✅ 모드: {'새 Plan 생성' if MODE == 'create' else '기존 Plan에 Run 추가'}")

if MODE == "create":
    print(f"\n{'─'*40}")
    plan_name = input("  📋 생성할 Test Plan 이름 입력 >> ").strip()
    if not plan_name:
        print("  ⚠️ Plan 이름을 입력하지 않았습니다. 종료합니다.")
        exit()
    plan_id = None

else:
    plans_data = api_get(f"get_plans/{PROJECT_ID}&milestone_id={milestone_id}&limit=50")
    plan_list  = plans_data.get("plans", [])

    if not plan_list:
        print("  ⚠️ 해당 Milestone에 Plan이 없습니다. 종료합니다.")
        exit()

    print(f"\n{'─'*40}")
    print("  📋 기존 Test Plan 목록")
    print('─'*40)
    for i, p in enumerate(plan_list):
        passed   = p.get("passed_count",   0)
        failed   = p.get("failed_count",   0)
        untested = p.get("untested_count", 0)
        print(f"  [{i+1}] {p['name']}  (ID: {p['id']})  "
              f"✅{passed} ❌{failed} ⬜{untested}")

    print("\n  선택 방법: 번호 1개만 입력")
    p_input = input("  선택 >> ").strip()

    if not p_input.isdigit() or not (1 <= int(p_input) <= len(plan_list)):
        print("  ⚠️ 잘못된 입력입니다. 종료합니다.")
        exit()

    selected_plan = plan_list[int(p_input) - 1]
    plan_id       = selected_plan["id"]
    plan_name     = selected_plan["name"]
    print(f"\n  ✅ 선택된 Plan: [{plan_id}] {plan_name}")

# ══════════════════════════════════════════════
# STEP 2. Lock Model 선택 (TC 필터)
# ══════════════════════════════════════════════
print(f"\n{'='*50}")
print("  🔍 TC 필터 조건 선택")
print('='*50)
print("  ※ 선택한 조건을 모두 포함하는 TC만 Run에 추가됩니다.")
print("  ※ 'skip' 입력 시 해당 필드는 필터 없이 전체 포함됩니다.")

filter_model = select_filter(MODEL_MAP, "🖥️  Lock Model")
model_label  = [MODEL_MAP[i] for i in filter_model] if filter_model else "전체"
print(f"\n  ✅ Lock Model 필터: {model_label}")

# ══════════════════════════════════════════════
# STEP 3. Lock Type 선택 (TC 필터)
# ══════════════════════════════════════════════
filter_type = select_filter(TYPE_MAP, "🔒 Lock Type")
type_label  = [TYPE_MAP[i] for i in filter_type] if filter_type else "전체"
print(f"\n  ✅ Lock Type 필터: {type_label}")

# ══════════════════════════════════════════════
# STEP 4. Operating Mode 선택 (TC 필터)
# ══════════════════════════════════════════════
filter_mode = select_filter(MODE_MAP, "⚙️  Operating Mode")
mode_label  = [MODE_MAP[i] for i in filter_mode] if filter_mode else "전체"
print(f"\n  ✅ Operating Mode 필터: {mode_label}")

# ══════════════════════════════════════════════
# STEP 5. Suite 선택
# ══════════════════════════════════════════════
suite_data      = api_get(f"get_suites/{PROJECT_ID}")
suite_list      = suite_data.get("suites", [])
selected_suites = select_items(suite_list, "id", "name", "📁 Suite")

if not selected_suites:
    print("  ⚠️ Suite를 선택하지 않았습니다. 종료합니다.")
    exit()

suite_labels = [s["name"] for s in selected_suites]
print(f"\n  ✅ 선택된 Suite: {suite_labels}")

# ══════════════════════════════════════════════
# STEP 6. Assign To 선택
# ══════════════════════════════════════════════
print(f"\n{'─'*40}")
print("  👤 Assign To 선택")
print('─'*40)
print("  [1] None (미지정)")
for i, u in enumerate(target_users):
    print(f"  [{i+2}] {u['name']}  ({u['email']})")

print("\n  선택 방법: 번호 1개만 입력")
user_input = input("  선택 >> ").strip()

assigned_to_id = None
assigned_label = "None (미지정)"
if user_input == "1":
    assigned_to_id = None
    assigned_label = "None (미지정)"
elif user_input.isdigit():
    idx = int(user_input) - 2
    if 0 <= idx < len(target_users):
        assigned_to_id = target_users[idx]["id"]
        assigned_label = target_users[idx]["name"]

print(f"\n  ✅ Assign To: {assigned_label}")

# ══════════════════════════════════════════════
# STEP 7. 최종 확인
# ══════════════════════════════════════════════
total_runs = len(selected_suites)

print(f"\n{'='*50}")
print("  📌 생성 내용 최종 확인")
print('='*50)
print(f"  모드            : {'새 Plan 생성' if MODE == 'create' else '기존 Plan에 Run 추가'}")
print(f"  Milestone       : [{milestone_id}] {milestone_name}")
print(f"  Plan            : {plan_name}")
print(f"  Lock Model      : {model_label}")
print(f"  Lock Type       : {type_label}")
print(f"  Operating Mode  : {mode_label}")
print(f"  Suites          : {suite_labels}")
print(f"  Assign To       : {assigned_label}")
print(f"  생성될 Run      : {total_runs}개")

confirm = input("\n  실행하시겠습니까? (y/n) >> ").strip().lower()
if confirm != "y":
    print("  ❌ 취소되었습니다.")
    exit()

# ══════════════════════════════════════════════
# STEP 8. Plan 생성 또는 기존 Plan 사용
# ══════════════════════════════════════════════
if MODE == "create":
    print("\n  ⏳ Plan 생성 중...")
    plan    = api_post(f"add_plan/{PROJECT_ID}", {
        "name"        : plan_name,
        "milestone_id": milestone_id
    })
    plan_id = plan.get("id")

    if not plan_id:
        print(f"  ⚠️ Plan 생성 실패: {plan}")
        exit()
    print(f"  ✅ Plan 생성 완료  (ID: {plan_id})")

else:
    print(f"\n  ✅ 기존 Plan 사용  (ID: {plan_id})")

# ══════════════════════════════════════════════
# STEP 9. Suite별 TC 필터링 후 Entry(Run) 추가
# ══════════════════════════════════════════════
print("\n  ⏳ Suite Entry 추가 중...")

for suite in selected_suites:

    tc_data = api_get(f"get_cases/{PROJECT_ID}&suite_id={suite['id']}")
    tc_list = tc_data.get("cases", [])

    print(f"\n  📋 [{suite['name']}]  전체 TC: {len(tc_list)}개")

    def match_tc(tc):
        tc_models = tc.get(model_sname) or [] if model_sname else []
        tc_types  = tc.get(type_sname)  or [] if type_sname  else []
        tc_modes  = tc.get(mode_sname)  or [] if mode_sname  else []

        if filter_model and not any(m in tc_models for m in filter_model):
            return False
        if filter_type  and not any(t in tc_types  for t in filter_type):
            return False
        if filter_mode  and not any(m in tc_modes  for m in filter_mode):
            return False

        return True

    filtered = [tc for tc in tc_list if match_tc(tc)]
    case_ids = [tc["id"] for tc in filtered]

    print(f"     └── 필터 후: {len(case_ids)}개 TC")

    entry_payload = {
        "suite_id"   : suite["id"],
        "name"       : suite["name"],
        "include_all": False,
        "case_ids"   : case_ids if case_ids else [-1],
    }
    if assigned_to_id is not None:
        entry_payload["assignedto_id"] = assigned_to_id

    api_post(f"add_plan_entry/{plan_id}", entry_payload)
    print(f"     ✅ Run 생성 완료")

# ══════════════════════════════════════════════
# 완료
# ══════════════════════════════════════════════
print(f"\n{'='*50}")
print(f"  🎉 완료!")
print(f"  Plan URL: {BASE_URL}/index.php?/plans/view/{plan_id}")
print('='*50)