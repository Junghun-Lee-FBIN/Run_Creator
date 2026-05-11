"""create_plan_gui.py — TestRail Test Plan 생성 GUI (6단계 Wizard)

Author: junghun.lee
"""

import sys
import ctypes
import threading
import webbrowser
import urllib3
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

urllib3.disable_warnings()

# ── Windows DPI 인식 설정 (Tk 생성 전에 호출해야 선명하게 렌더링됨) ──────────
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)   # Per-Monitor DPI Aware
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()    # fallback: System DPI Aware
    except Exception:
        pass

# ── config_loader 임포트 (실패 시 GUI 에러 메시지 표시 후 종료) ──────────────
try:
    from config_loader import (
        BASE_URL, AUTH, PROJECT_ID,
        api_get, api_post,
        load_field_map_auto,
        load_target_users,
    )
except (ValueError, Exception) as _cfg_err:
    _root = tk.Tk()
    _root.withdraw()
    messagebox.showerror(
        "설정 오류",
        ".env 파일에 다음 항목을 확인하세요:\n\n"
        "TESTRAIL_URL\nTESTRAIL_USER\nTESTRAIL_API_KEY\nTESTRAIL_PROJECT_ID\n\n"
        f"오류: {_cfg_err}"
    )
    sys.exit(1)

# ── Assign To 대상 이메일 목록 ────────────────────────────────────────────────
TARGET_EMAILS = [
    "Ahjin.Choi@fbin.com",
    "danny.lee@fbin.com",
    "hyunjae.lee@fbin.com",
    "jacky.shim@fbin.com",
    "junghun.lee@fbin.com",
    "tran.phan@august.com",
    "vu.thanhtrinh@august.com",
]

# ── 공통 폰트 상수 ────────────────────────────────────────────────────────────
TITLE_FONT  = ("Segoe UI", 18, "bold")
LABEL_FONT  = ("Segoe UI", 17)
NOTE_FONT   = ("Segoe UI", 15)
MONO_FONT   = ("Consolas", 13)
COLOR_HDR   = "#1a5276"
COLOR_DONE  = "#aed6f1"
COLOR_TODO  = "#d5d8dc"


