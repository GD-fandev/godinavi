"""Background screen observations for daily playtime; no game memory access."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import os
from pathlib import Path
import time

from auto_ui.character_resources import RESOURCES, ResourceReader, resource_boxes
from auto_ui.diagnostics import emit
from auto_ui.service import service as auto_regions
from .character_playtime import DailyPlaytime
from .playtime_alert import PlaytimeAlerts
from .window_attachment import client_screen_rect, is_minimized

LABELS = {'KR': '오늘의 플레이타임', 'JP': '今日のプレイ時間',
          'EN': "Today's playtime", 'ZH': '今日遊玩時間'}


class PlaytimeMonitor:
    def __init__(self, app, path=None):
        self.app = app
        self.path = Path(path) if path else Path(os.environ.get('LOCALAPPDATA', Path.home()/'AppData/Local'))/'GodiNavi/character-playtime.json'
        try:
            saved = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            saved = None
        self.tracker = DailyPlaytime(datetime.now(), saved)
        self.alerts = PlaytimeAlerts(app)
        self.reader = ResourceReader()
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='playtime-ocr')
        self.future = None
        self.job = None
        self.closed = False
        self.last_save = time.monotonic()
        self.last_target = None
        self.persisted = self.tracker.snapshot()
        self.job = self.app.root.after(500, self._tick)

    def label(self):
        self.tracker.maintain(time.monotonic(), datetime.now())
        language = self.app.map_engine.ui_language
        return f"{LABELS.get(language, LABELS['EN'])} : {self.tracker.formatted}"

    def _save(self):
        snapshot = self.tracker.snapshot()
        self.last_save = time.monotonic()
        if snapshot == self.persisted:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix('.json.tmp')
            temporary.write_text(json.dumps(snapshot, ensure_ascii=False), encoding='utf-8')
            os.replace(temporary, self.path)
            self.persisted = snapshot
        except OSError as exc:
            emit('playtime_save_failed', error=exc)

    def _tick(self):
        self.job = None
        if self.closed:
            return
        now, wall = time.monotonic(), datetime.now()
        before = (self.tracker.day, self.tracker.signature, id(self.tracker.active))
        fresh = False
        try:
            hwnd, rect = self.app.target_hwnd, self.app.client_rect
            if hwnd != self.last_target:
                self.tracker.disconnect()
                self.last_target = hwnd
            valid = bool(hwnd and rect and not is_minimized(hwnd) and client_screen_rect(hwnd) == rect)
            layout = auto_regions.request_snapshot(hwnd, rect) if valid else None
            boxes = resource_boxes((rect[2]-rect[0], rect[3]-rect[1]), layout.geometry) if layout and layout.geometry else {}
            key = (hwnd, tuple(rect) if rect else None, tuple(boxes.items()))
            if self.future is not None and self.future.done():
                future, self.future = self.future, None
                result = future.result()
                # A resize, scale change or a delayed result must not switch a
                # character or count a stalled worker/sleep interval as play.
                if (boxes and key == self.pending_key and now-self.sample_time < self.tracker.GAP_SECONDS
                        and self.sample_wall.date() == wall.date()):
                    pairs = [result.get(name, (None,None,None))[2] for name in RESOURCES]
                    signature = tuple(pair[1] for pair in pairs) if all(pairs) else None
                    if signature is None:
                        emit('playtime_ocr_incomplete', valid_fields=sum(pair is not None for pair in pairs))
                    self.tracker.observe(signature, self.sample_time, self.sample_wall)
                    fresh = signature is not None and self.tracker.last_seen == self.sample_time
            self.tracker.maintain(now, wall)
            if fresh and self.tracker.take_alert(self.alerts.settings):
                self._save()
                self.alerts.notify()
            if boxes and self.future is None:
                frame = self.app.map_engine.capture_coordinator.request_frame(rect)
                if frame is not None:
                    self.pending_key = key
                    self.sample_time, self.sample_wall = time.monotonic(), datetime.now()
                    self.future = self.executor.submit(self.reader.read, frame, boxes)
                else:
                    emit('playtime_capture_pending')
            elif self.future is not None and not self.future.done():
                emit('playtime_ocr_pending', elapsed_seconds=round(now-self.sample_time, 2))
        except Exception as exc:
            self.tracker.maintain(now, wall)
            emit('playtime_observation_failed', error=exc)
        after = (self.tracker.day, self.tracker.signature, id(self.tracker.active))
        if after != before or now-self.last_save >= 15:
            self._save()
        self.job = self.app.root.after(500, self._tick)

    def close(self):
        self.closed = True
        if self.job is not None:
            self.app.root.after_cancel(self.job)
            self.job = None
        self.tracker.maintain(time.monotonic(), datetime.now())
        self._save()
        self.alerts.shutdown()
        self.executor.shutdown(wait=False, cancel_futures=True)
