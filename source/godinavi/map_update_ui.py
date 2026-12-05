from __future__ import annotations
from godinavi.ui_fonts import current_font_family

import json
import os
import threading
from modal_window import bind_modal_drag
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path

from map_updater import download_and_install, fetch_manifest, load_local_version, update_is_available
from modal_window import activate_modal, bind_modal_drag, bind_modal_escape, modal_font_family, place_modal
from config_store import load_section, save_section
from .window_attachment import attach_above


TEXTS = {'ZH': {'title': '地圖資料更新',
     'current': '目前地圖版本',
     'latest': '最新地圖版本',
     'size': '下載大小',
     'checking': '正在檢查地圖更新…',
     'latest_status': '地圖已是最新版本。',
     'available': '有新的地圖資料。',
     'downloading': '正在下載地圖資料…',
     'installed': '地圖更新完成。',
     'failed': '無法檢查或安裝地圖更新。',
     'update': '更新',
     'later': '稍後',
     'retry': '重試',
     'close': '關閉',
     'prompt_message': '有新的地圖與怪物資料。\n要立即下載嗎？',
     'prompt_yes': '是',
     'prompt_tomorrow': '明天再提醒'},
    "KR": {
        "title": "지도 데이터 업데이트", "current": "현재 지도 버전", "latest": "최신 지도 버전",
        "size": "다운로드 크기", "checking": "업데이트를 확인하고 있습니다...",
        "latest_status": "현재 최신 지도입니다.", "available": "새 지도 데이터가 있습니다.",
        "downloading": "지도 데이터를 다운로드하고 있습니다...", "installed": "지도 업데이트가 완료되었습니다.",
        "failed": "지도 업데이트를 확인하거나 설치하지 못했습니다.", "update": "업데이트",
        "later": "나중에", "retry": "다시 시도", "close": "닫기",
        "prompt_message": "새로운 맵 & 몬스터 자료 업데이트가 있습니다.\n지금 받으시겠습니까?",
        "prompt_yes": "예", "prompt_tomorrow": "내일 다시 알림",
    },
    "JP": {
        "title": "マップデータ更新", "current": "現在のマップバージョン", "latest": "最新のマップバージョン",
        "size": "ダウンロードサイズ", "checking": "更新を確認しています...",
        "latest_status": "マップは最新です。", "available": "新しいマップデータがあります。",
        "downloading": "マップデータをダウンロードしています...", "installed": "マップ更新が完了しました。",
        "failed": "マップ更新を確認またはインストールできませんでした。", "update": "更新",
        "later": "後で", "retry": "再試行", "close": "閉じる",
        "prompt_message": "新しいマップ＆モンスターデータがあります。\n今すぐダウンロードしますか？",
        "prompt_yes": "はい", "prompt_tomorrow": "明日もう一度通知",
    },
    "EN": {
        "title": "Map Data Update", "current": "Current map version", "latest": "Latest map version",
        "size": "Download size", "checking": "Checking for map updates...",
        "latest_status": "Your maps are up to date.", "available": "New map data is available.",
        "downloading": "Downloading map data...", "installed": "Map update completed.",
        "failed": "Could not check or install the map update.", "update": "Update",
        "later": "Later", "retry": "Retry", "close": "Close",
        "prompt_message": "New map and monster data is available.\nWould you like to download it now?",
        "prompt_yes": "Yes", "prompt_tomorrow": "Remind me tomorrow",
    },
}


def map_reminder_path():
    return Path(os.environ.get("LOCALAPPDATA", Path.cwd())) / "GodiNavi" / "map-update-reminder.json"


def map_update_prompt_is_snoozed(path=None, today=None):
    today = today or date.today()
    if path is None:
        payload = load_section("map_update_reminder", {}, (map_reminder_path(),))
    else:
        path = Path(path)
        try:
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return False
    try:
        remind_after = date.fromisoformat(str(payload.get("remindAfter", "")))
    except (ValueError, AttributeError):
        return False
    return today < remind_after