# ════════════════════════════════════════════════════════════════════════════════
# 유틸: Checkbutton 다중 선택 위젯
# ════════════════════════════════════════════════════════════════════════════════
class CheckGroup(ttk.Frame):
    """항목 목록을 Checkbutton 그리드로 표시하는 재사용 위젯.

    Args:
        parent: 부모 위젯
        items:  [(value, label), ...] 리스트
        cols:   열 개수 (기본 4)
    """

    def __init__(self, parent, items: list, cols: int = 4, **kw):
        super().__init__(parent, **kw)
        self._vars: dict = {}
        for i, (val, label) in enumerate(items):
            var = tk.BooleanVar()
            cb  = ttk.Checkbutton(self, text=label, variable=var)
            cb.grid(row=i // cols, column=i % cols, sticky="w", padx=10, pady=3)
            self._vars[val] = var

    def get_selected(self) -> list:
        """선택된 value 목록을 반환한다."""
        return [v for v, var in self._vars.items() if var.get()]

    def select_all(self):
        """모든 항목을 선택 상태로 설정한다."""
        for var in self._vars.values():
            var.set(True)

    def deselect_all(self):
        """모든 항목을 해제 상태로 설정한다."""
        for var in self._vars.values():
            var.set(False)


# ════════════════════════════════════════════════════════════════════════════════
# Wizard 메인 윈도우
# ════════════════════════════════════════════════════════════════════════════════
class WizardApp(tk.Tk):
    """TestRail Test Plan 생성 6단계 Wizard 메인 윈도우."""

    STEP_NAMES = ["마일스톤", "Plan 설정", "Suite", "TC 필터", "Assignee", "확인 & 실행"]

    def __init__(self):
        super().__init__()
        self.title("TestRail  Test Plan 생성기")
        self.resizable(True, True)
        self.geometry("1080x1000")
        self.minsize(800, 700)

        # Combobox 드롭다운 목록(Listbox) 폰트 — ttk Style 과 별도로 설정 필요
        self.option_add("*TCombobox*Listbox.font", ("Segoe UI", 17))

        # ttk 전역 스타일 설정 (버튼·콤보박스·체크박스 폰트 확대)
        style = ttk.Style(self)
        style.configure("TButton",      font=("Segoe UI", 16),       padding=(12, 8))
        style.configure("TCombobox",    font=("Segoe UI", 18))
        style.configure("TCheckbutton", font=("Segoe UI", 18))
        style.configure("TRadiobutton", font=("Segoe UI", 18))
        style.configure("TLabelframe.Label", font=("Segoe UI", 18))

        # ── 공유 상태 딕셔너리 ──────────────────────────────────────────────
        self.state: dict = {}

        # ── API 로딩 데이터 (비동기 스레드에서 채움) ─────────────────────────
        self.model_map:    dict = {}
        self.type_map:     dict = {}
        self.mode_map:     dict = {}
        self.module_map:   dict = {}
        self.model_sname:  str  = ""
        self.type_sname:   str  = ""
        self.mode_sname:   str  = ""
        self.module_sname: str  = ""
        self.target_users: list = []
        self.milestones:   list = []
        self.suites:       list = []

        self._step_idx     = 0
        self._step_frames  = []
        self._step_labels  = []

        self._build_skeleton()
        self._load_data_async()

    # ── UI 골격 ─────────────────────────────────────────────────────────────
    def _build_skeleton(self):
        """헤더 · 스텝 인디케이터 · 컨텐츠 · 네비게이션 순서로 골격을 구성한다."""

        # 헤더
        hdr = tk.Frame(self, bg=COLOR_HDR, height=70)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(
            hdr, text="  TestRail   Test Plan 생성기",
            bg=COLOR_HDR, fg="white", font=("Segoe UI", 18, "bold")
        ).pack(side="left", padx=18, pady=16)

        # 스텝 인디케이터 바
        step_bar = tk.Frame(self, bg=COLOR_TODO, height=46)
        step_bar.pack(fill="x")
        step_bar.pack_propagate(False)
        for i, name in enumerate(self.STEP_NAMES):
            lbl = tk.Label(
                step_bar,
                text=f"  {i + 1}. {name}  ",
                bg=COLOR_TODO, fg="#7f8c8d",
                font=("Segoe UI", 13)
            )
            lbl.pack(side="left")
            self._step_labels.append(lbl)

        # 로딩 오버레이 (데이터 로딩 중 표시)
        self._overlay = tk.Frame(self, bg="white")
        self._overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        tk.Label(
            self._overlay,
            text="⏳  TestRail 데이터 로딩 중...",
            font=("Segoe UI", 17), bg="white"
        ).place(relx=0.5, rely=0.43, anchor="center")
        self._loading_bar = ttk.Progressbar(
            self._overlay, mode="indeterminate", length=480
        )
        self._loading_bar.place(relx=0.5, rely=0.53, anchor="center")
        self._loading_bar.start(12)

        # 컨텐츠 영역
        self._content = tk.Frame(self, bg="white")
        self._content.pack(fill="both", expand=True, padx=22, pady=14)

        # 하단 네비게이션
        nav = tk.Frame(self, relief="groove", bd=1)
        nav.pack(fill="x")
        self._btn_back = ttk.Button(nav, text="◀  이전", command=self._go_back, width=16)
        self._btn_back.pack(side="left",  padx=16, pady=12)
        self._btn_next = ttk.Button(nav, text="다음  ▶", command=self._go_next, width=16)
        self._btn_next.pack(side="right", padx=16, pady=12)

    # ── 비동기 데이터 로딩 ───────────────────────────────────────────────────
    def _load_data_async(self):
        """백그라운드 스레드에서 TestRail 초기 데이터를 로딩한다."""
        threading.Thread(target=self._load_data, daemon=True).start()

    def _load_data(self):
        """API 호출로 필드 맵, 사용자, 마일스톤, Suite를 가져온다.

        최적화:
        - get_case_fields 를 1회만 호출하여 model/type/mode 필드를 한 번에 파싱
        - case_fields / users / milestones / suites 를 ThreadPoolExecutor로 병렬 실행
        - 기존 순차 실행(최대 7회 API) → 병렬 실행(4회 동시) 로 로딩 시간 단축
        """
        from concurrent.futures import ThreadPoolExecutor

        def _parse_map(fields: list, keyword: str):
            """get_case_fields 응답에서 keyword 와 일치하는 Multi-select 필드를 파싱한다.

            Args:
                fields:  api_get("get_case_fields") 응답 리스트
                keyword: system_name 에서 검색할 키워드 (예: "model", "lock")

            Returns:
                tuple[dict, str | None]: (value_map, system_name)
            """
            MULTISELECT_TYPE_ID = 12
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

        def _fetch_case_fields():
            return api_get("get_case_fields")

        def _fetch_users():
            return load_target_users(TARGET_EMAILS)

        def _fetch_milestones():
            data = api_get(f"get_milestones/{PROJECT_ID}")
            ms   = data.get("milestones", [])
            return [m for m in ms if not m.get("parent_id")]

        def _fetch_suites():
            raw = api_get(f"get_suites/{PROJECT_ID}")
            return raw if isinstance(raw, list) else raw.get("suites", [])

        try:
            # 4개 API 요청을 동시에 실행
            with ThreadPoolExecutor(max_workers=4) as pool:
                f_fields     = pool.submit(_fetch_case_fields)
                f_users      = pool.submit(_fetch_users)
                f_milestones = pool.submit(_fetch_milestones)
                f_suites     = pool.submit(_fetch_suites)

                fields_data       = f_fields.result()
                self.target_users = f_users.result()
                self.milestones   = f_milestones.result()
                self.suites       = f_suites.result()

            # case_fields 결과로 3개 필드 맵을 추가 API 호출 없이 파싱
            self.model_map,  self.model_sname  = _parse_map(fields_data, "model")
            self.type_map,   self.type_sname   = _parse_map(fields_data, "lock")
            if not self.type_map:
                self.type_map, self.type_sname = _parse_map(fields_data, "type")
            self.mode_map,   self.mode_sname   = _parse_map(fields_data, "operating")
            if not self.mode_map:
                self.mode_map, self.mode_sname = _parse_map(fields_data, "mode")
            self.module_map, self.module_sname = _parse_map(fields_data, "module")

            self.after(0, self._on_data_ready)

        except Exception as exc:
            self.after(0, lambda: self._on_load_error(str(exc)))

    def _on_data_ready(self):
        """로딩 완료 후 스텝 프레임을 빌드하고 첫 번째 스텝을 표시한다."""
        self._overlay.destroy()
        self._build_steps()
        self._show_step(0)

    def _on_load_error(self, msg: str):
        """로딩 실패 시 에러 메시지 표시 후 종료한다."""
        self._loading_bar.stop()
        messagebox.showerror("로딩 실패", f"데이터 로딩 중 오류가 발생했습니다:\n\n{msg}")
        self.destroy()

    # ── 스텝 프레임 빌드 ────────────────────────────────────────────────────
    def _build_steps(self):
        """6개 스텝 프레임 인스턴스를 생성하고 컨텐츠 영역에 쌓는다."""
        self._step_frames = [
            StepMilestone(self._content, self),
            StepPlan     (self._content, self),
            StepSuite    (self._content, self),
            StepFilter   (self._content, self),
            StepAssignee (self._content, self),
            StepConfirm  (self._content, self),
        ]
        for frame in self._step_frames:
            frame.place(relx=0, rely=0, relwidth=1, relheight=1)

    # ── 스텝 전환 ───────────────────────────────────────────────────────────
    def _show_step(self, idx: int):
        """지정 인덱스의 스텝을 최상위로 올리고 인디케이터를 갱신한다."""
        self._step_idx = idx
        for i, lbl in enumerate(self._step_labels):
            if i == idx:
                lbl.config(bg=COLOR_HDR,  fg="white",   font=("Segoe UI", 13, "bold"))
            elif i < idx:
                lbl.config(bg=COLOR_DONE, fg="#154360",  font=("Segoe UI", 13))
            else:
                lbl.config(bg=COLOR_TODO, fg="#7f8c8d",  font=("Segoe UI", 13))

        frame = self._step_frames[idx]
        frame.lift()
        frame.on_show()

        is_last = (idx == len(self._step_frames) - 1)
        self._btn_next.config(text="▶  실행" if is_last else "다음  ▶", state="normal")
        self._btn_back.config(state="disabled" if idx == 0 else "normal")

    def _go_next(self):
        """현재 스텝을 검증·수집 후 다음 스텝으로 이동하거나 실행한다."""
        frame = self._step_frames[self._step_idx]
        if not frame.validate():
            return
        try:
            frame.collect()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("입력 수집 오류", f"입력값 처리 중 오류가 발생했습니다:\n{exc}")
            return

        if self._step_idx == len(self._step_frames) - 1:
            frame.execute()
        else:
            self._show_step(self._step_idx + 1)

    def _go_back(self):
        """이전 스텝으로 이동한다."""
        if self._step_idx > 0:
            self._show_step(self._step_idx - 1)


# ════════════════════════════════════════════════════════════════════════════════
# STEP 1 — 마일스톤 선택
# ════════════════════════════════════════════════════════════════════════════════
class StepMilestone(tk.Frame):
    """Parent Milestone → Sub-Milestone 순차 선택 스텝."""

    def __init__(self, parent, app: WizardApp):
        super().__init__(parent, bg="white")
        self.app        = app
        self._sub_list  = []

        tk.Label(self, text="① 마일스톤 선택", font=TITLE_FONT, bg="white").pack(anchor="w", pady=(0, 8))

        # Parent Milestone Combobox
        tk.Label(self, text="Milestone", font=LABEL_FONT, bg="white").pack(anchor="w")
        self._ms_var = tk.StringVar()
        self._ms_cb  = ttk.Combobox(self, textvariable=self._ms_var, state="readonly", width=62,
                                     font=("Segoe UI", 17))
        self._ms_cb.pack(anchor="w", pady=4)
        self._ms_cb.bind("<<ComboboxSelected>>", self._on_ms_select)

        # Sub-Milestone Combobox
        tk.Label(self, text="Sub-Milestone", font=LABEL_FONT, bg="white").pack(anchor="w", pady=(10, 0))
        self._sub_var = tk.StringVar()
        self._sub_cb  = ttk.Combobox(self, textvariable=self._sub_var, state="readonly", width=62,
                                      font=("Segoe UI", 17))
        self._sub_cb.pack(anchor="w", pady=4)

        tk.Label(
            self,
            text="※ Sub-Milestone이 없으면 Milestone을 직접 사용합니다.",
            font=NOTE_FONT, fg="#7f8c8d", bg="white"
        ).pack(anchor="w", pady=(4, 0))

    def on_show(self):
        """마일스톤 목록을 Combobox에 채운다."""
        names = [f"[{m['id']}]  {m['name']}" for m in self.app.milestones]
        self._ms_cb["values"] = names
        if names and not self._ms_var.get():
            self._ms_cb.current(0)
            self._on_ms_select()

    def _on_ms_select(self, _=None):
        """Parent 선택 시 Sub-Milestone 목록을 갱신한다."""
        idx = self._ms_cb.current()
        if idx < 0:
            return
        ms   = self.app.milestones[idx]
        subs = ms.get("milestones") or []
        self._sub_list = subs
        if subs:
            names = ["(선택 안 함 — Milestone 직접 사용)"] + [
                f"[{s['id']}]  {s['name']}" for s in subs
            ]
            self._sub_cb["values"] = names
            self._sub_cb.current(0)
            self._sub_cb.config(state="readonly")
        else:
            self._sub_cb["values"] = ["(Sub-Milestone 없음)"]
            self._sub_cb.current(0)
            self._sub_cb.config(state="disabled")

    def validate(self) -> bool:
        if self._ms_cb.current() < 0:
            messagebox.showwarning("입력 필요", "Milestone을 선택해주세요.")
            return False
        return True

    def collect(self):
        idx = self._ms_cb.current()
        ms  = self.app.milestones[idx]
        sub_idx = self._sub_cb.current()

        if self._sub_list and sub_idx > 0:
            sub = self._sub_list[sub_idx - 1]
            self.app.state["milestone_id"]    = sub["id"]
            self.app.state["milestone_label"] = f"{ms['name']} > {sub['name']}"
        else:
            self.app.state["milestone_id"]    = ms["id"]
            self.app.state["milestone_label"] = ms["name"]


# ════════════════════════════════════════════════════════════════════════════════
# STEP 2 — Plan 설정 (새 생성 / 기존 Plan에 Run 추가)
# ════════════════════════════════════════════════════════════════════════════════
class StepPlan(tk.Frame):
    """신규 Plan 생성 또는 기존 Plan 선택 스텝."""

    def __init__(self, parent, app: WizardApp):
        super().__init__(parent, bg="white")
        self.app        = app
        self._plan_list = []

        tk.Label(self, text="② Test Plan 설정", font=TITLE_FONT, bg="white").pack(anchor="w", pady=(0, 8))

        # 모드 라디오버튼
        self._mode_var = tk.StringVar(value="create")
        mode_frm = tk.Frame(self, bg="white")
        mode_frm.pack(anchor="w", pady=4)
        ttk.Radiobutton(
            mode_frm, text="새 Test Plan 생성",
            variable=self._mode_var, value="create",
            command=self._on_mode_change
        ).pack(side="left", padx=(0, 24))
        ttk.Radiobutton(
            mode_frm, text="기존 Test Plan에 Run 추가",
            variable=self._mode_var, value="append",
            command=self._on_mode_change
        ).pack(side="left")

        # ── 신규 Plan 이름 입력 영역 ────────────────────────────────────────
        self._create_frm = tk.Frame(self, bg="white")
        tk.Label(self._create_frm, text="Plan 이름", font=LABEL_FONT, bg="white").pack(anchor="w")
        self._plan_name_var = tk.StringVar()
        ttk.Entry(self._create_frm, textvariable=self._plan_name_var, width=58,
                  font=("Segoe UI", 17)).pack(anchor="w", pady=4)
        tk.Label(
            self._create_frm,
            text="※ 비워두면 자동 생성된 이름을 사용합니다.",
            font=NOTE_FONT, fg="#7f8c8d", bg="white"
        ).pack(anchor="w")

        # ── 기존 Plan 선택 영역 (다중 선택) ────────────────────────────────
        self._append_frm = tk.Frame(self, bg="white")
        tk.Label(
            self._append_frm,
            text="기존 Test Plan 선택  (다중 선택 가능)",
            font=LABEL_FONT, bg="white"
        ).pack(anchor="w")

        # 스크롤 가능 Checkbutton 목록
        list_outer = tk.Frame(self._append_frm, relief="sunken", bd=1, bg="white")
        list_outer.pack(fill="both", expand=True, pady=4)
        self._plan_canvas = tk.Canvas(list_outer, bg="white", highlightthickness=0, height=220)
        plan_scroll = ttk.Scrollbar(list_outer, orient="vertical", command=self._plan_canvas.yview)
        self._plan_canvas.configure(yscrollcommand=plan_scroll.set)
        plan_scroll.pack(side="right", fill="y")
        self._plan_canvas.pack(side="left", fill="both", expand=True)
        self._plan_inner = tk.Frame(self._plan_canvas, bg="white")
        self._plan_canvas.create_window((0, 0), window=self._plan_inner, anchor="nw")
        self._plan_inner.bind(
            "<Configure>",
            lambda e: self._plan_canvas.configure(scrollregion=self._plan_canvas.bbox("all"))
        )
        self._plan_canvas.bind(
            "<Enter>", lambda _: self._plan_canvas.bind_all("<MouseWheel>", self._on_plan_scroll)
        )
        self._plan_canvas.bind(
            "<Leave>", lambda _: self._plan_canvas.unbind_all("<MouseWheel>")
        )
        self._plan_check_vars: dict = {}   # plan_id -> BooleanVar

        # 버튼 행: 새로고침 / 전체 선택 / 전체 해제
        btn_row = tk.Frame(self._append_frm, bg="white")
        btn_row.pack(anchor="w", pady=(2, 0))
        ttk.Button(btn_row, text="↺  새로고침",   command=self._load_existing_plans, width=14).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="전체 선택",      command=self._plan_select_all,     width=12).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="전체 해제",      command=self._plan_deselect_all,   width=12).pack(side="left")

        self._on_mode_change()

    def on_show(self):
        """진입 시 Plan 이름 기본값을 마일스톤 레이블로 설정한다."""
        if not self._plan_name_var.get():
            label = self.app.state.get("milestone_label", "")
            self._plan_name_var.set(f"[{label}] Test Plan" if label else "Test Plan")

    def _on_mode_change(self):
        if self._mode_var.get() == "create":
            self._append_frm.pack_forget()
            self._create_frm.pack(anchor="w", fill="x", pady=8)
        else:
            self._create_frm.pack_forget()
            self._append_frm.pack(anchor="w", fill="x", pady=8)
            if not self._plan_list:
                self._load_existing_plans()

    def _load_existing_plans(self):
        """선택된 Milestone에 속한 기존 Plan 목록을 Checkbutton으로 로딩한다."""
        ms_id = self.app.state.get("milestone_id")
        if not ms_id:
            messagebox.showinfo("안내", "먼저 마일스톤을 선택해주세요.")
            return
        try:
            # #4 · 페이지네이션 — Plan이 250개 초과해도 전체 조회
            all_plans, offset = [], 0
            while True:
                data  = api_get(
                    f"get_plans/{PROJECT_ID}&milestone_id={ms_id}&limit=250&offset={offset}"
                )
                page  = data.get("plans", [])
                all_plans.extend(page)
                if len(page) < 250:
                    break
                offset += 250
            self._plan_list = all_plans

            # 기존 체크박스 전체 제거
            for w in self._plan_inner.winfo_children():
                w.destroy()
            self._plan_check_vars.clear()

            if not self._plan_list:
                tk.Label(
                    self._plan_inner, text="(해당 Milestone에 Plan이 없습니다)",
                    font=NOTE_FONT, fg="#7f8c8d", bg="white"
                ).pack(anchor="w", padx=8, pady=6)
            else:
                for p in self._plan_list:
                    var   = tk.BooleanVar()
                    total = (p.get("passed_count", 0)
                             + p.get("failed_count", 0)
                             + p.get("untested_count", 0))
                    label = (
                        f"  [{p['id']}]  {p['name']}"
                        f"   (P:{p.get('passed_count', 0)}"
                        f"  F:{p.get('failed_count', 0)}"
                        f"  Total:{total})"
                    )
                    cb = ttk.Checkbutton(
                        self._plan_inner, text=label,
                        variable=var, padding=4
                    )
                    cb.pack(anchor="w", padx=4)
                    self._plan_check_vars[p["id"]] = var
        except Exception as exc:
            messagebox.showerror("오류", f"Plan 목록 조회 실패:\n{exc}")

    def _on_plan_scroll(self, event):
        """Plan 목록 Canvas 마우스 휠 스크롤."""
        self._plan_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _plan_select_all(self):
        """Plan 목록 전체 선택."""
        for var in self._plan_check_vars.values():
            var.set(True)

    def _plan_deselect_all(self):
        """Plan 목록 전체 해제."""
        for var in self._plan_check_vars.values():
            var.set(False)

    def validate(self) -> bool:
        if self._mode_var.get() == "append":
            selected = [pid for pid, var in self._plan_check_vars.items() if var.get()]
            if not selected:
                messagebox.showwarning("입력 필요", "기존 Plan을 하나 이상 선택해주세요.")
                return False
        return True

    def collect(self):
        from datetime import date
        self.app.state["mode"] = self._mode_var.get()
        if self._mode_var.get() == "create":
            name = self._plan_name_var.get().strip()
            if not name:
                # 비어있으면 "[마일스톤] YYYY-MM-DD" 형식으로 자동 생성
                label = self.app.state.get("milestone_label", "Plan")
                name  = f"[{label}] {date.today().strftime('%Y-%m-%d')}"
                self._plan_name_var.set(name)   # Entry에도 반영
            self.app.state["plan_name"] = name
            self.app.state["plan_id"]   = None
            self.app.state["plan_ids"]  = []
        else:
            # 선택된 Plan 목록 (dict 리스트)
            selected_plans = [
                p for p in self._plan_list
                if p["id"] in self._plan_check_vars and self._plan_check_vars[p["id"]].get()
            ]
            self.app.state["plan_ids"]  = selected_plans
            self.app.state["plan_id"]   = selected_plans[0]["id"] if selected_plans else None
            self.app.state["plan_name"] = (
                selected_plans[0]["name"] if len(selected_plans) == 1
                else f"{len(selected_plans)}개 Plan 선택"
            )


