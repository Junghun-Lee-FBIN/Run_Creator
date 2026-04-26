import sys
<<<<<<< HEAD
import urllib3
__author__ = "junghun.lee"

from config_loader import BASE_URL, AUTH, PROJECT_ID, api_get, api_post
urllib3.disable_warnings()

=======
import requests
import urllib3
from dotenv import load_dotenv
__author__ = "junghun.lee"
load_dotenv()
urllib3.disable_warnings()

from config_loader import BASE_URL, AUTH, PROJECT_ID

>>>>>>> 494fc3b111a406947e1d0b0155922c5b68c5d6ff
# ── 색상 출력 ──────────────────────────────────────────────────────────────────
class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    CYAN    = "\033[96m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    RED     = "\033[91m"
    GRAY    = "\033[90m"

def color(text, *codes):
    return "".join(codes) + str(text) + C.RESET

<<<<<<< HEAD
# ── API 호출 — config_loader 공유 모듈 사용 (api_get, api_post) ──────────────

# ── 데이터 조회 ────────────────────────────────────────────────────────────────
def get_milestones():
    try:
        data = api_get("get_milestones/" + str(PROJECT_ID))
    except RuntimeError as e:
        print(color("  ❌ 마일스톤 조회 실패: " + str(e), C.RED))
        return []
=======
# ── API 호출 ───────────────────────────────────────────────────────────────────
def api_get(endpoint):
    url  = BASE_URL + "/index.php?/api/v2/" + endpoint
    resp = requests.get(url, auth=AUTH, verify=False)
    if resp.status_code != 200:
        print(color("  [ERROR] " + endpoint + " -> " + str(resp.status_code), C.RED))
        return {}
    return resp.json()

def api_post(endpoint, payload=None):
    url  = BASE_URL + "/index.php?/api/v2/" + endpoint
    resp = requests.post(url, auth=AUTH, json=payload or {}, verify=False)
    return resp

# ── 데이터 조회 ────────────────────────────────────────────────────────────────
def get_milestones():
    data   = api_get("get_milestones/" + str(PROJECT_ID))
>>>>>>> 494fc3b111a406947e1d0b0155922c5b68c5d6ff
    all_ms = data.get("milestones", [])
    return [m for m in all_ms if not m.get("parent_id")]

def get_sub_milestones(milestone):
    return milestone.get("milestones") or []

def get_plans_by_milestone(milestone_id):
<<<<<<< HEAD
    try:
        data = api_get("get_plans/" + str(PROJECT_ID))
    except RuntimeError as e:
        print(color("  ❌ Plan 조회 실패: " + str(e), C.RED))
        return []
=======
    data      = api_get("get_plans/" + str(PROJECT_ID))
>>>>>>> 494fc3b111a406947e1d0b0155922c5b68c5d6ff
    all_plans = data.get("plans", [])
    return [p for p in all_plans if p.get("milestone_id") == milestone_id]

# ── 선택 UI ────────────────────────────────────────────────────────────────────
def prompt_select(items, id_key, name_key, title, extra_fn=None):
    if not items:
        print(color("  (항목 없음)", C.GRAY))
        return None

    print("")
    print(color(title, C.BOLD, C.CYAN))
    print(color("─" * 60, C.GRAY))

    for i, item in enumerate(items, 1):
        name  = item.get(name_key, "(이름 없음)")
        extra = ("  " + extra_fn(item)) if extra_fn else ""
        num   = color(str(i).rjust(3), C.YELLOW)
        print("  " + num + ". " + name + color(extra, C.GRAY))

    print(color("─" * 60, C.GRAY))
    print(color("  0. 뒤로가기", C.GRAY))

    while True:
        try:
            n = int(input(color("  번호 입력 > ", C.BOLD)).strip())
            if n == 0:
                return None
            if 1 <= n <= len(items):
                return items[n - 1]
            print(color("  1~" + str(len(items)) + " 또는 0 을 입력하세요.", C.RED))
        except (ValueError, EOFError):
            print(color("  숫자를 입력하세요.", C.RED))

def prompt_multiselect_plans(plans):
    if not plans:
        print(color("  (Plan 없음)", C.GRAY))
        return []

    print("")
    print(color("■ Test Plan 선택 (Close 대상)", C.BOLD, C.CYAN))
    print(color("─" * 70, C.GRAY))

    for i, plan in enumerate(plans, 1):
        if plan.get("is_completed"):
            status = color("● CLOSED", C.GRAY)
        else:
            status = color("● OPEN  ", C.GREEN)

        name     = plan.get("name", "")
        passed   = plan.get("passed_count",   0)
        failed   = plan.get("failed_count",   0)
        blocked  = plan.get("blocked_count",  0)
        untested = plan.get("untested_count", 0)
        total    = passed + failed + blocked + untested
        stats    = "  (P:" + str(passed) + " F:" + str(failed) + " Total:" + str(total) + ")"
        num      = color(str(i).rjust(3), C.YELLOW)
        print("  " + num + ". " + status + " " + name + color(stats, C.GRAY))

    print(color("─" * 70, C.GRAY))
    print(color("  입력 예) 1 3 5   또는   all   또는   0 (뒤로)", C.GRAY))

    while True:
        try:
            raw = input(color("  번호 입력 > ", C.BOLD)).strip().lower()
            if raw == "0":
                return []
            if raw == "all":
                return [p for p in plans if not p.get("is_completed")]
            indices  = [int(x) for x in raw.split()]
            selected = []
            valid    = True
            for idx in indices:
                if 1 <= idx <= len(plans):
                    selected.append(plans[idx - 1])
                else:
                    print(color("  잘못된 번호: " + str(idx), C.RED))
                    valid = False
                    break
            if valid and selected:
                return selected
        except (ValueError, EOFError):
            print(color("  올바른 형식으로 입력하세요.", C.RED))

# ── Plan Close 실행 ────────────────────────────────────────────────────────────
def close_plans(plans):
    if not plans:
        return

    print("")
    print(color("■ Close 대상 확인", C.BOLD, C.YELLOW))
    print(color("─" * 60, C.GRAY))

    for plan in plans:
        pid      = plan["id"]
        name     = plan.get("name", "")
        passed   = plan.get("passed_count",   0)
        failed   = plan.get("failed_count",   0)
        blocked  = plan.get("blocked_count",  0)
        untested = plan.get("untested_count", 0)
        total    = passed + failed + blocked + untested
        info     = "(ID: " + str(pid) + "  총 " + str(total) + "개)"
        print("  - " + name + "  " + color(info, C.GRAY))

    print(color("─" * 60, C.GRAY))

    msg     = "  위 " + str(len(plans)) + "개 Plan을 Close하시겠습니까? (y/N) > "
    confirm = input(color(msg, C.BOLD)).strip().lower()

    if confirm != "y":
        print(color("  취소되었습니다.", C.GRAY))
        return

    print("")
    for plan in plans:
        pid  = plan["id"]
        name = plan.get("name", str(pid))

        if plan.get("is_completed"):
            print("  " + color("SKIP   ", C.GRAY) + " " + name + "  (이미 Closed)")
            continue

        resp = api_post("close_plan/" + str(pid))
        if resp.status_code == 200:
            print("  " + color("CLOSED ✓", C.GREEN) + " " + name)
        else:
            body = resp.text[:120] if resp.text else ""
            print("  " + color("FAILED ✗", C.RED) + " " + name +
                  "  -> " + str(resp.status_code) + ": " + body)

# ── 메인 흐름 ──────────────────────────────────────────────────────────────────
def main():
    print(color("\n=============================================", C.CYAN))
    print(color("    TestRail Test Plan Close Tool          ", C.CYAN, C.BOLD))
    print(color("=============================================\n", C.CYAN))
    print(color("  URL        : " + BASE_URL,        C.GRAY))
    print(color("  PROJECT_ID : " + str(PROJECT_ID), C.GRAY))
    print("")

    while True:
        # ── 1. 마일스톤 선택 ──────────────────────────────────────────────────
        milestones = get_milestones()
        milestone  = prompt_select(
            milestones, "id", "name",
            "① 마일스톤 선택",
            extra_fn=lambda m: "[Sub: " + str(len(m.get("milestones") or [])) + "개]"
        )
        if milestone is None:
            print(color("\n종료합니다.\n", C.GRAY))
            return

        # ── 2. 서브마일스톤 선택 ──────────────────────────────────────────────
        sub_milestones = get_sub_milestones(milestone)

        if sub_milestones:
            sub = prompt_select(
                sub_milestones, "id", "name",
                "② 서브마일스톤 선택  <- " + milestone["name"]
            )
            if sub is None:
                continue
            target_ms_id    = sub["id"]
            milestone_label = milestone["name"] + " > " + sub["name"]
        else:
            print(color("  (서브마일스톤 없음 — 마일스톤 직접 사용)", C.GRAY))
            target_ms_id    = milestone["id"]
            milestone_label = milestone["name"]

        # ── 3. 테스트플랜 다중 선택 ───────────────────────────────────────────
        plans = get_plans_by_milestone(target_ms_id)

        if not plans:
            print(color("\n  [" + milestone_label + "] 에 속한 Plan이 없습니다.", C.YELLOW))
            continue

        print(color("\n  <- " + milestone_label, C.GRAY))
        selected_plans = prompt_multiselect_plans(plans)

        if not selected_plans:
            continue

        # ── 4. Close 실행 ─────────────────────────────────────────────────────
        close_plans(selected_plans)

        # ── 계속 여부 ─────────────────────────────────────────────────────────
        again = input(color(
            "\n  계속 다른 Plan을 Close하시겠습니까? (y/N) > ", C.BOLD
        )).strip().lower()

        if again != "y":
            print(color("\n완료. 종료합니다.\n", C.GREEN))
            return

if __name__ == "__main__":
    main()