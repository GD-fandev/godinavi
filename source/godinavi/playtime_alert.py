"""Playtime alert preferences, sound preview and nonactivating top notice."""
from concurrent.futures import ThreadPoolExecutor
import ctypes
import math
import time
import tkinter as tk

from auto_ui.diagnostics import emit
from auto_ui.region_display import exclude_from_capture
from modal_window import activate_modal, bind_modal_drag, bind_modal_escape, modal_font_family, place_modal
from .round_slider import RoundSlider
from .window_attachment import (attach_above, client_screen_rect, is_minimized,
    make_noactivate_toolwindow, native_window_handle, user32)

DEFAULTS = dict(enabled=False, seconds=3600, sound=True, popup=True, volume=60)
TEXTS = {
    'KR': ('플레이 시간 알림', '오늘의 플레이시간 알림', '시간', '분 경과시 알림',
           '소리로 알림', '음량', '팝업으로 알림', '저장 및 닫기', '닫기',
           '시간과 분은 0 이상의 정수로 입력해 주세요.', '알림 시간은 1분 이상이어야 합니다.',
           '오늘 지정된 시간만큼 플레이하셨습니다.', '설정을 저장하지 못했습니다.'),
    'JP': ('プレイ時間通知', '今日のプレイ時間を通知', '時間', '分経過したら通知',
           '音で通知', '音量', 'ポップアップで通知', '保存して閉じる', '閉じる',
           '時間と分には0以上の整数を入力してください。', '通知時間は1分以上にしてください。',
           '今日のプレイ時間が設定した時間に達しました。', '設定を保存できませんでした。'),
    'EN': ('Playtime alert', "Today's playtime alert", 'hours', 'minutes elapsed',
           'Sound alert', 'Volume', 'Popup alert', 'Save and close', 'Close',
           'Enter non-negative whole hours and minutes.', 'The alert time must be at least 1 minute.',
           'You have played for the time set for today.', 'Could not save settings.'),
    'ZH': ('遊玩時間提醒', '今日遊玩時間提醒', '小時', '分鐘後提醒',
           '聲音提醒', '音量', '彈出提醒', '儲存並關閉', '關閉',
           '請輸入大於或等於0的整數小時和分鐘。', '提醒時間至少須為1分鐘。',
           '今天的遊玩時間已達到設定時間。', '無法儲存設定。'),
}


def duration_seconds(hours, minutes):
    values = []
    for value in (hours, minutes):
        value = str(value).strip() or '0'
        if not value.isascii() or not value.isdigit():
            raise ValueError('integer')
        try:
            values.append(int(value))
        except ValueError:
            raise ValueError('integer') from None
    seconds = values[0]*3600 + values[1]*60
    if seconds <= 0:
        raise ValueError('zero')
    return seconds


def normalize_settings(value):
    result = dict(DEFAULTS)
    if not isinstance(value, dict):
        return result
    for name in ('enabled', 'sound', 'popup'):
        if type(value.get(name)) is bool:
            result[name] = value[name]
    if type(value.get('seconds')) is int and value['seconds'] >= 60:
        result['seconds'] = value['seconds']//60*60
    if type(value.get('volume')) is int:
        result['volume'] = max(0, min(100, value['volume']))
    return result


class AlertSound:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='playtime-sound')
        self.closed = False
        self.alias = 'godinavi_playtime_alert'

    def play(self, volume, repeats=1):
        if not self.closed:
            self.executor.submit(self._play, max(0, min(100, int(volume))), repeats)

    def _play(self, volume, repeats=1):
        if self.closed:
            return
        from map_engine import BUNDLE_DIR
        path = BUNDLE_DIR/'assets'/'warn.mp3'
        try:
            send = ctypes.windll.winmm.mciSendStringW
            send(f'close {self.alias}', None, 0, None)
            if volume <= 0 or not path.is_file():
                return
            if send(f'open "{path}" type mpegvideo alias {self.alias}', None, 0, None):
                emit('playtime_audio_open_failed')
                return
            send(f'setaudio {self.alias} volume to {volume*10}', None, 0, None)
            for _ in range(repeats):
                if self.closed:
                    break
                send(f'play {self.alias} from 0 wait', None, 0, None)
        except (OSError, AttributeError) as exc:
            emit('playtime_audio_failed', error=exc)

    def _stop(self):
        try:
            ctypes.windll.winmm.mciSendStringW(f'close {self.alias}', None, 0, None)
        except (OSError, AttributeError):
            pass

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.executor.submit(self._stop)
        self.executor.shutdown(wait=False)


