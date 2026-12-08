"""Windows process waiting without owning or terminating unrelated processes."""

from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes
from pathlib import Path


SYNCHRONIZE = 0x00100000
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 0x102
ERROR_INVALID_PARAMETER = 87
ERROR_NO_MORE_FILES = 18


def wait_for_pid(pid, timeout_seconds=60, cancelled=None):
    if not pid or pid <= 0:
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenProcess(SYNCHRONIZE, False, pid)
    if not handle:
        error = ctypes.get_last_error()
        if error == ERROR_INVALID_PARAMETER:
            return True
        raise ctypes.WinError(error)
    try:
        deadline = time.monotonic() + timeout_seconds
        while time.monotonic() < deadline:
            if cancelled and cancelled():
                return False
            result = kernel32.WaitForSingleObject(handle, 100)
            if result == WAIT_OBJECT_0:
                return True
            if result != WAIT_TIMEOUT:
                raise ctypes.WinError(ctypes.get_last_error())
        return False
    finally:
        kernel32.CloseHandle(handle)


def core_process_ids(install_root):
    """Find this installation's Core without requesting termination rights."""
    expected = os.path.normcase(str((Path(install_root) / 'data/GodiNaviCore.exe').resolve()))

    class ProcessEntry(ctypes.Structure):
        _fields_ = [
            ('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
            ('th32ProcessID', wintypes.DWORD), ('th32DefaultHeapID', ctypes.c_size_t),
            ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
            ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', wintypes.LONG),
            ('dwFlags', wintypes.DWORD), ('szExeFile', wintypes.WCHAR * 260),
        ]

    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    api.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    for name in ('Process32FirstW', 'Process32NextW'):
        fn = getattr(api, name)
        fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
        fn.restype = wintypes.BOOL
    api.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    api.OpenProcess.restype = wintypes.HANDLE
    api.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    api.QueryFullProcessImageNameW.restype = wintypes.BOOL
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = api.CreateToolhelp32Snapshot(0x2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    found = []
    try:
        entry = ProcessEntry()
        entry.dwSize = ctypes.sizeof(entry)
        valid = api.Process32FirstW(snapshot, ctypes.byref(entry))
        while valid:
            if entry.szExeFile.casefold() == 'godinavicore.exe':
                handle = api.OpenProcess(0x1000, False, entry.th32ProcessID)
                if not handle:
                    error = ctypes.get_last_error()
                    if error != ERROR_INVALID_PARAMETER:
                        raise ctypes.WinError(error)
                else:
                    try:
                        buffer = ctypes.create_unicode_buffer(32768)
                        size = wintypes.DWORD(len(buffer))
                        if not api.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                            error = ctypes.get_last_error()
                            if error != ERROR_INVALID_PARAMETER:
                                raise ctypes.WinError(error)
                        elif os.path.normcase(str(Path(buffer.value).resolve())) == expected:
                            found.append(entry.th32ProcessID)
                    finally:
                        api.CloseHandle(handle)
            valid = api.Process32NextW(snapshot, ctypes.byref(entry))
        error = ctypes.get_last_error()
        if error != ERROR_NO_MORE_FILES:
            raise ctypes.WinError(error)
    finally:
        api.CloseHandle(snapshot)
    return found


def wait_for_core_exit(install_root, timeout_seconds=60, cancelled=None):
    deadline = time.monotonic() + timeout_seconds
    while True:
        if cancelled and cancelled():
            return False
        if not core_process_ids(install_root):
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)

