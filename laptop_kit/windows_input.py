"""Win32 focus and Unicode clipboard operations, used only from the local pad."""

from __future__ import annotations

import ctypes as ct
import os
import re
import subprocess
import unicodedata
import webbrowser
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


# Voice is treated as data. No arbitrary executable name, URL, shell text or
# coordinates can enter the command surface.
APPS = {
    "chrome": ("chrome", "google chrome", "క్రోమ్", "గూగుల్ క్రోమ్"),
    "edge": ("edge", "microsoft edge", "ఎడ్జ్", "ఎడ్జ్ బ్రౌజర్"),
    "notepad": ("notepad", "note pad", "నోట్ ప్యాడ్", "నోట్ప్యాడ్", "నోట్ పాడ్"),
    "explorer": ("explorer", "file explorer", "ఫైల్ ఎక్స్ప్లోరర్", "ఎక్స్ప్లోరర్", "ఎక్స్ ప్లోరర్"),
    "youtube": ("youtube", "you tube", "యూట్యూబ్", "యూ ట్యూబ్"),
    "chatgpt": ("chatgpt", "chat gpt", "chat g p t", "చాట్ జిపిటి", "చాట్ జీపీటీ", "చాట్ జి పి టి"),
    "calculator": ("calculator", "కాలిక్యులేటర్"),
}
ALIASES = {
    "down": ("scroll down", "కిందకి", "కిందికి", "క్రిందికి", "స్క్రోల్ డౌన్", "కిందకి స్క్రోల్"),
    "up": ("scroll up", "పైకి", "స్క్రోల్ అప్", "పైకి స్క్రోల్"),
    "back": ("back", "go back", "వెనక్కి", "వెనక్కి వెళ్ళు", "బ్యాక్"),
    "enter": ("enter", "press enter", "ఎంటర్", "ఎంటర్ నొక్కు"),
    "switch tab": ("switch tab", "next tab", "ట్యాబ్ మార్చు", "తర్వాతి ట్యాబ్", "స్విచ్ ట్యాబ్"),
    "close tab": ("close tab", "close the tab", "ట్యాబ్ మూసివేయి", "ట్యాబ్ మూసేయ్", "క్లోజ్ ట్యాబ్"),
    "copy": ("copy", "కాపీ"),
    "paste": ("paste", "పేస్ట్"),
    "undo": ("undo", "అన్డు", "అన్డూ", "అన్ డు", "అన్ డూ"),
    "show grid": (
        "show grid",
        "show the grid",
        "grid",
        "గ్రిడ్ చూపించు",
        "గ్రిడ్ చూపు",
        "షో గ్రిడ్",
    ),
    "hide grid": ("hide grid", "cancel grid", "గ్రిడ్ తీసేయి", "గ్రిడ్ దాచు"),
}
NUMBERS = (
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen",
    "ఒకటి రెండు మూడు నాలుగు ఐదు ఆరు ఏడు ఎనిమిది తొమ్మిది పది పదకొండు పన్నెండు పదమూడు పద్నాలుగు పదిహేను పదహారు",
)
NUMBERS = {w: i for row in NUMBERS for i, w in enumerate(row.split(), 1)}
BROWSERS = {"chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "opera.exe"}
KEYS = {
    "enter": (13,),
    "back": (18, 37),
    "switch tab": (17, 9),
    "close tab": (17, 87),
    "copy": (17, 67),
    "paste": (17, 86),
    "undo": (17, 90),
}
BROWSER_PATHS = {
    "chrome": "Google/Chrome/Application/chrome.exe",
    "edge": "Microsoft/Edge/Application/msedge.exe",
}
LINKS = {"youtube": "https://www.youtube.com/", "chatgpt": "https://chatgpt.com/"}


def parse_command(phrase):
    text = " ".join(
        unicodedata.normalize("NFC", phrase)
        .replace("\u200c", "")
        .replace("\u200d", "")
        .split()
    ).strip(" .?!।")
    word = text.casefold().removeprefix("please ").removeprefix("దయచేసి ")
    word = re.sub(r" (?:చేయి|చెయ్|చెయ్యి|చేయండి)$", "", word)
    app = re.sub(r"^(?:open|launch|focus|ఓపెన్) (?:the )?", "", word)
    app = re.sub(r" (?:తెరువు|తెరవండి|ఓపెన్|తెరువు ప్లీజ్)$", "", app)
    for name, terms in APPS.items():
        if app in terms:
            return ("open", name)
    for name, terms in ALIASES.items():
        if word in terms:
            return (name, None)
    match = re.fullmatch(r"(?:click|క్లిక్) (.+)|(.+?)(?: పై| మీద)? క్లిక్", word)
    if match:
        label = match[1] or match[2]
        if label.isdecimal() or label in NUMBERS:
            n = (
                int(label)
                if label.isdecimal() and len(label) <= 2
                else NUMBERS.get(label, 0)
            )
            if not 1 <= n <= 16:
                raise ValueError("Choose a grid number from 1 to 16.")
            return ("cell", n)
        if len(label) <= 90 and not any(ord(c) < 32 for c in label):
            return ("label", label)
    raise ValueError("Command not recognized. Say “open Notepad” or “show grid”.")


def grid_point(number, rect):
    if type(number) is not int or not 1 <= number <= 16:
        raise ValueError("Choose a grid number from 1 to 16.")
    left, top, right, bottom = rect
    row, col = divmod(number - 1, 4)
    return (
        left + (right - left) * (2 * col + 1) // 8,
        top + (bottom - top) * (2 * row + 1) // 8,
    )


def browser_path(name):
    for root in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.environ.get(root):
            path = Path(os.environ[root]) / BROWSER_PATHS[name]
            if path.is_file():
                return path
    return None


# A fixed script receives only an exact accessible name and the selected HWND
# via environment variables. It cannot invoke controls or evaluate dictated text.
LOOKUP = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName WindowsBase
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]([long]$env:MANAS_HWND))
$match = [System.Windows.Automation.PropertyCondition]::new(
    [System.Windows.Automation.AutomationElement]::NameProperty,
    [string]$env:MANAS_LABEL,
    [System.Windows.Automation.PropertyConditionFlags]::IgnoreCase)
