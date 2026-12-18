"""Small, STA-only WebView2 binding for the isolated catalog process (Windows x64)."""
from collections import deque
import ctypes as ct
from ctypes.wintypes import RECT
import os
from pathlib import Path
import sys
from uuid import UUID

PTR = ct.c_void_p
HRESULT = ct.c_long
URL = 'https://gd-fandev.github.io/godius-equipment-index/'
LANG = {'KR': 'ko', 'JP': 'ja', 'EN': 'en', 'ZH': 'zh-TW'}
UNKNOWN = UUID('00000000-0000-0000-c000-000000000046').bytes_le


def check(hr):
    if hr < 0:
        raise OSError(f'WebView2 HRESULT 0x{hr & 0xffffffff:08x}')


def call(obj, index, *args):
    # Slot numbers follow the immutable base interfaces in WebView2.h.
    address = ct.cast(obj, ct.POINTER(ct.POINTER(PTR)))[0][index]
    fn = ct.WINFUNCTYPE(HRESULT, PTR, *(type(arg) for arg in args))(address)
    return fn(obj, *args)


class Handler:
    """IUnknown and Invoke. The window pins all callbacks until COM shutdown."""
    def __init__(self, iid, function, error, completion=False):
        self.refs = 1
        supported = (UNKNOWN, UUID(iid).bytes_le)

        def query(this, requested, result):
            if ct.string_at(requested, 16) not in supported:
                result[0] = None
                return -2147467262
            result[0] = this
            add(this)
            return 0

        def add(this):
            self.refs += 1
            return self.refs

        def release(this):
            self.refs -= 1
            return self.refs

        def invoke(this, first, second):
            try:
                if completion:
                    check(first)
                function(second)
            except Exception as exc:
                error(exc)
            return 0

        self.methods = (
            ct.WINFUNCTYPE(HRESULT, PTR, PTR, ct.POINTER(PTR))(query),
            ct.WINFUNCTYPE(ct.c_ulong, PTR)(add),
            ct.WINFUNCTYPE(ct.c_ulong, PTR)(release),
            ct.WINFUNCTYPE(HRESULT, PTR, HRESULT if completion else PTR, PTR)(invoke),
        )
        self.table = (PTR * 4)(*(ct.cast(fn, PTR) for fn in self.methods))
        self.vtable = ct.cast(self.table, PTR)
        self.address = ct.cast(ct.pointer(self.vtable), PTR)


