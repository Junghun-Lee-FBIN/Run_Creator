import time
import requests
import os
import urllib3
from dotenv import load_dotenv
from urllib3.exceptions import InsecureRequestWarning

urllib3.disable_warnings(InsecureRequestWarning)   # InsecureRequestWarning 만 선택 억제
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

# ── 요청별 Timeout 설정 (초) ──────────────────
TIMEOUT_GET  = 15   # 목록 조회 GET
TIMEOUT_POST = 60   # Plan/Entry 생성 POST (TC 필터링 포함 서버 처리 여유)

# ── Retry 설정 ────────────────────────────────
MAX_RETRY    = 3    # 429 발생 시 최대 재시도 횟수


# ════════════════════════════════════════════════
# #3 · 전용 예외 클래스
# ════════════════════════════════════════════════
class TestRailAPIException(Exception):
    """TestRail API 호출 실패 시 발생하는 전용 예외.

    Attributes:
        status_code (int): HTTP 상태 코드
        endpoint    (str): 호출한 API 엔드포인트
        body        (str): 응답 바디 앞 300자
    """
    def __init__(self, status_code: int, endpoint: str, body: str = ""):
        self.status_code = status_code
        self.endpoint    = endpoint
        self.body        = body
        super().__init__(
            f"[TestRail API {status_code}] {endpoint}\n  → {body}"
        )

# Configuration 그룹명 → TC 필드명 매핑
GROUP_FIELD_MAP = {
    "type"          : "custom_case_custom_lock_type",
    "lock type"     : "custom_case_custom_lock_type",
    "lock_type"     : "custom_case_custom_lock_type",
    "mode"          : "custom_case_custom_operating_mode",
    "operating mode": "custom_case_custom_operating_mode",
}

def api_get(endpoint: str, _retry: int = 0):
    """TestRail API GET 요청 래퍼.

    #1 · 429 Too Many Requests 수신 시 Retry-After 헤더 대기 후 자동 재시도 (최대 MAX_RETRY회).
    #2 · TIMEOUT_GET(15초) 초과 시 requests.Timeout 예외 발생.
    #3 · 비-200 응답은 TestRailAPIException 으로 상세 정보 포함하여 raise.

    Args:
        endpoint (str): API 엔드포인트 (예: "get_cases/1&suite_id=2")
        _retry   (int): 내부 재시도 카운터 (직접 지정 불필요)

    Returns:
        dict | list: API 응답 JSON

    Raises:
        TestRailAPIException: HTTP 비-200 응답 수신 시
        requests.Timeout:     TIMEOUT_GET 초과 시
    """
    res = requests.get(
        f"{BASE_URL}/index.php?/api/v2/{endpoint}",
        auth=AUTH, verify=False, timeout=TIMEOUT_GET   # #2 · Timeout
    )

    # #1 · 429 Rate Limit — Retry-After 헤더 대기 후 재시도
    if res.status_code == 429:
        if _retry < MAX_RETRY:
            wait = int(res.headers.get("Retry-After", 60))
            print(f"  ⏳ [429 Rate Limit] {endpoint}  →  {wait}초 대기 후 재시도 ({_retry + 1}/{MAX_RETRY})")
            time.sleep(wait)
            return api_get(endpoint, _retry=_retry + 1)
        raise TestRailAPIException(429, endpoint, "MAX_RETRY 초과 — Rate Limit 해제 불가")

    if res.status_code != 200:
        raise TestRailAPIException(res.status_code, endpoint, res.text[:300])  # #3

    return res.json()


def api_post(endpoint: str, payload=None, _retry: int = 0):
    """TestRail API POST 요청 래퍼.

    #1 · 429 Too Many Requests 수신 시 Retry-After 헤더 대기 후 자동 재시도 (최대 MAX_RETRY회).
    #2 · TIMEOUT_POST(60초) 초과 시 requests.Timeout 예외 발생.
    #3 · 실패 응답은 TestRailAPIException 대신 경고 출력 후 원본 Response 반환 (호출부 판단 위임).

    Args:
        endpoint (str):       API 엔드포인트 (예: "add_plan/1")
        payload  (dict|None): 요청 바디 (기본값: 빈 dict)
        _retry   (int):       내부 재시도 카운터 (직접 지정 불필요)

    Returns:
        requests.Response: 원본 응답 객체 (status_code / .json() 모두 접근 가능)

    Raises:
        requests.Timeout: TIMEOUT_POST 초과 시
    """
    res = requests.post(
        f"{BASE_URL}/index.php?/api/v2/{endpoint}",
        auth=AUTH, verify=False, json=payload or {},
        timeout=TIMEOUT_POST   # #2 · Timeout
    )

    # #1 · 429 Rate Limit — Retry-After 헤더 대기 후 재시도
    if res.status_code == 429:
        if _retry < MAX_RETRY:
            wait = int(res.headers.get("Retry-After", 60))
            print(f"  ⏳ [429 Rate Limit] {endpoint}  →  {wait}초 대기 후 재시도 ({_retry + 1}/{MAX_RETRY})")
            time.sleep(wait)
            return api_post(endpoint, payload=payload, _retry=_retry + 1)
        print(f"  ⚠️ [429 MAX_RETRY 초과] {endpoint}")
        return res

    if res.status_code not in (200, 201):
        body = res.text[:300] if res.text else "(응답 없음)"
        print(f"  ⚠️ [API POST 실패 {res.status_code}] {endpoint}\n     → {body}")

    return res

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
