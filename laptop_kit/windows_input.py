"""Win32 focus and Unicode clipboard operations, used only from the local pad."""

from __future__ import annotations

import ctypes as ct
import os
import threading
import time
from ctypes import wintypes as wt
from pathlib import Path

# Only ordinary document editors, chat and browser windows are paste targets.
EDITORS = {
    "notepad.exe",
    "winword.exe",
    "wordpad.exe",
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "whatsapp.exe",
    "notepad++.exe",
    "soffice.bin",
    "brave.exe",
    "opera.exe",
    "outlook.exe",
    "onenote.exe",
    "powerpnt.exe",
    "teams.exe",
    "ms-teams.exe",
    "slack.exe",
    "obsidian.exe",
    "write.exe",
}


class Key(ct.Structure):
    _fields_ = [
        ("vk", wt.WORD),
        ("scan", wt.WORD),
        ("flags", wt.DWORD),
        ("time", wt.DWORD),
        ("extra", ct.c_size_t),
    ]


class Mouse(ct.Structure):
    _fields_ = [
        ("dx", wt.LONG),
        ("dy", wt.LONG),
        ("data", wt.DWORD),
        ("flags", wt.DWORD),
        ("time", wt.DWORD),
        ("extra", ct.c_size_t),
    ]


class Data(ct.Union):
    _fields_ = [("keyboard", Key), ("mouse", Mouse)]


class Input(ct.Structure):
    _fields_ = [("type", wt.DWORD), ("data", Data)]


def _function(dll, name, result, *args):
    method = getattr(dll, name)
    method.restype, method.argtypes = result, args
    return method