$hits = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants,$match)
foreach ($item in $hits) {
  $v = $item.Current
  if ($v.IsEnabled -and !$v.IsOffscreen -and !$v.IsPassword) {
    $p = [System.Windows.Point]::new()
    if ($item.TryGetClickablePoint([ref]$p)) {
      Write-Output ("{0} {1}" -f [int]$p.X,[int]$p.Y)
    }
  }
}
"""


def label_point(hwnd, label):
    exe = (
        Path(os.environ["SystemRoot"])
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    env = {
        k: os.environ[k]
        for k in (
            "SystemRoot",
            "WINDIR",
            "TEMP",
            "TMP",
            "LOCALAPPDATA",
            "USERPROFILE",
            "ProgramFiles",
            "ProgramData",
        )
        if k in os.environ
    }
    try:
        result = subprocess.run(
            [
                str(exe),
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-STA",
                "-Command",
                LOOKUP,
            ],
            env={**env, "MANAS_HWND": str(hwnd), "MANAS_LABEL": label},
            cwd=exe.parent,
            capture_output=True,
            timeout=7,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Label search timed out. Try Show grid.") from exc
    hits = result.stdout.strip().splitlines()
    if (
        result.returncode
        or len(hits) != 1
        or not re.fullmatch(rb"-?\d+ -?\d+", hits[0])
    ):
        raise ValueError("No unique clickable label. Use Show grid instead.")
    return tuple(map(int, hits[0].split()))


def overlay(rect, stop, ready):
    """Native, non-activating, click-through labels. No permanent overlay process."""
    u, g = ct.WinDLL("user32"), ct.WinDLL("gdi32")
    make = _function(
        u,
        "CreateWindowExW",
        wt.HWND,
        wt.DWORD,
        wt.LPCWSTR,
        wt.LPCWSTR,
        wt.DWORD,
        ct.c_int,
        ct.c_int,
        ct.c_int,
        ct.c_int,
        wt.HWND,
        wt.HMENU,
        wt.HINSTANCE,
        ct.c_void_p,
    )
    alpha = _function(
        u, "SetLayeredWindowAttributes", wt.BOOL, wt.HWND, wt.DWORD, wt.BYTE, wt.DWORD
    )
    send = _function(
        u, "SendMessageW", wt.LPARAM, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM
    )
    destroy = _function(u, "DestroyWindow", wt.BOOL, wt.HWND)
    create_font = _function(
        g, "CreateFontW", wt.HANDLE, *([ct.c_int] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR])
    )
    font = create_font(-28, 0, 0, 0, 750, 0, 0, 0, 1, 0, 0, 4, 0, "Segoe UI")
    windows = []
    try:
        for n in range(1, 17):
            x, y = grid_point(n, rect)
            # WS_EX_NOACTIVATE | LAYERED | TOOLWINDOW | TRANSPARENT | TOPMOST
            hwnd = make(
                0x080800A8,
                "STATIC",
                str(n),
                0x80800201,
                x - 24,
                y - 21,
                48,
                42,
                None,
                None,
                None,
                None,
            )
            if not hwnd:
                return
            windows.append(hwnd)
            if not alpha(hwnd, 0, 200, 2):
                return
            send(hwnd, 0x30, font, 1)
            u.ShowWindow(wt.HWND(hwnd), 4)
        ready.set()
        msg = wt.MSG()
        while not stop.wait(0.04):
            while u.PeekMessageW(ct.byref(msg), None, 0, 0, 1):
                u.TranslateMessage(ct.byref(msg))
                u.DispatchMessageW(ct.byref(msg))
    finally:
        for hwnd in windows:
            destroy(hwnd)
        if font:
            g.DeleteObject(wt.HANDLE(font))


class Desktop:
    def __init__(self, title):
        self.grid = None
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
            grid = self.grid
            if grid and current not in (self.pad, grid[0][0]):
                grid[2].set()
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
                        identity if identity and self.supported(identity) else None
                    )

    def open_app(self, name):
        if name in LINKS:
            if not webbrowser.open_new_tab(LINKS[name]):
                raise ValueError("Choose a default web browser first.")
            return "Opened " + name
        system = Path(os.environ["SystemRoot"])
        app = {
            "notepad": system / "System32/notepad.exe",
            "calculator": system / "System32/calc.exe",
            "explorer": system / "explorer.exe",
        }.get(name)
        if name in BROWSER_PATHS:
            app = browser_path(name)
        if not app or not app.is_file():
            raise ValueError("This application is not installed.")
        u = ct.WinDLL("user32")
        found = []

        @ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
        def visit(hwnd, arg):
            if u.IsWindowVisible(wt.HWND(hwnd)) and not self._is_pad(hwnd):
                identity = self._identity(hwnd)
                if (
                    identity
                    and identity[2] == app.name.lower()
                    and self.supported(identity)
                ):
                    found.append(hwnd)
                    return False
            return True

        u.EnumWindows(visit, 0)
        if found:
            if u.IsIconic(wt.HWND(found[0])):
                self.show(found[0], 9)
            if self.change(found[0]):
                return "Focused " + name
        subprocess.Popen([str(app)], cwd=app.parent)
        return "Started " + name

    def supported(self, identity):
        if identity[2] != "explorer.exe":
            return identity[2] in EDITORS
        name = ct.create_unicode_buffer(128)
        ct.WinDLL("user32").GetClassNameW(wt.HWND(identity[0]), name, len(name))
        return name.value in {"CabinetWClass", "ExploreWClass"}

    def rect(self, hwnd):
        bounds = wt.RECT()
        u = ct.WinDLL("user32")
        if not u.GetWindowRect(wt.HWND(hwnd), ct.byref(bounds)) or u.IsIconic(
            wt.HWND(hwnd)
        ):
            raise ValueError("Restore the target window first.")
        left, top = (
            max(bounds.left, u.GetSystemMetrics(76)),
            max(bounds.top, u.GetSystemMetrics(77)),
        )
        right = min(bounds.right, u.GetSystemMetrics(76) + u.GetSystemMetrics(78))
        bottom = min(bounds.bottom, u.GetSystemMetrics(77) + u.GetSystemMetrics(79))
        if right - left < 200 or bottom - top < 180:
            raise ValueError("Make the target window larger.")
        return left, top, right, bottom

    def hide_grid(self):
        if self.grid:
            _, _, stop, thread = self.grid
            stop.set()
            thread.join(1)
            self.grid = None

    def control(self, phrase, expected):
        name, arg = parse_command(phrase)
        if not self.active:
            raise ValueError("Use the Windows launcher for desktop actions.")
        if name == "hide grid":
            self.hide_grid()
            return "Grid closed."
        if name == "open":
            self.hide_grid()
            return self.open_app(arg)
        previous, pad = self.target, self.pad
        if (
            not previous
            or not pad
            or list(previous) != expected
            or not self.supported(previous)
        ):
            raise ValueError("Click the app to control, then return to the pad.")
        hwnd, _, exe = previous

        def valid():
            return (
                self.target == previous
                and self._identity(hwnd) == previous
                and hwnd != pad
                and self._is_pad(pad)
                and self.current() in (pad, hwnd)
            )

        if not valid():
            raise ValueError("Target changed. Select the app again.")
        if name in ("switch tab", "close tab") and exe not in BROWSERS:
            raise ValueError("Select a browser tab first.")
        if name == "show grid":
            self.hide_grid()
            rect = self.rect(hwnd)
            stop, ready = threading.Event(), threading.Event()
            thread = threading.Thread(
                target=overlay, args=(rect, stop, ready), daemon=True
            )
            thread.start()
            self.grid = previous, rect, stop, thread
            if not ready.wait(2) or not valid():
                self.hide_grid()
                raise ValueError("Grid unavailable. Select the window again.")
            return "Say “click 6” or “hide grid”."
        point = None
        if name == "cell":
            if (
                not self.grid
                or self.grid[0] != previous
                or self.grid[1] != self.rect(hwnd)
                or not self.grid[3].is_alive()
            ):
                self.hide_grid()
                raise ValueError("Say “show grid” again before choosing a number.")
            point = grid_point(arg, self.grid[1])
        self.hide_grid()
        if name == "label":
            point = label_point(hwnd, arg)
        if not valid():
            raise ValueError("Focus changed. Command cancelled.")
        if self.current() != hwnd:
            self.change(hwnd)
            time.sleep(0.07)
        minimized = self.current() == pad
        if minimized:
            self.show(pad, 6)
            for _ in range(15):
                if self.current() == hwnd:
                    break
                time.sleep(0.025)
        try:
            if self.current() != hwnd or not valid():
                raise ValueError(
                    "Windows blocked focus. Click the target and try again."
                )
            return self._send_control(name, point, hwnd, exe, valid)
        finally:
            if minimized and self.valid(pad):
                self.show(pad, 4)

    def _send_control(self, name, point, hwnd, exe, valid):
        if point:
            u = ct.WinDLL("user32")
            at = _function(u, "WindowFromPoint", wt.HWND, wt.POINT)
            ancestor = _function(u, "GetAncestor", wt.HWND, wt.HWND, wt.UINT)
            if ancestor(at(wt.POINT(*point)), 2) != hwnd or not u.SetCursorPos(*point):
                raise ValueError(
                    "The point is covered. Move the pad and show the grid again."
                )
            cursor = wt.POINT()
            if (
                not u.GetCursorPos(ct.byref(cursor))
                or (cursor.x, cursor.y) != point
                or ancestor(at(cursor), 2) != hwnd
            ):
                raise ValueError("Pointer moved. Click cancelled.")
            items = [Input(0, Data(mouse=Mouse(0, 0, 0, f, 0, 0))) for f in (2, 4)]
        elif name in ("up", "down"):
            # Page keys scroll the focused view even when the mouse is over the pad.
            key = 33 if name == "up" else 34
            items = [Input(1, Data(keyboard=Key(key, 0, f, 0, 0))) for f in (1, 3)]
        else:
            keys = KEYS[name]
            items = [
                Input(1, Data(keyboard=Key(k, 0, flag | (1 if k == 37 else 0), 0, 0)))
                for flag, order in [(0, keys), (2, reversed(keys))]
                for k in order
            ]
        if (
            self.current() != hwnd
            or not valid()
            or self.send(len(items), (Input * len(items))(*items), ct.sizeof(Input))
            != len(items)
        ):
            raise ValueError(
                "Input blocked or focus changed. Check the selected window."
            )
        return "Input sent to " + exe + " · Check the result."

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