class PlaytimeNotice:
    """Gold playtime notice, fading three times over six seconds."""
    def __init__(self, app):
        self.app = app
        self.window = None
        self.job = None

    def show(self, text):
        self.close()
        hwnd = self.app.target_hwnd
        rect = client_screen_rect(hwnd) if hwnd else None
        if not rect or is_minimized(hwnd):
            return
        left, top, right, bottom = rect
        win = self.window = tk.Toplevel(self.app.root)
        win.withdraw()
        win.overrideredirect(True)
        win.configure(bg='#d8b15a')
        win.attributes('-alpha', 0.0)
        family = modal_font_family(win, self.app.map_engine.ui_language)
        tk.Label(win, text=text, bg='#17130f', fg='#ffe09a', font=(family, 20, 'bold'),
                 wraplength=max(100, right-left-100), padx=36, pady=20).pack(padx=1, pady=1)
        win.update_idletasks()
        width, height = min(win.winfo_reqwidth(), right-left), min(win.winfo_reqheight(), bottom-top)
        x, y = left+(right-left-width)//2, min(top+48, bottom-height)
        win.geometry(f'{width}x{height}+{x}+{y}')
        make_noactivate_toolwindow(win)
        handle = native_window_handle(win)
        user32.SetWindowLongW(handle, -20, user32.GetWindowLongW(handle, -20) | 0x20)
        exclude_from_capture(win, True)
        attach_above(win, hwnd, x, y)
        self._blink_started = time.monotonic()
        self._blink()

    def _blink(self):
        self.job = None
        if self.window is None:
            return
        elapsed = max(0.0, time.monotonic() - self._blink_started)
        if elapsed >= 6.0:
            self.close()
            return
        alpha = (1.0 - math.cos(math.pi * elapsed)) / 2.0
        self.window.attributes('-alpha', alpha)
        self.job = self.app.root.after(16, self._blink)

    def close(self):
        if self.job is not None:
            self.app.root.after_cancel(self.job)
            self.job = None
        if self.window is not None:
            self.window.destroy()
            self.window = None


