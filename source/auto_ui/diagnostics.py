"""Bounded local OCR diagnostics; never save screenshots or recognized text."""
import json
import os
from pathlib import Path
import sys
import threading
import time
import traceback

from godinavi import __version__

BUILD = __version__ + '-ocr-render-2'
_lock = threading.RLock()
_last = {}
_started = False
MAX_BYTES = 1024 * 1024


def log_path():
    return Path(os.environ.get('LOCALAPPDATA', Path.home()/'AppData/Local'))/'GodiNavi/logs/ocr-diagnostic.log'


def _write(data):
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size >= MAX_BYTES:
        for index in (2, 1):
            source = path.with_name(path.name + (f'.{index-1}' if index > 1 else ''))
            if source.exists():
                os.replace(source, path.with_name(path.name+f'.{index}'))
    data = dict(time=time.strftime('%Y-%m-%dT%H:%M:%S%z'), pid=os.getpid(), **data)
    with path.open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(data, ensure_ascii=False, default=str)+'\n')


def emit(event, *, interval=5.0, details=None, error=None, **fields):
    """Rate-limit by event, evaluate costly details only when writing.

    Diagnostics must never prevent capture, including on read-only profiles.
    """
    global _started
    try:
        with _lock:
            now = time.monotonic()
            if event in _last and now-_last[event] < interval:
                return
            _last[event] = now
            if not _started:
                _write(dict(event='session_start', build=BUILD, frozen=bool(getattr(sys, 'frozen', False)),
                            python=sys.version.split()[0], windows=str(sys.getwindowsversion()) if sys.platform == 'win32' else sys.platform))
                _started = True
            if details is not None:
                fields.update(details())
            if error is not None:
                fields['exception'] = ''.join(traceback.format_exception(type(error), error, error.__traceback__))[-12000:]
            _write(dict(event=event, **fields))
    except Exception:
        pass


def frame_summary(frame):
    sample = frame.convert('RGB').resize((32, 32))
    extrema = sample.getextrema()
    return dict(frame_size=frame.size, sampled_rgb_extrema=extrema,
                sampled_black=all(high == 0 for low, high in extrema))


def window_dpi(hwnd):
    try:
        import ctypes
        user = ctypes.WinDLL('user32', use_last_error=True)
        user.GetDpiForWindow.argtypes = [ctypes.c_void_p]
        user.GetDpiForWindow.restype = ctypes.c_uint
        return {'window_dpi': int(user.GetDpiForWindow(hwnd))}
    except Exception as exc:
        return {'window_dpi_error': str(exc)}
