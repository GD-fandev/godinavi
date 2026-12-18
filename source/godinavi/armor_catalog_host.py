"""Run the catalog on its own UI process, independent of capture/OCR callbacks."""

import window_policy as wp
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
from types import SimpleNamespace

from config_store import load_section, save_section


MIN_SIZE = (860, 610)


def resize_rect(rect, bounds, edge, dx, dy):
    x, y, width, height = rect
    left, top, right, bottom = bounds
    x2, y2 = x + width, y + height
    if 'w' in edge:
        x = max(left, min(x + dx, x2 - MIN_SIZE[0]))
    if 'e' in edge:
        x2 = min(right, max(x2 + dx, x + MIN_SIZE[0]))
    if 'n' in edge:
        y = max(top, min(y + dy, y2 - MIN_SIZE[1]))
    if 's' in edge:
        y2 = min(bottom, max(y2 + dy, y + MIN_SIZE[1]))
    return x, y, x2 - x, y2 - y


def bind_resize(window, bounds, save):
    import tkinter as tk
    origin = None

    def start(event):
        nonlocal origin
        window._resizing = True
        origin = (event.x_root, event.y_root, window.winfo_x(), window.winfo_y(),
                  window.winfo_width(), window.winfo_height())

    def motion(event, edge):
        if origin is None:
            return
        sx, sy, *rect = origin
        x, y, w, h = resize_rect(rect, bounds(), edge, event.x_root-sx, event.y_root-sy)
        window.geometry(f'{w}x{h}+{x}+{y}')

    def stop(event):
        nonlocal origin
        origin = None
        window._resizing = False
        window.update_idletasks()
        save()

    for edge in ('n', 's', 'e', 'w', 'nw', 'ne', 'sw', 'se'):
        corner = len(edge) == 2
        cursor = {'n':'size_ns', 's':'size_ns', 'w':'size_we', 'e':'size_we',
                  'nw':'size_nw_se', 'se':'size_nw_se', 'ne':'size_ne_sw', 'sw':'size_ne_sw'}[edge]
        grip = tk.Frame(window, cursor=cursor, bg='#584630')
        grip.place(bordermode='outside', relx=int('e' in edge), rely=int('s' in edge),
                   anchor=edge if corner else {'e':'ne', 's':'sw'}.get(edge,'nw'),
                   **({'width':11,'height':11} if corner else
                      {'relwidth':1,'height':5} if edge in ('n','s') else
                      {'width':5,'relheight':1}))
        grip.bind('<ButtonPress-1>', start)
        grip.bind('<B1-Motion>', lambda e, side=edge: motion(e, side))
        grip.bind('<ButtonRelease-1>', stop)


class ArmorCatalogHost:
    def __init__(self, master, project_dir, language_provider):
        self.master = master
        self.project_dir = str(project_dir)
        self.language_provider = language_provider
        self.process = None
        self.visible = False
        self.events = queue.Queue()
        self.poll_job = None
        self.reader = None
        # Preserve the main application's visibility and shutdown interface.
        self.window = self

    def winfo_exists(self):
        return self.process is not None and self.process.poll() is None

    def winfo_viewable(self):
        return self.visible and self.winfo_exists()

    def _send(self, action, **values):
        if not self.winfo_exists():
            return
        try:
            self.process.stdin.write(json.dumps({'action': action, **values}) + '\n')
            self.process.stdin.flush()
        except (OSError, ValueError):
            self.visible = False

    def sync_bounds(self, rect):
        state = (rect, wp.restricted(), wp.reference(rect))
        if self.winfo_exists() and state != getattr(self, '_sent_bounds', None):
            self._send('bounds', rect=rect, restricted=state[1], reference=state[2])
            self._sent_bounds = state

    def open(self):
        language = self.language_provider() if self.language_provider else 'KR'
        if self.winfo_exists():
            self._send('open', language=language)
        else:
            if self.process is not None:
                self.process.stdin.close()
                if self.reader is not None:
                    self.reader.join(timeout=1)
            self._drain_events()
            args = [sys.executable]
            if not getattr(sys, 'frozen', False):
                args.append(str(Path(__file__).resolve().parents[1] / 'godinavi_launcher.py'))
            args += ['--equipment-catalog', '--project-dir', self.project_dir, '--language', language]
            self.process = subprocess.Popen(
                args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, encoding='utf-8', bufsize=1,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0,
            )
            self.reader = threading.Thread(target=self._read_events, args=(self.process,), daemon=True)
            self.reader.start()
            self._sent_bounds = None
            self.sync_bounds(wp.client)
        self.visible = True
        if self.poll_job is None:
            self.poll_job = self.master.after(50, self._poll_events)

    def _read_events(self, process):
        try:
            for line in process.stdout:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                self.events.put(event)
        finally:
            process.stdout.close()

    def _drain_events(self):
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                return
            # Save on the parent's UI loop, alongside other settings writes.
            if event.get('action') == 'save' and event.get('key') == 'modal_positions':
                value = event.get('value')
                if isinstance(value, dict) and 'armor_catalog' in value:
                    positions = dict(load_section('modal_positions', {}))
                    positions['armor_catalog'] = value['armor_catalog']
                    save_section('modal_positions', positions)
            elif event.get('action') == 'error':
                from tkinter import messagebox
                messagebox.showerror('GodiNavi', event.get('message', 'Equipment catalog failed.'), parent=self.master)
            elif event.get('action') == 'state':
                self.visible = bool(event.get('visible'))
                self.built_language = event.get('language')

    def _poll_events(self):
        self.poll_job = None
        self._drain_events()
        if self.winfo_exists():
            self.poll_job = self.master.after(50, self._poll_events)
        else:
            self.visible = False

    def close(self):
        self.visible = False
        self._send('hide')

    def shutdown(self):
        if self.poll_job is not None:
            self.master.after_cancel(self.poll_job)
            self.poll_job = None
        self._send('quit')
        if self.process is not None:
            self.process.stdin.close()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                self.process.wait(timeout=2)
            if self.reader is not None:
                self.reader.join(timeout=1)
        self._drain_events()
        self.visible = False


