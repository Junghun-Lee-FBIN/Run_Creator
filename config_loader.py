import requests
import os
import urllib3
from dotenv import load_dotenv

urllib3.disable_warnings()
load_dotenv()

# ── .env 에서 모두 읽어옴 ──────────────────────
BASE_URL   = os.getenv("TESTRAIL_URL", "")
AUTH       = (os.getenv("TESTRAIL_USER"), os.getenv("TESTRAIL_API_KEY"))
PROJECT_ID = int(os.getenv("TESTRAIL_PROJECT_ID", "0"))

# ── https:// 누락 자동 보정 ───────────────────
if BASE_URL and not BASE_URL.startswith("http"):
    BASE_URL = "https://" + BASE_URL

# ── 설정값 누락 검증 ──────────────────────────
if not BASE_URL:
    raise ValueError("❌ .env 파일에 TESTRAIL_URL 이 없습니다.")
if not AUTH[0] or not AUTH[1]:
    raise ValueError("❌ .env 파일에 TESTRAIL_USER 또는 TESTRAIL_API_KEY 가 없습니다.")
if PROJECT_ID == 0:
    raise ValueError("❌ .env 파일에 TESTRAIL_PROJECT_ID 가 없습니다.")

# Configuration 그룹명 → TC 필드명 매핑
GROUP_FIELD_MAP = {
    "type"          : "custom_case_custom_lock_type",
    "lock type"     : "custom_case_custom_lock_type",
    "lock_type"     : "custom_case_custom_lock_type",
    "mode"          : "custom_case_custom_operating_mode",
    "operating mode": "custom_case_custom_operating_mode",
}

def api_get(endpoint):
    res = requests.get(
        f"{BASE_URL}/index.php?/api/v2/{endpoint}",
        auth=AUTH, verify=False
    )
    return res.json()

def load_configurations():
    """Configuration 목록 + CONFIG_TC_FILTER 동적 생성"""
    raw         = api_get(f"get_configs/{PROJECT_ID}")
    tc_filter   = {}
    config_list = []

    # 응답 타입 방어 처리
    if isinstance(raw, list):
        configs = raw
    elif isinstance(raw, dict):
        configs = raw.get("configs", [])
    else:
        configs = []

    for group in configs:
        group_name = group["name"].lower()
        field_name = GROUP_FIELD_MAP.get(group_name)

        for idx, cfg in enumerate(group["configs"], start=1):
            cfg["group_name"] = group["name"]
            config_list.append(cfg)

            if field_name:
                tc_filter[cfg["id"]] = {
                    "field": field_name,
                    "value": idx
                }

    return config_list, tc_filter

def load_field_map_auto(keyword: str):
    """
    system_name 에 keyword 가 포함된 Multi-select 필드를 자동 탐색
    예) keyword="model" → custom_case_custom_model, custom_ko_model 등 자동 감지
    """
    MULTISELECT_TYPE_ID = 12
    fields = api_get("get_case_fields")

    if not isinstance(fields, list):
        return {}, None

    for field in fields:
        if field.get("type_id") != MULTISELECT_TYPE_ID:
            continue
        sname = field.get("system_name", "")
        if keyword.lower() not in sname.lower():
            continue
        try:
            items_raw = field["configs"][0]["options"].get("items", "")
            result = {}
            for line in items_raw.strip().split("\n"):
                line = line.strip()
                if "," in line:
                    idx, name = line.split(",", 1)
                    result[int(idx.strip())] = name.strip()
            if result:
                return result, sname
        except Exception:
            continue

    return {}, None

def load_target_users(emails: list):
    """프로젝트 기반 사용자 동적 조회"""
    user_res  = api_get(f"get_users/{PROJECT_ID}")
    all_users = user_res.get("users", [])
    if not all_users:
        all_users = user_res if isinstance(user_res, list) else []
    return [u for u in all_users if u.get("email") in emails]