class PlaytimeAlerts:
    def __init__(self, app):
        self.app = app
        config = app.map_engine.config
        self.settings = normalize_settings(config.get('playtime_alert') if isinstance(config, dict) else None)
        self.window = None
        self.sound = AlertSound()
        self.notice = PlaytimeNotice(app)

    def texts(self):
        return TEXTS.get(self.app.map_engine.ui_language, TEXTS['EN'])

    def notify(self):
        if self.settings['sound']:
            self.sound.play(self.settings['volume'], repeats=3)
        if self.settings['popup']:
            self.notice.show(self.texts()[11])

    def open(self):
        if self.window is not None:
            activate_modal(self.window)
            return
        text = self.texts()
        win = self.window = tk.Toplevel(self.app.root)
        win.withdraw()
        win.overrideredirect(True)
        win.configure(bg='#d8b15a')
        family = modal_font_family(win, self.app.map_engine.ui_language)
        body = tk.Frame(win, bg='#17130f')
        body.pack(fill='both', expand=True, padx=1, pady=1)
        header = tk.Label(body, text=text[0], anchor='w', bg='#5a4932', fg='#ffe09a',
                          font=(family, 12, 'bold'), padx=14, pady=10)
        header.pack(fill='x')
        content = tk.Frame(body, bg='#17130f', padx=18, pady=14)
        content.pack(fill='both', expand=True)
        def label(parent, value):
            return tk.Label(parent, text=value, bg='#17130f', fg='#f1e5c7', font=(family, 10))
        def check(parent, value, variable, command):
            return tk.Checkbutton(parent, text=value, variable=variable, command=command,
                bg='#17130f', fg='#f1e5c7', selectcolor='#2a2118', activebackground='#17130f',
                activeforeground='#ffe09a', disabledforeground='#756a56', font=(family, 10))
        self.enabled = tk.BooleanVar(win, self.settings['enabled'])
        self.sound_on = tk.BooleanVar(win, self.settings['sound'])
        self.popup_on = tk.BooleanVar(win, self.settings['popup'])
        self.enable_check = check(content, text[1], self.enabled, self._sync_enabled)
        self.enable_check.pack(anchor='w', pady=(0, 10))
        hours, minutes = divmod(self.settings['seconds']//60, 60)
        self.hours = tk.StringVar(win, str(hours))
        self.minutes = tk.StringVar(win, str(minutes))
        duration = tk.Frame(content, bg='#17130f')
        duration.pack(fill='x', pady=(0, 12))
        self.entries = []
        for variable, caption in ((self.hours,text[2]), (self.minutes,text[3])):
            entry = tk.Entry(duration, textvariable=variable, width=6, justify='right',
                bg='#2a2118', fg='#f1e5c7', insertbackground='#f1e5c7', relief='flat',
                disabledbackground='#211c16', disabledforeground='#756a56', font=(family, 11))
            entry.pack(side='left', ipady=5)
            self.entries.append(entry)
            label(duration, caption).pack(side='left', padx=(6, 10))
        sound_row = tk.Frame(content, bg='#17130f')
        sound_row.pack(fill='x', pady=(0, 10))
        self.sound_check = check(sound_row, text[4], self.sound_on, self._sync_enabled)
        self.sound_check.pack(side='left')
        label(sound_row, text[5]).pack(side='left', padx=(18, 8))
        self.volume = RoundSlider(sound_row, value=self.settings['volume'], length=140)
        self.volume.pack(side='left')
        self.volume.bind('<ButtonRelease-1>', self.preview, add='+')
        self.popup_check = check(content, text[6], self.popup_on, self._sync_enabled)
        self.popup_check.pack(anchor='w')
        self.error = label(content, '')
        self.error.configure(fg='#ff9999', wraplength=430, anchor='w', justify='left')
        self.error.pack(fill='x', pady=(8, 0))
        footer = tk.Frame(body, bg='#17130f', padx=12, pady=12)
        footer.pack(fill='x')
        for caption, command in ((text[7],self.apply),):
            tk.Button(footer, text=caption, command=command, bg='#6b5537', fg='#fff1c9',
                      relief='flat', padx=14, pady=7, font=(family, 9, 'bold')).pack(side='right', padx=4)
        self._sync_enabled()
        place_modal(win, minimum_width=470, minimum_height=280, position_key='playtime_alert')
        bind_modal_drag(win, (header,), lambda: self.app.client_rect, position_key='playtime_alert')
        bind_modal_escape(win, self.close)
        win.protocol('WM_DELETE_WINDOW', self.close)
        win.deiconify()
        activate_modal(win)

    def _sync_enabled(self):
        enabled = self.enabled.get()
        for widget in (*self.entries, self.sound_check, self.popup_check):
            widget.configure(state='normal' if enabled else 'disabled')
        self.volume.set_enabled(enabled and self.sound_on.get())

    def preview(self, _event=None):
        if self.enabled.get() and self.sound_on.get():
            self.sound.play(self.volume.get())

    def apply(self):
        try:
            seconds = (duration_seconds(self.hours.get(), self.minutes.get())
                       if self.enabled.get() else self.settings['seconds'])
        except ValueError as exc:
            self.error.configure(text=self.texts()[10 if str(exc)=='zero' else 9])
            return
        settings = dict(enabled=self.enabled.get(), seconds=seconds, sound=self.sound_on.get(),
                        popup=self.popup_on.get(), volume=self.volume.get())
        from map_engine import save_config
        config = dict(self.app.map_engine.config)
        config['playtime_alert'] = settings
        try:
            save_config(config)
        except OSError:
            self.error.configure(text=self.texts()[12])
            return
        self.app.map_engine.config['playtime_alert'] = settings
        self.settings = settings
        self.close()

    def close(self):
        if self.window is not None:
            self.window.destroy()
            self.window = None

    def shutdown(self):
        self.close()
        self.notice.close()
        self.sound.close()