def ensure_catalog_stdio():
    """Windowed Python/PyInstaller sets sys.std* to None despite inherited pipes."""
    if os.name != 'nt':
        return
    import ctypes
    import msvcrt
    get_handle = ctypes.windll.kernel32.GetStdHandle
    get_handle.argtypes = [ctypes.c_ulong]
    get_handle.restype = ctypes.c_void_p
    if sys.stdin is None:
        descriptor = msvcrt.open_osfhandle(get_handle(-10), os.O_RDONLY)
        sys.stdin = os.fdopen(descriptor, 'r', encoding='utf-8')
    if sys.stdout is None:
        descriptor = msvcrt.open_osfhandle(get_handle(-11), os.O_WRONLY)
        sys.stdout = os.fdopen(descriptor, 'w', encoding='utf-8', buffering=1)


def run_catalog_process(project_dir, language):
    """No imports of the main app or OCR engines on this entry path."""
    import tkinter as tk
    import config_store
    import modal_window
    from .catalog_webview import CatalogView
    from .ui_fonts import register_bundled_fonts, apply_tk_default_fonts
    from v2_runtime_assets import installed_data_root, materialize_runtime_assets
    ensure_catalog_stdio()
    if os.name == 'nt':
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()

    settings = config_store._read()
    wp.configure(settings)
    wp.update(modal_window.client_screen_rect(modal_window.find_godius_window()))
    commands = queue.Queue()
    cached_sections = {}

    def emit(event):
        sys.stdout.write(json.dumps(event, ensure_ascii=True) + '\n')
        sys.stdout.flush()

    def load_section(key, default=None, legacy_paths=()):
        # Read only in this process. All shared-config mutations stay in the
        # parent, preventing simultaneous writes from the two UI loops.
        result = dict(default or {})
        for path in legacy_paths:
            try:
                value = json.loads(Path(path).read_text(encoding='utf-8-sig'))
                if isinstance(value, dict):
                    result.update(value)
            except (OSError, ValueError):
                pass
        value = config_store._read().get(key)
        if isinstance(value, dict):
            result.update(value)
        result.update(cached_sections.get(key, {}))
        return result

    def save_section_remote(key, value):
        previous = load_section(key)
        cached_sections[key] = dict(value)
        if key == 'modal_positions':
            value = {name: position for name, position in value.items() if previous.get(name) != position}
        emit({'action': 'save', 'key': key, 'value': value})

    modal_window.load_section = load_section
    modal_window.save_section = save_section_remote
    root = tk.Tk()
    root.withdraw()
    data_root = installed_data_root() if getattr(sys, 'frozen', False) else None
    bundle = materialize_runtime_assets(data_root) if data_root else Path(project_dir) / 'private/content-source/runtime'
    register_bundled_fonts(bundle / 'assets/fonts')
    apply_tk_default_fonts(root, language)
    labels = {
        'KR': ('장비 도감', '닫기'), 'JP': ('装備図鑑', '閉じる'),
        'EN': ('Equipment Catalog', 'Close'), 'ZH': ('裝備圖鑑', '關閉'),
    }
    window = tk.Toplevel(root)
    window.withdraw()
    window.overrideredirect(True)
    window.configure(bg='#584630', padx=5, pady=5)
    footer = tk.Frame(window, bg='#302419')
    footer.pack(side='bottom', fill='x')
    frame = tk.Frame(window, bg='#181410')
    frame.pack(fill='both', expand=True)
    bounds = None

    def report_state():
        emit({'action': 'state', 'visible': window.state() != 'withdrawn',
              'language': language})

    def hide():
        view.visible(False)
        window.withdraw()
        report_state()

    def quit_catalog():
        view.dispose()
        root.destroy()

    def failed(exc):
        emit({'action': 'error', 'message': str(exc)})
        root.after_idle(quit_catalog)

    button = tk.Button(footer, command=hide, bg='#584630', fg='#ffe09a',
                       relief='flat', padx=16, pady=2)
    button.pack(side='right', padx=(0, 12), pady=(2, 5))
    def remember(_event=None):
        if not bounds:
            return
        positions = modal_window._positions()
        positions['armor_catalog'] = {
            'x': window.winfo_x() - wp.reference(wp.client or bounds)[0],
            'y': window.winfo_y() - wp.reference(wp.client or bounds)[1],
            'width': window.winfo_width(), 'height': window.winfo_height(),
        }
        save_section_remote('modal_positions', positions)

    drag = modal_window.bind_modal_drag(window, (footer,), lambda: bounds, on_stop=remember)
    bind_resize(window, lambda: wp.bounds(wp.client or bounds), remember)

    def header_drag():
        # Read physical mouse state here so releasing outside the WebView also stops the drag.
        if not window.winfo_viewable() or not ctypes.windll.user32.GetAsyncKeyState(1) & 0x8000:
            return
        def pointer():
            x, y = window.winfo_pointerxy()
            return SimpleNamespace(x_root=x, y_root=y)

        def track():
            if not window.winfo_viewable() or not ctypes.windll.user32.GetAsyncKeyState(1) & 0x8000:
                drag.stop()
                return
            drag.motion(pointer())
            window.after(10, track)

        drag.start(pointer())
        track()

    modal_window.bind_modal_escape(window, hide)
    window.protocol('WM_DELETE_WINDOW', hide)
    view = CatalogView(frame, hide, failed, header_drag)

    def show(code):
        nonlocal language, bounds
        language = code if code in labels else 'KR'
        apply_tk_default_fonts(root, language)
        caption, close = labels[language]
        window.title(caption)
        button.configure(text=close)
        saved = modal_window._positions().get('armor_catalog', {})
        width = saved.get('width', 1440)
        height = saved.get('height', 1000)
        _, bounds = modal_window.place_modal(
            window, max(MIN_SIZE[0], width), max(MIN_SIZE[1], height), 'armor_catalog')
        window.deiconify()
        modal_window.activate_modal(window)
        view.set_language(language)
        view.visible(True)
        report_state()

    def read_commands():
        pending = b''
        while True:
            chunk = os.read(sys.stdin.fileno(), 4096)
            if not chunk:
                break
            pending += chunk
            while b'\n' in pending:
                line, pending = pending.split(b'\n', 1)
                try:
                    commands.put(json.loads(line))
                except ValueError:
                    continue
        commands.put({'action': 'quit'})

    def poll_commands():
        while not commands.empty():
            command = commands.get_nowait()
            if command.get('action') == 'bounds':
                settings[wp.MODAL_KEY] = command['restricted']
                settings[wp.ANCHOR] = command['reference']
                wp.update(command['rect'])
                continue
            if command.get('action') == 'quit':
                quit_catalog()
                return
            if command.get('action') == 'hide':
                hide()
            elif command.get('action') == 'open':
                show(command.get('language', language))
        root.after(20, poll_commands)

    try:
        show(language)
        threading.Thread(target=read_commands, daemon=True).start()
        root.after(20, poll_commands)
        root.mainloop()
    finally:
        view.dispose()
