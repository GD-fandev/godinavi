import window_policy as wp
from modal_window import bind_modal_drag
from godinavi.ui_fonts import current_font_family
from auto_ui.mode import legacy_enabled
from auto_ui.region_display import exclude_from_capture
from auto_ui.service import service as auto_regions
from auto_ui.diagnostics import emit as emit_ocr_diagnostic
from godinavi.process_match import matches_game_process
from languages import language_badge
import ctypes
import difflib
import json
import os
import re
import sys
import threading
import time
import tkinter as tk
import unicodedata
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes
from pathlib import Path
from tkinter import messagebox, ttk

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps, ImageTk
from capture_coordinator import CaptureCoordinator
from map_store import MapStore
from v2_assets import V2AssetStore
from v2_runtime_assets import installed_data_root, materialize_runtime_assets
from app_update_checker import APP_VERSION, fetch_latest_release, is_newer_version
from config_store import AUXILIARY_KEYS
from godinavi.map_geometry import project_coordinate
from godinavi.world_map_hotkey import WorldMapHotkey
from godinavi.world_map_overlay import draw_overlay as draw_world_overlay, marker_visibility, reaper_schedule, draw_clock, clock_text, map_pk_level, COLORS as WORLD_MAP_COLORS
from godinavi.map_annotations import annotate_points, draw_party_name


if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    v2_data = installed_data_root()
    BUNDLE_DIR = materialize_runtime_assets(v2_data) if v2_data else Path(getattr(sys, "_MEIPASS", APP_DIR))
    RESOURCE_DIR = v2_data if v2_data else APP_DIR
    V2_MANAGED_INSTALL = v2_data is not None
else:
    APP_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = APP_DIR.parent
    BUNDLE_DIR = RESOURCE_DIR / "private" / "content-source" / "runtime"
    V2_MANAGED_INSTALL = False

LOCAL_APPDATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
CONFIG_PATH = LOCAL_APPDATA / "GodiNavi" / "godinavi-config.json"
MAP_STORE = MapStore(RESOURCE_DIR)
ASSET_STORE = V2AssetStore(RESOURCE_DIR)


class PerformanceMetrics:
    """Low-overhead rolling performance log for field diagnostics."""

    def __init__(self, enabled, path=None, interval=10.0):
        self.enabled = bool(enabled)
        self.path = Path(path or (LOCAL_APPDATA / "GodiNavi" / "performance.log"))
        if not self.enabled:
            try:
                self.path.unlink(missing_ok=True)
            except OSError:
                pass
        self.interval = float(interval)
        self.lock = threading.Lock()
        self.metrics = {}
        self.started_at = time.perf_counter()
        self.process_cpu_at = time.process_time()

    def record(self, name, elapsed, cpu_elapsed=0.0):
        if not self.enabled:
            return
        with self.lock:
            item = self.metrics.setdefault(name, [0, 0.0, 0.0, 0.0])
            item[0] += 1
            item[1] += max(0.0, float(elapsed))
            item[2] = max(item[2], max(0.0, float(elapsed)))
            item[3] += max(0.0, float(cpu_elapsed))

    def flush_if_due(self, state="", force=False):
        if not self.enabled:
            return
        now = time.perf_counter()
        wall_seconds = now - self.started_at
        if not force and wall_seconds < self.interval:
            return
        process_cpu_now = time.process_time()
        process_cpu_seconds = max(0.0, process_cpu_now - self.process_cpu_at)
        logical_cpus = max(1, os.cpu_count() or 1)
        normalized_cpu = process_cpu_seconds / max(wall_seconds, 0.001) / logical_cpus * 100.0
        core_equivalent = process_cpu_seconds / max(wall_seconds, 0.001) * 100.0
        with self.lock:
            snapshot = self.metrics
            self.metrics = {}
            self.started_at = now
            self.process_cpu_at = process_cpu_now
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            f"[{timestamp}] window={wall_seconds:.2f}s cpu={normalized_cpu:.1f}% "
            f"core_equivalent={core_equivalent:.1f}% logical_cpus={logical_cpus} {state}".rstrip()
        ]
        for name in sorted(snapshot):
            count, total, maximum, cpu_total = snapshot[name]
            average_ms = total / max(1, count) * 1000.0
            lines.append(
                f"  {name}: count={count} avg={average_ms:.2f}ms "
                f"max={maximum * 1000.0:.2f}ms total={total * 1000.0:.2f}ms "
                f"cpu_total={cpu_total * 1000.0:.2f}ms"
            )
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write("\n".join(lines) + "\n")
        except OSError:
            self.enabled = False

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
OCR_LANGUAGE_BY_UI = {'ZH': 'zh-TW', "KR": "ko", "JP": "ja", "EN": "en"}
ERROR_ALREADY_EXISTS = 183
GWL_EXSTYLE = -20
GWLP_HWNDPARENT = -8
GA_ROOT = 2
GW_OWNER = 4
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TRANSPARENT = 0x00000020
HWND_TOPMOST = wintypes.HWND(-1)
HWND_TOP = wintypes.HWND(0)
HWND_NOTOPMOST = wintypes.HWND(-2)
SW_SHOWNOACTIVATE = 4
SW_HIDE = 0
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_SHOWWINDOW = 0x0040
VK_F10 = 0x79

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

try:
    user32.SetProcessDPIAware()
except Exception:
    pass

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
user32.SetWindowLongPtrW.restype = ctypes.c_void_p
user32.EnableWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
user32.EnableWindow.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE


def is_toggle_key_down():
    return bool(user32.GetAsyncKeyState(VK_F10) & 0x8000)


def avoid_overlapping_rect(rect, obstacle, bounds):
    """Move rect inside bounds by the shortest axis needed to clear obstacle."""
    left, top, right, bottom = rect
    obs_left, obs_top, obs_right, obs_bottom = obstacle
    bound_left, bound_top, bound_right, bound_bottom = bounds
    if right <= obs_left or left >= obs_right or bottom <= obs_top or top >= obs_bottom:
        return left, top

    candidates = [
        (obs_left - (right - left), top),
        (obs_right, top),
        (left, obs_top - (bottom - top)),
        (left, obs_bottom),
    ]
    valid = [
        (x, y) for x, y in candidates
        if x >= bound_left and y >= bound_top
        and x + (right - left) <= bound_right
        and y + (bottom - top) <= bound_bottom
    ]
    if not valid:
        return left, top
    return min(valid, key=lambda point: abs(point[0] - left) + abs(point[1] - top))


DEFAULT_OCR_INTERVAL_MS = 250
NAME_OCR_REFRESH_SECONDS = 1.0


def normalized_ocr_interval_ms(value):
    try:
        interval = int(value)
    except (TypeError, ValueError):
        interval = DEFAULT_OCR_INTERVAL_MS
    return max(100, min(interval, DEFAULT_OCR_INTERVAL_MS))


DEFAULT_CONFIG = {
    "process_name": "Godius.exe",
    "window_title": "Godius Client",
    "capture_region": None,
    "capture_reference_size": None,
    "coordinate_region": None,
    "coordinate_reference_size": None,
    "debug_x": 35,
    "debug_y": 35,
    "map_x": 1200,
    "map_y": 80,
    "map_offset_x": None,
    "map_offset_y": None,
    "map_unrestricted_x": None,
    "map_unrestricted_y": None,
    "map_size_scale": 1.0,
    "map_opacity_percent": 100,
    "world_map_size_scale": 1.0,
    "world_map_offset_x": None,
    "world_map_offset_y": None,
    "world_map_opacity_percent": 100,
    "dock_offset_x": None,
    "dock_offset_y": None,
    "dock_orientation": "horizontal",
    "dock_icon_scale": 1.0,
    "ocr_interval_ms": DEFAULT_OCR_INTERVAL_MS,
    "performance_logging_enabled": False,
    "map_match_hold_seconds": 2.0,
    "ui_language": None,
    "ocr_backend": "paddle",
    "ignored_app_update_version": None,
    "favorites": {'ZH': [], "KR": [], "JP": [], "EN": []},
    "favorite_presets": None,
    "favorite_active_preset": 0,
    "favorite_overlay_visible": False,
    "favorite_overlay_offset_x": None,
    "favorite_overlay_offset_y": None,
    "favorite_overlay_scale": 1.0,
    "favorite_overlay_opacity_percent": 100,
    "minimap_enabled": True,
    "minimap_boundary_restricted": True,
    "pk_zone_alert_enabled": True,
    "monster_list_overlay_enabled": False,
    "monster_list_overlay_scale": 1.0,
    "monster_list_overlay_opacity_percent": 100,
    "monster_list_overlay_orientation": "horizontal",
    "monster_list_overlay_offset_x": None,
    "monster_list_overlay_offset_y": None,
    "tutorial_read_flags": {},
    "tutorial_notice_dismissed": False,
    "clock_overlay_enabled": False,
    "clock_overlay_scale": 1.0,
    "clock_overlay_scale_normalized": False,
    "clock_overlay_opacity_percent": 100,
    "clock_24_hour_format": False,
    "clock_overlay_offset_x": None,
    "clock_overlay_offset_y": None,
    "clock_stopwatch_overlay_enabled": False,
    "clock_stopwatch_overlay_scale": 1.0,
    "clock_stopwatch_overlay_opacity_percent": 100,
    "clock_stopwatch_overlay_offset_x": None,
    "clock_stopwatch_overlay_offset_y": None,
    "clock_stopwatch_sound_volume": 60,
    "clock_stopwatch_five_second_alert": False,
    "clock_xp_tracking_enabled": False,
    "clock_xp_region": None,
    "clock_xp_reference_size": None,
    "clock_xp_measurements": [],
    "clock_alarms": [],
    "clock_alarm_sound_volume": 60,
}


def detect_windows_ui_language():
    from languages import detect_ui_language
    return detect_ui_language()


def load_config():
    if not CONFIG_PATH.exists():
        config = dict(DEFAULT_CONFIG)
        config["ui_language"] = detect_windows_ui_language()
        return config
    try:
        saved = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        config = {**DEFAULT_CONFIG, **saved}
        config["ocr_interval_ms"] = normalized_ocr_interval_ms(config.get("ocr_interval_ms"))
        if config.get("ui_language") not in ("KR", "JP", "EN", "ZH"):
            config["ui_language"] = detect_windows_ui_language()
        return config
    except Exception:
        config = dict(DEFAULT_CONFIG)
        config["ui_language"] = detect_windows_ui_language()
        return config


def save_config(config):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        current = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        current = current if isinstance(current, dict) else {}
    except (OSError, UnicodeError, json.JSONDecodeError):
        current = {}
    merged = dict(config)
    for key in AUXILIARY_KEYS:
        if key in current:
            merged[key] = current[key]
    temporary = CONFIG_PATH.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, CONFIG_PATH)


def contributors_for_map(map_record):
    if not isinstance(map_record, dict):
        return []
    raw_names = map_record.get("contributors", [])
    names = raw_names if isinstance(raw_names, list) else [raw_names]
    clean_names = []
    for raw_name in names:
        name = " ".join(str(raw_name).split()).strip()
        if name and name not in clean_names:
            clean_names.append(name[:40])
    return clean_names[:5]


def contributor_credit_prefix(map_record):
    if isinstance(map_record, dict) and str(map_record.get("credit_type", "")).strip().lower() == "supported":
        return "Supported by "
    return "Charted by "


STATUS_TEXTS = {
    "searching": {'ZH': '正在尋找 Godius 遊戲視窗', "KR": "Godius Client 탐색 중", "JP": "Godius Clientを検索中", "EN": "Searching for Godius Client"},
    "no_map_resize": {'ZH': '沒有可調整大小的小地圖。', "KR": "표시 중인 미니맵이 없어 크기를 조절할 수 없습니다.", "JP": "表示中のミニマップがないため、サイズを変更できません。", "EN": "No minimap is available to resize."},
    "resize_mode": {'ZH': '調整小地圖大小 · 拖曳黃色控制點 · 點選鎖頭完成', "KR": "미니맵 크기 조절 중 · 노란 꼭짓점을 드래그 · 자물쇠로 완료", "JP": "ミニマップのサイズ変更中・黄色いハンドルをドラッグ・鍵で完了", "EN": "Resizing minimap · Drag the yellow handle · Click the lock to finish"},
    "opacity": {'ZH': '小地圖透明度 {percent}%', "KR": "미니맵 불투명도 {percent}%", "JP": "ミニマップ不透明度 {percent}%", "EN": "Minimap opacity {percent}%"},
    "size": {'ZH': '小地圖大小 {percent}% · 放開控制點即可儲存', "KR": "미니맵 크기 {percent}% · 꼭짓점을 놓으면 저장", "JP": "ミニマップサイズ {percent}%・ハンドルを離すと保存", "EN": "Minimap size {percent}% · Release the handle to save"},
    "target_missing": {'ZH': '找不到 Godius 遊戲視窗。', "KR": "Godius Client 창을 찾지 못했습니다.", "JP": "Godius Clientウィンドウが見つかりません。", "EN": "Godius Client window was not found."},
    "need_name_region": {'ZH': '請從地圖選單開啟「編輯 OCR 範圍」，設定並儲存地圖名稱範圍。', "KR": "지도 메뉴에서 OCR 영역 편집을 열어 맵 이름 영역을 저장해 주세요.", "JP": "地図メニューからOCR領域編集を開き、マップ名の範囲を保存してください。", "EN": "Open Edit OCR region from the map menu and save the map-name region."},
    "need_coordinate_region": {'ZH': '請從地圖選單開啟「編輯 OCR 範圍」，設定並儲存座標範圍。', "KR": "지도 메뉴에서 OCR 영역 편집을 열어 좌표 영역을 저장해 주세요.", "JP": "地図メニューからOCR領域編集を開き、座標範囲を保存してください。", "EN": "Open Edit OCR region from the map menu and save the coordinate region."},
    "debug_overlap": {'ZH': 'GodiNavi 視窗遮住 OCR 範圍 · 請移動視窗', "KR": "GodiNavi 창이 OCR 영역을 가림 · 창을 옮겨 주세요", "JP": "GodiNaviウィンドウがOCR範囲を覆っています・ウィンドウを移動してください", "EN": "The GodiNavi window overlaps the OCR region · Move the window"},
    "map_overlap": {'ZH': '小地圖遮住 OCR 範圍 · 請在編輯模式中移動', "KR": "미니맵이 OCR 영역을 가림 · 수정 모드에서 옮겨 주세요", "JP": "ミニマップがOCR範囲を覆っています・編集モードで移動してください", "EN": "The minimap overlaps the OCR region · Move it in edit mode"},
    "capture_failed": {'ZH': '{backend} 擷取失敗：{error}', "KR": "{backend} 캡처 실패: {error}", "JP": "{backend}のキャプチャーに失敗: {error}", "EN": "{backend} capture failed: {error}"},
    "error": {'ZH': '錯誤：{error}', "KR": "오류: {error}", "JP": "エラー: {error}", "EN": "Error: {error}"},
    "black_frame": {'ZH': '已略過全黑畫面 · 保留上次有效狀態', "KR": "검은 캡처 프레임 폐기 · 마지막 정상 상태 유지", "JP": "黒いキャプチャーフレームを破棄・最後の正常状態を維持", "EN": "Discarded a black capture frame · Keeping the last valid state"},
    "confirmed": {'ZH': '已確認：{name} [{language}] · 相似度 {score:.0%}', "KR": "확정됨: {name} [{language}] · 유사도 {score:.0%}", "JP": "確定: {name} [{language}]・類似度 {score:.0%}", "EN": "Confirmed: {name} [{language}] · Similarity {score:.0%}"},
    "confirming": {'ZH': '正在確認地圖名稱（1/2）', "KR": "맵 이름 재확인 중 (1/2)", "JP": "マップ名を再確認中 (1/2)", "EN": "Confirming map name (1/2)"},
    "no_map_data": {'ZH': '已連續 5 秒未辨識到地圖名稱 · 無地圖資料', "KR": "맵 이름을 5초 이상 찾지 못함 · No Map Data", "JP": "マップ名を5秒以上検出できません・No Map Data", "EN": "Map name not found for 5 seconds · No Map Data"},
    "temporary_miss": {'ZH': '暫時無法辨識地圖名稱 · 保留目前地圖', "KR": "맵 이름 일시 인식 실패 · 현재 맵 유지", "JP": "マップ名を一時的に認識できません・現在のマップを維持", "EN": "Temporary map-name miss · Keeping the current map"},
    "finding_map": {'ZH': '正在搜尋已儲存的地圖名稱', "KR": "저장된 맵 이름을 찾는 중", "JP": "保存済みのマップ名を検索中", "EN": "Searching saved map names"},
    "minimized": {'ZH': 'Godius 已最小化，辨識暫停。', "KR": "Godius가 최소화되어 인식을 일시정지했습니다.", "JP": "Godiusが最小化されたため認識を一時停止しました。", "EN": "Recognition paused because Godius is minimized."},
    "other_foreground": {'ZH': '其他視窗位於前景，擷取暫停 · 保留上次有效狀態', "KR": "다른 창이 전면이라 캡처 일시정지 · 마지막 정상 상태 유지", "JP": "別のウィンドウが前面のためキャプチャーを一時停止・最後の正常状態を維持", "EN": "Capture paused while another window is in front · Keeping the last valid state"},
    "world_map_open": {'ZH': '世界地圖已開啟 · 按 F10 關閉', "KR": "월드맵 표시 중 · F10으로 닫기", "JP": "ワールドマップを表示中・F10で閉じる", "EN": "World map displayed · F10 to close"},
    "world_map_missing": {'ZH': '找不到世界地圖圖片：maps/other/worldmap.jpg', "KR": "월드맵 이미지를 찾을 수 없습니다: maps/other/worldmap.jpg", "JP": "ワールドマップ画像が見つかりません: maps/other/worldmap.jpg", "EN": "World map image not found: maps/other/worldmap.jpg"},
    "world_resize_mode": {'ZH': '調整世界地圖 · 右下角控制點／滑鼠滾輪 · 點選鎖頭完成', "KR": "월드맵 조정 중 · 우측 하단 손잡이/마우스 휠 · 자물쇠로 완료", "JP": "ワールドマップ調整中・右下ハンドル／マウスホイール・鍵で完了", "EN": "Adjusting world map · Bottom-right handle/mouse wheel · Click the lock to finish"},
    "world_opacity": {'ZH': '世界地圖透明度 {percent}%', "KR": "월드맵 불투명도 {percent}%", "JP": "ワールドマップ不透明度 {percent}%", "EN": "World map opacity {percent}%"},
    "world_size": {'ZH': '世界地圖大小 {percent}%', "KR": "월드맵 크기 {percent}%", "JP": "ワールドマップサイズ {percent}%", "EN": "World map size {percent}%"},
}

SECTION_LABELS = {'ZH': {'ocr': 'OCR', 'recognized': '辨識內容', 'status': '狀態', 'favorites': '我的最愛'},
    "KR": {"ocr": "OCR", "recognized": "인식된 내용", "status": "상태", "favorites": "즐겨찾기"},
    "JP": {"ocr": "OCR", "recognized": "認識結果", "status": "状態", "favorites": "お気に入り"},
    "EN": {"ocr": "OCR", "recognized": "Recognized Content", "status": "Status", "favorites": "Favorites"},
}

FAVORITE_TEXTS = {'ZH': {'register': '新增',
     'show': '顯示',
     'hide': '隱藏',
     'edit': '編輯',
     'done': '完成',
     'title': '我的最愛',
     'map_list': '地圖清單',
     'registered': '已登錄地點',
     'overlay_label': '浮動標籤',
     'destination': '目的地地圖名稱',
     'command': '要複製的指令',
     'add': '新增',
     'update': '更新',
     'delete': '刪除',
     'close': '關閉',
     'empty': '尚未登錄地點，請先新增地點。',
     'show_first': '請先顯示浮動視窗。',
     'limit': '最多可登錄五個地點。',
     'select_map': '請選擇地圖或輸入目的地。',
     'invalid': '',
     'map_name': '地圖名稱',
     'label': '標籤',
     'saved': '已儲存我的最愛。',
     'search': '搜尋地圖名稱',
     'preset': '預設組',
     'drag_hint': '使用滑鼠滾輪調整透明度'},
    "KR": {
        "register": "등록", "show": "표시", "hide": "비표시", "edit": "편집", "done": "완료",
        "title": "즐겨찾기 등록", "map_list": "맵 목록", "registered": "등록된 장소",
        "overlay_label": "오버레이 글자", "destination": "이동할 맵 이름", "command": "복사될 명령어",
        "add": "등록", "update": "내용 수정", "delete": "삭제", "close": "닫기",
        "empty": "등록된 장소가 없습니다. 먼저 장소를 등록해주세요.",
        "show_first": "먼저 오버레이를 켜주세요.", "limit": "즐겨찾기는 최대 5개까지 등록할 수 있습니다.",
        "select_map": "왼쪽 맵 목록에서 장소를 선택하거나 이동할 맵 이름을 입력해주세요.",
        "invalid": "영어 환경에서는 즐겨찾기 기능을 사용할 수 없습니다.",
        "map_name": "맵 이름", "label": "표시", "saved": "즐겨찾기를 저장했습니다.",
        "search": "맵 이름 검색",
        "preset": "프리셋", "drag_hint": "마우스 휠로 투명도 조절",
    },
    "JP": {
        "register": "登録", "show": "表示", "hide": "非表示", "edit": "編集", "done": "完了",
        "title": "お気に入り登録", "map_list": "マップ一覧", "registered": "登録済みの場所",
        "overlay_label": "オーバーレイ文字", "destination": "移動先のマップ名", "command": "コピーするコマンド",
        "add": "登録", "update": "内容を変更", "delete": "削除", "close": "閉じる",
        "empty": "登録された場所がありません。先に場所を登録してください。",
        "show_first": "先にオーバーレイを表示してください。", "limit": "お気に入りは最大5件まで登録できます。",
        "select_map": "左のマップ一覧から場所を選ぶか、移動先のマップ名を入力してください。",
        "invalid": "英語環境ではお気に入り機能を利用できません。",
        "map_name": "マップ名", "label": "表示", "saved": "お気に入りを保存しました。",
        "search": "マップ名を検索",
        "preset": "プリセット", "drag_hint": "マウスホイールで透明度調整",
    },
    "EN": {
        "register": "Register", "show": "Show", "hide": "Hide", "edit": "Edit", "done": "Done",
        "title": "Favorites", "map_list": "Map list", "registered": "Registered places",
        "overlay_label": "Overlay label", "destination": "Destination map name", "command": "Command to copy",
        "add": "Register", "update": "Update", "delete": "Delete", "close": "Close",
        "empty": "No places are registered. Register a place first.", "show_first": "Show the overlay first.",
        "limit": "Up to five favorites can be registered.", "select_map": "Select a map or enter a destination.",
        "invalid": "",
        "map_name": "Map name", "label": "Label", "saved": "Favorites saved.",
        "search": "Search map names",
        "preset": "Preset", "drag_hint": "Use the mouse wheel to adjust opacity",
    },
}

