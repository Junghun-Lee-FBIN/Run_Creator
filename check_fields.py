import urllib3
from dotenv import load_dotenv

load_dotenv()
urllib3.disable_warnings()

__author__ = "junghun.lee"
from config_loader import (
    api_get,
    BASE_URL,
    PROJECT_ID,
    GROUP_FIELD_MAP,
    load_field_map_auto,
    load_configurations
)

# ── 연결 정보 출력 ──────────────────────────────
print("\n" + "="*50)
print("  🔌 TestRail 연결 정보")
print("="*50)
print(f"  URL        : {BASE_URL}")
print(f"  PROJECT_ID : {PROJECT_ID}")

# ══════════════════════════════════════════════
# STEP 1. 전체 커스텀 필드 목록 조회
#         → Multi-select 타입만 자동 추출
# ══════════════════════════════════════════════
print("\n" + "="*50)
print("  🔍 커스텀 필드 목록 조회 (Multi-select)")
print("="*50)

MULTISELECT_TYPE_ID = 12  # TestRail type_id 12 = Multi-select

fields      = api_get("get_case_fields")
found_fields = {}

if not isinstance(fields, list):
    print("  ⚠️ 필드 목록 조회 실패:", fields)
else:
    for field in fields:
        if field.get("type_id") != MULTISELECT_TYPE_ID:
            continue

        sname = field.get("system_name", "")
        label = field.get("label", "")

        try:
            items_raw = field["configs"][0]["options"].get("items", "")
            parsed = {}
            for line in items_raw.strip().split("\n"):
                line = line.strip()
                if "," in line:
                    idx, name = line.split(",", 1)
                    parsed[int(idx.strip())] = name.strip()
            if parsed:
                found_fields[sname] = {"label": label, "options": parsed}
        except Exception as e:
            print(f"  ⚠️ [{sname}] 파싱 오류: {e}")

    if found_fields:
        for sname, info in found_fields.items():
            print(f"\n  📋 {info['label']}  ({sname})")
            print('─'*40)
            for k, v in info["options"].items():
                print(f"    [{k}] {v}")
    else:
        print("  ⚠️ Multi-select 필드 없음")

# ══════════════════════════════════════════════
# STEP 2. Configuration → TC 필드 매핑 확인
# ══════════════════════════════════════════════
print(f"\n{'='*50}")
print("  ⚙️ Configuration → TC 필드 자동 매핑 확인")
print('='*50)

raw_configs = api_get(f"get_configs/{PROJECT_ID}")

if isinstance(raw_configs, dict):
    if "error" in raw_configs:
        print(f"  ⚠️ Configuration 조회 오류: {raw_configs['error']}")
        configs = []
    else:
        configs = raw_configs.get("configs", [])
elif isinstance(raw_configs, list):
    configs = raw_configs
else:
    configs = []

if configs:
    for group in configs:
        group_name = group["name"].lower()
        field_name = GROUP_FIELD_MAP.get(group_name, "⚠️ 매핑 없음")
        print(f"\n  [Group] {group['name']}  → TC 필드: {field_name}")
        for idx, cfg in enumerate(group["configs"], start=1):
            print(f"    [{cfg['id']}] {cfg['name']}  → value: {idx}")
else:
    print("  ⚠️ Configuration 없음 또는 조회 실패")

# ══════════════════════════════════════════════
# STEP 3. 실제 TC 샘플 필드값 확인
# ══════════════════════════════════════════════
print(f"\n{'='*50}")
print("  🧪 실제 TC 샘플 필드값 확인")
print('='*50)

suite_res = api_get(f"get_suites/{PROJECT_ID}")
suites    = suite_res.get("suites", [])

if suites:
    first_suite = suites[0]
    tc_res  = api_get(f"get_cases/{PROJECT_ID}&suite_id={first_suite['id']}&limit=1")
    tc_list = tc_res.get("cases", [])

    if tc_list:
        tc = tc_list[0]
        print(f"\n  Suite : [{first_suite['id']}] {first_suite['name']}")
        print(f"  TC ID : {tc['id']}  /  {tc.get('title', '')}")
        print(f"\n  {'필드명':<45} {'값'}")
        print('─'*60)
        for sname in found_fields:
            val = tc.get(sname, "N/A")
            print(f"  {sname:<45} {val}")
    else:
        print("  ⚠️ TC 없음")
else:
    print("  ⚠️ Suite 없음")

# ══════════════════════════════════════════════
# STEP 4. config_loader 동적 로딩 검증
#         → STEP 1에서 발견된 필드 기준으로 검증
# ══════════════════════════════════════════════
print(f"\n{'='*50}")
print("  ✅ config_loader 동적 로딩 검증")
print('='*50)

MODEL_MAP, model_sname = load_field_map_auto("model")
TYPE_MAP,  type_sname  = load_field_map_auto("lock")

if not TYPE_MAP:
    TYPE_MAP, type_sname = load_field_map_auto("type")

all_configs, tc_filter = load_configurations()

print(f"\n  감지된 Model 필드  : {model_sname or '⚠️ 없음'}")
print(f"  감지된 Type 필드   : {type_sname  or '⚠️ 없음'}")
print(f"\n  MODEL_MAP        : {MODEL_MAP  if MODEL_MAP  else '⚠️ 로딩 실패'}")
print(f"  TYPE_MAP         : {TYPE_MAP   if TYPE_MAP   else '⚠️ 로딩 실패'}")
print(f"  CONFIG_TC_FILTER : {tc_filter  if tc_filter  else '⚠️ 없음 (정상일 수 있음)'}")

if MODEL_MAP and TYPE_MAP:
    print("\n  ✅ 모든 필드 정상 로딩 — create_plan.py 자동 적용 가능")
elif MODEL_MAP or TYPE_MAP:
    print("\n  ⚠️ 일부 필드 로딩 실패")
else:
    print("\n  ⚠️ 전체 로딩 실패 — STEP 1 결과에서 system_name 확인 필요")

print("\n✅ 조회 완료")