# ════════════════════════════════════════════════════════════════════════════════
# STEP 3 — Suite 선택
# ════════════════════════════════════════════════════════════════════════════════
class StepSuite(tk.Frame):
    """Run을 생성할 Suite를 다중 선택하는 스텝."""

    def __init__(self, parent, app: WizardApp):
        super().__init__(parent, bg="white")
        self.app          = app
        self._check_vars  = {}

        tk.Label(self, text="③ Suite 선택", font=TITLE_FONT, bg="white").pack(anchor="w", pady=(0, 4))
        tk.Label(
            self, text="Run을 생성할 Suite를 하나 이상 선택하세요.",
            font=LABEL_FONT, fg="#555", bg="white"
        ).pack(anchor="w", pady=(0, 6))

        # 전체 선택 / 해제 버튼
        btn_frm = tk.Frame(self, bg="white")
        btn_frm.pack(anchor="w", pady=(0, 4))
        ttk.Button(btn_frm, text="전체 선택",  command=self._select_all,      width=14).pack(side="left", padx=(0, 8))
        ttk.Button(btn_frm, text="전체 해제",  command=self._deselect_all,    width=14).pack(side="left", padx=(0, 8))
        ttk.Button(btn_frm, text="Scripts All", command=self._select_scripts,  width=14).pack(side="left")

        # 스크롤 가능 Suite 목록
        outer  = tk.Frame(self, relief="sunken", bd=1, bg="white")
        outer.pack(fill="both", expand=True)
        self._canvas = tk.Canvas(outer, bg="white", highlightthickness=0)
        scroll = ttk.Scrollbar(outer, orient="vertical", command=self._canvas.yview)
        self._canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._inner = tk.Frame(self._canvas, bg="white")
        self._canvas.create_window((0, 0), window=self._inner, anchor="nw")
        self._inner.bind(
            "<Configure>",
            lambda e: self._canvas.configure(scrollregion=self._canvas.bbox("all"))
        )

        # 마우스 휠 스크롤 바인딩 (canvas + 내부 위젯 진입/이탈 시 자동 등록/해제)
        self._canvas.bind("<Enter>", self._on_enter)
        self._canvas.bind("<Leave>", self._on_leave)

    def _on_scroll(self, event):
        """마우스 휠 이벤트를 Canvas 스크롤로 변환한다. 스크롤이 필요한 경우에만 동작."""
        if self._inner.winfo_reqheight() > self._canvas.winfo_height():
            self._canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_enter(self, _=None):
        """마우스가 캔버스 영역에 진입하면 휠 이벤트를 등록한다."""
        self._canvas.bind_all("<MouseWheel>", self._on_scroll)

    def _on_leave(self, _=None):
        """마우스가 캔버스 영역을 벗어나면 휠 이벤트를 해제한다."""
        self._canvas.unbind_all("<MouseWheel>")

    def on_show(self):
        """Suite 목록 Checkbutton을 최초 1회만 빌드한다 (재진입 시 재생성 생략)."""
        if self._check_vars:
            return  # 이미 빌드됨 — 위젯 재생성 불필요
        for suite in self.app.suites:
            var = tk.BooleanVar()
            cb  = ttk.Checkbutton(
                self._inner,
                text=f"  {suite['name']}",
                variable=var, padding=4
            )
            cb.pack(anchor="w", padx=8)
            self._check_vars[suite["id"]] = var

    def _select_all(self):
        for var in self._check_vars.values():
            var.set(True)

    def _deselect_all(self):
        for var in self._check_vars.values():
            var.set(False)

    def _select_scripts(self):
        """Suite 이름에 'Script'가 포함된 항목만 선택한다."""
        for suite in self.app.suites:
            var = self._check_vars.get(suite["id"])
            if var:
                var.set("script" in suite["name"].lower())

    def validate(self) -> bool:
        if not any(var.get() for var in self._check_vars.values()):
            messagebox.showwarning("입력 필요", "Suite를 하나 이상 선택해주세요.")
            return False
        return True

    def collect(self):
        self.app.state["selected_suites"] = [
            s for s in self.app.suites
            if s["id"] in self._check_vars and self._check_vars[s["id"]].get()
        ]