class CatalogView:
    def __init__(self, frame, close, failed, drag=None):
        self.drag = drag
        self.frame, self.close, self.failed = frame, close, failed
        # WebView2 COM callbacks can run inside Tk's native message dispatch.
        # Do not enter Tcl from them, even on the same STA thread.
        self.events = deque()
        self.hwnd = frame.winfo_id()
        dpi = getattr(ct.windll.user32, 'GetDpiForWindow', None)
        self.scale = ((dpi(PTR(self.hwnd)) if dpi else 0) or 96) / 96
        self.size = (frame.winfo_width(), frame.winfo_height())
        self.handlers = []
        self.controller, self.web = PTR(), PTR()
        self.disposed = self.ready = False
        self.language = 'KR'
        self.active = True
        self.com = ct.OleDLL('ole32')
        self.com.CoInitializeEx(None, 2)
        folder = (Path(sys._MEIPASS) / 'webview2' if getattr(sys, 'frozen', False)
                  else Path(__file__).resolve().parents[2] / 'private/vendor/webview2-sdk/sdk/build/native/x64')
        self.loader = ct.WinDLL(str(folder / 'WebView2Loader.dll'))
        create = self.loader.CreateCoreWebView2EnvironmentWithOptions
        create.argtypes = (ct.c_wchar_p, ct.c_wchar_p, PTR, PTR)
        create.restype = HRESULT
        profile = Path(os.environ['LOCALAPPDATA']) / 'GodiNavi' / 'CatalogWebView'
        profile.mkdir(parents=True, exist_ok=True)
        check(create(None, str(profile), None, self.handler(
            '4e8a3389-c9d8-4bd2-b6b5-124fee6cc14d', self.environment)))
        frame.bind('<Configure>', self.resize)
        self.poll = frame.after(20, self.drain)

    def drain(self):
        self.poll = None
        while self.events and not self.disposed:
            action, args = self.events.popleft()
            action(*args)
        if not self.disposed:
            self.poll = self.frame.after(20, self.drain)

    def handler(self, iid, func, completion=True):
        handler = Handler(iid, lambda arg: None if self.disposed else func(arg),
                          lambda exc: None if self.disposed else self.events.append((self.failed, (exc,))), completion)
        self.handlers.append(handler)
        return handler.address

    def environment(self, env):
        check(call(env, 3, PTR(self.hwnd), self.handler(
            '6c4819f3-c9b7-4260-8127-c9f5bde7f68c', self.created)))

    def created(self, controller):
        self.controller = PTR(controller)
        call(controller, 1)  # retain the borrowed controller
        check(call(controller, 25, ct.pointer(self.web)))
        self.resize()
        self.visible(self.active)
        for index, iid, callback in (
            (34, '57213f19-00e6-49fa-8e07-898ea01ecbd2', self.message),
            (15, 'd33a35bf-1c49-4f98-93ab-006e0533fe1c', self.loaded),
        ):
            check(call(self.web, index, self.handler(iid, callback, False),
                       ct.pointer(ct.c_int64())))
        # Apply only to this profile's embedded document. Preserve the masthead
        # for the language picker and the seasonal canvas.
        script = """
        if (window === top && location.origin + location.pathname === '%s') {
          document.addEventListener('DOMContentLoaded', () => {
            const style = document.createElement('style');
            style.textContent = `
              html,body {height:100%%;overflow:hidden;margin:0;max-width:none}
              body {box-sizing:border-box;display:flex;flex-direction:column;border:none;padding-bottom:2px}
              main {display:contents}
              .festival-area {flex:none}
              .masthead {cursor:move;user-select:none}
              .masthead img {-webkit-user-drag:none}
              .masthead .language {cursor:auto}
              .godinavi-promo {visibility:hidden}
              footer {display:none!important}
              body .workspace {height:auto;max-height:none;min-height:0;flex:1;
                grid-template-rows:minmax(0,1fr);margin:4px 5px;gap:5px}
              .workspace .panel {min-height:0;overflow:auto;scrollbar-color:var(--header) var(--bg)}
              .workspace .detail>#detail {min-height:0}
              .workspace .comparison {max-height:48%%;overflow:auto;padding:6px}
              .workspace .preview-tools {flex-wrap:nowrap;padding:3px}
              .workspace .preview-tools button {min-height:32px;padding-inline:4px}
              .workspace .preview-header {margin:4px}
              .workspace .worn-panel {min-height:145px;max-height:30vh;overflow:auto}
              .workspace .scene {min-height:180px}
            `;
            document.head.append(style);
            document.querySelector('.masthead')?.addEventListener('pointerdown', e => {
              if (e.button !== 0 || e.target.closest('label,select,button,a,input')) return;
              e.preventDefault();
              chrome.webview.postMessage('drag');
            });
          });
          document.addEventListener('keydown', e => {
            if (e.key === 'Escape' && !e.defaultPrevented && !document.querySelector('dialog[open]'))
              chrome.webview.postMessage('close');
          });
        }
        """ % URL
        check(call(self.web, 27, ct.c_wchar_p(script), self.handler(
            'b99369f3-9b11-47b5-bc6f-8e7895fcea17', self.navigate)))

    def navigate(self, _=None):
        self.ready = False
        check(call(self.web, 5, ct.c_wchar_p(URL + '?embed=godinavi&lang=' + LANG[self.language])))

    def loaded(self, args):
        success = ct.c_int()
        check(call(args, 3, ct.pointer(success)))
        if not success.value:
            return  # WebView2 provides its localized network error and reload UI.
        self.ready = True
        self.set_language(self.language)

    def set_language(self, language):
        self.language = language
        if not self.ready:
            return
        script = """if (location.origin + location.pathname === '%s') {
          const picker = document.querySelector('#language');
          if (picker && picker.value !== '%s') {
            picker.value = '%s';
            picker.dispatchEvent(new Event('change'));
          }
        }""" % (URL, LANG[language], LANG[language])
        check(call(self.web, 29, ct.c_wchar_p(script), PTR()))

    def message(self, args):
        # No native handles or caller-supplied coordinates cross the bridge.
        value = PTR()
        if call(args, 5, ct.pointer(value)) >= 0 and value:
            try:
                command = ct.wstring_at(value)
                if command == 'drag' and self.drag:
                    self.events.append((self.drag, ()))
                elif command == 'close':
                    self.events.append((self.close, ()))
            finally:
                self.com.CoTaskMemFree(value)

    def resize(self, event=None):
        if event is not None:
            self.size = event.width, event.height
        if self.controller:
            width, height = self.size
            check(call(self.controller, 6, RECT(0, 0, width, height)))
            # WebView2 applies Windows scaling in addition to controller zoom.
            zoom = min(1, width / (1220 * self.scale), height / (825 * self.scale))
            check(call(self.controller, 8, ct.c_double(max(.25, zoom))))

    def visible(self, active):
        self.active = active
        if self.controller:
            check(call(self.controller, 4, ct.c_int(active)))

    def dispose(self):
        if self.disposed:
            return
        self.disposed = True
        if self.poll is not None:
            self.frame.after_cancel(self.poll)
        if self.controller:
            call(self.controller, 24)
        for obj in (self.web, self.controller):
            if obj:
                call(obj, 2)
                obj.value = None
        self.com.CoUninitialize()