class Desktop:
    def __init__(self, title):
        self.label = title
        self.target = self.pad = None
        self.active = os.name == "nt"
        if not self.active:
            return
        u, k = (
            ct.WinDLL("user32", use_last_error=True),
            ct.WinDLL("kernel32", use_last_error=True),
        )
        hwnd, handle, dword = wt.HWND, wt.HANDLE, wt.DWORD
        self.current = _function(u, "GetForegroundWindow", hwnd)
        self.process_id = _function(
            u, "GetWindowThreadProcessId", dword, hwnd, ct.POINTER(dword)
        )
        self.title = _function(u, "GetWindowTextW", ct.c_int, hwnd, wt.LPWSTR, ct.c_int)
        self.open_process = _function(k, "OpenProcess", handle, dword, wt.BOOL, dword)
        self.process_name = _function(
            k,
            "QueryFullProcessImageNameW",
            wt.BOOL,
            handle,
            dword,
            wt.LPWSTR,
            ct.POINTER(dword),
        )
        self.close_handle = _function(k, "CloseHandle", wt.BOOL, handle)
        self.set_pos = _function(
            u,
            "SetWindowPos",
            wt.BOOL,
            hwnd,
            hwnd,
            ct.c_int,
            ct.c_int,
            ct.c_int,
            ct.c_int,
            wt.UINT,
        )
        self.change = _function(u, "SetForegroundWindow", wt.BOOL, hwnd)
        self.show = _function(u, "ShowWindowAsync", wt.BOOL, hwnd, ct.c_int)
        self.valid = _function(u, "IsWindow", wt.BOOL, hwnd)
        self.post = _function(
            u, "PostMessageW", wt.BOOL, hwnd, wt.UINT, wt.WPARAM, wt.LPARAM
        )
        self.send = _function(
            u, "SendInput", wt.UINT, wt.UINT, ct.POINTER(Input), ct.c_int
        )
        self.alloc = _function(k, "GlobalAlloc", handle, wt.UINT, ct.c_size_t)
        self.lock = _function(k, "GlobalLock", ct.c_void_p, handle)
        self.unlock = _function(k, "GlobalUnlock", wt.BOOL, handle)
        self.free = _function(k, "GlobalFree", handle, handle)
        self.open_clip = _function(u, "OpenClipboard", wt.BOOL, hwnd)
        self.empty = _function(u, "EmptyClipboard", wt.BOOL)
        self.close_clip = _function(u, "CloseClipboard", wt.BOOL)
        self.set_clip = _function(u, "SetClipboardData", handle, wt.UINT, handle)
        self.clip_id = _function(u, "RegisterClipboardFormatW", wt.UINT, wt.LPCWSTR)
        self.sequence = _function(u, "GetClipboardSequenceNumber", dword)

    def _identity(self, hwnd):
        pid, size = wt.DWORD(), wt.DWORD(1024)
        self.process_id(hwnd, ct.byref(pid))
        handle = self.open_process(0x1000, False, pid.value)
        if handle:
            try:
                value = ct.create_unicode_buffer(size.value)
                if self.process_name(handle, 0, value, ct.byref(size)):
                    return hwnd, pid.value, Path(value.value).name.lower()
            finally:
                self.close_handle(handle)
        return None

    def _is_pad(self, hwnd):
        buf = ct.create_unicode_buffer(128)
        self.title(hwnd, buf, len(buf))
        return buf.value.startswith(self.label)

    def watch(self, stop: threading.Event):
        if not self.active:
            return
        last = None
        while not stop.wait(0.12):
            current = self.current()
            if current and (
                current != last or (current != self.pad and self._is_pad(current))
            ):
                last = current
                identity = self._identity(current)
                if identity and self._is_pad(current):
                    self.pad = current
                    if self.target and self.target[0] == current:
                        self.target = None
                    # HWND_TOPMOST, preserve size/location, no activation
                    self.set_pos(current, -1, 0, 0, 0, 0, 0x0013)
                else:
                    self.target = (
                        identity if identity and identity[2] in EDITORS else None
                    )

    def _clip_data(self, fmt, data):
        block = self.alloc(2, len(data))
        if not block:
            raise OSError("Clipboard allocation failed.")
        try:
            ptr = self.lock(block)
            if not ptr:
                raise OSError("Clipboard lock failed.")
            ct.memmove(ptr, data, len(data))
            self.unlock(block)
            if not self.set_clip(fmt, block):
                raise OSError("Clipboard update failed.")
            block = None  # ownership transferred to Windows
        finally:
            if block:
                self.free(block)

    def copy(self, text):
        if not self.active or not self.pad or not self._is_pad(self.pad):
            raise ValueError("Select the Windows voice pad and try again.")
        if not self.open_clip(self.pad):
            raise ValueError("Clipboard busy. Try again.")
        try:
            if not self.empty():
                raise ValueError("Could not prepare clipboard.")
            for name in ("CanIncludeInClipboardHistory", "CanUploadToCloudClipboard"):
                self._clip_data(self.clip_id(name), b"\0" * 4)
            self._clip_data(13, (text + "\0").encode("utf-16-le"))  # CF_UNICODETEXT
        finally:
            self.close_clip()
        return self.sequence()

    def interact(self, expected, text=None, scroll=0):
        previous, pad = self.target, self.pad
        if not previous or not pad or expected != list(previous):
            raise ValueError("Click a document first, then return to the pad.")
        hwnd = previous[0]
        if (
            hwnd == pad
            or self._identity(hwnd) != previous
            or previous[2] not in EDITORS
            or not self._is_pad(pad)
            or self.current() != pad
        ):
            raise ValueError("Focus changed. Click your document, then return here.")
        sequence = self.copy(text) if text is not None else None
        # Minimize the pad briefly if Windows denies a background focus change.
        self.change(hwnd)
        minimized = self.current() != hwnd
        if minimized:
            self.show(pad, 6)
        try:
            for _ in range(15):
                if self.current() == hwnd:
                    break
                time.sleep(0.025)
            if self.current() != hwnd or self._identity(hwnd) != previous:
                raise ValueError(
                    "Windows blocked focus. Use Copy and the editor’s Paste menu."
                )
            if scroll:
                if not self.post(hwnd, 0x020A, ((120 * scroll) & 0xFFFF) << 16, 0):
                    raise ValueError("This window rejected scrolling.")
                return
            events = (Input * 4)(
                *(
                    Input(1, Data(keyboard=Key(key, 0, flag, 0, 0)))
                    for key, flag in ((17, 0), (86, 0), (86, 2), (17, 2))
                )
            )
            if self.sequence() != sequence or self.current() != hwnd:
                raise ValueError("Clipboard or focus changed. Paste cancelled.")
            if self.send(4, events, ct.sizeof(Input)) != 4:
                raise ValueError("Windows blocked paste. Use the editor’s Paste menu.")
        finally:
            if minimized and self.valid(pad):
                self.show(pad, 4)