# ════════════════════════════════════════════════════════════════════════════════
# STEP 4 — TC 필터 (Lock Model / Lock Type / Operating Mode)
# ════════════════════════════════════════════════════════════════════════════════
class StepFilter(tk.Frame):
    """TC 3축 필터 선택 스텝.

    미선택 시 해당 필드 필터 없이 전체 포함. 공란 TC는 전 제품 공통으로 항상 통과.
    """

    def __init__(self, parent, app: WizardApp):
        super().__init__(parent, bg="white")
        self.app           = app
        self._model_grp    = None
        self._type_grp     = None
        self._mode_grp     = None
        self._module_grp   = None

        tk.Label(self, text="④ TC 필터 설정", font=TITLE_FONT, bg="white").pack(anchor="w", pady=(0, 4))
        tk.Label(
            self,
            text="※ 미선택 시 해당 축은 필터 없이 전체 포함됩니다.  "
                 "※ 필드가 공란인 TC는 전 제품 공통 TC로 항상 포함됩니다.",
            font=NOTE_FONT, fg="#7f8c8d", bg="white", wraplength=1060
        ).pack(anchor="w", pady=(0, 8))

        # 스크롤 컨테이너
        self._fcanvas = tk.Canvas(self, bg="white", highlightthickness=0)
        scroll = ttk.Scrollbar(self, orient="vertical", command=self._fcanvas.yview)
        self._fcanvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self._fcanvas.pack(side="left", fill="both", expand=True)
        self._filter_inner = tk.Frame(self._fcanvas, bg="white")
        self._fcanvas.create_window((0, 0), window=self._filter_inner, anchor="nw")
        self._filter_inner.bind(
            "<Configure>",
            lambda e: self._fcanvas.configure(scrollregion=self._fcanvas.bbox("all"))
        )

        # 마우스 휠 스크롤 바인딩
        self._fcanvas.bind("<Enter>", lambda _: self._fcanvas.bind_all("<MouseWheel>", self._on_scroll))
        self._fcanvas.bind("<Leave>", lambda _: self._fcanvas.unbind_all("<MouseWheel>"))

    def _on_scroll(self, event):
        """마우스 휠 이벤트를 Canvas 스크롤로 변환한다. 스크롤이 필요한 경우에만 동작."""
        if self._filter_inner.winfo_reqheight() > self._fcanvas.winfo_height():
            self._fcanvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def on_show(self):
        """필터 그룹을 최초 1회만 빌드한다 (재진입 시 재생성 생략)."""
        if any(g is not None for g in (
            self._model_grp, self._type_grp, self._mode_grp, self._module_grp
        )):
            return  # 이미 빌드됨 — 위젯 재생성 불필요
        if not (self.app.model_map or self.app.type_map or self.app.mode_map or self.app.module_map):
            return  # 데이터 아직 미로딩 (정상적으로는 발생 안 함)
        self._model_grp  = self._make_group("🖥   Lock Model",    self.app.model_map)
        self._type_grp   = self._make_group("🔒  Lock Type",      self.app.type_map)
        self._mode_grp   = self._make_group("⚙   Operating Mode", self.app.mode_map)
        self._module_grp = self._make_group("📦  Module",          self.app.module_map)

    def _make_group(self, title: str, mapping: dict):
        """필터 그룹 LabelFrame과 CheckGroup을 생성하여 반환한다."""
        if not mapping:
            tk.Label(
                self._filter_inner,
                text=f"{title}  (필드 없음 — 자동 skip)",
                font=LABEL_FONT, fg="#aaa", bg="white"
            ).pack(anchor="w", pady=4)
            return None

        sec = tk.LabelFrame(
            self._filter_inner, text=title,
            font=LABEL_FONT, bg="white", padx=8, pady=6
        )
        sec.pack(fill="x", pady=6, padx=4)

        grp = CheckGroup(sec, [(k, v) for k, v in mapping.items()], cols=4)
        grp.pack(anchor="w")

        btn_frm = tk.Frame(sec, bg="white")
        btn_frm.pack(anchor="w", pady=(4, 0))
        ttk.Button(btn_frm, text="전체 선택", width=12, command=grp.select_all  ).pack(side="left", padx=(0, 8))
        ttk.Button(btn_frm, text="전체 해제", width=12, command=grp.deselect_all).pack(side="left")
        return grp

    def validate(self) -> bool:
        return True  # 필터는 선택 없이 통과 가능

    def collect(self):
        self.app.state["filter_model"]  = self._model_grp.get_selected()  if self._model_grp  else []
        self.app.state["filter_type"]   = self._type_grp.get_selected()   if self._type_grp   else []
        self.app.state["filter_mode"]   = self._mode_grp.get_selected()   if self._mode_grp   else []
        self.app.state["filter_module"] = self._module_grp.get_selected() if self._module_grp else []