def snooze_map_update_prompt(path=None, today=None):
    today = today or date.today()
    payload = {"remindAfter": (today + timedelta(days=1)).isoformat()}
    if path is None:
        save_section("map_update_reminder", payload)
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


class MapUpdateUI:
    def __init__(self, root, app_dir, language_provider, state_callback=None, installed_callback=None, target_rect_provider=None, owner_hwnd_provider=None, prompt_decision_callback=None, before_install_callback=None, preview_decision_callback=None):
        self.root = root
        self.app_dir = Path(app_dir)
        self.language_provider = language_provider
        self.state_callback = state_callback
        self.installed_callback = installed_callback
        self.target_rect_provider = target_rect_provider
        self.owner_hwnd_provider = owner_hwnd_provider
        self.prompt_decision_callback = prompt_decision_callback
        self.before_install_callback = before_install_callback
        self.preview_decision_callback = preview_decision_callback
        self.drag_origin = None
        self.state = "idle"
        self.manifest = None
        self.error = ""
        self.progress = 0
        self.window = None
        self.labels = {}
        self.progress_canvas = None
        self.primary_button = None
        self.secondary_button = None
        self.prompt_window = None
        self.prompt_preview = False
        self.busy = False

    @property
    def update_available(self):
        return self.state == "available"

    def language(self):
        value = self.language_provider()
        return value if value in TEXTS else "EN"

    def check(self, show_window=False):
        if show_window:
            self.open()
        if self.busy:
            return
        self.busy = True
        self.state = "checking"
        self.error = ""
        self._changed()
        threading.Thread(target=self._check_worker, daemon=True, name="godinavi-map-check").start()

    def _check_worker(self):
        try:
            manifest = fetch_manifest()
            state = "available" if update_is_available(load_local_version(self.app_dir), manifest) else "latest"
            self.root.after(0, lambda: self._finish_check(manifest, state, ""))
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
            self.root.after(0, lambda: self._finish_check(None, "error", detail))

    def _finish_check(self, manifest, state, error):
        self.busy = False
        self.manifest = manifest
        self.state = state
        self.error = error
        self._changed()

    def install(self):
        self._close_update_prompt()
        if self.busy or not self.manifest:
            return
        if self.before_install_callback:
            self.before_install_callback()
        self.busy = True
        self.state = "downloading"
        self.progress = 0
        self._changed()
        threading.Thread(target=self._install_worker, daemon=True, name="godinavi-map-install").start()

    def show_update_prompt(self, force=False, preview=False):
        if not force and (self.state != "available" or map_update_prompt_is_snoozed()):
            return
        if self.prompt_window and self.prompt_window.winfo_exists():
            self.prompt_window.deiconify()
            self.prompt_window.lift()
            activate_modal(self.prompt_window)
            return
        text = TEXTS[self.language()]
        self.prompt_preview = preview
        win = tk.Toplevel(self.root)
        self.prompt_window = win
        win.overrideredirect(True)
        win.configure(bg="#17130f")
        win.transient(self.root)
        frame = tk.Frame(win, bg="#17130f", padx=10, pady=10, highlightbackground="#d8b15a", highlightthickness=1)
        frame.pack(fill="both", expand=True)
        family = modal_font_family(win, self.language())
        header = tk.Frame(frame, bg="#5a4932")
        header.pack(fill="x", pady=(0, 14))
        title = tk.Label(header, text=text["title"], bg="#5a4932", fg="#ffe09a", anchor="w", padx=14, pady=10, font=(family, 12, "bold"))
        title.pack(fill="x")
        tk.Label(frame, text=text["prompt_message"], bg="#17130f", fg="#f1e5c7", anchor="w", justify="left", padx=8, pady=10, font=(family, 10)).pack(fill="both", expand=True)
        footer = tk.Frame(frame, bg="#17130f")
        footer.pack(side="bottom", fill="x", pady=(14, 0))
        tk.Button(footer, text=text["prompt_yes"], command=self._accept_update_prompt, relief="flat", bg="#6b5537", fg="#fff1c9", activebackground="#806846", activeforeground="#ffffff", padx=18, pady=7, font=(family, 9, "bold")).pack(side="right")
        tk.Button(footer, text=text["prompt_tomorrow"], command=self._snooze_update_prompt, relief="flat", bg="#2a2118", fg="#f1e5c7", activebackground="#443422", activeforeground="#ffffff", padx=14, pady=7, font=(family, 9)).pack(side="right", padx=(0, 8))
        _owner, bounds = place_modal(win, minimum_width=500, minimum_height=220, position_key="map_update_prompt")
        bind_modal_drag(win, (header, title), lambda: bounds, position_key="map_update_prompt")
        bind_modal_escape(win, self._close_update_prompt)

    def _close_update_prompt(self):
        if self.prompt_window and self.prompt_window.winfo_exists():
            self.prompt_window.destroy()
        self.prompt_window = None

    def _accept_update_prompt(self):
        self._close_update_prompt()
        if self.prompt_preview:
            self.prompt_preview = False
            if self.preview_decision_callback:
                self.preview_decision_callback("accepted")
            return
        if self.prompt_decision_callback:
            self.prompt_decision_callback("accepted")
        self.open()

    def _snooze_update_prompt(self):
        if self.prompt_preview:
            self._close_update_prompt()
            self.prompt_preview = False
            if self.preview_decision_callback:
                self.preview_decision_callback("declined")
            return
        snooze_map_update_prompt()
        self._close_update_prompt()
        if self.prompt_decision_callback:
            self.prompt_decision_callback("declined")

    def _install_worker(self):
        try:
            result = download_and_install(self.manifest, self.app_dir, self._record_progress)
            self.root.after(0, lambda: self._finish_install(result, ""))
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
            self.root.after(0, lambda: self._finish_install(None, detail))

    def _record_progress(self, downloaded, total):
        value = max(0, min(100, round(downloaded * 100 / total))) if total else 0
        if value != self.progress:
            self.progress = value
            self.root.after(0, self._refresh)

    def _finish_install(self, result, error):
        self.busy = False
        self.error = error
        self.state = "installed" if result else "error"
        if result and self.installed_callback:
            self.installed_callback()
        self._changed()

    def _changed(self):
        if self.state_callback:
            self.state_callback()
        self._refresh()

    def open(self):
        if self.window and self.window.winfo_exists():
            self.window.deiconify()
            owner = self.owner_hwnd_provider() if self.owner_hwnd_provider else None
            if owner:
                attach_above(self.window, owner)
            else:
                self.window.lift()
            activate_modal(self.window)
            self._refresh()
            return
        win = tk.Toplevel(self.root)
        self.window = win
        bind_modal_escape(win, self.close)
        win.overrideredirect(True)
        win.configure(bg="#17130f")
        win.resizable(False, False)
        win.transient(self.root)
        frame = tk.Frame(win, bg="#17130f", padx=10, pady=10, highlightbackground="#d8b15a", highlightthickness=1)
        frame.pack(fill="both", expand=True)
        header = tk.Frame(frame, bg="#5a4932")
        header.pack(fill="x", pady=(0, 12))
        self.labels["title"] = tk.Label(header, bg="#5a4932", fg="#ffe09a", anchor="w", padx=12, pady=9, font=(current_font_family(), 13, "bold"))
        self.labels["title"].pack(side="left", fill="x", expand=True)
        tk.Button(header, text="×", command=self.close, bg="#5a4932", fg="#ffffff", activebackground="#6b5537", activeforeground="#ffffff", relief="flat", bd=0, padx=12, font=(current_font_family(), 13, "bold")).pack(side="right", fill="y")
        bind_modal_drag(win, (header, self.labels["title"]))
        for key in ("current", "latest", "size"):
            row = tk.Frame(frame, bg="#17130f")
            row.pack(fill="x", pady=3)
            self.labels[key + "_name"] = tk.Label(row, bg="#17130f", fg="#bda982", anchor="w", width=19, font=(current_font_family(), 9))
            self.labels[key + "_name"].pack(side="left")
            self.labels[key] = tk.Label(row, bg="#2a2118", fg="#fff1c9", anchor="w", padx=9, pady=4, width=24, font=(current_font_family(), 9, "bold"))
            self.labels[key].pack(side="left", fill="x", expand=True)
        self.labels["status"] = tk.Label(frame, bg="#17130f", fg="#f1e5c7", anchor="w", justify="left", wraplength=410, pady=12, font=(current_font_family(), 9))
        self.labels["status"].pack(fill="x")
        self.progress_canvas = tk.Canvas(frame, height=14, bg="#2a2118", highlightthickness=1, highlightbackground="#5a4932")
        self.progress_canvas.pack(fill="x", pady=(0, 12))
        buttons = tk.Frame(frame, bg="#17130f")
        buttons.pack(fill="x")
        self.primary_button = tk.Button(buttons, relief="flat", bg="#6b5537", fg="#fff1c9", activebackground="#806846", activeforeground="#ffffff", padx=18, pady=6, font=(current_font_family(), 9, "bold"))
        self.primary_button.pack(side="right")
        self.secondary_button = tk.Button(buttons, command=self.close, relief="flat", bg="#2a2118", fg="#f1e5c7", activebackground="#443422", activeforeground="#ffffff", padx=18, pady=6, font=(current_font_family(), 9))
        self.secondary_button.pack(side="right", padx=(0, 7))
        win.update_idletasks()
        self._center_window()
        self._refresh()

    def _center_window(self):
        self.window.update_idletasks()
        width, height = self.window.winfo_reqwidth(), self.window.winfo_reqheight()
        rect = self.target_rect_provider() if self.target_rect_provider else None
        if rect:
            left, top, right, bottom = rect
            x, y = left + (right - left - width) // 2, top + (bottom - top - height) // 2
        else:
            x, y = (self.window.winfo_screenwidth() - width) // 2, (self.window.winfo_screenheight() - height) // 2
        self.window.geometry(f"+{max(0, x)}+{max(0, y)}")
        owner = self.owner_hwnd_provider() if self.owner_hwnd_provider else None
        if owner:
            attach_above(self.window, owner, max(0, x), max(0, y))



    def close(self):
        if self.window and self.window.winfo_exists():
            self.window.withdraw()

    def _refresh(self):
        if not self.window or not self.window.winfo_exists():
            return
        text = TEXTS[self.language()]
        self.labels["title"].configure(text=text["title"])
        for key in ("current", "latest", "size"):
            self.labels[key + "_name"].configure(text=text[key])
        self.labels["current"].configure(text=load_local_version(self.app_dir))
        self.labels["latest"].configure(text=self.manifest["version"] if self.manifest else "-")
        size = self.manifest["size"] if self.manifest else 0
        self.labels["size"].configure(text=f"{size / 1024 / 1024:.1f} MB" if size else "-")
        status_key = "latest_status" if self.state == "latest" else (self.state if self.state in text else "checking")
        status = text[status_key]
        if self.state == "downloading":
            status += f"  {self.progress}%"
        elif self.state == "error" and self.error:
            status += f"\n{self.error}"
        self.labels["status"].configure(text=status, fg="#ff7770" if self.state == "error" else "#f1e5c7")
        self.progress_canvas.delete("all")
        self.progress_canvas.update_idletasks()
        width = max(1, self.progress_canvas.winfo_width() - 2)
        fill = self.progress if self.state == "downloading" else (100 if self.state in ("latest", "installed") else 0)
        self.progress_canvas.create_rectangle(1, 1, 1 + width * fill / 100, 13, fill="#d8b15a", outline="")
        if self.state == "available":
            self.primary_button.configure(text=text["update"], command=self.install, state="normal")
            self.secondary_button.configure(text=text["later"])
        elif self.state == "error":
            self.primary_button.configure(text=text["retry"], command=lambda: self.check(False), state="normal")
            self.secondary_button.configure(text=text["close"])
        else:
            self.primary_button.configure(text=text["update"], command=self.install, state="disabled")
            self.secondary_button.configure(text=text["close"])