FAVORITE_LANGUAGES = ("KR", "JP", "EN", "ZH")
FAVORITE_NAME_KEYS = {'ZH': 'zh-TW', "KR": "ko", "JP": "ja", "EN": "en"}

UPDATE_TEXTS = {
    "available": {'ZH': '有可用的地圖更新，點此更新。',
        "KR": "최신 맵 업데이트가 있습니다. 업데이트하시려면 여기를 눌러주세요.",
        "JP": "最新のマップ更新があります。更新するにはここをクリックしてください。",
        "EN": "A map update is available. Click here to update.",
    },
    "downloading": {'ZH': '正在下載地圖資料… {percent}%',
        "KR": "맵 데이터를 다운로드하고 있습니다... {percent}%",
        "JP": "マップデータをダウンロードしています... {percent}%",
        "EN": "Downloading map data... {percent}%",
    },
    "installed": {'ZH': '地圖更新完成 · 版本 {version} · {count} 張地圖',
        "KR": "맵 업데이트 완료 · 버전 {version} · 맵 {count}개",
        "JP": "マップ更新完了・バージョン {version}・マップ {count}件",
        "EN": "Map update complete · Version {version} · {count} maps",
    },
    "failed": {'ZH': '地圖更新失敗，點此重試。',
        "KR": "맵 업데이트에 실패했습니다. 다시 시도하려면 여기를 눌러주세요.",
        "JP": "マップ更新に失敗しました。再試行するにはここをクリックしてください。",
        "EN": "Map update failed. Click here to try again.",
    },
}

UPDATE_ERROR_DIALOGS = {'ZH': {'title': '地圖更新失敗', 'message': '無法完成地圖更新。\n\n{error}\n\n錯誤記錄：%LOCALAPPDATA%\\GodiNavi\\update-error.log'},
    "KR": {
        "title": "맵 업데이트 실패",
        "message": "맵 업데이트를 완료하지 못했습니다.\n\n{error}\n\n오류 로그: %LOCALAPPDATA%\\GodiNavi\\update-error.log",
    },
    "JP": {
        "title": "マップ更新失敗",
        "message": "マップ更新を完了できませんでした。\n\n{error}\n\nエラーログ: %LOCALAPPDATA%\\GodiNavi\\update-error.log",
    },
    "EN": {
        "title": "Map update failed",
        "message": "The map update could not be completed.\n\n{error}\n\nError log: %LOCALAPPDATA%\\GodiNavi\\update-error.log",
    },
}

WAITING_TEXTS = {'ZH': '（等待中）',
    "KR": "(대기 중)",
    "JP": "(待機中)",
    "EN": "(Waiting)",
}

VERSION_LABELS = {'ZH': f'v{APP_VERSION} 穩定版',
    "KR": f"v{APP_VERSION} 정식 릴리스",
    "JP": f"v{APP_VERSION} 正式リリース",
    "EN": f"v{APP_VERSION} Stable Release",
}

APP_UPDATE_DIALOGS = {'ZH': {'title': 'GodiNavi 更新', 'message': 'GodiNavi 有新版本（{version}）。\n要開啟下載頁面嗎？', 'yes': '是', 'no': '否', 'skip': '下次更新前不再通知'},
    "KR": {
        "title": "GodiNavi 업데이트",
        "message": "GodiNavi 프로그램의 새 버전({version})이 있습니다.\n다운로드하러 가시겠습니까?",
        "yes": "예",
        "no": "아니오",
        "skip": "다음 업데이트까지 알리지 않음",
    },
    "JP": {
        "title": "GodiNaviアップデート",
        "message": "GodiNaviの新しいバージョン（{version}）があります。\nダウンロードページを開きますか？",
        "yes": "はい",
        "no": "いいえ",
        "skip": "次のアップデートまで通知しない",
    },
    "EN": {
        "title": "GodiNavi Update",
        "message": "A new version of GodiNavi ({version}) is available.\nWould you like to open the download page?",
        "yes": "Yes",
        "no": "No",
        "skip": "Don't notify until the next update",
    },
}


def load_map_database():
    try:
        return MAP_STORE.load_maps()
    except Exception:
        return []


def map_image_for_locale(map_record, ui_language):
    locale_key = {'ZH': 'zh-TW', "KR": "ko", "JP": "ja", "EN": "en"}.get(str(ui_language).upper(), "en")
    localized = map_record.get("images")
    if isinstance(localized, dict):
        candidate = localized.get(locale_key) or localized.get(str(ui_language).upper())
        if candidate:
            return str(candidate)
    base_image = str(map_record.get("image", ""))
    if locale_key not in ("en", "zh-TW") and base_image:
        base_path = Path(base_image)
        return str(base_path.parent / locale_key / base_path.name).replace("\\", "/")
    return base_image


def world_map_image_for_locale(resource_dir, ui_language):
    base = Path(resource_dir) / "maps" / "other"
    locale_key = {"KR": "ko", "JP": "ja"}.get(str(ui_language).upper())
    if locale_key:
        localized = base / locale_key / "worldmap.jpg"
        if localized.is_file():
            return localized
    return base / "worldmap.jpg"


def map_database_signature():
    return MAP_STORE.signature()


def normalize_text(value):
    return "".join(ch.lower() for ch in value if ch.isalnum())


def canonicalize_for_match(value):
    normalized = unicodedata.normalize("NFKC", value).casefold()
    substitutions = {
        "o": "0",
        "〇": "0",
        "○": "0",
        "l": "1",
        "i": "1",
        "|": "1",
        "!": "1",
        "굴": "글",
        "충": "층",
    }
    result = []
    for character in normalized:
        if character.isalnum() or character in substitutions:
            result.append(substitutions.get(character, character))
    return "".join(result)


def find_best_map_match(name_results, maps, active_map=None):
    per_map = {}
    for map_record in maps:
        map_id = map_record.get("id")
        best_for_map = (0.0, None)
        aliases = map_record.get("names", {})
        for language_key, recognized in name_results.items():
            recognized_key = canonicalize_for_match(recognized)
            if not recognized_key:
                continue
            for alias in aliases.get(language_key, []):
                alias_key = canonicalize_for_match(alias)
                if not alias_key:
                    continue
                if recognized_key == alias_key:
                    score = 1.0
                else:
                    matcher = difflib.SequenceMatcher(None, recognized_key, alias_key)
                    if map_record.get("kind") == "facility-art":
                        # Permit one OCR character error in a sufficiently long
                        # facility name, without accepting truncated town names.
                        if min(len(recognized_key), len(alias_key)) < 6:
                            continue
                        errors = sum(max(i2-i1, j2-j1)
                                     for tag, i1, i2, j1, j2 in matcher.get_opcodes()
                                     if tag != 'equal')
                        if errors > 1:
                            continue
                    score = matcher.ratio()
                if score > best_for_map[0]:
                    best_for_map = (score, language_key)
        if best_for_map[1] is not None:
            per_map[map_id] = (best_for_map[0], best_for_map[1], map_record)

    ranked = sorted(per_map.values(), key=lambda item: item[0], reverse=True)
    if not ranked or ranked[0][0] < 0.76:
        return None, None, 0.0

    best_score, best_language, best_map = ranked[0]
    if best_score >= 0.999:
        return best_map, best_language, best_score

    if len(ranked) > 1 and best_score - ranked[1][0] < 0.04:
        active_id = active_map.get("id") if active_map else None
        active_candidate = next((item for item in ranked if item[2].get("id") == active_id and best_score - item[0] < 0.04), None)
        if active_candidate:
            return active_candidate[2], active_candidate[1], active_candidate[0]
        return None, None, 0.0

    return best_map, best_language, best_score


def debug_valid_locale(name_results, matched_language=None, match_score=0.0):
    """Choose one trustworthy locale for the debug readout, if possible."""
    if matched_language in ("ko", "ja", "en", "zh-TW") and match_score >= 0.76:
        return matched_language

    # Even without registered map data, a result made predominantly from the
    # Latin alphabet is clearly an English-locale read. Digits and punctuation
    # do not dilute the ratio, and a minimum length avoids classifying "B1".
    english_text = unicodedata.normalize("NFKC", str(name_results.get("en", "")))
    letters = [character for character in english_text if character.isalpha()]
    latin_letters = [character for character in letters if "a" <= character.casefold() <= "z"]
    if len(latin_letters) >= 3 and len(latin_letters) / max(1, len(letters)) >= 0.70:
        return "en"
    return None


def process_path_from_pid(pid):
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(32768)
        buf = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def process_name_for_hwnd(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return os.path.basename(process_path_from_pid(pid.value))


def window_title_for_hwnd(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def find_target_window(process_name, window_title):
    title_matches = []
    process_matches = []
    title_needle = window_title.lower()

    def callback(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        title = window_title_for_hwnd(hwnd)
        if title_needle and title_needle in title.lower():
            title_matches.append(hwnd)
        if matches_game_process(process_name_for_hwnd(hwnd), process_name):
            process_matches.append(hwnd)
        return True

    user32.EnumWindows(EnumWindowsProc(callback), 0)
    return title_matches[0] if title_matches else process_matches[0] if process_matches else None


def get_client_screen_rect(hwnd):
    rect = wintypes.RECT()
    origin = wintypes.POINT(0, 0)
    if not hwnd or not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    if not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        return None
    if rect.right <= 0 or rect.bottom <= 0:
        return None
    return origin.x, origin.y, origin.x + rect.right, origin.y + rect.bottom


def set_noactivate_toolwindow(window, click_through=False):
    window.update_idletasks()
    hwnd = user32.GetAncestor(window.winfo_id(), GA_ROOT) or window.winfo_id()
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    style |= WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
    if click_through:
        style |= WS_EX_TRANSPARENT
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)


def set_window_click_through(window, enabled):
    window.update_idletasks()
    widget_hwnd = window.winfo_id()
    root_hwnd = user32.GetAncestor(widget_hwnd, GA_ROOT) or widget_hwnd
    # Apply layered/input styles only to the native top-level wrapper. Applying
    # WS_EX_LAYERED to Tk's child canvas prevents the minimap from painting.
    style = user32.GetWindowLongW(root_hwnd, GWL_EXSTYLE)
    style |= WS_EX_TOOLWINDOW | WS_EX_LAYERED
    if enabled:
        style |= WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
    else:
        style &= ~(WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)
    user32.SetWindowLongW(root_hwnd, GWL_EXSTYLE, style)
    user32.SetWindowPos(
        root_hwnd,
        HWND_TOP,
        0,
        0,
        0,
        0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED,
    )
    # A disabled window can still consume hit-testing and redirect activation
    # to its owner. Keep it enabled and let the transparent layered style pass
    # mouse input directly to the game underneath.
    user32.EnableWindow(root_hwnd, True)


def keep_topmost(window):
    if not window.winfo_viewable():
        window.deiconify()
    hwnd = user32.GetAncestor(window.winfo_id(), GA_ROOT) or window.winfo_id()
    user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)


def show_above_owner(window, owner_hwnd, x=None, y=None):
    was_viewable = bool(window.winfo_viewable())
    window.update_idletasks()
    hwnd = user32.GetAncestor(window.winfo_id(), GA_ROOT) or window.winfo_id()
    previous_owner = getattr(window, "_attached_owner_hwnd", None)
    owner_changed = bool(owner_hwnd and previous_owner != owner_hwnd)
    foreground = user32.GetForegroundWindow()
    current = foreground
    owner_group_foreground = False
    visited = set()
    while current and current not in visited:
        if current == hwnd or current == owner_hwnd:
            owner_group_foreground = True
            break
        visited.add(current)
        current = user32.GetWindow(current, GW_OWNER)
    foreign_foreground = bool(foreground and not owner_group_foreground)
    if owner_changed and foreign_foreground and was_viewable:
        user32.ShowWindow(hwnd, SW_HIDE)
    if owner_changed:
        user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, owner_hwnd)
        window._attached_owner_hwnd = owner_hwnd
    flags = SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
    if x is None or y is None:
        x = y = 0
        flags |= SWP_NOMOVE
    if foreign_foreground:
        user32.SetWindowPos(
            hwnd, HWND_TOP, int(x), int(y), 0, 0,
            (flags & ~SWP_SHOWWINDOW) | SWP_NOZORDER,
        )
        user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
        return
    if not was_viewable:
        window.deiconify()
    if was_viewable and not owner_changed:
        user32.SetWindowPos(hwnd, HWND_TOP, int(x), int(y), 0, 0, flags | SWP_NOZORDER)
        return
    user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
    user32.SetWindowPos(hwnd, HWND_NOTOPMOST, int(x), int(y), 0, 0, flags)
    user32.SetWindowPos(hwnd, HWND_TOP, int(x), int(y), 0, 0, flags)


def show_interactive_above_owner(window, owner_hwnd):
    """Show an editor above the game without forcing the Windows foreground."""
    if not window.winfo_viewable():
        window.deiconify()
    window.update_idletasks()
    hwnd = user32.GetAncestor(window.winfo_id(), GA_ROOT) or window.winfo_id()
    if owner_hwnd:
        user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, owner_hwnd)
    flags = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
    user32.SetWindowPos(hwnd, HWND_NOTOPMOST, 0, 0, 0, 0, flags)
    user32.SetWindowPos(hwnd, HWND_TOP, 0, 0, 0, 0, flags)
    window.lift()
    window.focus_set()