# ════════════════════════════════════════════════════════════════════════════════
# STEP 5 — Assignee 선택 (Combobox)
# ════════════════════════════════════════════════════════════════════════════════
class StepAssignee(tk.Frame):
    """담당자를 Combobox 드롭다운으로 선택하는 스텝."""

    def __init__(self, parent, app: WizardApp):
        super().__init__(parent, bg="white")
        self.app = app

        tk.Label(self, text="⑤ Assign To 설정", font=TITLE_FONT, bg="white").pack(anchor="w", pady=(0, 8))
        tk.Label(
            self, text="Run에 할당할 담당자를 선택하세요.",
            font=LABEL_FONT, fg="#555", bg="white"
        ).pack(anchor="w", pady=(0, 16))

        tk.Label(self, text="담당자", font=LABEL_FONT, bg="white").pack(anchor="w")
        self._assignee_var = tk.StringVar()
        self._assignee_cb  = ttk.Combobox(
            self, textvariable=self._assignee_var,
            state="readonly", width=50,
            font=("Segoe UI", 17)
        )
        self._assignee_cb.pack(anchor="w", pady=4)

        tk.Label(
            self,
            text="※ 'None (미지정)' 선택 시 Assignee 없이 Run이 생성됩니다.",
            font=NOTE_FONT, fg="#7f8c8d", bg="white"
        ).pack(anchor="w", pady=(6, 0))

    def on_show(self):
        """사용자 목록을 Combobox에 채운다."""
        users = self.app.target_users
        names = ["None (미지정)"] + [
            f"{u['name']}  ({u['email']})" for u in users
        ]
        self._assignee_cb["values"] = names
        if self._assignee_cb.current() < 0:
            self._assignee_cb.current(0)

    def validate(self) -> bool:
        return True

    def collect(self):
        idx = self._assignee_cb.current()
        if idx <= 0:
            self.app.state["assigned_to_id"]    = None
            self.app.state["assigned_to_label"] = "None (미지정)"
        else:
            user = self.app.target_users[idx - 1]
            self.app.state["assigned_to_id"]    = user["id"]
            self.app.state["assigned_to_label"] = user["name"]


