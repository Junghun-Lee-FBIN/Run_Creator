"""setup_gui.py — TestRail Automation Tool Build GUI

1개 exe 빌드: create_plan_gui.exe
"""

import os
import sys
import shutil
import subprocess
import threading
import tkinter as tk
from tkinter import ttk
import ctypes

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ── 빌드 대상 정의 ────────────────────────────────────────────────────────────
BUILDS = [
    {"name": "create_plan_gui.exe", "script": "create_plan_gui.py", "console": False},
]
HIDDEN_IMPORTS = ["dotenv", "requests", "urllib3"]
ADD_DATA       = "config_loader.py;."

COLOR_HDR  = "#1a5276"
FONT_TITLE = ("Segoe UI", 13, "bold")
FONT_BODY  = ("Segoe UI", 11)
FONT_MONO  = ("Consolas", 10)


class SetupApp(tk.Tk):
    """PyInstaller 빌드 진행 상황을 게이지로 표시하는 GUI."""

    def __init__(self):
        super().__init__()
        self.title("TestRail  Build Setup")
        self.resizable(False, False)
        self.geometry("620x330")

        self._total   = 3 + len(BUILDS)
        self._current = 0

        self._build_ui()
        self.after(400, self._start)

    def _build_ui(self):
        hdr = tk.Frame(self, bg=COLOR_HDR, height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Label(
            hdr, text="  TestRail Automation Tool  —  Build Setup",
            bg=COLOR_HDR, fg="white", font=FONT_TITLE
        ).pack(side="left", padx=16, pady=14)

        body = tk.Frame(self, bg="white")
        body.pack(fill="both", expand=True, padx=24, pady=18)

        self._step_var = tk.StringVar(value="준비 중...")
        tk.Label(body, textvariable=self._step_var,
                 font=FONT_BODY, bg="white", anchor="w").pack(fill="x")

        self._pbar = ttk.Progressbar(
            body, mode="determinate",
            maximum=self._total, length=560
        )
        self._pbar.pack(fill="x", pady=(8, 2))

        self._cnt_var = tk.StringVar(value=f"0 / {self._total}")
        tk.Label(body, textvariable=self._cnt_var,
                 font=("Segoe UI", 10), fg="#777", bg="white",
                 anchor="e").pack(fill="x")

        self._detail_var = tk.StringVar(value="")
        tk.Label(body, textvariable=self._detail_var,
                 font=FONT_MONO, fg="#999", bg="white",
                 anchor="w", wraplength=560).pack(fill="x", pady=(6, 0))

        self._sub = ttk.Progressbar(body, mode="indeterminate", length=560)
        self._sub.pack(fill="x", pady=(4, 0))
        self._sub.pack_forget()

        self._result_var = tk.StringVar(value="")
        self._result_lbl = tk.Label(
            body, textvariable=self._result_var,
            font=("Segoe UI", 12, "bold"), bg="white", anchor="w"
        )
        self._result_lbl.pack(fill="x", pady=(10, 0))

        self._close_btn = ttk.Button(
            body, text="닫기", command=self.destroy, width=12
        )

    def _set(self, msg: str, detail: str = ""):
        self._step_var.set(msg)
        self._detail_var.set(detail)
        self.update_idletasks()

    def _advance(self):
        self._current += 1
        self._pbar["value"] = self._current
        self._cnt_var.set(f"{self._current} / {self._total}")
        self.update_idletasks()

    def _show_sub(self, visible: bool):
        if visible:
            self._sub.pack(fill="x", pady=(4, 0))
            self._sub.start(14)
        else:
            self._sub.stop()
            self._sub.pack_forget()
        self.update_idletasks()

    def _start(self):
        threading.Thread(target=self._run_thread, daemon=True).start()

    def _run_thread(self):
        base = os.path.dirname(os.path.abspath(__file__))

        try:
            # [1] .env 확인
            self.after(0, lambda: self._set(
                f"[1 / {self._total}]  .env 파일 확인 중..."
            ))
            if not os.path.exists(os.path.join(base, ".env")):
                self.after(0, lambda: self._fail(
                    ".env 파일이 없습니다.\n.env 파일을 생성 후 다시 실행하세요."
                ))
                return
            self.after(0, self._advance)

            # [2] Python 확인
            ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            self.after(0, lambda: self._set(
                f"[2 / {self._total}]  Python 확인",
                f"Python {ver}"
            ))
            self.after(0, self._advance)

            # [3] pip install
            self.after(0, lambda: self._set(
                f"[3 / {self._total}]  라이브러리 설치 중...",
                "pip install requests  python-dotenv  pyinstaller"
            ))
            self.after(0, lambda: self._show_sub(True))
            r = subprocess.run(
                [sys.executable, "-m", "pip", "install",
                 "requests", "python-dotenv", "pyinstaller", "--quiet"],
                capture_output=True, text=True, cwd=base
            )
            self.after(0, lambda: self._show_sub(False))
            if r.returncode != 0:
                err = r.stderr[:300]
                self.after(0, lambda e=err: self._fail(
                    f"라이브러리 설치 실패:\n{e}"
                ))
                return
            self.after(0, self._advance)

            # [4+] PyInstaller 빌드
            for idx, build in enumerate(BUILDS, start=4):
                name   = build["name"]
                script = build["script"]

                self.after(0, lambda i=idx, n=name, s=script: self._set(
                    f"[{i} / {self._total}]  {n}  빌드 중...",
                    f"PyInstaller --onefile {s}"
                ))
                self.after(0, lambda: self._show_sub(True))

                subprocess.run(
                    ["taskkill", "/f", "/im", name],
                    capture_output=True
                )

                exe_path = os.path.join(base, name)
                if os.path.exists(exe_path):
                    try:
                        os.remove(exe_path)
                    except Exception as e:
                        self.after(0, lambda: self._show_sub(False))
                        self.after(0, lambda n=name, e=e: self._fail(
                            f"{n} 삭제 실패 (프로그램이 실행 중일 수 있습니다):\n{e}"
                        ))
                        return

                cmd = [
                    sys.executable, "-m", "PyInstaller",
                    "--onefile",
                    "--console" if build["console"] else "--noconsole",
                    "--distpath", ".",
                    "--workpath", "build",
                    "--specpath", ".",
                    "--hidden-import", "dotenv",
                    "--hidden-import", "requests",
                    "--hidden-import", "urllib3",
                    "--add-data", ADD_DATA,
                    script,
                ]
                r = subprocess.run(
                    cmd, capture_output=True, text=True, cwd=base
                )

                for path in [
                    os.path.join(base, "build"),
                    os.path.join(base, script.replace(".py", ".spec")),
                ]:
                    if os.path.isdir(path):
                        shutil.rmtree(path, ignore_errors=True)
                    elif os.path.isfile(path):
                        try:
                            os.remove(path)
                        except Exception:
                            pass

                self.after(0, lambda: self._show_sub(False))

                if not os.path.exists(exe_path):
                    err = (r.stderr or r.stdout or "알 수 없는 오류")[-400:]
                    self.after(0, lambda n=name, e=err: self._fail(
                        f"{n} 빌드 실패:\n{e}"
                    ))
                    return

                self.after(0, self._advance)

            self.after(0, self._success)

        except Exception as exc:
            self.after(0, lambda e=str(exc): self._fail(f"예외 발생:\n{e}"))

    def _success(self):
        self._pbar["value"] = self._total
        self._cnt_var.set(f"{self._total} / {self._total}")
        self._result_var.set("빌드 완료!")
        self._result_lbl.config(fg="#1a7a1a")
        self._step_var.set("모든 exe 빌드가 성공적으로 완료되었습니다.")
        self._detail_var.set("")
        self._close_btn.pack(pady=(8, 0))

    def _fail(self, msg: str):
        self._result_var.set("빌드 실패")
        self._result_lbl.config(fg="#c0392b")
        self._step_var.set(msg)
        self._detail_var.set("")
        self._close_btn.pack(pady=(8, 0))


if __name__ == "__main__":
    app = SetupApp()
    app.mainloop()