class MapEngine:
    def __init__(self, master=None, shell_mode=False, on_calibration_confirmed=None):
        self.shell_mode = bool(shell_mode)
        self.on_calibration_confirmed = on_calibration_confirmed
        self.config = load_config()
        self.config.pop("performance_logging_enabled", None)
        self.performance = PerformanceMetrics(False)
        self.ui_language = self.config.get("ui_language", "EN")
        self._party_marker_font = None
        favorites = self.config.get("favorites")
        if not isinstance(favorites, dict):
            favorites = {}
        self.config["favorites"] = {
            language: list(favorites.get(language, []))[:5] if isinstance(favorites.get(language, []), list) else []
            for language in FAVORITE_LANGUAGES
        }
        raw_presets = self.config.get("favorite_presets")
        presets = {language: [] for language in FAVORITE_LANGUAGES}
        for language in FAVORITE_LANGUAGES:
            source = raw_presets.get(language, []) if isinstance(raw_presets, dict) else []
            for index in range(4):
                if index < len(source) and isinstance(source[index], list):
                    presets[language].append(list(source[index])[:5])
                elif index == 0:
                    presets[language].append(list(self.config["favorites"][language]))
                else:
                    presets[language].append([])
        self.config["favorite_presets"] = presets
        self.config["favorite_active_preset"] = max(0, min(3, int(self.config.get("favorite_active_preset", 0))))
        self.activate_favorite_preset(self.config["favorite_active_preset"], save=False)
        self.current_status_key = "searching"
        self.current_status_values = {}
        self.current_status_color = "#ffd066"
        self.maps = load_map_database()
        self.synchronize_favorite_locales()
        self.map_database_state = map_database_signature()
        self.active_map = None
        # This is deliberately session-only. Forgetting to turn the override
        # off must not leave the next launch stuck on the labyrinth map.
        self.labyrinth_map_mode = False
        self.pending_map_id = None
        self.pending_map_hits = 0
        self.target_hwnd = None
        self.calibration_mode = None
        self.last_toggle_down = False
        self.ocr_running = False
        self.last_ocr_at = 0
        self.last_map_match_at = 0.0
        self.map_miss_started_at = None
        self.map_ocr_language = OCR_LANGUAGE_BY_UI.get(self.ui_language, "en")
        self.map_ocr_language_misses = 0
        self.map_ocr_language_miss_limit = 3
        self.no_map_data_visible = False
        self.no_map_data_shown_at = None
        self.no_map_data_dismissed_for_miss = False
        self.no_map_animation_step = 1
        self.last_no_map_animation_at = 0.0
        self.last_coordinate_at = 0.0
        self.current_game_coordinate = None
        self.party_positions = []
        self.credit_map_id = None
        self.credit_started_at = None
        self.credit_visible_until = 0.0
        self.app_update_future = None
        self.app_update_dialog = None
        self.marker_visible = True
        self.last_marker_blink_at = time.monotonic()
        self.capture_bboxes = {"name": None, "coordinates": None}
        self.ocr_guide_window = None
        self.ocr_guide_image = None
        self.ocr_guide_text_label = None
        self.ocr_guide_confirm_button = None
        self.ocr_guide_drag_origin = None
        self.stable_client_rect = None
        self.pending_client_rect = None
        self.pending_client_rect_hits = 0
        self.map_dragging = False
        self.minimap_enabled = bool(self.config.get("minimap_enabled", True))
        self.minimap_boundary_restricted = bool(self.config.get("minimap_boundary_restricted", True))
        self.map_resize_mode = False
        self.map_resizing = False
        self.map_resize_corner = None
        self.map_resize_anchor = None
        self.map_resize_start_scale = None
        self.map_resize_start_size = None
        self.scale_indicator_until = 0.0
        self.opacity_indicator_until = 0.0
        self.map_drag_start = None
        self.map_drag_origin = None
        self.world_map_mode = False
        self.world_map_original_image = None
        self.world_map_photo = None
        self.world_map_scale = 1.0
        self.world_map_render_key = None
        self.favorite_overlay_editing = False
        self.overlays_temporarily_hidden = False
        self.favorite_drag_start = None
        self.favorite_drag_origin = None
        self.favorite_copied_index = None
        self.favorite_copied_after_id = None
        self.favorite_preset_indicator_after_id = None
        self.favorite_lock_button = None
        self.favorite_header_window = None
        self.favorite_grip_window = None
        self.favorite_icon_images = {}
        self.favorite_location_buttons = []
        self.favorite_resize_origin = None
        self.favorite_overlay_scale_min = 0.63
        self.favorite_overlay_scale_max = 1.5
        self.favorite_overlay_scale_step = 0.25
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="godinavi-ocr")
        self.app_update_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="godinavi-app-update")
        self.ocr_backend_name = os.environ.get(
            "GodiNavi_OCR_BACKEND", self.config.get("ocr_backend", "paddle")
        ).lower()
        if self.ocr_backend_name == "windows":
            # WinRT and ONNX Runtime can conflict when both native runtimes are
            # loaded in the same process.  Import only the selected backend.
            from windows_ocr_backend import WindowsOcrBackend

            self.ocr = WindowsOcrBackend()
        else:
            try:
                from paddle_ocr_backend import PaddleOcrBackend

                self.ocr = PaddleOcrBackend(RESOURCE_DIR / "content" / "ocr_models.pak" if V2_MANAGED_INSTALL else RESOURCE_DIR / "content-source" / "ocr_models")
                self.ocr_backend_name = "paddle"
            except Exception:
                from windows_ocr_backend import WindowsOcrBackend

                self.ocr = WindowsOcrBackend()
                self.ocr_backend_name = "windows"
        self.last_name_ocr_at = 0.0
        self.name_ocr_refresh_seconds = NAME_OCR_REFRESH_SECONDS
        self.last_coordinate_signature = None
        self.capture_coordinator = CaptureCoordinator(self.performance)
        auto_regions.set_capture_provider(self.capture_coordinator.capture_client)
        self.capture_backend = self.capture_coordinator.backend
        self.closed = False

        self.root = tk.Toplevel(master) if master is not None else tk.Tk()
        self.dialog_parent = master if self.shell_mode and master is not None else self.root
        if self.shell_mode:
            self.root.withdraw()
        try:
            self.window_icon = tk.PhotoImage(file=str(BUNDLE_DIR / "assets" / "icons" / "Godius_104.png"))
            self.root.iconphoto(True, self.window_icon)
        except Exception:
            self.window_icon = None
        self.root.title("GodiNavi")
        self.root.configure(bg="#15191f")
        self.root.attributes("-topmost", True)
        debug_width = min(680, max(560, self.root.winfo_screenwidth() - 40))
        debug_height = min(490, max(430, self.root.winfo_screenheight() - 80))
        debug_x = max(0, min(int(self.config["debug_x"]), self.root.winfo_screenwidth() - debug_width))
        debug_y = max(0, min(int(self.config["debug_y"]), self.root.winfo_screenheight() - debug_height))
        self.root.geometry(f"{debug_width}x{debug_height}+{debug_x}+{debug_y}")
        self.root.minsize(560, 430)
        self.root.resizable(True, True)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)

        header = tk.Frame(self.root, bg="#15191f")
        header.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(header, text="GodiNavi", fg="#55c7f3", bg="#15191f", font=(current_font_family(), 11, "bold")).pack(side="left")
        self.version_label = tk.Label(
            header,
            text=VERSION_LABELS[self.ui_language],
            fg="#8f9ba8",
            bg="#15191f",
            font=(current_font_family(), 8),
        )
        self.version_label.pack(side="left", padx=(7, 0), pady=(3, 0))
        tk.Button(header, text="EXIT", command=self.quit, bg="#3b4652", fg="white", relief="flat", padx=12).pack(side="right")
        tk.Button(header, text="HELP", command=self.show_help, bg="#3b4652", fg="white", relief="flat", padx=12).pack(side="right", padx=(0, 6))
        self.locale_button = tk.Button(
            header,
            text=language_badge(self.ui_language),
            command=self.cycle_locale,
            bg="#3b4652",
            fg="white",
            relief="flat",
            width=4,
        )
        self.locale_button.pack(side="right", padx=(0, 6))

        self.section_labels = {}

        def add_section_label(key):
            label = tk.Label(
                self.root,
                text=SECTION_LABELS[self.ui_language][key],
                anchor="w",
                fg="#8f9ba8",
                bg="#15191f",
                font=(current_font_family(), 9, "bold"),
            )
            label.pack(fill="x", padx=12, pady=(5, 0))
            self.section_labels[key] = label

        add_section_label("ocr")

        self.preview_label = tk.Label(self.root, bg="black", bd=1, relief="solid")
        self.preview_label.pack(fill="x", padx=12, pady=5, ipady=2)
        self.preview_label.configure(height=8)

        add_section_label("recognized")
        result_frame = tk.Frame(self.root, bg="#20262d", bd=1, relief="solid", padx=10, pady=7)
        result_frame.pack(fill="x", padx=12, pady=(5, 7))
        self.ocr_result_labels = {}
        result_rows = (
            ("ko", "KR", "#72d6ff"),
            ("ja", "JP", "#ff9fcf"),
            ("en", "EN", "#a8e6a3"),
            ("zh-TW", "TW", "#5EEAD4"),
            ("coordinates", "X:Y", "#ffe27a"),
        )
        for row_index, (key, title, color) in enumerate(result_rows):
            tk.Label(
                result_frame,
                text=title,
                width=8,
                anchor="w",
                fg=color,
                bg="#20262d",
                font=(current_font_family(), 11, "bold"),
            ).grid(row=row_index, column=0, sticky="nw", pady=3)
            value_label = tk.Label(
                result_frame,
                text=WAITING_TEXTS[self.ui_language],
                anchor="w",
                justify="left",
                wraplength=530,
                fg="white",
                bg="#20262d",
                font=(current_font_family(), 12, "bold"),
            )
            value_label.grid(row=row_index, column=1, sticky="ew", padx=(8, 0), pady=3)
            self.ocr_result_labels[key] = value_label
        result_frame.columnconfigure(1, weight=1)
        result_frame.bind(
            "<Configure>",
            lambda event: [
                label.configure(wraplength=max(260, event.width - 120))
                for label in self.ocr_result_labels.values()
            ],
        )

        add_section_label("status")
        state_frame = tk.Frame(self.root, bg="#0d1117", height=68, bd=1, relief="solid")
        state_frame.pack(fill="x", padx=12, pady=(0, 12))
        state_frame.pack_propagate(False)
        self.state_frame = state_frame
        self.state_label = tk.Label(
            state_frame,
            text=STATUS_TEXTS[self.current_status_key][self.ui_language],
            anchor="w",
            justify="left",
            wraplength=620,
            fg="#ffd066",
            bg="#0d1117",
            font=(current_font_family(), 10),
        )
        self.state_label.pack(fill="both", expand=True, padx=4, pady=4)
        state_frame.bind(
            "<Configure>",
            lambda event: self.state_label.configure(wraplength=max(300, event.width - 8)),
        )

        add_section_label("favorites")
        favorite_bar = tk.Frame(self.root, bg="#15191f")
        favorite_bar.pack(fill="x", padx=12, pady=(4, 10))
        self.favorite_buttons = {}
        for key, command in (
            ("register", self.open_favorite_dialog),
            ("show", self.toggle_favorite_overlay),
            ("edit", self.toggle_favorite_edit_mode),
        ):
            button = tk.Button(
                favorite_bar,
                text=FAVORITE_TEXTS[self.ui_language][key],
                command=command,
                bg="#3b4652",
                fg="white",
                activebackground="#586675",
                activeforeground="white",
                relief="flat",
                padx=14,
            )
            button.pack(side="left", padx=(0, 6))
            self.favorite_buttons[key] = button

        self.root.update_idletasks()
        required_height = self.root.winfo_reqheight() + 8
        fitted_height = min(self.root.winfo_screenheight() - 80, max(debug_height, required_height))
        fitted_y = max(0, min(debug_y, self.root.winfo_screenheight() - fitted_height))
        self.root.geometry(f"{debug_width}x{fitted_height}+{debug_x}+{fitted_y}")
        self.root.minsize(560, min(fitted_height, required_height))

        self.preview_photo = None
        self.map_photo = None
        self.region_window = self.create_region_window("name")
        self.coordinate_region_window = self.create_region_window("coordinates")
        self.ocr_guide_window = self.create_ocr_guide_window()
        self.map_window = self.create_map_window()
        self.favorite_window = self.create_favorite_overlay()
        self.refresh_favorite_controls()
        self.drag_region_kind = None
        self.drag_kind = None
        self.drag_start = None
        self.drag_bbox = None
        if not self.shell_mode:
            self.root.after(1600, self.start_app_update_check)
        self.root.after(50, self.tick)

        self.world_map_hotkey = WorldMapHotkey()
        self.root.after(20, self.drain_world_map_hotkey)

        if self.shell_mode:
            self.root.withdraw()

    def start_app_update_check(self):
        if self.closed or self.app_update_future is not None:
            return
        self.app_update_future = self.app_update_executor.submit(fetch_latest_release)

    def finish_app_update_check(self):
        future = self.app_update_future
        self.app_update_future = None
        try:
            release = future.result()
        except Exception:
            # Version checking must never interrupt normal program startup.
            return
        version = release["version"]
        if not is_newer_version(version):
            return
        if self.config.get("ignored_app_update_version") == version:
            return
        self.show_app_update_dialog(release)

    def show_app_update_dialog(self, release):
        if self.app_update_dialog and self.app_update_dialog.winfo_exists():
            return
        texts = APP_UPDATE_DIALOGS[self.ui_language]
        window = tk.Toplevel(self.root)
        self.app_update_dialog = window
        window.title(texts["title"])
        window.configure(bg="#15191f")
        window.resizable(False, False)
        window.transient(self.dialog_parent)
        window.grab_set()
        if self.window_icon is not None:
            window.iconphoto(True, self.window_icon)
        tk.Label(
            window,
            text=texts["message"].format(version=release["version"]),
            justify="left",
            fg="white",
            bg="#15191f",
            font=(current_font_family(), 10),
            padx=20,
            pady=18,
        ).pack(fill="x")
        buttons = tk.Frame(window, bg="#15191f")
        buttons.pack(fill="x", padx=14, pady=(0, 14))

        def close():
            window.grab_release()
            window.destroy()
            self.app_update_dialog = None

        window.bind("<Escape>", lambda _event: close() or "break")

        def open_release():
            close()
            webbrowser.open(release["url"], new=2)

        def ignore_version():
            self.config["ignored_app_update_version"] = release["version"]
            save_config(self.config)
            close()

        tk.Button(buttons, text=texts["yes"], command=open_release, width=10).pack(side="left", padx=3)
        tk.Button(buttons, text=texts["no"], command=close, width=10).pack(side="left", padx=3)
        tk.Button(buttons, text=texts["skip"], command=ignore_version).pack(side="left", padx=3)
        window.protocol("WM_DELETE_WINDOW", close)
        window.bind("<Escape>", lambda _event: close() or "break")
        window.update_idletasks()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - window.winfo_reqwidth()) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - window.winfo_reqheight()) // 2)
        window.geometry(f"+{x}+{y}")

    def set_status(self, key, color="#ffd066", **values):
        self.current_status_key = key
        self.current_status_values = values
        self.current_status_color = color
        translations = STATUS_TEXTS.get(key, STATUS_TEXTS["error"])
        template = translations.get(self.ui_language, translations["EN"])
        self.state_label.configure(text=template.format(**values), fg=color)

    def refresh_status(self):
        self.set_status(self.current_status_key, self.current_status_color, **self.current_status_values)

    def cycle_locale(self):
        languages = ("KR", "JP", "EN", "ZH")
        previous_waiting_text = WAITING_TEXTS[self.ui_language]
        self.ui_language = languages[(languages.index(self.ui_language) + 1) % len(languages)]
        self.map_ocr_language = OCR_LANGUAGE_BY_UI[self.ui_language]
        self.map_ocr_language_misses = 0
        self.last_name_ocr_at = 0.0
        self.config["ui_language"] = self.ui_language
        save_config(self.config)
        self.locale_button.configure(text=language_badge(self.ui_language))
        self.version_label.configure(text=VERSION_LABELS[self.ui_language])
        for key, label in self.section_labels.items():
            label.configure(text=SECTION_LABELS[self.ui_language][key])
        for label in self.ocr_result_labels.values():
            if label.cget("text") in WAITING_TEXTS.values() or label.cget("text") == previous_waiting_text:
                label.configure(text=WAITING_TEXTS[self.ui_language])
        self.refresh_status()
        self.refresh_favorite_controls()
        self.rebuild_favorite_overlay()
        if self.ocr_guide_text_label:
            self.ocr_guide_text_label.configure(text=self.ocr_guide_text())
        if self.ocr_guide_confirm_button:
            self.ocr_guide_confirm_button.configure(text=self.ocr_guide_confirm_text())
        if self.active_map:
            self.set_active_map(self.active_map)
        if self.world_map_mode:
            self.world_map_original_image = None
            self.world_map_render_key = None
            if self.load_world_map_image():
                self.render_world_map()
                self.show_world_map()

    def favorite_text(self, key):
        return FAVORITE_TEXTS[self.ui_language][key]

    def favorite_entries(self, language=None, preset_index=None):
        language = language or self.ui_language
        if language not in FAVORITE_LANGUAGES:
            return []
        index = self.config.get("favorite_active_preset", 0) if preset_index is None else preset_index
        return self.config["favorite_presets"].setdefault(language, [[], [], [], []])[max(0, min(3, int(index)))]

    def activate_favorite_preset(self, index, save=True):
        index = max(0, min(3, int(index)))
        self.config["favorite_active_preset"] = index
        # Keep the legacy key synchronized so a 1.x rollback still sees the
        # currently selected set instead of losing all portal destinations.
        self.config["favorites"] = {
            language: self.config["favorite_presets"].setdefault(language, [[], [], [], []])[index]
            for language in FAVORITE_LANGUAGES
        }
        if save:
            save_config(self.config)
        return index

    def cycle_favorite_preset(self, direction=1):
        current = int(self.config.get("favorite_active_preset", 0))
        step = 1 if int(direction) >= 0 else -1
        index = current
        for distance in range(1, 5):
            candidate = (current + step * distance) % 4
            if self.favorite_entries(preset_index=candidate):
                index = candidate
                break
        index = self.activate_favorite_preset(index)
        self.rebuild_favorite_overlay()
        self.refresh_favorite_controls()
        self.show_favorite_preset_indicator(index)
        if hasattr(self, "root"):
            self.root.after_idle(self.focus_godius_after_portal_copy)
        return index

    def show_favorite_preset_indicator(self, index):
        """Temporarily show the selected preset on the lock tile.

        Resetting the timer on every click makes rapid navigation immediately
        display the newest preset for a full second.
        """
        if self.favorite_preset_indicator_after_id:
            try:
                self.root.after_cancel(self.favorite_preset_indicator_after_id)
            except (tk.TclError, ValueError):
                pass
        if self.favorite_lock_button and self.favorite_lock_button.winfo_exists():
            self.favorite_lock_button.configure(text=("I", "II", "III", "IV")[int(index)])
        self.favorite_preset_indicator_after_id = self.root.after(1000, self.restore_favorite_lock_label)

    def restore_favorite_lock_label(self):
        self.favorite_preset_indicator_after_id = None
        if self.favorite_lock_button and self.favorite_lock_button.winfo_exists():
            self.favorite_lock_button.configure(text="🔓" if self.favorite_overlay_editing else "🔒")

    def move_favorite_entry(self, index, direction):
        index = int(index)
        entries = self.favorite_entries()
        target = index + int(direction)
        if index < 0 or index >= len(entries) or target < 0 or target >= len(entries):
            return None
        for language in FAVORITE_LANGUAGES:
            locale_entries = self.favorite_entries(language)
            if index < len(locale_entries) and target < len(locale_entries):
                locale_entries[index], locale_entries[target] = locale_entries[target], locale_entries[index]
        save_config(self.config)
        self.rebuild_favorite_overlay()
        self.refresh_favorite_controls()
        return target

    def favorite_command(self, destination, language=None):
        language = language or self.ui_language
        prefix = "/이동 " if language == "KR" else "/MOVE "
        return prefix + destination.strip()

    def preferred_map_name(self, map_record, language=None):
        language = language or self.ui_language
        language_key = FAVORITE_NAME_KEYS.get(language, "en")
        names = map_record.get("names", {}).get(language_key, [])
        if not isinstance(names, list):
            names = [names]
        return next((str(name).strip() for name in names if str(name).strip()), "")

    def find_map_for_favorite(self, item):
        map_id = str(item.get("map_id", "")).strip() if isinstance(item, dict) else ""
        if map_id:
            matched = next((record for record in self.maps if str(record.get("id", "")) == map_id), None)
            if matched:
                return matched
        destination = str(item.get("destination", "")).strip() if isinstance(item, dict) else ""
        if not destination:
            return None
        for record in self.maps:
            for language_key in FAVORITE_NAME_KEYS.values():
                names = record.get("names", {}).get(language_key, [])
                if not isinstance(names, list):
                    names = [names]
                if any(str(name).strip() == destination for name in names):
                    return record
        return None

    def synchronize_favorite_locales(self):
        for preset_index in range(4):
            self.synchronize_favorite_preset(preset_index)
        self.activate_favorite_preset(self.config.get("favorite_active_preset", 0), save=False)

    def synchronize_favorite_preset(self, preset_index):
        locale_items = {
            language: self.favorite_entries(language, preset_index)
            for language in FAVORITE_LANGUAGES
        }
        pair_count = min(5, max((len(items) for items in locale_items.values()), default=0))
        synchronized = {language: [] for language in FAVORITE_LANGUAGES}
        for index in range(pair_count):
            items = {
                language: dict(locale_items[language][index])
                if index < len(locale_items[language]) and isinstance(locale_items[language][index], dict)
                else {}
                for language in FAVORITE_LANGUAGES
            }
            map_record = next(
                (matched for item in items.values() if (matched := self.find_map_for_favorite(item))),
                None,
            )
            map_id = str(map_record.get("id", "")) if map_record else next(
                (str(item.get("map_id", "")) for item in items.values() if item.get("map_id")), ""
            )
            fallback_destination = next(
                (str(item.get("destination", "")).strip() for item in items.values() if str(item.get("destination", "")).strip()),
                "",
            )
            fallback_command = next(
                (str(item.get("command", "")) for item in items.values() if "command" in item),
                "",
            )
            for language in FAVORITE_LANGUAGES:
                item = items[language]
                destination = str(item.get("destination", "")).strip()
                if not destination and map_record:
                    destination = self.preferred_map_name(map_record, language)
                if not destination:
                    destination = fallback_destination
                if not destination:
                    continue
                label = str(item.get("label", "")).strip() or destination[:2]
                if "command" in item:
                    command = str(item.get("command", ""))
                elif map_record:
                    command = self.favorite_command(destination, language)
                elif fallback_command:
                    command = fallback_command
                else:
                    command = self.favorite_command(destination, language)
                synchronized[language].append({
                    "map_id": map_id,
                    "label": label[:10],
                    "destination": destination[:80],
                    "command": command[:100],
                })
        for language in FAVORITE_LANGUAGES:
            self.config["favorite_presets"][language][preset_index] = synchronized[language]

    def refresh_favorite_controls(self):
        if not hasattr(self, "favorite_buttons"):
            return
        texts = FAVORITE_TEXTS[self.ui_language]
        if self.favorite_chrome_exists(getattr(self, "favorite_header_window", None)):
            labels = self.favorite_header_window.winfo_children()
            if labels:
                labels[0].configure(text=texts["drag_hint"])
        enabled = self.ui_language in FAVORITE_LANGUAGES
        visible = bool(self.config.get("favorite_overlay_visible")) and enabled
        self.favorite_buttons["register"].configure(text=texts["register"], state="normal" if enabled else "disabled")
        self.favorite_buttons["show"].configure(
            text=texts["hide"] if visible else texts["show"],
            state="normal" if enabled else "disabled",
        )
        self.favorite_buttons["edit"].configure(
            text=texts["done"] if self.favorite_overlay_editing else texts["edit"],
            state="normal" if enabled else "disabled",
        )
        if not enabled and hasattr(self, "favorite_window"):
            self.favorite_window.withdraw()
            self.hide_favorite_chrome()

    def open_favorite_dialog(self):
        if hasattr(self, "favorite_dialog") and self.favorite_dialog.winfo_exists():
            target = self.find_target()
            if target:
                client = wp.reference(self.get_stable_client_rect())
                offset = getattr(self, "favorite_dialog_offset", None)
                if client and offset:
                    x, y = wp.fit(client, client[0]+offset[0], client[1]+offset[1], self.favorite_dialog.winfo_width(), self.favorite_dialog.winfo_height())
                    self.favorite_dialog.geometry(f"+{x}+{y}")
                show_interactive_above_owner(self.favorite_dialog, target)
            return
        texts = FAVORITE_TEXTS[self.ui_language]
        window = tk.Toplevel(self.dialog_parent)
        self.favorite_dialog = window
        window.title(texts["title"])
        window.overrideredirect(True)
        window.configure(bg="#d8b15a")
        window.grab_set()
        if self.window_icon is not None:
            window.iconphoto(True, self.window_icon)

        style = ttk.Style(window)
        style.theme_use("clam")
        style.configure("Portal.TFrame", background="#2a2118")
        style.configure("Portal.TLabel", background="#2a2118", foreground="#f1e5c7")
        style.configure("Portal.TLabelframe", background="#2a2118", foreground="#e4bd68", bordercolor="#8f7a52")
        style.configure("Portal.TLabelframe.Label", background="#2a2118", foreground="#e4bd68")
        style.configure(
            "Portal.TEntry", fieldbackground="#3b3022", foreground="#fff0c9",
            insertcolor="#fff0c9", bordercolor="#8f7a52", lightcolor="#8f7a52", darkcolor="#8f7a52",
        )
        style.map("Portal.TEntry", fieldbackground=[("readonly", "#34291d")], foreground=[("readonly", "#e4bd68")])
        style.configure("Portal.Treeview", background="#34291d", fieldbackground="#34291d", foreground="#f1e5c7", rowheight=28, bordercolor="#8f7a52")
        style.map("Portal.Treeview", background=[("selected", "#5a4932")], foreground=[("selected", "#fff1c9")])
        style.configure("Portal.Treeview.Heading", background="#5a4932", foreground="#ffe3a1", relief="flat", padding=(6, 5))
        style.map("Portal.Treeview.Heading", background=[("active", "#6a573b")])
        style.configure("Portal.Vertical.TScrollbar", background="#5a4932", troughcolor="#211a14", arrowcolor="#f1d28c")

        content = tk.Frame(window, bg="#2a2118")
        content.pack(fill="both", expand=True, padx=1, pady=1)
        header = tk.Frame(content, bg="#5a4932", height=40, cursor="fleur")
        header.pack(fill="x")
        header.pack_propagate(False)
        title_label = tk.Label(
            header, text=texts["title"], bg="#5a4932", fg="#ffe3a1",
            font=(current_font_family(), 10, "bold"), padx=12,
        )
        title_label.pack(side="left", fill="y")
        close_button = tk.Button(
            header, text="×", bg="#2a2118", fg="#f1e5c7", activebackground="#6a3028",
            activeforeground="white", relief="flat", bd=0, width=4, font=(current_font_family(), 12, "bold"),
        )

        def portal_button(parent, text, command=None):
            return tk.Button(
                parent,
                text=text,
                command=command,
                bg="#2a2118",
                fg="#f3d68f",
                activebackground="#5a4932",
                activeforeground="#fff4d2",
                disabledforeground="#756954",
                relief="flat",
                bd=0,
                padx=10,
                pady=6,
                font=(current_font_family(), 9, "bold"),
                cursor="hand2",
            )

        body = ttk.Frame(content, padding=12, style="Portal.TFrame")
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=2)
        body.columnconfigure(1, weight=3)
        body.rowconfigure(0, weight=3, minsize=285)
        body.rowconfigure(4, weight=2, minsize=105)

        map_panel = ttk.Frame(body, style="Portal.TFrame")
        map_panel.grid(row=0, column=0, sticky="nsew")
        map_panel.columnconfigure(0, weight=1)
        map_panel.rowconfigure(3, weight=1)
        ttk.Label(map_panel, text=texts["map_list"], style="Portal.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 5))
        ttk.Label(map_panel, text=texts["search"], style="Portal.TLabel").grid(row=1, column=0, sticky="w")
        search_var = tk.StringVar()
        ttk.Entry(map_panel, textvariable=search_var, style="Portal.TEntry").grid(row=2, column=0, sticky="ew", pady=(3, 7))
        map_list = tk.Listbox(map_panel, exportselection=False, font=(current_font_family(), 10))
        map_list.configure(
            bg="#34291d", fg="#f1e5c7", selectbackground="#6a573b", selectforeground="#fff1c9",
            highlightbackground="#8f7a52", highlightcolor="#d8b15a", relief="flat", bd=1,
        )
        map_scroll = ttk.Scrollbar(map_panel, orient="vertical", command=map_list.yview, style="Portal.Vertical.TScrollbar")
        map_list.configure(yscrollcommand=map_scroll.set)
        map_list.grid(row=3, column=0, sticky="nsew", padx=(0, 3))
        map_scroll.grid(row=3, column=0, sticky="nse", padx=(0, 3))

        form = ttk.LabelFrame(body, text=texts["title"], padding=10, style="Portal.TLabelframe")
        form.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        form.columnconfigure(0, weight=1)
        destination_var = tk.StringVar()
        label_var = tk.StringVar()
        command_var = tk.StringVar()
        editing_index = {"value": None}
        selected_map_id = {"value": ""}

        ttk.Label(form, text=texts["destination"], style="Portal.TLabel").grid(row=0, column=0, sticky="w")
        destination_entry = ttk.Entry(form, textvariable=destination_var, style="Portal.TEntry")
        destination_entry.grid(row=1, column=0, sticky="ew", pady=(3, 12))
        ttk.Label(form, text=texts["overlay_label"], style="Portal.TLabel").grid(row=2, column=0, sticky="w")
        ttk.Entry(form, textvariable=label_var, style="Portal.TEntry").grid(row=3, column=0, sticky="ew", pady=(3, 12))
        ttk.Label(form, text=texts["command"], style="Portal.TLabel").grid(row=4, column=0, sticky="w")
        ttk.Entry(form, textvariable=command_var, style="Portal.TEntry").grid(row=5, column=0, sticky="ew", pady=(3, 14))

        action_bar = ttk.Frame(form, style="Portal.TFrame")
        action_bar.grid(row=6, column=0, sticky="ew")
        add_button = portal_button(action_bar, texts["add"])
        update_button = portal_button(action_bar, texts["update"])
        delete_button = portal_button(action_bar, texts["delete"])
        add_button.pack(side="left", padx=(0, 5))
        update_button.pack(side="left", padx=(0, 5))
        delete_button.pack(side="left")

        preset_bar = tk.Frame(body, bg="#2a2118")
        preset_bar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        tk.Label(
            preset_bar, text=texts["preset"], bg="#2a2118", fg="#e4bd68",
            font=(current_font_family(), 9, "bold"), padx=2,
        ).pack(side="left", padx=(0, 8))
        preset_buttons = []
        for preset_index, numeral in enumerate(("I", "II", "III", "IV")):
            button = portal_button(
                preset_bar,
                numeral,
                lambda selected=preset_index: select_preset(selected),
            )
            button.configure(width=4)
            button.pack(side="left", padx=(0, 4))
            preset_buttons.append(button)

        ttk.Label(body, text=texts["registered"], style="Portal.TLabel").grid(row=3, column=0, columnspan=2, sticky="w", pady=(14, 5))
        columns = ("label", "destination", "command")
        registered_panel = ttk.Frame(body, style="Portal.TFrame")
        registered_panel.grid(row=4, column=0, columnspan=2, sticky="nsew")
        registered_panel.columnconfigure(0, weight=1)
        registered_panel.rowconfigure(0, weight=1)
        registered = ttk.Treeview(registered_panel, columns=columns, show="headings", selectmode="browse", height=6, style="Portal.Treeview")
        registered.heading("label", text=texts["label"])
        registered.heading("destination", text=texts["map_name"])
        registered.heading("command", text=texts["command"])
        registered.column("label", width=85, stretch=False, anchor="center")
        registered.column("destination", width=220)
        registered.column("command", width=300)
        registered.grid(row=0, column=0, sticky="nsew")
        order_bar = tk.Frame(registered_panel, bg="#2a2118")
        order_bar.grid(row=1, column=0, sticky="e", pady=(5, 0))
        move_up_button = portal_button(order_bar, "▲")
        move_down_button = portal_button(order_bar, "▼")
        move_up_button.configure(width=3, padx=5, pady=3)
        move_down_button.configure(width=3, padx=5, pady=3)
        move_up_button.pack(side="left", padx=(0, 3))
        move_down_button.pack(side="left")

        all_map_items = []
        seen = set()
        for map_record in self.maps:
            name = self.preferred_map_name(map_record)
            if name and name not in seen:
                seen.add(name)
                all_map_items.append((name, str(map_record.get("id", ""))))
        all_map_items.sort(key=lambda item: item[0].casefold())
        displayed_map_items = list(all_map_items)

        def filter_map_list(*_args):
            query = unicodedata.normalize("NFKC", search_var.get()).strip().casefold()
            displayed_map_items.clear()
            displayed_map_items.extend(
                item
                for item in all_map_items
                if not query or unicodedata.normalize("NFKC", item[0]).casefold().startswith(query)
            )
            map_list.delete(0, "end")
            for name, _map_id in displayed_map_items:
                map_list.insert("end", name)

        search_var.trace_add("write", filter_map_list)
        filter_map_list()

        def refresh_registered():
            registered.delete(*registered.get_children())
            for index, item in enumerate(self.favorite_entries()):
                destination = str(item.get("destination", "")).strip()
                label = str(item.get("label", "")).strip()
                command = str(item.get("command", "")) if "command" in item else self.favorite_command(destination)
                registered.insert("", "end", iid=str(index), values=(label, destination, command))
            refresh_action_states()

        def refresh_action_states():
            index = editing_index["value"]
            state = "normal" if index is not None else "disabled"
            update_button.configure(state=state)
            delete_button.configure(state=state)
            entry_count = len(self.favorite_entries())
            move_up_button.configure(state="normal" if index is not None and index > 0 else "disabled")
            move_down_button.configure(
                state="normal" if index is not None and index < entry_count - 1 else "disabled"
            )

        def refresh_preset_buttons():
            active = int(self.config.get("favorite_active_preset", 0))
            for index, button in enumerate(preset_buttons):
                selected = index == active
                button.configure(
                    bg="#8a6a36" if selected else "#3b3022",
                    fg="#fff4d2" if selected else "#d8b15a",
                    relief="sunken" if selected else "flat",
                )

        def select_preset(index):
            self.activate_favorite_preset(index)
            editing_index["value"] = None
            selected_map_id["value"] = ""
            destination_var.set("")
            label_var.set("")
            command_var.set("")
            refresh_registered()
            refresh_preset_buttons()
            self.rebuild_favorite_overlay()
            self.refresh_favorite_controls()

        def choose_map(_event=None):
            selection = map_list.curselection()
            if not selection:
                return
            if selection[0] >= len(displayed_map_items):
                return
            name, map_id = displayed_map_items[selection[0]]
            editing_index["value"] = None
            selected_map_id["value"] = map_id
            destination_var.set(name)
            label_var.set(name[:2])
            command_var.set(self.favorite_command(name))
            registered.selection_remove(*registered.selection())
            refresh_action_states()

        def choose_registered(_event=None):
            selection = registered.selection()
            if not selection:
                return
            index = int(selection[0])
            entries = self.favorite_entries()
            if index >= len(entries):
                return
            editing_index["value"] = index
            item = entries[index]
            selected_map_id["value"] = str(item.get("map_id", ""))
            destination_var.set(str(item.get("destination", "")))
            label_var.set(str(item.get("label", "")))
            command_var.set(str(item.get("command", "")))
            refresh_action_states()

        def validated_item():
            destination = destination_var.get().strip()
            if not destination:
                messagebox.showinfo(texts["title"], texts["select_map"], parent=window)
                return None
            label = label_var.get().strip() or destination[:2]
            return {
                "map_id": selected_map_id["value"],
                "label": label[:10],
                "destination": destination[:80],
                "command": command_var.get()[:100],
            }

        def save_changes():
            save_config(self.config)
            self.rebuild_favorite_overlay()
            self.refresh_favorite_controls()
            refresh_registered()

        def add_item():
            item = validated_item()
            if item is None:
                return
            entries = self.favorite_entries()
            if len(entries) >= 5:
                messagebox.showinfo(texts["title"], texts["limit"], parent=window)
                return
            map_record = next(
                (record for record in self.maps if str(record.get("id", "")) == item["map_id"]),
                None,
            )
            self.favorite_entries(self.ui_language).append(item)
            auto_command = self.favorite_command(item["destination"], self.ui_language)
            for other_language in FAVORITE_LANGUAGES:
                if other_language == self.ui_language:
                    continue
                other_destination = self.preferred_map_name(map_record, other_language) if map_record else item["destination"]
                if not other_destination:
                    other_destination = item["destination"]
                self.favorite_entries(other_language).append({
                    "map_id": item["map_id"],
                    "label": other_destination[:2],
                    "destination": other_destination[:80],
                    "command": (
                        self.favorite_command(other_destination, other_language)
                        if item["command"] == auto_command
                        else item["command"]
                    ),
                })
            editing_index["value"] = len(self.favorite_entries()) - 1
            save_changes()
            registered.selection_set(str(editing_index["value"]))

        def update_item():
            index = editing_index["value"]
            item = validated_item()
            if index is None or item is None:
                return
            entries = self.favorite_entries()
            if index < len(entries):
                entries[index] = item
                save_changes()
                registered.selection_set(str(index))

        def delete_item():
            index = editing_index["value"]
            entries = self.favorite_entries()
            if index is None or index >= len(entries):
                return
            for language in FAVORITE_LANGUAGES:
                locale_entries = self.favorite_entries(language)
                if index < len(locale_entries):
                    del locale_entries[index]
            editing_index["value"] = None
            selected_map_id["value"] = ""
            destination_var.set("")
            label_var.set("")
            command_var.set("")
            save_changes()

        def move_item(direction):
            index = editing_index["value"]
            if index is None:
                return
            target = self.move_favorite_entry(index, direction)
            if target is None:
                refresh_action_states()
                return
            editing_index["value"] = target
            refresh_registered()
            registered.selection_set(str(target))
            registered.focus(str(target))
            registered.see(str(target))
            refresh_action_states()

        map_list.bind("<<ListboxSelect>>", choose_map)
        registered.bind("<<TreeviewSelect>>", choose_registered)
        add_button.configure(command=add_item)
        update_button.configure(command=update_item)
        delete_button.configure(command=delete_item)
        move_up_button.configure(command=lambda: move_item(-1))
        move_down_button.configure(command=lambda: move_item(1))
        refresh_registered()
        refresh_preset_buttons()
        window.update_idletasks()
        body.rowconfigure(0, minsize=max(285, form.winfo_reqheight()))

        def close():
            try:
                window.grab_release()
            except Exception:
                pass
            window.destroy()

        close_button.configure(command=close)
        window.bind("<Escape>", lambda _event: close() or "break")
        footer_close_button = portal_button(body, texts["close"], close)
        footer_close_button.configure(bg="#3b3022", padx=14, pady=7)
        footer_close_button.grid(row=5, column=0, columnspan=2, sticky="e", pady=(12, 0))
        window.protocol("WM_DELETE_WINDOW", close)

        target = self.find_target()
        client = wp.reference(self.get_stable_client_rect())
        if not target or not client:
            close()
            return
        left, top, right, bottom = client
        available_height = max(300, bottom - top - 24)
        desired_height = max(650, content.winfo_reqheight() + 2)
        width = max(320, min(780, right - left - 24))
        height = min(desired_height, available_height)
        x = left + max(0, (right - left - width) // 2)
        y = top + max(0, (bottom - top - height) // 2)
        window.geometry(f"{width}x{height}+{x}+{y}")

        dialog_drag = {"start": None, "origin": None}

        def start_dialog_drag(event):
            self.favorite_dialog_dragging = True
            dialog_drag["start"] = (event.x_root, event.y_root)
            dialog_drag["origin"] = (window.winfo_x(), window.winfo_y())


        def stop_dialog_drag(_event):
            dialog_drag["start"] = None
            dialog_drag["origin"] = None
            self.favorite_dialog_dragging = False
            current_client = wp.reference(self.get_stable_client_rect())
            if current_client:
                self.favorite_dialog_offset = (
                    window.winfo_x() - current_client[0], window.winfo_y() - current_client[1]
                )

        bind_modal_drag(window, (header, title_label), self.get_stable_client_rect,
                        on_start=start_dialog_drag, on_stop=stop_dialog_drag)
        show_interactive_above_owner(window, target)
        self.favorite_dialog_offset = (x - left, y - top)
        self.favorite_dialog_dragging = False

    def create_favorite_overlay(self):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", False)
        win.configure(bg="#ff00ff")
        win.wm_attributes("-transparentcolor", "#ff00ff")
        self.favorite_shell = tk.Frame(win, bg="#ff00ff", padx=0, pady=0)
        self.favorite_shell.pack(fill="both", expand=True)
        self.favorite_frame = tk.Frame(self.favorite_shell, bg="#ff00ff")
        self.favorite_frame.pack(fill="both", expand=True)
        self.favorite_shell.bind("<MouseWheel>", self.favorite_overlay_wheel)
        win.withdraw()
        set_noactivate_toolwindow(win, click_through=False)
        win.attributes("-alpha", max(50, min(100, int(self.config.get("favorite_overlay_opacity_percent", 100)))) / 100.0)
        self.rebuild_favorite_overlay()
        return win

    def favorite_button_size(self):
        scale = max(
            self.favorite_overlay_scale_min,
            min(self.favorite_overlay_scale_max, float(self.config.get("favorite_overlay_scale", 1.0))),
        )
        self.config["favorite_overlay_scale"] = scale
        return max(1, round(60 * scale)), max(1, round(56 * scale))

    def favorite_button_images(self):
        width, height = self.favorite_button_size()
        key = (width, height)
        cached = self.favorite_icon_images.get(key)
        if cached:
            return cached
        path = BUNDLE_DIR / "assets" / "icons" / "godinavi" / "blank.jpg"
        try:
            with Image.open(path) as source:
                normal = source.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
            hover = ImageEnhance.Brightness(normal).enhance(1.12)
            images = ImageTk.PhotoImage(normal), ImageTk.PhotoImage(hover)
            self.favorite_icon_images[key] = images
            return images
        except Exception:
            return None, None

    def create_favorite_image_button(self, parent, text, command):
        normal, hover = self.favorite_button_images()
        width, height = self.favorite_button_size()
        scale = float(self.config.get("favorite_overlay_scale", 1.0))
        button = tk.Button(
            parent,
            text=text,
            image=normal or "",
            compound="center",
            command=command,
            bg="#2a2118",
            fg="#4b2b17",
            activebackground="#443422",
            activeforeground="#2c170d",
            disabledforeground="#796d59",
            relief="flat",
            bd=0,
            highlightthickness=0,
            width=width if normal else 7,
            height=height if normal else 2,
            font=(current_font_family(), max(8, round(9 * scale)), "bold"),
            cursor="arrow" if self.favorite_overlay_editing else "hand2",
            takefocus=False,
        )
        button._normal_icon = normal
        button._hover_icon = hover
        button.bind("<Enter>", lambda _event, current=button: current.configure(image=current._hover_icon) if current._hover_icon else None)
        button.bind("<Leave>", lambda _event, current=button: current.configure(image=current._normal_icon) if current._normal_icon else None)
        button.bind("<MouseWheel>", self.favorite_overlay_wheel)
        return button

    def rebuild_favorite_overlay(self):
        if not hasattr(self, "favorite_frame"):
            return
        for child in self.favorite_frame.winfo_children():
            child.destroy()
        self.favorite_location_buttons = []
        previous_button = self.create_favorite_image_button(
            self.favorite_frame,
            "◀",
            lambda: self.cycle_favorite_preset(-1),
        )
        previous_button.pack(side="left", padx=1, pady=1)
        next_button = self.create_favorite_image_button(
            self.favorite_frame,
            "▶",
            lambda: self.cycle_favorite_preset(1),
        )
        next_button.pack(side="left", padx=1, pady=1)
        for index, item in enumerate(self.favorite_entries()):
            label = str(item.get("label", "")).strip() or str(item.get("destination", ""))[:2]
            button = self.create_favorite_image_button(
                self.favorite_frame,
                label,
                lambda item_index=index: self.copy_favorite(item_index),
            )
            button.pack(side="left", padx=1, pady=1)
            self.favorite_location_buttons.append(button)
        lock_button = self.create_favorite_image_button(
            self.favorite_frame,
            "🔓" if self.favorite_overlay_editing else "🔒",
            self.toggle_favorite_edit_mode,
        )
        lock_button.pack(side="left", padx=1, pady=1)
        self.favorite_lock_button = lock_button
        if self.favorite_overlay_editing:
            self.favorite_shell.configure(bg="#d8b15a", padx=1, pady=1)
            self.favorite_frame.configure(bg="#17130f", cursor="arrow")
        else:
            self.favorite_shell.configure(bg="#ff00ff", padx=0, pady=0)
            self.favorite_frame.configure(bg="#ff00ff", cursor="arrow")
        if hasattr(self, "favorite_window") and self.config.get("favorite_overlay_visible"):
            # Release the previous explicit geometry so Tk measures the newly
            # rebuilt (and possibly rescaled) buttons before positioning them.
            self.favorite_window.geometry("")
            self.favorite_window.update_idletasks()
            self.show_favorite_overlay()

    def copy_favorite(self, index):
        if self.favorite_overlay_editing:
            return
        entries = self.favorite_entries()
        if index >= len(entries):
            return
        command = str(entries[index].get("command", ""))
        if "command" not in entries[index]:
            command = self.favorite_command(str(entries[index].get("destination", "")))
        self.root.clipboard_clear()
        self.root.clipboard_append(command)
        self.root.update()
        self.favorite_copied_index = index
        if index < len(self.favorite_location_buttons):
            self.favorite_location_buttons[index].configure(text="Copied!")
        if self.favorite_copied_after_id:
            self.root.after_cancel(self.favorite_copied_after_id)
        self.favorite_copied_after_id = self.root.after(900, self.restore_favorite_labels)
        # Run after the button-release handler has completed so the overlay
        # cannot reclaim focus after we hand keyboard input back to the game.
        self.root.after_idle(self.focus_godius_after_portal_copy)

    def focus_godius_after_portal_copy(self):
        target = self.find_target()
        # Never steal focus back if the user has already switched to an
        # unrelated application before this idle callback runs.
        if target and not user32.IsIconic(target) and self.is_target_foreground():
            user32.SetForegroundWindow(target)

    def restore_favorite_labels(self):
        self.favorite_copied_after_id = None
        self.favorite_copied_index = None
        self.rebuild_favorite_overlay()

    def toggle_favorite_overlay(self):
        visible = bool(self.config.get("favorite_overlay_visible"))
        self.config["favorite_overlay_visible"] = not visible
        if visible:
            self.favorite_overlay_editing = False
            self.favorite_window.withdraw()
            self.hide_favorite_chrome()
        else:
            self.rebuild_favorite_overlay()
            self.show_favorite_overlay()
        save_config(self.config)
        self.refresh_favorite_controls()

    def toggle_favorite_edit_mode(self):
        if not self.config.get("favorite_overlay_visible") or not self.favorite_window.winfo_viewable():
            messagebox.showinfo(self.favorite_text("title"), self.favorite_text("show_first"), parent=self.dialog_parent)
            return
        anchor = self.favorite_overlay_anchor()
        self.favorite_overlay_editing = not self.favorite_overlay_editing
        self.rebuild_favorite_overlay()
        self.restore_favorite_overlay_anchor(anchor)
        self.show_favorite_chrome()
        self.refresh_favorite_controls()
        self.save_favorite_overlay_position()
        save_config(self.config)

    def favorite_overlay_anchor(self):
        if not hasattr(self, "favorite_frame"):
            return None
        self.favorite_window.update_idletasks()
        buttons = self.favorite_frame.winfo_children()
        if not buttons:
            return None
        return buttons[0].winfo_rootx(), buttons[0].winfo_rooty()

    def restore_favorite_overlay_anchor(self, anchor):
        if not anchor:
            return
        self.favorite_window.update_idletasks()
        buttons = self.favorite_frame.winfo_children()
        if not buttons:
            return
        current_x = buttons[0].winfo_rootx()
        current_y = buttons[0].winfo_rooty()
        x = self.favorite_window.winfo_x() + anchor[0] - current_x
        y = self.favorite_window.winfo_y() + anchor[1] - current_y
        self.favorite_window.geometry(f"+{round(x)}+{round(y)}")
        self.position_favorite_chrome()
        self.favorite_window.update_idletasks()

    def favorite_overlay_wheel(self, event):
        if not self.favorite_overlay_editing or not event.delta:
            return
        current = int(self.config.get("favorite_overlay_opacity_percent", 100))
        updated = max(50, min(100, current + (5 if event.delta > 0 else -5)))
        self.config["favorite_overlay_opacity_percent"] = updated
        self.favorite_window.attributes("-alpha", updated / 100.0)
        save_config(self.config)
        return "break"

    @staticmethod
    def favorite_chrome_exists(window):
        try:
            return bool(window and window.winfo_exists())
        except tk.TclError:
            return False

    def ensure_favorite_header_window(self):
        if self.favorite_chrome_exists(getattr(self, "favorite_header_window", None)):
            return self.favorite_header_window
        window = tk.Toplevel(self.root)
        window.overrideredirect(True)
        window.configure(bg="#d8b15a")
        label = tk.Label(
            window, text=FAVORITE_TEXTS[self.ui_language]["drag_hint"],
            bg="#5a4932", fg="#fff1c9", anchor="w", padx=8, pady=4,
            cursor="fleur", font=(current_font_family(), 8, "bold"),
        )
        label.pack(fill="both", expand=True, padx=1, pady=1)
        label.bind("<ButtonPress-1>", self.favorite_overlay_press)
        label.bind("<B1-Motion>", self.favorite_overlay_drag)
        label.bind("<ButtonRelease-1>", self.favorite_overlay_release)
        label.bind("<MouseWheel>", self.favorite_overlay_wheel)
        window.withdraw()
        set_noactivate_toolwindow(window, click_through=False)
        self.favorite_header_window = window
        return window

    def ensure_favorite_grip_window(self):
        if self.favorite_chrome_exists(getattr(self, "favorite_grip_window", None)):
            return self.favorite_grip_window
        window = tk.Toplevel(self.root)
        window.overrideredirect(True)
        window.configure(bg="#d8b15a")
        grip = tk.Canvas(
            window, width=16, height=16, bg="#35291c",
            highlightthickness=1, highlightbackground="#d8b15a", cursor="size_nw_se",
        )
        grip.pack(fill="both", expand=True)
        grip.create_line(4, 14, 14, 4, fill="#fff1c9", width=1)
        grip.create_line(9, 14, 14, 9, fill="#fff1c9", width=1)
        grip.bind("<ButtonPress-1>", self.favorite_resize_press)
        grip.bind("<B1-Motion>", self.favorite_resize_drag)
        grip.bind("<ButtonRelease-1>", self.favorite_resize_release)
        grip.bind("<MouseWheel>", self.favorite_overlay_wheel)
        window.withdraw()
        set_noactivate_toolwindow(window, click_through=False)
        self.favorite_grip_window = window
        return window

    def show_favorite_chrome(self):
        if self.favorite_overlay_editing:
            windows = (self.ensure_favorite_header_window(), self.ensure_favorite_grip_window())
        else:
            self.hide_favorite_edit_chrome()
            return
        self.position_favorite_chrome()
        for window in windows:
            show_above_owner(window, self.target_hwnd, window.winfo_x(), window.winfo_y())

    def hide_favorite_edit_chrome(self):
        for window in (
            getattr(self, "favorite_header_window", None), getattr(self, "favorite_grip_window", None),
        ):
            if self.favorite_chrome_exists(window):
                window.withdraw()

    def hide_favorite_chrome(self):
        for window in (
            getattr(self, "favorite_header_window", None), getattr(self, "favorite_grip_window", None),
            getattr(self, "favorite_lock_window", None),
        ):
            if self.favorite_chrome_exists(window):
                window.withdraw()

    def position_favorite_chrome(self):
        if not hasattr(self, "favorite_window") or not self.favorite_window.winfo_viewable():
            return
        left, top, right, bottom = self.favorite_bar_screen_rect()
        client = wp.favorites.bounds(self.get_stable_client_rect())
        if not self.favorite_overlay_editing:
            return
        header = self.ensure_favorite_header_window()
        grip = self.ensure_favorite_grip_window()
        header_height = 28
        header_y = top - header_height - 4
        if client and header_y < client[1]:
            header_y = bottom + 4
        header.geometry(f"{max(80, right - left)}x{header_height}+{left}+{header_y}")
        grip.update_idletasks()
        grip_width, grip_height = grip.winfo_reqwidth(), grip.winfo_reqheight()
        grip.geometry(f"+{right - grip_width}+{bottom - grip_height}")

    def favorite_resize_press(self, event):
        if not self.favorite_overlay_editing:
            return
        left, top, right, bottom = self.favorite_bar_screen_rect()
        self.favorite_resize_origin = (
            event.x_root, event.y_root, float(self.config.get("favorite_overlay_scale", 1.0)),
            max(1, right - left), max(1, bottom - top), self.favorite_overlay_anchor(),
        )
        try:
            event.widget.grab_set()
        except tk.TclError:
            pass

    def favorite_resize_drag(self, event):
        if not self.favorite_overlay_editing or not self.favorite_resize_origin:
            return
        start_x, start_y, start_scale, start_width, start_height, anchor = self.favorite_resize_origin
        horizontal_ratio = (start_width + event.x_root - start_x) / start_width
        vertical_ratio = (start_height + event.y_root - start_y) / start_height
        updated = max(
            self.favorite_overlay_scale_min,
            min(self.favorite_overlay_scale_max, round(start_scale * (horizontal_ratio + vertical_ratio) / 2.0, 2)),
        )
        if abs(updated - float(self.config.get("favorite_overlay_scale", 1.0))) < 0.01:
            return
        self.config["favorite_overlay_scale"] = updated
        self.favorite_icon_images.clear()
        self.rebuild_favorite_overlay()
        self.restore_favorite_overlay_anchor(anchor)
        self.position_favorite_chrome()

    def favorite_resize_release(self, event):
        if not self.favorite_resize_origin:
            return
        try:
            event.widget.grab_release()
        except tk.TclError:
            pass
        self.favorite_resize_origin = None
        self.save_favorite_overlay_position()
        save_config(self.config)

    def favorite_overlay_press(self, event):
        if not self.favorite_overlay_editing:
            return
        self.favorite_drag_start = (event.x_root, event.y_root)
        self.favorite_drag_origin = (self.favorite_window.winfo_x(), self.favorite_window.winfo_y())

    def favorite_overlay_drag(self, event):
        if not self.favorite_overlay_editing or not self.favorite_drag_start or not self.favorite_drag_origin:
            return
        dx = event.x_root - self.favorite_drag_start[0]
        dy = event.y_root - self.favorite_drag_start[1]
        x = self.favorite_drag_origin[0] + dx
        y = self.favorite_drag_origin[1] + dy
        client = wp.favorites.bounds(self.get_stable_client_rect())
        if client:
            left, top, right, bottom = client
            bar_left, bar_top, bar_right, bar_bottom = self.favorite_bar_screen_rect()
            relative_x = bar_left - self.favorite_window.winfo_x()
            relative_y = bar_top - self.favorite_window.winfo_y()
            bar_width = bar_right - bar_left
            bar_height = bar_bottom - bar_top
            desired_bar_x = max(left, min(x + relative_x, right - bar_width))
            desired_bar_y = max(top, min(y + relative_y, bottom - bar_height))
            x = desired_bar_x - relative_x
            y = desired_bar_y - relative_y
        self.favorite_window.geometry(f"+{round(x)}+{round(y)}")

    def favorite_overlay_release(self, _event):
        if self.favorite_overlay_editing and self.favorite_drag_start:
            self.save_favorite_overlay_position()
            save_config(self.config)
        self.favorite_drag_start = None
        self.favorite_drag_origin = None

    def save_favorite_overlay_position(self):
        client = wp.favorites.reference(self.get_stable_client_rect())
        if client:
            bar_left, bar_top, _bar_right, _bar_bottom = self.favorite_bar_screen_rect()
            self.config["favorite_overlay_offset_x"] = bar_left - client[0]
            self.config["favorite_overlay_offset_y"] = bar_top - client[1]

    def favorite_bar_screen_rect(self):
        self.favorite_window.update_idletasks()
        buttons = self.favorite_frame.winfo_children()
        if not buttons:
            x = self.favorite_frame.winfo_rootx()
            y = self.favorite_frame.winfo_rooty()
            return x, y, x + self.favorite_frame.winfo_width(), y + self.favorite_frame.winfo_height()
        left = min(button.winfo_rootx() for button in buttons)
        top = min(button.winfo_rooty() for button in buttons)
        right = max(button.winfo_rootx() + button.winfo_width() for button in buttons)
        bottom = max(button.winfo_rooty() + button.winfo_height() for button in buttons)
        return left, top, right, bottom

    def position_favorite_overlay(self):
        client = wp.favorites.reference(self.get_stable_client_rect())
        if not client:
            return
        self.favorite_window.update_idletasks()
        left, top, right, bottom = client
        width = max(1, self.favorite_window.winfo_reqwidth())
        height = max(1, self.favorite_window.winfo_reqheight())
        bar_left, bar_top, bar_right, bar_bottom = self.favorite_bar_screen_rect()
        bar_width = max(1, bar_right - bar_left)
        bar_height = max(1, bar_bottom - bar_top)
        relative_x = bar_left - self.favorite_window.winfo_x()
        relative_y = bar_top - self.favorite_window.winfo_y()
        offset_x = self.config.get("favorite_overlay_offset_x")
        offset_y = self.config.get("favorite_overlay_offset_y")
        if offset_x is None or offset_y is None:
            offset_x = max(0, ((right - left) - bar_width) // 2)
            offset_y = max(0, ((bottom - top) - bar_height) // 2)
            self.config["favorite_overlay_offset_x"] = offset_x
            self.config["favorite_overlay_offset_y"] = offset_y
        desired_bar_x, desired_bar_y = wp.favorites.fit(client, left+int(offset_x), top+int(offset_y), bar_width, bar_height)
        x = desired_bar_x - relative_x
        y = desired_bar_y - relative_y
        self.favorite_window.geometry(f"{width}x{height}+{x}+{y}")

    def show_favorite_overlay(self):
        if getattr(self, "overlays_temporarily_hidden", False):
            self.favorite_window.withdraw()
            self.hide_favorite_chrome()
            return
        if not self.find_target():
            self.favorite_window.withdraw()
            self.hide_favorite_chrome()
            return
        self.position_favorite_overlay()
        show_above_owner(self.favorite_window, self.target_hwnd)
        self.show_favorite_chrome()

    def show_help(self):
        if hasattr(self, "help_window") and self.help_window.winfo_exists():
            self.help_window.lift()
            return

        help_texts = {'ZH': '擷取範圍\n  F10：顯示或隱藏世界地圖\n  地圖選單的「編輯 OCR 範圍」：編輯地圖名稱及 X:Y 範圍\n\n  拖曳方框：移動範圍\n  拖曳右下角控制點：調整大小\n\n小地圖操作\n  地圖選單的「調整地圖位置／大小」：調整目前的小地圖或世界地圖\n  拖曳右下角黃色控制點：調整大小（40–500%）\n  滑鼠滾輪：調整透明度（30–100%）\n  拖曳：移動小地圖\n\n我的最愛\n  四組預設組各可登錄最多五個目的地。\n  點選傳送按鈕即可複製指令。\n\n僅在 Godius 遊戲視窗位於前景時執行 OCR。',
            "KR": (
                "캡처 영역 설정\n"
                "  F10 : 월드맵 표시/숨기기\n"
                "  지도 메뉴의 OCR 영역 편집 : 맵 이름과 X:Y 좌표 영역 동시 편집\n\n"
                "  박스 드래그 : 영역 이동\n"
                "  우측 하단 손잡이 드래그 : 영역 크기 조절\n\n"
                "미니맵 조작\n"
                "  지도 메뉴의 위치·크기 조절 : 현재 미니맵/월드맵 조절\n"
                "  우측 하단 노란 손잡이 드래그 : 크기 조절 (40~500%)\n"
                "  마우스 휠 : 불투명도 조절 (30~100%)\n"
                "  드래그 : 미니맵 이동\n\n"
                "즐겨찾기\n"
                "  등록 : 맵을 선택하고 복사할 이동 명령어를 저장\n"
                "  KR/JP 항목은 함께 생성되며 수정은 현재 언어에만 반영\n"
                "  표시/비표시 : 게임 안의 즐겨찾기 버튼을 켜거나 끔\n"
                "  편집/완료 : 즐겨찾기 버튼 오버레이의 위치를 이동\n"
                "  버튼 클릭 : 명령어를 클립보드에 복사 (자동 입력하지 않음)\n\n"
                "OCR은 Godius Client가 전면에 있을 때만 실행됩니다."
            ),
            "JP": (
                "キャプチャー範囲の設定\n"
                "  F10 : ワールドマップを表示／非表示\n"
                "  地図メニューのOCR領域編集 : マップ名とX:Y座標の範囲を同時編集\n\n"
                "  ボックスをドラッグ : 範囲を移動\n"
                "  右下のハンドルをドラッグ : 範囲のサイズを変更\n\n"
                "ミニマップ操作\n"
                "  地図メニューの位置・サイズ調整 : 表示中のミニマップ／ワールドマップを調整\n"
                "  右下の黄色いハンドルをドラッグ : サイズ変更（40～500%）\n"
                "  マウスホイール : 不透明度の調整（30～100%）\n"
                "  ドラッグ : ミニマップの移動\n\n"
                "お気に入り\n"
                "  登録 : マップを選び、コピーする移動コマンドを保存\n"
                "  KR/JP項目は同時に作成され、変更は現在の言語だけに反映\n"
                "  表示／非表示 : ゲーム内のお気に入りボタンを表示／非表示\n"
                "  編集／完了 : お気に入りオーバーレイの位置を移動\n"
                "  ボタンをクリック : コマンドをクリップボードへコピー（自動入力なし）\n\n"
                "OCRはGodius Clientが最前面にある場合のみ実行されます。"
            ),
            "EN": (
                "Capture regions\n"
                "  F10 : Show or hide the world map\n"
                "  Edit OCR region in the map menu : Edit map-name and X:Y regions\n\n"
                "  Drag the box : Move the region\n"
                "  Drag the bottom-right handle : Resize the region\n\n"
                "Minimap controls\n"
                "  Adjust position/size in the map menu : Adjust the current minimap/world map\n"
                "  Drag the yellow bottom-right handle : Resize (40–500%)\n"
                "  Mouse wheel : Adjust opacity (30–100%)\n"
                "  Drag : Move the minimap\n\n"
                "Favorites\n"
                "  Register up to five destinations in each of four presets.\n"
                "  Click a portal button to copy its command.\n\n"
                "OCR runs only while Godius Client is in the foreground."
            ),
        }

        window = tk.Toplevel(self.root)
        self.help_window = window
        window.title("GodiNavi HELP")
        window.transient(self.dialog_parent)
        window.grab_set()

        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        available_width = max(440, screen_width - 100)
        available_height = max(320, screen_height - 140)
        content_width = min(720, available_width - 48)

        body = ttk.Frame(window, padding=(20, 18, 20, 12))
        body.pack(fill="both", expand=True)
        tk.Message(
            body,
            text=help_texts[self.ui_language],
            width=content_width,
            anchor="nw",
            justify="left",
            font=(current_font_family(), 11),
        ).pack(fill="both", expand=True)
        ttk.Button(body, text="OK", command=window.destroy).pack(pady=(16, 0))

        window.update_idletasks()
        width = min(available_width, max(480, window.winfo_reqwidth()))
        height = min(available_height, max(300, window.winfo_reqheight()))
        x = max(0, min(screen_width - width, self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2))
        y = max(0, min(screen_height - height, self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2))
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", window.destroy)
        window.bind("<Escape>", lambda _event: window.destroy() or "break")

    def create_map_window(self):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", False)
        win.configure(bg="#000000")
        self.map_canvas = tk.Canvas(win, bg="#000000", highlightthickness=2, highlightbackground="#444444", cursor="fleur")
        self.map_canvas.pack(fill="both", expand=True)
        self.map_canvas.bind("<ButtonPress-1>", self.map_press)
        self.map_canvas.bind("<B1-Motion>", self.map_drag)
        self.map_canvas.bind("<ButtonRelease-1>", self.map_release)
        self.map_canvas.bind("<MouseWheel>", self.map_wheel)
        self.map_canvas.bind("<Motion>", self.map_pointer_motion)
        self.map_canvas.bind(
            "<Leave>",
            lambda _event: self.map_canvas.configure(cursor="fleur" if self.map_resize_mode else "arrow"),
        )
        self.pk_mark_photo = None
        try:
            mark_path = BUNDLE_DIR / "assets" / "icons" / "godinavi" / "pkmark.png"
            with Image.open(mark_path) as source:
                mark = source.convert("RGBA").resize(
                    (source.width * 2, source.height * 2),
                    Image.Resampling.NEAREST,
                )
                self.pk_mark_photo = ImageTk.PhotoImage(mark, master=self.root)
        except (OSError, ValueError, tk.TclError):
            pass
        self.map_width = 1
        self.map_height = 1
        self.map_scale = 1.0
        self.map_base_image = None
        self.map_original_image = None
        self.active_map_image_path = None
        win.geometry(f"1x1+{int(self.config['map_x'])}+{int(self.config['map_y'])}")
        win.withdraw()
        # Outside edit mode the overlay is disabled and all mouse input passes through.
        set_noactivate_toolwindow(win, click_through=True)
        set_window_click_through(win, True)
        return win

    def load_world_map_image(self):
        self.world_map_background_key = None
        self.world_map_layout = None
        if ASSET_STORE.exists('maps/other/worldmap-layout.json'):
            try:
                layout = json.loads(ASSET_STORE.read('maps/other/worldmap-layout.json'))
                with ASSET_STORE.open(layout['image']) as stream, Image.open(stream) as source:
                    if list(source.size) != layout['size']:
                        raise ValueError('World map layout/image size mismatch')
                    self.world_map_original_image = source.convert('RGB')
                self.world_map_layout = layout
                self.world_map_render_key = None
                return True
            except (OSError, ValueError, KeyError, TypeError):
                pass
        locale_key = {"KR": "ko", "JP": "ja"}.get(str(self.ui_language).upper())
        candidates = []
        if locale_key:
            candidates.append(f"maps/other/{locale_key}/worldmap.jpg")
        candidates.append("maps/other/worldmap.jpg")
        try:
            relative = next(value for value in candidates if ASSET_STORE.exists(value))
            with ASSET_STORE.open(relative) as stream, Image.open(stream) as source:
                self.world_map_original_image = source.convert("RGBA")
            self.world_map_render_key = None
            return True
        except Exception:
            self.world_map_original_image = None
            return False

    def render_world_map(self):
        if not self.world_map_mode or self.world_map_original_image is None:
            return
        if self.map_dragging:
            return
        client = wp.world.reference(self.get_stable_client_rect())
        if not client:
            return
        left, top, right, bottom = client
        client_width = max(1, right - left)
        client_height = max(1, bottom - top)
        source_width, source_height = self.world_map_original_image.size
        fit_ratio = min((client_width * 0.78) / source_width, (client_height * 0.78) / source_height, 1.0)
        size_scale = max(0.4, min(2.0, float(self.config.get("world_map_size_scale", 1.0))))
        self.config["world_map_size_scale"] = size_scale
        ratio = fit_ratio * size_scale
        width = max(1, round(source_width * ratio))
        height = max(1, round(source_height * ratio))
        self.world_map_scale = ratio
        self.map_width = width + 4
        self.map_height = height + 4
        offset_x = self.config.get("world_map_offset_x")
        offset_y = self.config.get("world_map_offset_y")
        if offset_x is None or offset_y is None:
            offset_x = (client_width - self.map_width) // 2
            offset_y = (client_height - self.map_height) // 2
        minimum_x = min(left, right - self.map_width)
        maximum_x = max(left, right - self.map_width)
        minimum_y = min(top, bottom - self.map_height)
        maximum_y = max(top, bottom - self.map_height)
        x = max(minimum_x, min(left + int(offset_x), maximum_x))
        y = max(minimum_y, min(top + int(offset_y), maximum_y))
        if not wp.world.restricted():
            x, y = wp.world.fit(client, left+int(offset_x), top+int(offset_y), self.map_width, self.map_height)
        self.map_window.geometry(f"{self.map_width}x{self.map_height}+{x}+{y}")
        position = self.active_map.get("worldMapPosition") if self.active_map else None
        position_key = None
        if isinstance(position, dict):
            position_key = (position.get("x"), position.get("y"))
        schedule = reaper_schedule()
        resizing = bool(getattr(self, 'map_resize_mode', False))
        render_key = (width, height, str(self.active_map.get("id", "")) if self.active_map else "", position_key, self.ui_language, schedule[1], resizing)
        if render_key == self.world_map_render_key:
            marker_visibility(self.map_canvas, getattr(self, 'marker_visible', True))
            if getattr(self, 'world_map_layout', None):
                draw_clock(self.map_canvas, (width, height), self.ui_language, schedule)
            return
        self.world_map_render_key = render_key
        background_key = (id(self.world_map_original_image), width, height, resizing)
        if background_key != getattr(self, 'world_map_background_key', None):
            image = self.world_map_original_image.resize((width, height),
                    Image.Resampling.BILINEAR if resizing else Image.Resampling.LANCZOS, reducing_gap=3.0)
            self.world_map_photo = ImageTk.PhotoImage(image)
            self.world_map_background_key = background_key
        self.map_canvas.configure(
            width=width,
            height=height,
            highlightbackground="#7a1c1c",
            highlightcolor="#7a1c1c",
        )
        self.map_canvas.delete("all")
        self.map_canvas.create_image(0, 0, image=self.world_map_photo, anchor="nw")

        if getattr(self, 'world_map_layout', None):
            draw_world_overlay(self.map_canvas, self.world_map_layout, self.maps,
                               self.active_map.get('id') if self.active_map else None,
                               (width, height), self.ui_language, schedule[1])
            draw_clock(self.map_canvas, (width, height), self.ui_language, schedule)
            marker_visibility(self.map_canvas, getattr(self, 'marker_visible', True))
        elif isinstance(position, dict):
            try:
                marker_x = round(float(position["x"]) * ratio)
                marker_y = round(float(position["y"]) * ratio)
                marker_x = max(12, min(width - 12, marker_x))
                marker_y = max(26, min(height - 4, marker_y))
                # The polygon tip is the stored world-map pixel. A black outer
                # arrow keeps the red marker visible over bright terrain.
                outer = (
                    marker_x - 13, marker_y - 34,
                    marker_x + 13, marker_y - 34,
                    marker_x + 13, marker_y - 18,
                    marker_x + 23, marker_y - 18,
                    marker_x, marker_y + 2,
                    marker_x - 23, marker_y - 18,
                    marker_x - 13, marker_y - 18,
                )
                inner = (
                    marker_x - 9, marker_y - 30,
                    marker_x + 9, marker_y - 30,
                    marker_x + 9, marker_y - 15,
                    marker_x + 16, marker_y - 15,
                    marker_x, marker_y - 1,
                    marker_x - 16, marker_y - 15,
                    marker_x - 9, marker_y - 15,
                )
                self.map_canvas.create_polygon(*outer, fill="#000000", outline="#000000")
                self.map_canvas.create_polygon(*inner, fill="#ff2020", outline="#ff6666", width=2)
            except (KeyError, TypeError, ValueError):
                pass
        self.draw_map_edit_chrome()
        self.draw_resize_handles()
        self.draw_world_map_lock()
        self.draw_adjustment_indicators()

    def draw_world_map_lock(self):
        self.map_canvas.delete("world_map_lock")
        if not self.world_map_mode:
            return
        height = max(1, int(float(self.map_canvas.cget("height"))))
        left = 8
        top = max(8, height - 42)
        right = 42
        bottom = max(top + 30, height - 8)
        self.map_canvas.create_rectangle(
            left,
            top,
            right,
            bottom,
            fill="#17130f",
            outline="#d8b15a" if self.map_resize_mode else "#8f7a52",
            width=2,
            tags="world_map_lock",
        )
        self.map_canvas.create_text(
            (left + right) // 2,
            (top + bottom) // 2,
            text="🔓" if self.map_resize_mode else "🔒",
            fill="#ffe29a",
            font=("Segoe UI Emoji", 14),
            tags="world_map_lock",
        )

    def world_map_lock_at(self, x, y):
        if not self.world_map_mode:
            return False
        items = self.map_canvas.find_overlapping(x, y, x, y)
        return any("world_map_lock" in self.map_canvas.gettags(item) for item in items)

    def apply_world_map_mouse_mode(self):
        # A locked world map still needs hover input. Keep it interactive but
        # non-activating; edit mode may activate for resize and wheel controls.
        set_window_click_through(self.map_window, False)
        if not self.map_resize_mode:
            set_noactivate_toolwindow(self.map_window, click_through=False)

    def show_world_map(self):
        if getattr(self, "overlays_temporarily_hidden", False):
            self.map_window.withdraw()
            return
        self.render_world_map()
        show_above_owner(self.map_window, self.target_hwnd)
        self.apply_world_map_mouse_mode()

    def hide_world_map(self):
        if self.map_window.winfo_viewable():
            self.map_window.withdraw()

    def toggle_world_map(self):
        if self.world_map_mode:
            self.world_map_mode = False
            self.map_resize_mode = False
            self.hide_world_map()
            self.world_map_render_key = None
            set_window_click_through(self.map_window, True)
            if self.active_map and self.minimap_enabled:
                self.apply_minimap_border()
                self.apply_map_size()
                self.apply_map_opacity()
                self.show_map()
            return
        if not self.find_target():
            self.set_status("target_missing", "#ff7777")
            return
        if self.world_map_original_image is None and not self.load_world_map_image():
            self.set_status("world_map_missing", "#ff7777")
            return
        if self.config.get('world_map_view_version') != 2:
            self.config['world_map_size_scale'] = min(1.0, float(self.config.get('world_map_size_scale', 1.0)))
            self.config['world_map_view_version'] = 2
        self.calibration_mode = None
        self.region_window.withdraw()
        self.coordinate_region_window.withdraw()
        self.hide_ocr_guide()
        self.map_resize_mode = False
        set_window_click_through(self.map_window, True)
        self.hide_map()
        self.world_map_mode = True
        self.apply_map_opacity()
        self.set_status("world_map_open", "#ff7777")
        self.show_world_map()

    def set_active_map(self, map_record):
        self.no_map_data_visible = False
        self.no_map_data_shown_at = None
        self.no_map_data_dismissed_for_miss = False
        self.apply_map_opacity()
        image_value = map_image_for_locale(map_record, self.ui_language)
        path = Path(image_value)
        candidates = [image_value]
        base_image = str(map_record.get("image", ""))
        if image_value != base_image:
            candidates.append(base_image)
        selected = None
        for candidate in candidates:
            candidate_path = Path(candidate)
            if candidate_path.is_absolute() and candidate_path.is_file():
                selected = candidate_path
                break
            if candidate and ASSET_STORE.exists(candidate):
                selected = candidate
                break
        resolved_path = str(selected.resolve()) if isinstance(selected, Path) else str(selected or "")
        if (
            self.active_map
            and self.active_map.get("id") == map_record.get("id")
            and self.map_base_image is not None
            and self.active_map_image_path == resolved_path
        ):
            self.apply_map_size()
            return
        if selected is None:
            return
        if isinstance(selected, Path):
            with Image.open(selected) as source:
                self.map_original_image = source.convert("RGBA")
        else:
            with ASSET_STORE.open(selected) as stream, Image.open(stream) as source:
                self.map_original_image = source.convert("RGBA")
        self.active_map_image_path = resolved_path
        self.active_map = map_record
        map_id = str(map_record.get("id", ""))
        if contributors_for_map(map_record):
            self.credit_map_id = map_id
            self.credit_started_at = time.monotonic()
            self.credit_visible_until = self.credit_started_at + 3.0
        else:
            self.credit_map_id = None
            self.credit_started_at = None
            self.credit_visible_until = 0.0
        self.apply_map_size()
        if self.world_map_mode:
            self.render_world_map()

    def toggle_labyrinth_map_mode(self):
        enabling = not self.labyrinth_map_mode
        if enabling:
            maze_map = next((record for record in self.maps if str(record.get("id", "")) == "maze1"), None)
            if not maze_map:
                return False
            self.labyrinth_map_mode = True
            self.pending_map_id = None
            self.pending_map_hits = 0
            self.map_miss_started_at = None
            self.set_active_map(maze_map)
            if self.minimap_enabled and not self.world_map_mode:
                self.show_map()
            return True

        self.labyrinth_map_mode = False
        self.pending_map_id = None
        self.pending_map_hits = 0
        self.map_miss_started_at = None
        if self.active_map and str(self.active_map.get("id", "")) == "maze1":
            self.active_map = None
            self.active_map_image_path = None
            self.map_original_image = None
            self.map_base_image = None
            if not self.world_map_mode:
                self.hide_map()
        if self.minimap_enabled:
            self.set_status("finding_map")
            self.request_immediate_ocr()
        return False

    def apply_map_size(self):
        if self.map_original_image is None:
            return
        original_width = max(1, self.map_original_image.width)
        size_scale = max(0.4, min(5.0, float(self.config.get("map_size_scale", 1.0))))
        max_size = round(420 * size_scale)
        original_height = max(1, self.map_original_image.height)
        resize_ratio = max_size / max(original_width, original_height)
        resized_width = max(1, round(original_width * resize_ratio))
        resized_height = max(1, round(original_height * resize_ratio))
        facility_art = (self.active_map or {}).get("kind") == "facility-art"
        if facility_art:
            width, height, previous_scale = getattr(
                self, "last_terrain_viewport", (420, 210, 1.0))
            viewport = (max(1, round(width * size_scale / previous_scale)),
                        max(1, round(height * size_scale / previous_scale)))
            fitted = ImageOps.contain(self.map_original_image, viewport, Image.Resampling.LANCZOS)
            image = Image.new("RGBA", viewport, (0, 0, 0, 255))
            image.alpha_composite(fitted, ((viewport[0] - fitted.width) // 2,
                                          (viewport[1] - fitted.height) // 2))
        else:
            image = self.map_original_image.resize((resized_width, resized_height), Image.Resampling.LANCZOS)
            self.last_terrain_viewport = (image.width, image.height, size_scale)
        self.map_scale = image.width / original_width
        black = Image.new("RGBA", image.size, (0, 0, 0, 255))
        black.alpha_composite(image)
        self.map_base_image = black
        self.map_width = image.width + 4
        self.map_height = image.height + 4
        self.map_canvas.configure(width=image.width, height=image.height)
        self.render_map()
        if self.map_window.winfo_viewable():
            self.position_map()

    def toggle_map_resize_mode(self):
        if not self.world_map_mode and not self.active_map:
            self.set_status("no_map_resize")
            return
        self.calibration_mode = None
        self.region_window.withdraw()
        self.coordinate_region_window.withdraw()
        self.hide_ocr_guide()
        self.map_resize_mode = not self.map_resize_mode
        if self.world_map_mode:
            self.apply_world_map_mouse_mode()
        else:
            set_window_click_through(self.map_window, not self.map_resize_mode)
        self.apply_minimap_border()
        if self.world_map_mode:
            self.world_map_render_key = None
        if self.map_resize_mode:
            self.set_status("world_resize_mode" if self.world_map_mode else "resize_mode", "#ffe27a")
            self.render_map()
            self.show_map()
        else:
            self.render_map()
            save_config(self.config)
            if self.target_hwnd:
                user32.SetForegroundWindow(self.target_hwnd)

    def map_wheel(self, event):
        if not self.map_resize_mode:
            return
        opacity_key = "world_map_opacity_percent" if self.world_map_mode else "map_opacity_percent"
        current = int(self.config.get(opacity_key, 100))
        change = 5 if event.delta > 0 else -5
        self.config[opacity_key] = max(30, min(100, current + change))
        self.apply_map_opacity()
        save_config(self.config)
        self.opacity_indicator_until = time.monotonic() + 1.0
        self.draw_adjustment_indicators()
        percent = self.config[opacity_key]
        self.set_status("world_opacity" if self.world_map_mode else "opacity", "#ffe27a", percent=percent)
        return "break"

    def render_map(self):
        if self.world_map_mode:
            self.render_world_map()
            return
        if self.map_base_image is None or self.no_map_data_visible:
            return
        render_started = time.perf_counter()
        render_cpu_started = time.process_time()
        controls = getattr(self, "map_controls", None)
        facility_art = (self.active_map or {}).get("kind") == "facility-art"
        transform = self.active_map.get("transform") if self.active_map else None
        has_location_data = (
            isinstance(transform, dict)
            and isinstance(transform.get("imageX"), dict)
            and isinstance(transform.get("imageY"), dict)
        )
        position = None
        if self.current_game_coordinate and self.active_map and has_location_data:
            game_x, game_y = self.current_game_coordinate
            position = project_coordinate(self.active_map, game_x, game_y, self.map_base_image.size)
        if controls is not None and not facility_art:
            player = controls.values['player']
            marker = (*position, player['radius'] + 2) if position and player['visible'] else None
            image = controls.compose(self.map_base_image, self.active_map, OCR_LANGUAGE_BY_UI[self.ui_language], marker)
        else:
            image = self.map_base_image.copy()
        if self.marker_visible and position is not None:
            px, py = map(round, position)
            if -10 <= px <= image.width + 10 and -10 <= py <= image.height + 10:
                if controls is not None:
                    annotate_points(image, self.active_map,
                                    [{'x': game_x, 'y': game_y, 'name': controls.tr('내 위치')}],
                                    controls.values['player'], OCR_LANGUAGE_BY_UI[self.ui_language], annotations=False)
                else:
                    draw = ImageDraw.Draw(image)
                    radius = 7
                    draw.ellipse((px - radius, py - radius, px + radius, py + radius), fill="#ffe500", outline="#000000", width=2)
        if self.active_map and has_location_data:
            active_id = str(self.active_map.get("id", ""))
            draw = ImageDraw.Draw(image)
            for member in self.party_positions:
                if member.get("map_id") != active_id:
                    continue
                try:
                    game_x, game_y = int(member["x"]), int(member["y"])
                    position = project_coordinate(self.active_map, game_x, game_y, image.size)
                    if position is None:
                        continue
                    px, py = map(round, position)
                    if -10 <= px <= image.width + 10 and -10 <= py <= image.height + 10:
                        radius = 6
                        draw.ellipse((px - radius, py - radius, px + radius, py + radius),
                                     fill=member.get("color", "#39d6ff"), outline="#001820", width=2)
                        if member.get("show_name", True):
                            draw_party_name(draw, (px + 9, py - 8), str(member.get("display_name", "?"))[:8],
                                            member.get("color", "#39d6ff"))
                except (KeyError, TypeError, ValueError):
                    continue
        self.map_photo = ImageTk.PhotoImage(image)
        self.apply_minimap_border()
        self.map_canvas.delete("all")
        self.map_canvas.create_image(0, 0, image=self.map_photo, anchor="nw")
        self.draw_pk_area_label()
        if self.active_map and not has_location_data and not facility_art:
            label = self.map_canvas.create_text(
                image.width - 7,
                image.height - 6,
                text="No location data",
                anchor="se",
                fill="#ffe36a",
                font=(current_font_family(), 8),
                tags="no_location_data",
            )
            bounds = self.map_canvas.bbox(label)
            if bounds:
                background = self.map_canvas.create_rectangle(
                    bounds[0] - 3,
                    bounds[1] - 2,
                    bounds[2] + 3,
                    bounds[3] + 2,
                    fill="#000000",
                    outline="",
                    stipple="gray50",
                    tags="no_location_data",
                )
                self.map_canvas.tag_lower(background, label)
        self.draw_contributor_credit(image.width, image.height)
        self.draw_map_edit_chrome()
        self.draw_resize_handles()
        self.draw_minimap_edit_lock()
        self.draw_adjustment_indicators()
        performance = getattr(self, "performance", None)
        if performance is not None:
            performance.record(
                "render_minimap",
                time.perf_counter() - render_started,
                time.process_time() - render_cpu_started,
            )

    def draw_pk_area_label(self):
        """Give PK-enabled maps a compact warning treatment."""
        self.map_canvas.delete("pk_area_label")
        self.map_canvas.delete("minimap_event_clock")
        if self.map_resize_mode or not self.active_map:
            return
        schedule = reaper_schedule()
        level = map_pk_level(self.active_map, schedule[1])
        width = max(1, int(float(self.map_canvas.cget("width"))))
        height = max(1, int(float(self.map_canvas.cget("height"))))
        if (self.config.get('map_display', {}).get('reaper_timer', True)
                and map_pk_level(self.active_map, False) != map_pk_level(self.active_map, True)):
            timer = self.map_canvas.create_text(
                width-6, height-6, text=clock_text(schedule, getattr(self, 'ui_language', 'KR')).split('\n', 1)[1],
                anchor="se", justify="right", fill=WORLD_MAP_COLORS['free'] if schedule[1] else '#f4e7bc',
                font=(current_font_family(), 8, "bold"), width=max(40, width-12), tags="minimap_event_clock")
            box = self.map_canvas.bbox(timer)
            if box:
                bg = self.map_canvas.create_rectangle(box[0]-3, box[1]-2, box[2]+3, box[3]+2,
                                                      fill="#0b1b27", outline="", tags="minimap_event_clock")
                self.map_canvas.tag_lower(bg, timer)
        if not self.config.get("pk_zone_alert_enabled", True) or not level:
            return
        accent = WORLD_MAP_COLORS["free" if level == 2 else "pk"]
        self.map_canvas.create_rectangle(0, 0, width-1, height-1,
                                        outline=accent, width=1, tags="pk_area_label")
        photo = getattr(self, 'pk_mark_photo', None)
        icon_right, icon_top = width-4, 4
        if photo is not None:
            self.map_canvas.create_image(icon_right, icon_top, image=photo, anchor="ne", tags="pk_area_label")
        self.map_canvas.create_text(
            icon_right, icon_top + photo.height() + 1 if photo is not None else icon_top,
            text="FREE PK" if level == 2 else "PK", anchor="ne", fill=accent,
            font=("Arial", 11, "bold"), tags="pk_area_label")

    def apply_minimap_border(self):
        level = map_pk_level(self.active_map, reaper_schedule()[1])
        if self.world_map_mode:
            color = "#7a1c1c"
        elif self.map_resize_mode:
            color = "#d8b15a"
        elif (
            self.config.get("pk_zone_alert_enabled", True)
            and level
        ):
            color = WORLD_MAP_COLORS["free" if level == 2 else "pk"]
        else:
            color = "#444444"
        self.map_canvas.configure(highlightbackground=color, highlightcolor=color)

    def set_party_positions(self, positions):
        self.party_positions = list(positions or [])
        if self.active_map and not self.world_map_mode:
            self.render_map()

    def _get_party_marker_font(self):
        if self._party_marker_font is not None:
            return self._party_marker_font
        fonts_dir = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        # Nicknames can mix Korean, Japanese and Latin in every UI language.
        # PIL does not provide Tk/Windows font fallback for missing glyphs.
        candidates = (
            BUNDLE_DIR / "assets/fonts/notosanskr-variablefont_wght.ttf",
            BUNDLE_DIR / "assets/fonts/notosansjp-variablefont_wght.ttf",
            fonts_dir / "malgun.ttf",
            fonts_dir / "YuGothM.ttc",
            fonts_dir / "segoeui.ttf",
        )
        for path in candidates:
            try:
                self._party_marker_font = ImageFont.truetype(str(path), 13)
                return self._party_marker_font
            except (OSError, ValueError):
                continue
        self._party_marker_font = ImageFont.load_default()
        return self._party_marker_font

    def draw_minimap_edit_lock(self):
        self.map_canvas.delete("minimap_edit_lock")
        if self.world_map_mode or not self.map_resize_mode:
            return
        width = max(1, int(float(self.map_canvas.cget("width"))))
        height = max(1, int(float(self.map_canvas.cget("height"))))
        size = 48
        left = max(2, (width - size) // 2)
        top = max(2, (height - size) // 2)
        right = min(width - 2, left + size)
        bottom = min(height - 2, top + size)
        self.map_canvas.create_rectangle(
            left, top, right, bottom,
            fill="#17130f", outline="#d8b15a", width=2,
            tags="minimap_edit_lock",
        )
        self.map_canvas.create_text(
            (left + right) // 2, (top + bottom) // 2,
            text="🔓", fill="#ffe29a", font=("Segoe UI Emoji", 18),
            tags="minimap_edit_lock",
        )

    def minimap_edit_lock_at(self, x, y):
        if self.world_map_mode or not self.map_resize_mode:
            return False
        items = self.map_canvas.find_overlapping(x, y, x, y)
        return any("minimap_edit_lock" in self.map_canvas.gettags(item) for item in items)

    def draw_contributor_credit(self, width, height):
        if not self.active_map:
            return
        map_id = str(self.active_map.get("id", ""))
        if map_id != self.credit_map_id or time.monotonic() >= self.credit_visible_until:
            return
        names = contributors_for_map(self.active_map)
        if not names or self.credit_started_at is None:
            return
        credit = contributor_credit_prefix(self.active_map) + ", ".join(names)
        label = self.map_canvas.create_text(
            7,
            height - 6,
            text=credit,
            width=max(80, width - 14),
            anchor="sw",
            justify="left",
            fill=self.contributor_credit_color(),
            font=(current_font_family(), 10, "bold"),
            tags=("contributor_credit", "contributor_credit_text"),
        )
        bounds = self.map_canvas.bbox(label)
        if bounds:
            background = self.map_canvas.create_rectangle(
                bounds[0] - 3,
                bounds[1] - 2,
                bounds[2] + 3,
                bounds[3] + 2,
                fill="#000000",
                outline="",
                stipple="gray50",
                tags="contributor_credit",
            )
            self.map_canvas.tag_lower(background, label)

    def contributor_credit_color(self):
        if self.credit_started_at is None:
            return "#00ffff"
        elapsed = max(0.0, time.monotonic() - self.credit_started_at)
        colors = ((0, 255, 255), (255, 0, 255), (255, 255, 0))
        phase = (elapsed % 1.8) / 0.6
        index = int(phase) % 3
        fraction = phase - int(phase)
        start = colors[index]
        end = colors[(index + 1) % 3]
        rgb = [
            round(start[channel] + (end[channel] - start[channel]) * fraction)
            for channel in range(3)
        ]
        remaining = self.credit_visible_until - time.monotonic()
        if remaining < 0.5:
            fade = max(0.0, remaining / 0.5)
            rgb = [round(value * fade) for value in rgb]
        return "#{:02x}{:02x}{:02x}".format(*rgb)

    def draw_resize_handles(self):
        self.map_canvas.delete("resize_handle")
        if not self.map_resize_mode or self.no_map_data_visible:
            return
        width = max(1, int(float(self.map_canvas.cget("width"))))
        height = max(1, int(float(self.map_canvas.cget("height"))))
        size = 10
        x = width - size
        y = height - size
        self.map_canvas.create_rectangle(
            x,
            y,
            x + size,
            y + size,
            fill="#5a4932",
            outline="#d8b15a",
            width=2,
            tags="resize_handle",
        )

    def draw_map_edit_chrome(self):
        self.map_canvas.delete("map_edit_chrome")
        if not self.map_resize_mode or self.no_map_data_visible:
            return
        width = max(1, int(float(self.map_canvas.cget("width"))))
        height = max(1, int(float(self.map_canvas.cget("height"))))
        label = {'ZH': '⠿  移動地圖 · 調整大小 · 滾輪調整透明度',
            "KR": "⠿  지도 이동 · 크기 조절 · 휠로 투명도 조절",
            "JP": "⠿  地図移動・サイズ調整・ホイールで透明度調整",
            "EN": "⠿  Move map · Resize · Wheel adjusts opacity",
        }.get(self.ui_language, "⠿  지도 이동 · 크기 조절 · 휠로 투명도 조절")
        self.map_canvas.create_rectangle(2, 2, width - 3, height - 3, outline="#3b3022", width=8, tags="map_edit_chrome")
        self.map_canvas.create_rectangle(8, 8, width - 9, 42, fill="#5a4932", outline="#3b3022", width=2, tags="map_edit_chrome")
        self.map_canvas.create_text(
            width // 2, 25, text=label, fill="#fff1c9",
            font=(current_font_family(), 9, "bold"), tags="map_edit_chrome",
        )

    def draw_adjustment_indicators(self):
        self.map_canvas.delete("scale_indicator")
        self.map_canvas.delete("opacity_indicator")
        now = time.monotonic()
        if now < self.opacity_indicator_until:
            opacity_key = "world_map_opacity_percent" if self.world_map_mode else "map_opacity_percent"
            self.draw_corner_indicator(
                f"{int(self.config.get(opacity_key, 100))}%",
                8,
                "nw",
                "opacity_indicator",
            )
        if now < self.scale_indicator_until and not self.no_map_data_visible:
            width = int(float(self.map_canvas.cget("width")))
            scale_key = "world_map_size_scale" if self.world_map_mode else "map_size_scale"
            self.draw_corner_indicator(
                f"{round(float(self.config.get(scale_key, 1.0)) * 100)}%",
                width - 8,
                "ne",
                "scale_indicator",
            )

    def draw_corner_indicator(self, text, x, anchor, tag):
        text_id = self.map_canvas.create_text(
            x,
            18,
            text=text,
            anchor=anchor,
            fill="#ffe000",
            font=(current_font_family(), 10, "bold"),
            tags=tag,
        )
        box = self.map_canvas.bbox(text_id)
        if box:
            background = self.map_canvas.create_rectangle(
                box[0] - 4,
                box[1] - 2,
                box[2] + 4,
                box[3] + 2,
                fill="#000000",
                outline="#666666",
                tags=tag,
            )
            self.map_canvas.tag_lower(background, text_id)

    def apply_map_opacity(self):
        opacity_key = "world_map_opacity_percent" if self.world_map_mode else "map_opacity_percent"
        percent = max(30, min(100, int(self.config.get(opacity_key, 100))))
        self.config[opacity_key] = percent
        self.map_window.attributes("-alpha", percent / 100.0)

    def show_no_map_data(self):
        if self.no_map_data_dismissed_for_miss:
            return
        if not self.no_map_data_visible:
            size_scale = 0.5
            width = round(680 * size_scale)
            height = round(280 * size_scale)
            self.map_width = width
            self.map_height = height
            self.map_canvas.configure(width=width - 4, height=height - 4)
            self.map_canvas.delete("all")
            self.map_canvas.create_rectangle(0, 0, width, height, fill="#000000", outline="")
            self.map_canvas.create_text(
                0,
                height / 2,
                text="No Map Data",
                fill="#ffe000",
                font=(current_font_family(), 15, "bold"),
                anchor="w",
                tags="no_map_base",
            )
            self.map_canvas.create_text(
                0,
                height / 2,
                text="...",
                fill="#ffe000",
                font=(current_font_family(), 15, "bold"),
                anchor="w",
                tags="no_map_dots",
            )
            base_box = self.map_canvas.bbox("no_map_base")
            dots_box = self.map_canvas.bbox("no_map_dots")
            base_width = base_box[2] - base_box[0] if base_box else 140
            dots_width = dots_box[2] - dots_box[0] if dots_box else 24
            gap = 3
            start_x = (width - base_width - gap - dots_width) / 2
            self.map_canvas.coords("no_map_base", start_x, height / 2)
            self.map_canvas.coords("no_map_dots", start_x + base_width + gap, height / 2)
            self.map_canvas.itemconfigure("no_map_dots", text=".")
            self.apply_map_opacity()
            self.no_map_data_visible = True
            self.no_map_data_shown_at = time.monotonic()
            self.last_no_map_animation_at = self.no_map_data_shown_at
            self.no_map_animation_step = 1
        self.show_map()

    def map_pointer_motion(self, event):
        if self.world_map_lock_at(event.x, event.y) or self.minimap_edit_lock_at(event.x, event.y):
            self.map_canvas.configure(cursor="hand2")
            return
        if self.map_resize_mode and not self.no_map_data_visible:
            corner = self.corner_at(event.x, event.y)
            if corner == "br":
                self.map_canvas.configure(cursor="size_nw_se")
                return
        self.map_canvas.configure(cursor="fleur" if self.map_resize_mode else "arrow")

    def corner_at(self, x, y):
        margin = 18
        width = self.map_canvas.winfo_width()
        height = self.map_canvas.winfo_height()
        if self.world_map_mode:
            return "br" if x >= width - margin and y >= height - margin else None
        return "br" if x >= width - margin and y >= height - margin else None

    def map_press(self, event):
        if self.world_map_lock_at(event.x, event.y) or self.minimap_edit_lock_at(event.x, event.y):
            self.toggle_map_resize_mode()
            return "break"
        if not self.map_resize_mode:
            return
        corner = self.corner_at(event.x, event.y) if self.map_resize_mode and not self.no_map_data_visible else None
        if corner:
            x = self.map_window.winfo_x()
            y = self.map_window.winfo_y()
            self.map_resizing = True
            self.map_resize_corner = corner
            self.map_resize_anchor = {
                "tl": (x + self.map_width, y + self.map_height),
                "tr": (x, y + self.map_height),
                "bl": (x + self.map_width, y),
                "br": (x, y),
            }[corner]
            scale_key = "world_map_size_scale" if self.world_map_mode else "map_size_scale"
            self.map_resize_start_scale = float(self.config.get(scale_key, 1.0))
            self.map_resize_start_size = (self.map_window.winfo_width(), self.map_window.winfo_height())
            return
        self.map_dragging = True
        self.map_drag_start = (event.x_root, event.y_root)
        self.map_drag_origin = (self.map_window.winfo_x(), self.map_window.winfo_y())

    def map_drag(self, event):
        if self.map_resizing and self.map_resize_anchor and self.map_resize_start_size:
            anchor_x, anchor_y = self.map_resize_anchor
            start_width, start_height = self.map_resize_start_size
            desired_width = event.x_root - anchor_x
            desired_height = event.y_root - anchor_y
            start_diagonal = max(1.0, (start_width**2 + start_height**2) ** 0.5)
            ratio = (desired_width**2 + desired_height**2) ** 0.5 / start_diagonal
            scale_key = "world_map_size_scale" if self.world_map_mode else "map_size_scale"
            maximum = 2.0 if self.world_map_mode else 5.0
            self.config[scale_key] = round(max(0.4, min(maximum, self.map_resize_start_scale * ratio)), 4)
            self.scale_indicator_until = time.monotonic() + 1.0
            if self.world_map_mode:
                self.world_map_render_key = None
                self.render_world_map()
                percent = round(self.config[scale_key] * 100)
                self.set_status("world_size", "#ffe27a", percent=percent)
                return
            self.apply_map_size()
            if "l" in self.map_resize_corner:
                x = anchor_x - self.map_width
            else:
                x = anchor_x
            if "t" in self.map_resize_corner:
                y = anchor_y - self.map_height
            else:
                y = anchor_y
            self._set_map_window_geometry(x, y, self.map_width, self.map_height)
            percent = round(self.config[scale_key] * 100)
            self.set_status("size", "#ffe27a", percent=percent)
            return
        if not self.map_dragging or not self.map_drag_start or not self.map_drag_origin:
            return
        dx = event.x_root - self.map_drag_start[0]
        dy = event.y_root - self.map_drag_start[1]
        x = self.map_drag_origin[0] + dx
        y = self.map_drag_origin[1] + dy
        client = self.get_stable_client_rect()
        if client and (wp.world.restricted() if self.world_map_mode else getattr(self, "minimap_boundary_restricted", True)):
            left, top, right, bottom = client
            minimum_x = min(left, right - self.map_width)
            maximum_x = max(left, right - self.map_width)
            minimum_y = min(top, bottom - self.map_height)
            maximum_y = max(top, bottom - self.map_height)
            x = max(minimum_x, min(x, maximum_x))
            y = max(minimum_y, min(y, maximum_y))
        elif client and wp.client:
            policy = wp.world if self.world_map_mode else wp.minimap
            x, y = policy.fit(client, x, y, self.map_width, self.map_height)
        # During a move, change only the position. Reapplying the requested
        # size on every mouse event can make Tk temporarily clip a large world
        # map to its 40% minimum render until the button is released.
        self._set_map_window_geometry(x, y)
        self.map_window.update_idletasks()

    def map_release(self, _event):
        if self.map_resizing:
            self.map_resizing = False
            self.map_resize_corner = None
            self.map_resize_anchor = None
            self.map_resize_start_scale = None
            self.map_resize_start_size = None
            self.save_map_position()
            save_config(self.config)
            self.draw_resize_handles()
            return
        if not self.map_dragging:
            return
        self.save_map_position()
        save_config(self.config)
        self.map_dragging = False
        self.map_drag_start = None
        self.map_drag_origin = None

    def save_map_position(self):
        client = self.get_stable_client_rect()
        if self.world_map_mode:
            client = wp.world.reference(client)
        if client:
            prefix = "world_map" if self.world_map_mode else "map"
            if not self.world_map_mode and not self.minimap_boundary_restricted:
                self.config["map_unrestricted_x"] = self.map_window.winfo_x()
                self.config["map_unrestricted_y"] = self.map_window.winfo_y()
                return
            self.config[f"{prefix}_offset_x"] = self.map_window.winfo_x() - client[0]
            self.config[f"{prefix}_offset_y"] = self.map_window.winfo_y() - client[1]

    def _set_map_window_geometry(self, x, y, width=None, height=None):
        """Position the minimap using absolute virtual-screen coordinates.

        Tk interprets a negative geometry coordinate as a distance from the
        right/bottom edge, which sends a window meant for a left-hand monitor
        to the far side of the right-hand monitor. Win32 accepts the intended
        signed virtual-screen coordinate directly. SWP_NOZORDER deliberately
        preserves the minimap's existing owner/Z-order behavior.
        """
        x, y = round(x), round(y)
        if x >= 0 and y >= 0:
            size = f"{int(width)}x{int(height)}" if width is not None and height is not None else ""
            self.map_window.geometry(f"{size}{x:+d}{y:+d}")
            return
        if not hasattr(self.map_window, "winfo_id") or not hasattr(self.map_window, "update_idletasks"):
            size = f"{int(width)}x{int(height)}" if width is not None and height is not None else ""
            self.map_window.geometry(f"{size}{x:+d}{y:+d}")
            return
        try:
            if width is not None and height is not None:
                self.map_window.geometry(f"{int(width)}x{int(height)}")
            self.map_window.update_idletasks()
            hwnd = user32.GetAncestor(self.map_window.winfo_id(), GA_ROOT) or self.map_window.winfo_id()
            user32.SetWindowPos(
                hwnd, 0, x, y, 0, 0,
                SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
            )
        except (AttributeError, tk.TclError):
            size = f"{int(width)}x{int(height)}" if width is not None and height is not None else ""
            self.map_window.geometry(f"{size}{x:+d}{y:+d}")

    def create_region_window(self, kind):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", False)
        win.attributes("-alpha", 0.62)
        win.configure(bg="#ff00ff")
        win.wm_attributes("-transparentcolor", "#ff00ff")
        canvas = tk.Canvas(win, bg="#ff00ff", highlightthickness=0, cursor="fleur")
        canvas.pack(fill="both", expand=True)
        canvas.bind("<ButtonPress-1>", lambda event: self.region_press(event, kind))
        canvas.bind("<B1-Motion>", lambda event: self.region_drag(event, kind))
        canvas.bind("<ButtonRelease-1>", lambda event: self.region_release(event, kind))
        canvas.bind("<Motion>", lambda event: self.region_pointer_motion(event, kind))
        canvas.bind("<Leave>", lambda _event: canvas.configure(cursor="fleur"))
        win.withdraw()
        set_noactivate_toolwindow(win)
        return win

    def ocr_guide_text(self):
        return {'ZH': '請將紅框對準地圖名稱，黃框對準座標。\n拖曳各方框右下角的控制點可調整大小。\n完成後請按下方按鈕確認。\n可從左下角主圖示調整小地圖的位置與大小。',
            "KR": "빨간 박스는 맵 이름에, 노란 박스는 좌표에 맞춰주세요.\n각 박스의 우측 하단 손잡이로 크기를 조절할 수 있습니다.\n세팅이 완료되면 아래 버튼으로 확정해주세요.\n미니맵의 위치·크기 조절은 좌측 하단 메인 아이콘에서 할 수 있습니다.",
            "JP": "赤い枠をマップ名に、黄色い枠を座標に合わせてください。\n各枠の右下ハンドルでサイズを調整できます。\n設定が完了したら下のボタンで確定してください。\nミニマップの位置・サイズ調整は左下のメインアイコンから行えます。",
            "EN": "Align the red box with the map name and the yellow box with the coordinates.\nResize each box using its bottom-right handle.\nWhen finished, use the button below to confirm.\nAdjust the minimap's position and size from the main icon at the bottom left.",
        }.get(self.ui_language, "빨간 박스는 맵 이름에, 노란 박스는 좌표에 맞춰주세요.")

    def ocr_guide_confirm_text(self):
        return {'ZH': '確認並關閉', "KR": "확정 및 닫기", "JP": "確定して閉じる", "EN": "Confirm and close"}.get(
            self.ui_language, "확정 및 닫기"
        )

    def create_ocr_guide_window(self):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", False)
        win.configure(bg="#d8b15a")
        panel = tk.Frame(win, bg="#2a2118")
        panel.pack(fill="both", expand=True, padx=2, pady=2)

        image_path = BUNDLE_DIR / "assets" / "map_ocr" / "calibration_example.png"
        if image_path.exists():
            with Image.open(image_path) as source:
                self.ocr_guide_image = ImageTk.PhotoImage(source.convert("RGB"))
            tk.Label(panel, image=self.ocr_guide_image, bg="#17130f", bd=0).pack(
                padx=10, pady=(10, 7)
            )

        self.ocr_guide_text_label = tk.Label(
            panel,
            text=self.ocr_guide_text(),
            bg="#2a2118",
            fg="#fff1c9",
            justify="left",
            anchor="w",
            padx=12,
            pady=9,
            font=(current_font_family(), 9),
        )
        self.ocr_guide_text_label.pack(fill="x")
        self.ocr_guide_confirm_button = tk.Button(
            panel, text=self.ocr_guide_confirm_text(), command=self.confirm_ocr_calibration,
            bg="#5a4932", fg="#fff1c9", activebackground="#756044", activeforeground="#ffffff",
            relief="flat", bd=0, cursor="hand2", font=(current_font_family(), 9, "bold"),
        )
        self.ocr_guide_confirm_button.pack(fill="x", padx=10, pady=(0, 10), ipady=5)
        draggable_widgets = [win, panel, self.ocr_guide_text_label]
        if self.ocr_guide_image:
            draggable_widgets.append(panel.winfo_children()[0])
        for widget in draggable_widgets:
            widget.configure(cursor="fleur")
            widget.bind("<ButtonPress-1>", self.begin_ocr_guide_drag)
            widget.bind("<B1-Motion>", self.ocr_guide_drag)
            widget.bind("<ButtonRelease-1>", self.end_ocr_guide_drag)

        win.withdraw()
        win.update_idletasks()
        set_noactivate_toolwindow(win)
        return win

    def confirm_ocr_calibration(self):
        if self.calibration_mode:
            self.toggle_calibration()
            callback = getattr(self, "on_calibration_confirmed", None)
            if callback:
                callback()

    def begin_ocr_guide_drag(self, event):
        self.ocr_guide_drag_origin = (
            event.x_root,
            event.y_root,
            self.ocr_guide_window.winfo_x(),
            self.ocr_guide_window.winfo_y(),
        )

    def ocr_guide_drag(self, event):
        if not self.ocr_guide_drag_origin:
            return
        start_x, start_y, window_x, window_y = self.ocr_guide_drag_origin
        self.ocr_guide_window.geometry(
            f"+{window_x + event.x_root - start_x}+{window_y + event.y_root - start_y}"
        )

    def end_ocr_guide_drag(self, _event):
        if not self.ocr_guide_drag_origin:
            return
        self.ocr_guide_drag_origin = None
        client = self.get_stable_client_rect()
        if client:
            self.config["ocr_guide_offset_x"] = self.ocr_guide_window.winfo_x() - client[0]
            self.config["ocr_guide_offset_y"] = self.ocr_guide_window.winfo_y() - client[1]
        save_config(self.config)

    def show_ocr_guide(self):
        if not self.ocr_guide_window:
            return
        win = self.ocr_guide_window
        self.ocr_guide_text_label.configure(text=self.ocr_guide_text())
        win.update_idletasks()
        client = self.get_stable_client_rect()
        if not client or not self.target_hwnd:
            win.withdraw()
            return
        left, top, right, bottom = client
        offset_x = self.config.get("ocr_guide_offset_x")
        offset_y = self.config.get("ocr_guide_offset_y")
        if offset_x is None or offset_y is None:
            offset_x = max(0, (right - left - win.winfo_reqwidth()) // 2)
            offset_y = max(0, (bottom - top - win.winfo_reqheight()) // 3)
        x, y = left + int(offset_x), top + int(offset_y)
        win.geometry(f"+{int(x)}+{int(y)}")
        show_above_owner(win, self.target_hwnd, x, y)

    def hide_ocr_guide(self):
        if self.ocr_guide_window:
            self.ocr_guide_window.withdraw()

    def find_target(self):
        if self.target_hwnd and get_client_screen_rect(self.target_hwnd):
            return self.target_hwnd
        self.target_hwnd = find_target_window(self.config["process_name"], self.config["window_title"])
        self.stable_client_rect = None
        self.pending_client_rect = None
        self.pending_client_rect_hits = 0
        return self.target_hwnd

    def can_capture_game(self):
        foreground = user32.GetForegroundWindow()
        if not foreground:
            return False
        if matches_game_process(process_name_for_hwnd(foreground), self.config["process_name"]):
            return True
        if self.map_resize_mode:
            map_root = user32.GetAncestor(self.map_window.winfo_id(), GA_ROOT) or self.map_window.winfo_id()
            return foreground == map_root
        favorite_root = user32.GetAncestor(self.favorite_window.winfo_id(), GA_ROOT) or self.favorite_window.winfo_id()
        if foreground == favorite_root:
            return True
        return False

    def is_target_foreground(self):
        if not self.target_hwnd:
            return False
        foreground = user32.GetForegroundWindow()
        if not foreground:
            return False
        foreground_root = user32.GetAncestor(foreground, GA_ROOT) or foreground
        target_root = user32.GetAncestor(self.target_hwnd, GA_ROOT) or self.target_hwnd
        if foreground_root == target_root:
            return True
        if self.map_resize_mode or getattr(self, 'world_map_mode', False):
            map_root = user32.GetAncestor(self.map_window.winfo_id(), GA_ROOT) or self.map_window.winfo_id()
            return foreground_root == map_root
        favorite_root = user32.GetAncestor(self.favorite_window.winfo_id(), GA_ROOT) or self.favorite_window.winfo_id()
        if foreground_root == favorite_root:
            return True
        if self.calibration_mode:
            for region_window in (self.region_window, self.coordinate_region_window):
                region_root = user32.GetAncestor(region_window.winfo_id(), GA_ROOT) or region_window.winfo_id()
                if foreground_root == region_root:
                    return True
        return False

    def reload_map_database_if_changed(self):
        modified = map_database_signature()
        if modified == self.map_database_state:
            return
        self.map_database_state = modified
        MAP_STORE.close()
        ASSET_STORE.close()
        updated_maps = load_map_database()
        active_id = self.active_map.get("id") if self.active_map else None
        self.maps = updated_maps
        if getattr(self, "world_map_mode", False):
            self.load_world_map_image()
        if active_id:
            updated_active = next((item for item in self.maps if item.get("id") == active_id), None)
            if updated_active:
                self.active_map_image_path = None
                self.set_active_map(updated_active)
            else:
                self.active_map = None
                self.current_game_coordinate = None
                self.hide_map()

    def get_stable_client_rect(self):
        raw = get_client_screen_rect(self.target_hwnd)
        if not raw:
            return self.stable_client_rect
        if not legacy_enabled(self.config) or self.calibration_mode:
            if raw != self.stable_client_rect:
                self.capture_coordinator.invalidate()
                auto_regions.invalidate()
                self.last_ocr_at = self.last_name_ocr_at = 0.0
                self.last_coordinate_signature = None
            self.stable_client_rect = raw
            self.pending_client_rect = None
            self.pending_client_rect_hits = 0
            return raw
        if self.stable_client_rect is None:
            self.stable_client_rect = raw
            return raw

        difference = max(abs(raw[i] - self.stable_client_rect[i]) for i in range(4))
        if difference <= 3:
            self.stable_client_rect = raw
            self.pending_client_rect = None
            self.pending_client_rect_hits = 0
            return raw

        # A genuine move/resize remains stable for multiple 50 ms ticks. A
        # single bad ClientToScreen result is ignored and never reaches OCR.
        if self.pending_client_rect and max(abs(raw[i] - self.pending_client_rect[i]) for i in range(4)) <= 3:
            self.pending_client_rect_hits += 1
        else:
            self.pending_client_rect = raw
            self.pending_client_rect_hits = 1

        if self.pending_client_rect_hits >= 3:
            self.stable_client_rect = raw
            self.pending_client_rect = None
            self.pending_client_rect_hits = 0
        return self.stable_client_rect

    def current_bbox(self, kind="name", allow_default=False):
        hwnd = self.find_target()
        client = self.get_stable_client_rect()
        emit_ocr_diagnostic('map_region_request', hwnd=hwnd, client_rect=client,
                            manual=legacy_enabled(self.config), kind=kind)
        if not client:
            return None
        if not legacy_enabled(self.config):
            layout = auto_regions.request_snapshot(hwnd, client)
            return layout.bbox("coordinates" if kind == "coordinates" else "map")
        left, top, right, bottom = client
        client_w = right - left
        client_h = bottom - top
        region_key = "coordinate_region" if kind == "coordinates" else "capture_region"
        reference_key = "coordinate_reference_size" if kind == "coordinates" else "capture_reference_size"
        region = self.config.get(region_key)
        reference = self.config.get(reference_key)
        if not region or len(region) != 4 or not reference or len(reference) != 2:
            if not allow_default:
                return None
            width = min(480, max(160, int(client_w * (0.30 if kind == "coordinates" else 0.45))))
            height = 70 if kind == "coordinates" else 90
            x = left + (client_w - width) // 2
            y = top + (max(20, int(client_h * 0.85)) if kind == "coordinates" else max(20, int(client_h * 0.06)))
            return x, y, x + width, y + height
        sx = client_w / max(1, reference[0])
        sy = client_h / max(1, reference[1])
        return (
            left + round(region[0] * sx),
            top + round(region[1] * sy),
            left + round(region[2] * sx),
            top + round(region[3] * sy),
        )

    def store_bbox(self, bbox, kind=None):
        if not legacy_enabled(self.config):
            return
        client = self.get_stable_client_rect()
        if not client:
            return
        cl, ct, cr, cb = client
        left, top, right, bottom = bbox
        left = max(cl, min(left, cr - 40))
        top = max(ct, min(top, cb - 24))
        right = max(left + 40, min(right, cr))
        bottom = max(top + 24, min(bottom, cb))
        kind = kind or "name"
        region_key = "coordinate_region" if kind == "coordinates" else "capture_region"
        reference_key = "coordinate_reference_size" if kind == "coordinates" else "capture_reference_size"
        self.config[region_key] = [left - cl, top - ct, right - cl, bottom - ct]
        self.config[reference_key] = [cr - cl, cb - ct]
        save_config(self.config)

    def toggle_calibration(self):
        emit_ocr_diagnostic('map_region_display_toggle', interval=0,
                            manual=legacy_enabled(self.config),
                            auto_viewing_before=getattr(self, 'auto_region_viewing', False))
        if not legacy_enabled(self.config):
            self.auto_region_viewing = not getattr(self, "auto_region_viewing", False)
            if self.auto_region_viewing:
                self.update_region_windows()
            else:
                self.region_window.withdraw()
                self.coordinate_region_window.withdraw()
            return
        if not self.find_target():
            self.set_status("target_missing", "#ff7777")
            return
        if self.map_resize_mode:
            self.map_resize_mode = False
            self.apply_minimap_border()
            set_window_click_through(self.map_window, True)
            self.render_map()
            if self.target_hwnd:
                user32.SetForegroundWindow(self.target_hwnd)
            save_config(self.config)
        if self.calibration_mode:
            for kind in ("name", "coordinates"):
                bbox = self.capture_bboxes.get(kind) or self.current_bbox(kind, allow_default=True)
                if bbox:
                    self.store_bbox(bbox, kind)
            self.calibration_mode = None
            self.region_window.withdraw()
            self.coordinate_region_window.withdraw()
            self.hide_ocr_guide()
        else:
            if self.world_map_mode:
                self.toggle_world_map()
            boxes = {kind: self.current_bbox(kind, allow_default=True) for kind in ("name", "coordinates")}
            self.calibration_mode = "both"
            for kind, box in boxes.items():
                if box:
                    self.store_bbox(box, kind)
                self.capture_bboxes[kind] = box
            self.hide_map()
            self.show_ocr_guide()
            self.update_region_windows()

    def update_region_windows(self):
        if self.calibration_mode and self.ocr_guide_window and not self.ocr_guide_drag_origin:
            self.show_ocr_guide()
        self.update_region_window("name", self.region_window)
        self.update_region_window("coordinates", self.coordinate_region_window)

    def update_region_window(self, kind, region_window):
        bbox = self.current_bbox(kind, allow_default=True)
        if not bbox or not self.target_hwnd or user32.IsIconic(self.target_hwnd):
            emit_ocr_diagnostic('map_region_hidden_'+kind, bbox=bbox, hwnd=self.target_hwnd,
                                reason='no_bbox' if not bbox else 'no_window_or_minimized')
            region_window.withdraw()
            return
        self.capture_bboxes[kind] = bbox
        left, top, right, bottom = bbox
        width = max(40, right - left)
        height = max(24, bottom - top)
        region_window.geometry(f"{width}x{height}+{left}+{top}")
        canvas = region_window.winfo_children()[0]
        canvas.configure(width=width, height=height)
        canvas.delete("all")
        color = "#ffd400" if kind == "coordinates" else "#ff3535"
        fill = "#947d00" if kind == "coordinates" else "#b51f1f"
        canvas.create_rectangle(2, 2, width - 3, height - 3, outline=color, fill=fill, width=4)
        read_only = not legacy_enabled(self.config)
        exclude_from_capture(region_window, read_only)
        canvas.configure(cursor="arrow" if read_only else "fleur")
        if not read_only:
            handle = 12
            x = width - handle - 2
            y = height - handle - 2
            canvas.create_oval(x, y, x + handle, y + handle, fill="white", outline=color, width=2)
        show_above_owner(region_window, self.target_hwnd, left, top)
        emit_ocr_diagnostic('map_region_shown_'+kind, bbox=bbox, read_only=read_only)

    def region_press(self, event, kind):
        if not legacy_enabled(self.config):
            return
        region_window = self.coordinate_region_window if kind == "coordinates" else self.region_window
        width = max(1, region_window.winfo_width())
        height = max(1, region_window.winfo_height())
        margin = 24
        right = event.x >= width - margin
        bottom = event.y >= height - margin
        self.drag_kind = "br" if right and bottom else "move"
        self.drag_region_kind = kind
        self.drag_start = (event.x_root, event.y_root)
        self.drag_bbox = self.capture_bboxes.get(kind) or self.current_bbox(kind, allow_default=True)

    def region_pointer_motion(self, event, kind):
        if not legacy_enabled(self.config):
            event.widget.configure(cursor="arrow")
            return
        region_window = self.coordinate_region_window if kind == "coordinates" else self.region_window
        width = max(1, region_window.winfo_width())
        height = max(1, region_window.winfo_height())
        if event.x >= width - 24 and event.y >= height - 24:
            event.widget.configure(cursor="size_nw_se")
        else:
            event.widget.configure(cursor="fleur")

    def region_drag(self, event, kind):
        if not legacy_enabled(self.config):
            return
        if self.drag_region_kind != kind or not self.drag_start or not self.drag_bbox:
            return
        dx = event.x_root - self.drag_start[0]
        dy = event.y_root - self.drag_start[1]
        l, t, r, b = self.drag_bbox
        if self.drag_kind == "move":
            l, t, r, b = l + dx, t + dy, r + dx, b + dy
        else:
            if "l" in self.drag_kind:
                l = min(l + dx, r - 40)
            if "r" in self.drag_kind:
                r = max(r + dx, l + 40)
            if "t" in self.drag_kind:
                t = min(t + dy, b - 24)
            if "b" in self.drag_kind:
                b = max(b + dy, t + 24)
        self.capture_bboxes[kind] = (round(l), round(t), round(r), round(b))
        self.store_bbox(self.capture_bboxes[kind], kind)
        region_window = self.coordinate_region_window if kind == "coordinates" else self.region_window
        self.update_region_window(kind, region_window)

    def region_release(self, _event, kind):
        if not legacy_enabled(self.config):
            return
        if self.drag_region_kind == kind and self.capture_bboxes.get(kind):
            self.store_bbox(self.capture_bboxes[kind], kind)
        self.drag_region_kind = None
        self.drag_start = None
        self.drag_bbox = None
        self.drag_kind = None

    def capture_and_submit(self):
        name_bbox = self.current_bbox("name")
        coordinate_bbox = self.current_bbox("coordinates")
        if not name_bbox:
            self.set_status("need_name_region")
            return
        if not coordinate_bbox:
            self.set_status("need_coordinate_region")
            return


        def overlaps(first, second):
            return first[0] < second[2] and first[2] > second[0] and first[1] < second[3] and first[3] > second[1]

        self.root.update_idletasks()
        if self.root.winfo_viewable():
            debug_rect = (
                self.root.winfo_rootx(),
                self.root.winfo_rooty(),
                self.root.winfo_rootx() + self.root.winfo_width(),
                self.root.winfo_rooty() + self.root.winfo_height(),
            )
            if overlaps(debug_rect, name_bbox) or overlaps(debug_rect, coordinate_bbox):
                self.set_status("debug_overlap", "#ff7777")
                return
        if self.map_window.winfo_viewable():
            map_rect = (
                self.map_window.winfo_rootx(),
                self.map_window.winfo_rooty(),
                self.map_window.winfo_rootx() + self.map_window.winfo_width(),
                self.map_window.winfo_rooty() + self.map_window.winfo_height(),
            )
            if overlaps(map_rect, name_bbox) or overlaps(map_rect, coordinate_bbox):
                self.set_status("map_overlap", "#ff7777")
                return
        client = self.get_stable_client_rect()
        if not client:
            return
        try:
            client_frame = self.capture_coordinator.request_frame(client)
            if client_frame is None:
                return
        except Exception as exc:
            self.set_status("capture_failed", "#ff7777", backend=self.capture_backend, error=exc)
            return

        if (self.current_bbox("name") != name_bbox or
                self.current_bbox("coordinates") != coordinate_bbox or
                self.get_stable_client_rect() != client):
            return
        client_left, client_top, _client_right, _client_bottom = client

        def crop_from_client(bbox):
            left = max(0, round(bbox[0] - client_left))
            top = max(0, round(bbox[1] - client_top))
            right = min(client_frame.width, round(bbox[2] - client_left))
            bottom = min(client_frame.height, round(bbox[3] - client_top))
            if right <= left or bottom <= top:
                raise ValueError("OCR 영역이 게임 클라이언트 밖에 있습니다.")
            return client_frame.crop((left, top, right, bottom))

        try:
            name_capture = crop_from_client(name_bbox)
            coordinate_capture = crop_from_client(coordinate_bbox)
        except ValueError as exc:
            self.set_status("error", "#ff7777", error=exc)
            return


        def is_black_frame(image):
            grayscale = image.convert("L")
            low, high = grayscale.getextrema()
            return high <= 4 or (high - low <= 2 and high <= 8)

        if is_black_frame(name_capture) or is_black_frame(coordinate_capture):
            self.set_status("black_frame")
            return

        prepare_started = time.perf_counter()
        prepare_cpu_started = time.process_time()
        preview_width = max(name_capture.width, coordinate_capture.width)
        preview = Image.new("RGB", (preview_width, name_capture.height + coordinate_capture.height + 2), "black")
        preview.paste(name_capture, (0, 0))
        preview.paste(coordinate_capture, (0, name_capture.height + 2))
        preview.thumbnail((490, 110), Image.Resampling.NEAREST)
        self.preview_photo = ImageTk.PhotoImage(preview)
        self.preview_label.configure(image=self.preview_photo, height=110)

        def prepare(capture):
            enlarged = capture.resize((capture.width * 4, capture.height * 4), Image.Resampling.NEAREST)
            enlarged = ImageEnhance.Contrast(enlarged).enhance(1.8)
            return ImageOps.autocontrast(enlarged)

        if self.ocr_backend_name == "paddle":
            name_input = name_capture
            coordinate_input = coordinate_capture
        else:
            name_input = prepare(name_capture)
            coordinate_input = prepare(coordinate_capture)
        self.performance.record(
            "prepare_and_preview",
            time.perf_counter() - prepare_started,
            time.process_time() - prepare_cpu_started,
        )

        now = time.monotonic()
        coordinate_signature = self.ocr_capture_signature(coordinate_capture)
        coordinate_changed = coordinate_signature != self.last_coordinate_signature
        recognize_name = (
            not self.active_map
            or bool(self.pending_map_id)
            or now - self.last_name_ocr_at >= self.name_ocr_refresh_seconds
            or not hasattr(self.ocr, "recognize_coordinates")
        )
        if not recognize_name and not coordinate_changed:
            self.performance.record("ocr_skipped_unchanged_coordinate", 0.0)
            return
        if recognize_name:
            self.last_name_ocr_at = now
        self.last_coordinate_signature = coordinate_signature

        def recognize_inputs():
            ocr_started = time.perf_counter()
            ocr_cpu_started = time.process_time()
            if recognize_name:
                language_key = self.map_ocr_language
                name_results, coordinate_text = self.ocr.recognize_map_language(
                    name_input, coordinate_input, language_key
                )
                result = (name_results, coordinate_text, True)
                metric_name = f"ocr_map_name_{language_key}_and_coordinate"
            else:
                result = ({}, self.ocr.recognize_coordinates(coordinate_input), False)
                metric_name = "ocr_coordinate_only"
            self.performance.record(
                metric_name,
                time.perf_counter() - ocr_started,
                time.process_time() - ocr_cpu_started,
            )
            return result

        self.ocr_running = True
        future = self.executor.submit(recognize_inputs)
        future.capture_context = (self.target_hwnd, tuple(client), name_bbox, coordinate_bbox)
        future.add_done_callback(lambda result: self.root.after(0, self.finish_ocr, result))

    @staticmethod
    def ocr_capture_signature(capture):
        """Cheap, noise-tolerant fingerprint for skipping unchanged OCR crops."""
        grayscale = capture.convert("L").resize((64, 16), Image.Resampling.BILINEAR)
        return grayscale.point(lambda value: value // 16).tobytes()

    def finish_ocr(self, future):
        self.ocr_running = False
        if self.closed:
            return
        context = getattr(future, "capture_context", None)
        if context and context != (self.find_target(), tuple(self.get_stable_client_rect() or ()),
                                   self.current_bbox("name"), self.current_bbox("coordinates")):
            self.last_coordinate_signature = None
            self.last_name_ocr_at = 0.0
            return
        try:
            name_results, coordinate_text, recognized_name = future.result()
        except Exception as exc:
            for label in self.ocr_result_labels.values():
                label.configure(text="OCR 錯誤" if self.ui_language == "ZH" else "OCR 오류")
            self.set_status("error", "#ff7777", error=exc)
            return

        if not recognized_name:
            self._accept_coordinate_text(coordinate_text)
            return

        matched_map, matched_language, match_score = find_best_map_match(name_results, self.maps, self.active_map)
        valid_locale = debug_valid_locale(name_results, matched_language, match_score)
        for language_key in ("ko", "ja", "en", "zh-TW"):
            display_text = name_results.get(language_key)
            if valid_locale and language_key != valid_locale:
                display_text = "invalid"
            self.ocr_result_labels[language_key].configure(text=display_text or "(No data)")
        self.ocr_result_labels["coordinates"].configure(text=coordinate_text or "(No data)")

        if self.labyrinth_map_mode:
            maze_map = next((record for record in self.maps if str(record.get("id", "")) == "maze1"), None)
            if maze_map and (not self.active_map or str(self.active_map.get("id", "")) != "maze1"):
                self.set_active_map(maze_map)
            self.pending_map_id = None
            self.pending_map_hits = 0
            self.map_miss_started_at = None
            if self.active_map and self.minimap_enabled and not self.world_map_mode:
                self.show_map()
            self._accept_coordinate_text(coordinate_text)
            return

        if matched_map:
            self.map_ocr_language = matched_language
            self.map_ocr_language_misses = 0
            self.map_miss_started_at = None
            matched_id = matched_map.get("id")
            active_id = self.active_map.get("id") if self.active_map else None
            if matched_id == active_id:
                self.pending_map_id = None
                self.pending_map_hits = 0
            elif matched_id == self.pending_map_id:
                self.pending_map_hits += 1
            else:
                self.pending_map_id = matched_id
                self.pending_map_hits = 1

            # Require two consecutive readings before initially selecting or
            # changing a map. An OCR miss never clears an already selected map.
            if matched_id == active_id or self.pending_map_hits >= 2:
                self.last_map_match_at = time.monotonic()
                self.set_active_map(matched_map)
                self.pending_map_id = None
                self.pending_map_hits = 0
                names = matched_map.get("names", {})
                preferred_names = names.get(matched_language, [])
                display_name = next(
                    (values[0] for values in (preferred_names, names.get("ko", []), names.get("ja", []), names.get("en", [])) if values),
                    matched_map.get("id", "맵"),
                )
                if matched_map.get("kind") == "facility-art":
                    display_name = name_results.get(matched_language) or display_name
                self.set_status(
                    "confirmed",
                    "#6df0ae",
                    name=display_name,
                    language=matched_language.upper(),
                    score=match_score,
                )
                self.show_map()
            else:
                self.set_status("confirming")
        else:
            self.map_ocr_language_misses += 1
            if self.map_ocr_language_misses >= self.map_ocr_language_miss_limit:
                languages = ("ko", "ja", "en", "zh-TW")
                current_index = languages.index(self.map_ocr_language)
                self.map_ocr_language = languages[(current_index + 1) % len(languages)]
                self.map_ocr_language_misses = 0
                self.last_name_ocr_at = 0.0
            self.pending_map_id = None
            self.pending_map_hits = 0
            now = time.monotonic()
            if self.map_miss_started_at is None:
                self.map_miss_started_at = now
            miss_seconds = now - self.map_miss_started_at
            if miss_seconds >= 5.0:
                self.set_status("no_map_data")
                self.show_no_map_data()
            elif self.active_map:
                self.set_status("temporary_miss")
                self.show_map()
            else:
                self.set_status("finding_map")

        self._accept_coordinate_text(coordinate_text)

    def _accept_coordinate_text(self, coordinate_text):
        numbers = re.findall(r"-?\d+", str(coordinate_text or "").replace(",", " ").replace(":", " "))
        if len(numbers) >= 2:
            coordinate = (int(numbers[0]), int(numbers[1]))
            self.last_coordinate_at = time.monotonic()
            if coordinate != self.current_game_coordinate:
                self.current_game_coordinate = coordinate
                self.render_map()

    def position_map(self):
        if self.map_dragging or self.map_resizing:
            return
        if self.world_map_mode:
            self.render_world_map()
            return
        client = self.get_stable_client_rect()
        if not client:
            return
        left, top, right, bottom = client
        offset_x = self.config.get("map_offset_x")
        offset_y = self.config.get("map_offset_y")
        absolute_x = self.config.get("map_unrestricted_x")
        absolute_y = self.config.get("map_unrestricted_y")
        boundary_restricted = getattr(self, "minimap_boundary_restricted", True)
        if (
            not boundary_restricted
            and isinstance(absolute_x, (int, float))
            and isinstance(absolute_y, (int, float))
        ):
            x, y = int(absolute_x), int(absolute_y)
        elif offset_x is None or offset_y is None:
            x = left + max(0, ((right - left) - self.map_width) // 2)
            y = top + max(0, ((bottom - top) - self.map_height) // 2)
        else:
            x = left + int(offset_x)
            y = top + int(offset_y)
        if not boundary_restricted and (absolute_x is None or absolute_y is None):
            self.config["map_unrestricted_x"] = x
            self.config["map_unrestricted_y"] = y
        if not boundary_restricted and wp.client:
            x, y = wp.minimap.fit(client, x, y, self.map_width, self.map_height)
        if boundary_restricted:
            x = max(left, min(x, right - self.map_width))
            y = max(top, min(y, bottom - self.map_height))
            avoid_rect = getattr(self, "minimap_avoid_rect", None)
            if avoid_rect:
                x, y = avoid_overlapping_rect(
                    (x, y, x + self.map_width, y + self.map_height),
                    avoid_rect,
                    client,
                )
        self._set_map_window_geometry(x, y, self.map_width, self.map_height)

    def show_map(self):
        if getattr(self, "overlays_temporarily_hidden", False):
            self.map_window.withdraw()
            return
        if self.world_map_mode:
            self.show_world_map()
            return
        if (not self.minimap_enabled
                or ((self.active_map or {}).get("kind") == "facility-art"
                    and not self.config.get("map_display", {}).get("facility_art", {}).get("visible", True))):
            self.hide_map()
            return
        self.position_map()
        show_above_owner(self.map_window, self.target_hwnd)
        # Deiconify/owner changes can cause Tk or Windows to rebuild extended
        # styles, so enforce the correct input behavior after every show.
        set_window_click_through(self.map_window, not self.map_resize_mode)

    def hide_map(self):
        if self.map_window.winfo_viewable():
            self.map_window.withdraw()

    def set_overlays_temporarily_hidden(self, hidden):
        self.overlays_temporarily_hidden = bool(hidden)
        if getattr(self, "overlays_temporarily_hidden", False):
            self.map_window.withdraw()
            self.favorite_window.withdraw()
            self.hide_favorite_chrome()
            self.region_window.withdraw()
            self.coordinate_region_window.withdraw()
            if self.ocr_guide_window and self.ocr_guide_window.winfo_exists():
                self.ocr_guide_window.withdraw()
            return
        if self.config.get("favorite_overlay_visible"):
            self.show_favorite_overlay()
        if self.world_map_mode:
            self.show_world_map()
        elif self.minimap_enabled and self.active_map:
            self.show_map()

    def toggle_minimap(self):
        self.minimap_enabled = not self.minimap_enabled
        self.config["minimap_enabled"] = self.minimap_enabled
        save_config(self.config)
        if not self.minimap_enabled:
            if not self.world_map_mode:
                self.hide_map()
            return False
        if self.active_map and not self.world_map_mode:
            self.apply_map_size()
            self.apply_map_opacity()
            self.show_map()
        elif not self.world_map_mode:
            self.set_status("finding_map")
            self.request_immediate_ocr()
        return True

    def toggle_pk_zone_alert(self):
        enabled = not bool(self.config.get("pk_zone_alert_enabled", True))
        controls = getattr(self, "map_controls", None)
        if controls is not None:
            controls.set_pk_enabled(enabled)
            return enabled
        self.config["pk_zone_alert_enabled"] = enabled
        save_config(self.config)
        if self.active_map and not self.world_map_mode:
            self.render_map()
        return enabled

    def request_immediate_ocr(self):
        """Run one OCR pass as soon as Tk is idle instead of waiting for tick()."""
        self.last_ocr_at = 0

        def run():
            if self.closed or self.calibration_mode or self.ocr_running:
                return
            self.find_target()
            if (
                self.target_hwnd
                and not user32.IsIconic(self.target_hwnd)
                and self.can_capture_game()
            ):
                self.last_ocr_at = time.monotonic()
                self.capture_and_submit()

        self.root.after_idle(run)

    def poll_world_map_key(self):
        if getattr(getattr(self, 'world_map_hotkey', None), 'enabled', False):
            return
        down = is_toggle_key_down()
        pressed = down and not self.last_toggle_down
        self.last_toggle_down = down
        if pressed and not self.overlays_temporarily_hidden and self.is_target_foreground():
            self.toggle_world_map()

    def drain_world_map_hotkey(self):
        if self.closed:
            return
        events = self.world_map_hotkey.drain()
        if events and not self.overlays_temporarily_hidden:
            allowed = {self.target_hwnd} if self.target_hwnd else set()
            for window in (self.map_window, self.favorite_window):
                hwnd = window.winfo_id()
                allowed.add(user32.GetAncestor(hwnd, GA_ROOT) or hwnd)
            if self.target_hwnd:
                allowed.add(user32.GetAncestor(self.target_hwnd, GA_ROOT) or self.target_hwnd)
            count = sum((user32.GetAncestor(hwnd, GA_ROOT) or hwnd) in allowed for hwnd in events if hwnd)
            # Preserve every press's final state without replaying stale intermediate frames.
            if count % 2:
                self.toggle_world_map()
        self.root.after(20, self.drain_world_map_hotkey)

    def tick(self):
        if self.closed:
            return
        self.poll_world_map_key()
        self.reload_map_database_if_changed()
        self.find_target()
        self.get_stable_client_rect()
        if self.overlays_temporarily_hidden:
            if self.map_window.winfo_viewable():
                self.map_window.withdraw()
            if self.favorite_window.winfo_viewable():
                self.favorite_window.withdraw()
            self.hide_favorite_chrome()
            self.root.after(50, self.tick)
            return
        favorite_should_show = (
            bool(self.config.get("favorite_overlay_visible"))
            and bool(self.target_hwnd)
            and not user32.IsIconic(self.target_hwnd)
        )
        if favorite_should_show:
            if not self.favorite_drag_start:
                self.position_favorite_overlay()
            if not self.favorite_window.winfo_viewable():
                show_above_owner(self.favorite_window, self.target_hwnd)
            self.show_favorite_chrome()
        elif self.favorite_window.winfo_viewable():
            self.favorite_window.withdraw()
            self.hide_favorite_chrome()

        if (
            hasattr(self, "favorite_dialog")
            and self.favorite_dialog.winfo_exists()
            and self.favorite_dialog.winfo_viewable()
            and self.target_hwnd
            and not getattr(self, "favorite_dialog_dragging", False)
        ):
            client = wp.reference(self.get_stable_client_rect())
            offset = getattr(self, "favorite_dialog_offset", None)
            if client and offset:
                x, y = wp.fit(client, client[0]+offset[0], client[1]+offset[1], self.favorite_dialog.winfo_width(), self.favorite_dialog.winfo_height())
                self.favorite_dialog.geometry(f"+{x}+{y}")

        if getattr(self, "auto_region_viewing", False):
            self.update_region_windows()
        if self.calibration_mode:
            self.update_region_windows()
        elif not self.target_hwnd:
            self.set_status("target_missing", "#ff7777")
            self.hide_map()
            self.hide_world_map()
        elif user32.IsIconic(self.target_hwnd):
            self.set_status("minimized")
            self.hide_map()
            self.hide_world_map()
        elif not self.can_capture_game():
            self.set_status("other_foreground")
        elif not self.ocr_running:
            now = time.monotonic()
            interval = max(0.1, int(self.config["ocr_interval_ms"]) / 1000.0)
            if now - self.last_ocr_at >= interval:
                self.last_ocr_at = now
                self.capture_and_submit()

        if self.map_window.winfo_viewable() and self.target_hwnd:
            self.position_map()
        if self.world_map_mode and self.map_window.winfo_viewable() and self.target_hwnd:
            self.render_world_map()
        elif self.world_map_mode and self.target_hwnd and not user32.IsIconic(self.target_hwnd):
            self.show_world_map()

        now = time.monotonic()
        if self.app_update_future is not None and self.app_update_future.done():
            self.finish_app_update_check()
        if self.credit_visible_until:
            if now >= self.credit_visible_until:
                self.credit_visible_until = 0.0
                self.map_canvas.delete("contributor_credit")
            elif self.map_window.winfo_viewable():
                self.map_canvas.itemconfigure(
                    "contributor_credit_text",
                    fill=self.contributor_credit_color(),
                )
        if self.opacity_indicator_until and now >= self.opacity_indicator_until:
            self.opacity_indicator_until = 0.0
            self.map_canvas.delete("opacity_indicator")
        if self.scale_indicator_until and now >= self.scale_indicator_until:
            self.scale_indicator_until = 0.0
            self.map_canvas.delete("scale_indicator")

        if self.no_map_data_visible and self.no_map_data_shown_at is not None:
            if now - self.no_map_data_shown_at >= 5.0:
                self.no_map_data_visible = False
                self.no_map_data_shown_at = None
                self.no_map_data_dismissed_for_miss = True
                self.hide_map()
            elif now - self.last_no_map_animation_at >= 0.45:
                self.last_no_map_animation_at = now
                self.no_map_animation_step = self.no_map_animation_step % 3 + 1
                self.map_canvas.itemconfigure("no_map_dots", text="." * self.no_map_animation_step)

        if now - self.last_marker_blink_at >= 0.5:
            self.last_marker_blink_at = now
            self.marker_visible = not self.marker_visible
            if self.map_window.winfo_viewable():
                self.render_map()

        self.performance.flush_if_due(
            state=(
                f"minimap={int(bool(self.minimap_enabled))} "
                f"map_active={int(bool(self.active_map))} "
                f"ocr_running={int(bool(self.ocr_running))}"
            )
        )
        self.root.after(50, self.tick)

    def quit(self):
        self.closed = True
        if getattr(self, 'world_map_hotkey', None):
            self.world_map_hotkey.close()
        self.performance.flush_if_due(state="shutdown=1", force=True)
        if not self.shell_mode:
            self.config["debug_x"] = self.root.winfo_x()
            self.config["debug_y"] = self.root.winfo_y()
        if self.map_window.winfo_exists():
            self.config["map_x"] = self.map_window.winfo_x()
            self.config["map_y"] = self.map_window.winfo_y()
        save_config(self.config)
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.app_update_executor.shutdown(wait=False, cancel_futures=True)
        auto_regions.close()
        self.capture_coordinator.close()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    if sys.platform != "win32":
        raise SystemExit("This overlay is Windows-only.")
    mutex = kernel32.CreateMutexW(None, False, "Local\\MapEngine.SingleInstance")
    if not mutex or ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        language = load_config().get("ui_language", "EN")
        message = {'ZH': 'GodiNavi 已在執行中。',
            "KR": "GodiNavi이 이미 실행 중입니다.",
            "JP": "GodiNaviは既に実行中です。",
            "EN": "GodiNavi is already running.",
        }[language]
        ctypes.windll.user32.MessageBoxW(None, message, "GodiNavi", 0x40)
        return
    try:
        MapEngine().run()
    finally:
        kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    main()