# ════════════════════════════════════════════════════════════════════════════════
# STEP 6 — 확인 & 실행
# ════════════════════════════════════════════════════════════════════════════════
class StepConfirm(tk.Frame):
    """최종 선택 요약 → 실행 → 실시간 로그 표시 스텝."""

    def __init__(self, parent, app: WizardApp):
        super().__init__(parent, bg="white")
        self.app        = app
        self._plan_urls: list = []   # [(name, url), ...]

        tk.Label(self, text="⑥ 확인 및 실행", font=TITLE_FONT, bg="white").pack(anchor="w", pady=(0, 6))

        # 선택 내용 요약 박스
        self._summary_var = tk.StringVar()
        tk.Label(
            self, textvariable=self._summary_var,
            font=MONO_FONT, justify="left",
            bg="#f2f3f4", relief="sunken", bd=1,
            anchor="nw", wraplength=1060
        ).pack(fill="x", pady=(0, 6), ipady=6, ipadx=10)

        # 진행 바
        self._progress_bar = ttk.Progressbar(self, mode="indeterminate", length=760)
        self._progress_bar.pack(fill="x", pady=(0, 4))

        # 실행 로그 (어두운 테마 ScrolledText)
        tk.Label(self, text="실행 로그", font=LABEL_FONT, bg="white").pack(anchor="w")
        self._log_box = scrolledtext.ScrolledText(
            self, height=13,
            font=MONO_FONT,
            state="disabled",
            bg="#1c1c1c", fg="#e8e8e8",
            insertbackground="white"
        )
        self._log_box.pack(fill="both", expand=True)

        # 완료 후 URL 링크 영역 (Plan 수만큼 동적 생성)
        self._url_frm = tk.Frame(self, bg="white")

    # ── on_show ─────────────────────────────────────────────────────────────
    def on_show(self):
        """진입 시 선택 내용 요약을 표시하고 로그를 초기화한다."""
        st = self.app.state

        def _labels(fmap, keys):
            return ", ".join(fmap.get(k, str(k)) for k in keys) or "전체"

        model_lbl  = _labels(self.app.model_map,  st.get("filter_model",  []))
        type_lbl   = _labels(self.app.type_map,   st.get("filter_type",   []))
        mode_lbl   = _labels(self.app.mode_map,   st.get("filter_mode",   []))
        module_lbl = _labels(self.app.module_map, st.get("filter_module", []))
        suites    = ", ".join(s["name"] for s in st.get("selected_suites", []))

        # 다중 Plan 선택 시 각 Plan 이름 표시
        if st.get("mode") == "append":
            plans = st.get("plan_ids", [])
            if len(plans) <= 1:
                plan_str = st.get("plan_name", "")
            else:
                indent   = "\n" + " " * 19
                plan_str = indent.join(f"[{p['id']}] {p['name']}" for p in plans)
        else:
            plan_str = st.get("plan_name", "")

        n_runs = len(st.get("selected_suites", [])) * max(1, len(st.get("plan_ids", [])) or 1)

        self._summary_var.set(
            f"  모드           : {'새 Plan 생성' if st.get('mode') == 'create' else '기존 Plan에 Run 추가'}\n"
            f"  Milestone      : {st.get('milestone_label', '')}\n"
            f"  Plan           : {plan_str}\n"
            f"  Lock Model     : {model_lbl}\n"
            f"  Lock Type      : {type_lbl}\n"
            f"  Operating Mode : {mode_lbl}\n"
            f"  Module         : {module_lbl}\n"
            f"  Suites         : {suites}\n"
            f"  Assign To      : {st.get('assigned_to_label', 'None')}\n"
            f"  생성될 Run     : {n_runs}개"
        )
        self._clear_log()
        self._url_frm.pack_forget()
        for w in self._url_frm.winfo_children():
            w.destroy()
        self._plan_urls = []

    # ── 로그 헬퍼 ───────────────────────────────────────────────────────────
    def _append_log(self, msg: str):
        """로그 창에 한 줄을 추가한다 (thread-safe: after()로 호출)."""
        self._log_box.config(state="normal")
        self._log_box.insert("end", msg + "\n")
        self._log_box.see("end")
        self._log_box.config(state="disabled")

    def _clear_log(self):
        self._log_box.config(state="normal")
        self._log_box.delete("1.0", "end")
        self._log_box.config(state="disabled")

    # ── validate / collect / execute ────────────────────────────────────────
    def validate(self) -> bool:
        return True

    def collect(self):
        pass

    def execute(self):
        """실행 버튼 클릭 → 백그라운드 스레드에서 Plan/Run 생성을 수행한다."""
        self.app._btn_next.config(state="disabled")
        self.app._btn_back.config(state="disabled")
        self._progress_bar.start(12)
        threading.Thread(target=self._run_thread, daemon=True).start()

    # ── 실행 스레드 ─────────────────────────────────────────────────────────
    def _run_thread(self):
        """Plan 생성 → Suite별 TC 필터링 → Entry 추가를 순차 실행한다."""
        st   = self.app.state
        log  = lambda msg: self.app.after(0, lambda m=msg: self._append_log(m))

        try:
            mode            = st["mode"]
            plan_name       = st["plan_name"]
            milestone_id    = st["milestone_id"]
            selected_suites = st["selected_suites"]
            filter_model    = st.get("filter_model")  or []
            filter_type     = st.get("filter_type")   or []
            filter_mode     = st.get("filter_mode")   or []
            filter_module   = st.get("filter_module") or []
            assigned_to_id  = st.get("assigned_to_id")

            model_sname  = self.app.model_sname
            type_sname   = self.app.type_sname
            mode_sname   = self.app.mode_sname
            module_sname = self.app.module_sname

            # ── TC 필터 함수 (클로저) ────────────────────────────────────────
            def match_tc(tc: dict) -> bool:
                """TC가 선택된 4축 필터 조건을 통과하는지 검사한다.

                Args:
                    tc: TestRail Test Case dict

                Returns:
                    bool: True = 포함, False = 제외
                """
                tc_models  = tc.get(model_sname)  or [] if model_sname  else []
                tc_types   = tc.get(type_sname)   or [] if type_sname   else []
                tc_modes   = tc.get(mode_sname)   or [] if mode_sname   else []
                tc_modules = tc.get(module_sname) or [] if module_sname else []

                if filter_model:
                    if tc_models and not any(m in tc_models for m in filter_model):
                        return False
                if filter_type:
                    if tc_types and not any(t in tc_types for t in filter_type):
                        return False
                if filter_mode:
                    if tc_modes and not any(m in tc_modes for m in filter_mode):
                        return False
                if filter_module:
                    if tc_modules and not any(m in tc_modules for m in filter_module):
                        return False
                return True

            # ── Suite별 TC 사전 수집 (Plan 수와 무관하게 1회만 fetch) ────────
            log("\n  ⏳ Suite TC 수집 중...\n")
            suite_case_ids: dict = {}   # suite_id -> [case_id, ...]
            for suite in selected_suites:
                log(f"  📋 [{suite['name']}]")
                all_cases: list = []
                offset = 0
                limit  = 250
                while True:
                    data  = api_get(
                        f"get_cases/{PROJECT_ID}&suite_id={suite['id']}"
                        f"&limit={limit}&offset={offset}"
                    )
                    cases = data.get("cases", [])
                    all_cases.extend(cases)
                    if len(cases) < limit:
                        break
                    offset += limit
                filtered = [tc for tc in all_cases if match_tc(tc)]
                case_ids = [tc["id"] for tc in filtered]
                suite_case_ids[suite["id"]] = case_ids
                log(f"     전체 TC: {len(all_cases)}개  →  필터 후: {len(case_ids)}개")

            # ── Plan 대상 목록 결정 ──────────────────────────────────────────
            if mode == "create":
                log("\n  ⏳ Plan 생성 중...")
                resp = api_post(f"add_plan/{PROJECT_ID}", {
                    "name"        : plan_name,
                    "milestone_id": milestone_id,
                })
                if resp.status_code not in (200, 201):
                    raise RuntimeError(f"Plan 생성 실패 [{resp.status_code}]: {resp.text[:200]}")
                plan_data = resp.json()
                new_plan_id = plan_data.get("id")
                if not new_plan_id:
                    raise RuntimeError(f"Plan ID 없음: {plan_data}")
                log(f"  ✅ Plan 생성 완료  (ID: {new_plan_id})")
                plan_targets = [{"id": new_plan_id, "name": plan_name}]
            else:
                plan_targets = st.get("plan_ids") or [{"id": st["plan_id"], "name": plan_name}]

            # ── 각 Plan에 Suite Entry 추가 ───────────────────────────────────
            self._plan_urls = []
            for plan_target in plan_targets:
                target_id   = plan_target["id"]
                target_name = plan_target["name"]
                log(f"\n  📌 Plan [{target_id}] {target_name}")

                for suite in selected_suites:
                    case_ids = suite_case_ids[suite["id"]]
                    entry_payload = {
                        "suite_id"   : suite["id"],
                        "name"       : suite["name"],
                        "include_all": False,
                        "case_ids"   : case_ids if case_ids else [-1],
                    }
                    if assigned_to_id is not None:
                        entry_payload["assignedto_id"] = assigned_to_id
                    resp2 = api_post(f"add_plan_entry/{target_id}", entry_payload)
                    if resp2.status_code not in (200, 201):
                        log(f"     ⚠️  [{suite['name']}] 실패 [{resp2.status_code}]: {resp2.text[:80]}")
                    else:
                        log(f"     ✅ [{suite['name']}] Run 생성 완료")

                url = f"{BASE_URL}/index.php?/plans/view/{target_id}"
                self._plan_urls.append((target_name, url))

            # ── 완료 ────────────────────────────────────────────────────────
            log("\n  🎉 모든 작업 완료!")
            for name_t, url_t in self._plan_urls:
                log(f"  {name_t}: {url_t}")
            self.app.after(0, self._on_success)

        except Exception as exc:
            log(f"\n  ❌ 오류 발생: {exc}")
            self.app.after(0, self._on_error)

    # ── 완료 / 에러 콜백 ────────────────────────────────────────────────────
    def _on_success(self):
        """완료 후 각 Plan URL 클릭 링크와 전체 복사 버튼을 표시한다."""
        self._progress_bar.stop()

        for w in self._url_frm.winfo_children():
            w.destroy()

        for plan_name, url in self._plan_urls:
            row = tk.Frame(self._url_frm, bg="white")
            row.pack(anchor="w", pady=1)
            lbl = tk.Label(
                row,
                text=f"  🔗  {plan_name}",
                fg="#1a5276", font=("Segoe UI", 9, "underline"),
                bg="white", cursor="hand2"
            )
            lbl.pack(side="left")
            lbl.bind("<Button-1>", lambda _, u=url: webbrowser.open(u))
            ttk.Button(
                row, text="URL 복사", width=10,
                command=lambda u=url: self._copy_single_url(u)
            ).pack(side="left", padx=6)

        if len(self._plan_urls) > 1:
            ttk.Button(
                self._url_frm, text="전체 URL 복사", width=14,
                command=self._copy_all_urls
            ).pack(anchor="w", padx=4, pady=(4, 0))

        self._url_frm.pack(anchor="w", pady=4)
        self.app._btn_back.config(state="normal")
        self.app._btn_next.config(state="normal")

    def _on_error(self):
        self._progress_bar.stop()
        self.app._btn_back.config(state="normal")
        self.app._btn_next.config(state="normal")

    def _copy_single_url(self, url: str):
        """단일 Plan URL을 클립보드에 복사한다."""
        self.app.clipboard_clear()
        self.app.clipboard_append(url)
        messagebox.showinfo("복사 완료", "URL이 클립보드에 복사되었습니다.")

    def _copy_all_urls(self):
        """모든 Plan URL을 줄바꿈으로 구분하여 클립보드에 복사한다."""
        text = "\n".join(url for _, url in self._plan_urls)
        self.app.clipboard_clear()
        self.app.clipboard_append(text)
        messagebox.showinfo("복사 완료", f"{len(self._plan_urls)}개 URL이 클립보드에 복사되었습니다.")


# ════════════════════════════════════════════════════════════════════════════════
# 진입점
# ════════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    app = WizardApp()
    app.mainloop()
