"""Owner Local Mode. Only a session-bound loopback pad can invoke desktop actions."""

from __future__ import annotations

import http.client
import json
import os
import re
import secrets
import socket
import subprocess
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __package__:
    from . import autonomous_daemon, documents, windows_input
else:
    import autonomous_daemon
    import documents
    import windows_input

HERE = Path(__file__).resolve().parent
HOST, PORT = "localhost", 8765
ORIGIN = f"http://{HOST}:{PORT}"
HOME = "https://skillupdateupdate-ctrl.github.io/manas-ciel-os/"
URLS = {
    "hub": HOME,
    "ecg": HOME + "ecg.html",
    "tools": HOME + "tools/index.html",
    "whatsapp": "https://web.whatsapp.com/",
    "github": autonomous_daemon.ORIGIN[:-4],
}
APPS = {"notepad": "notepad.exe", "calculator": "calc.exe"}
PROFILES = json.loads((HERE / "desktop_agent_profiles.json").read_text("utf-8"))
CAPTURE = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$area = [Windows.Forms.SystemInformation]::VirtualScreen
$image = New-Object Drawing.Bitmap($area.Width,$area.Height)
$g = [Drawing.Graphics]::FromImage($image)
try {
  $g.CopyFromScreen($area.Location,[Drawing.Point]::Empty,$area.Size)
  $image.Save($env:MANAS_CAPTURE,[Drawing.Imaging.ImageFormat]::Png)
} finally { $g.Dispose(); $image.Dispose() }
"""


def local_text(data):
    text = data.get("text")
    if (
        not isinstance(text, str)
        or "\0" in text
        or not text.strip()
        or len(text) > 6000
    ):
        raise ValueError("Speak first. Keep each dictation below 6,000 characters.")
    return " ".join(text.splitlines()).strip()


def freefall(topic, key):
    """Use the upstream Windows client in preview mode on a separate, paired port."""
    profile = PROFILES["freefall"]
    folder = Path(os.environ["ProgramFiles"]) / "Freefall"
    python = folder / "brain/python/python.exe"
    client = folder / "bin/freefall-windows.exe"
    if not python.is_file() or not client.is_file():
        raise ValueError("Freefall Windows preview is not installed in Program Files.")
    if not key:
        raise ValueError("Freefall cloud preview requires GEMINI_API_KEY on this PC.")
    endpoint = "ws://127.0.0.1:8799/v1/session"
    env = {
        **os.environ,
        "GEMINI_API_KEY": key,
        "FREEFALL_OWNER_TOKEN": secrets.token_hex(32),
        "FREEFALL_OWNER_BRAIN": endpoint,
    }
    brain = subprocess.Popen(
        [
            str(python),
            "-I",
            "-B",
            "-m",
            "freefall.cli",
            "serve",
            "--port",
            "8799",
            "--only-named-hosted",
            "--provider",
            profile["provider"],
            "--decider",
            profile["decider"],
        ],
        cwd=folder,
        env=env,
        creationflags=subprocess.CREATE_NEW_CONSOLE,
    )
    try:
        for _ in range(30):
            if brain.poll() is not None:
                raise ValueError(
                    "Freefall could not start. Check preview version and port 8799."
                )
            probe = subprocess.run(
                [str(client), "--fake", "--brain", endpoint],
                env=env,
                cwd=folder,
                capture_output=True,
                check=False,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=10,
            )
            if probe.returncode == 0:
                break
            time.sleep(1)
        else:
            raise ValueError("Freefall did not become ready.")
        action = subprocess.Popen(
            [
                str(client),
                "--brain",
                endpoint,
                "--mode",
                "dry-run",
                "--private",
                "notepad",
                "--text",
                topic,
            ],
            env=env,
            cwd=folder,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
    except BaseException:
        if brain.poll() is None:
            brain.terminate()
        raise

    def cleanup():
        action.wait()
        if brain.poll() is None:
            brain.terminate()

    threading.Thread(target=cleanup, daemon=True).start()
    return "Freefall opened. Review the preview’s sharing prompt."


def launch_opensky():
    for base in ("APPDATA", "ProgramData"):
        start = Path(os.environ[base]) / "Microsoft/Windows/Start Menu/Programs"
        for directory in (start, start / "Opensky"):
            shortcut = directory / PROFILES["opensky"]["shortcut"]
            if shortcut.is_file():
                os.startfile(shortcut)
                return "OpenSky launched. Choose a cloud model in its own setup."
    raise ValueError("No OpenSky Start menu shortcut found. See Setup.")


def transcribe_groq(audio, language, key):
    """Explicit recording only. Fixed TLS destination, no redirects or files."""
    if not key:
        raise ValueError("Add a Groq key in this pad before recording.")
    if (
        language not in ("te", "en")
        or not audio.startswith(b"\x1aE\xdf\xa3")
        or len(audio) > 2_097_152
    ):
        raise ValueError("Record up to 30 seconds of WebM audio in Chrome or Edge.")
    boundary = "Manas" + secrets.token_hex(16)
    fields = {
        "language": language,
        "model": "whisper-large-v3",
        "response_format": "json",
    }
    header = "".join(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
        for name, value in fields.items()
    )
    header += f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="voice.webm"\r\nContent-Type: audio/webm\r\n\r\n'
    connection = http.client.HTTPSConnection("api.groq.com", timeout=30)
    try:
        connection.request(
            "POST",
            "/openai/v1/audio/transcriptions",
            header.encode() + audio + f"\r\n--{boundary}--\r\n".encode(),
            {
                "Authorization": "Bearer " + key,
                "Content-Type": "multipart/form-data; boundary=" + boundary,
            },
        )
        response = connection.getresponse()
        if response.status in (401, 403):
            raise ValueError("Groq rejected the key. Replace it in the pad.")
        if response.status == 429:
            raise ValueError(
                "Groq quota reached. Wait and try again or use browser speech."
            )
        if response.status != 200:
            raise ValueError(
                "Groq could not transcribe this recording. Try a shorter clip."
            )
        result = json.loads(response.read(65536))
        text = result.get("text") if isinstance(result, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise ValueError("No transcript. Check Test Mic and record again.")
        return text.strip()[:4000]
    except (
        OSError,
        http.client.HTTPException,
        json.JSONDecodeError,
        UnicodeError,
    ) as exc:
        raise ValueError(
            "Could not reach Groq. Check your connection and retry."
        ) from exc
    finally:
        connection.close()


class Owner:
    def __init__(self, root):
        self.root = root
        self.inbox = root / "inbox"
        self.out = root / "outputs" / "private"
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.out.mkdir(parents=True, exist_ok=True)
        self.token = secrets.token_urlsafe(32)
        self.title = "MANAS • " + secrets.token_hex(3)
        self.worker = autonomous_daemon.Worker(root)
        self.desktop = windows_input.Desktop(self.title)
        self.busy = threading.Lock()
        self.groq = (
            (os.getenv("GROQ_API_KEY") or os.getenv("GROQ_API_KEYS", ""))
            .split(",")[0]
            .strip()
        )
        self.gemini = os.getenv("GEMINI_API_KEY", "")

    def start(self):
        threading.Thread(target=self.worker.run, daemon=True).start()
        threading.Thread(
            target=self.desktop.watch, args=(self.worker.stopped,), daemon=True
        ).start()

    def import_keys(self, raw):
        if not isinstance(raw, str) or len(raw) > 16384:
            raise ValueError("Choose a short local settings file.")
        keys = {}
        for line in raw.splitlines():
            name, _, value = line.partition("=")
            value = value.strip().strip("'\"")
            if name.strip() in {
                "GEMINI_API_KEY",
                "GEMINI_API_KEYS",
                "GROQ_API_KEY",
                "GROQ_API_KEYS",
                "TELEGRAM_CHAT_ID",
                "TELEGRAM_BOT_TOKEN",
            }:
                keys[name.strip()] = value.split(",")[0].strip()
        if "TELEGRAM_BOT_TOKEN" in keys or "TELEGRAM_CHAT_ID" in keys:
            token, chat = (
                keys.get("TELEGRAM_BOT_TOKEN", ""),
                keys.get("TELEGRAM_CHAT_ID", ""),
            )
            if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+", token) or not re.fullmatch(
                r"[1-9]\d*", chat
            ):
                raise ValueError(
                    "Include a bot token and a positive private chat ID together."
                )
            self.worker.bot = (token, chat)
        model = keys.get("GEMINI_API_KEY") or keys.get("GEMINI_API_KEYS")
        if model:
            self.gemini = model
        groq = keys.get("GROQ_API_KEY") or keys.get("GROQ_API_KEYS")
        if groq:
            self.action({"action": "groq-key", "text": groq})
        if not model and not groq and not keys.get("TELEGRAM_BOT_TOKEN"):
            raise ValueError("No compatible credentials found.")
        return "Settings loaded in memory for this session only."

    def action(self, data):
        action = data.get("action")
        if not isinstance(action, str) or not action:
            raise ValueError("Choose a pad action.")
        if action == "load-settings":
            return self.import_keys(data.get("text"))
        if action == "status":
            return {
                "target": self.desktop.target,
                "worker": self.worker.status,
                "auto": self.worker.auto,
                "profiles": PROFILES,
                "windows": self.desktop.active,
                "groq": bool(self.groq),
            }
        if action == "groq-key":
            key = data.get("text")
            if not isinstance(key, str) or (
                key and not re.fullmatch(r"[A-Za-z0-9_-]{8,512}", key)
            ):
                raise ValueError("Paste a single Groq key.")
            self.groq = key
            return (
                "Groq key set in memory for this session."
                if key
                else "Groq key removed."
            )
        if action == "desktop":
            return self.desktop.control(local_text(data), data.get("target"))
        if action in URLS:
            if not webbrowser.open_new_tab(URLS[action]):
                raise ValueError("No browser found.")
            return "Opened " + action
        if action == "brief":
            self.worker.generate(["brief"])
            webbrowser.open_new_tab(
                (self.worker.outputs / "daily_suggestions.html").as_uri()
            )
            return "Brief saved in Outputs."
        if action in ("lead", "shorts"):
            value = documents.asset(action, local_text(data))
            page = self.out / f"{action}-{time.time_ns()}.html"
            page.write_text(value, encoding="utf-8")
            webbrowser.open_new_tab(page.as_uri())
            return f"Saved {page.name} in Private."
        if action == "clean":
            return documents.batch(self.inbox, self.out)
        if action == "paste":
            self.desktop.interact(data.get("target"), text=local_text(data))
            return "Paste requested. Verify the target document."
        if action == "copy":
            self.desktop.copy(local_text(data))
            return "Copied to the Windows clipboard."
        if action in ("up", "down"):
            self.desktop.interact(
                data.get("target"), scroll=3 if action == "up" else -3
            )
            return "Scroll requested."
        if action in ("push", "pull"):
            if action == "push":
                self.worker.generate(autonomous_daemon.COMMANDS)
            return self.worker.git(push=action == "push")
        if action in ("publish-on", "publish-off"):
            self.worker.publish(action == "publish-on")
            return "Automatic public template sync " + (
                "on" if self.worker.auto else "off"
            )
        if os.name != "nt":
            raise ValueError("Use the Windows launcher for desktop actions.")
        system = Path(os.environ["SystemRoot"]) / "System32"
        if action in APPS:
            subprocess.Popen([str(system / APPS[action])], cwd=system)
            return "Opened " + action
        if action in ("inbox", "outputs", "private"):
            os.startfile(
                {
                    "inbox": self.inbox,
                    "outputs": self.worker.outputs,
                    "private": self.out,
                }[action]
            )
            return "Opened " + action
        if action == "screenshot":
            path = self.out / f"desktop-{time.time_ns()}.png"
            subprocess.run(
                [
                    str(system / "WindowsPowerShell/v1.0/powershell.exe"),
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    CAPTURE,
                ],
                env={**os.environ, "MANAS_CAPTURE": str(path)},
                cwd=system,
                timeout=20,
                creationflags=subprocess.CREATE_NO_WINDOW,
                check=True,
            )
            if not path.exists():
                raise ValueError("Windows could not capture the screen.")
            return f"Saved {path.name} in Private."
        if action == "install-git":
            winget = (
                Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WindowsApps/winget.exe"
            )
            subprocess.Popen(
                [
                    str(winget),
                    "install",
                    "--id",
                    "Git.Git",
                    "--source",
                    "winget",
                    "--exact",
                ],
                creationflags=subprocess.CREATE_NEW_CONSOLE,
                cwd=system,
            )
            return "Review Git for Windows in App Installer. Restart the kit after installation."
        if action == "opensky":
            return launch_opensky()
        if action == "freefall":
            return freefall(local_text(data), self.gemini)
        raise ValueError("Unknown action.")


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *args):
        # Keep dictated text, headers and tokens out of logs.
        return None

    def valid_host(self):
        return self.client_address[0] == self.server.server_address[
            0
        ] and self.headers.get_all("Host") == [self.server.authority]

    def reply(self, status, value, nonce=None):
        body = (
            value.encode() if nonce else json.dumps(value, ensure_ascii=False).encode()
        )
        self.send_response(status)
        self.send_header(
            "Content-Type",
            ("text/html" if nonce else "application/json") + "; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; "
            "connect-src 'self'; style-src 'self' 'unsafe-inline'; base-uri 'none'; "
            f"form-action 'none'; script-src 'nonce-{nonce}'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.valid_host() or self.path != "/":
            return self.reply(403, {"error": "Local pad only."})
        nonce = secrets.token_urlsafe(24)
        page = (HERE / "voice_pad.html").read_text("utf-8")
        self.reply(
            200,
            page.replace("__NONCE__", nonce).replace(
                "__TITLE__", self.server.owner.title
            ),
            nonce,
        )

    def do_POST(self):
        owner = self.server.owner
        recording = self.path == "/whisper"
        if (
            not self.valid_host()
            or self.path not in ("/action", "/whisper")
            or self.headers.get_all("Origin") != ["http://" + self.server.authority]
            or self.headers.get_content_type()
            != ("audio/webm" if recording else "application/json")
            or self.headers.get("Transfer-Encoding")
            or not secrets.compare_digest(
                self.headers.get("X-Owner-Key", "").encode(), owner.token.encode()
            )
        ):
            return self.reply(403, {"error": "Reopen the Windows launcher."})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 1 <= n <= (2097152 if recording else 32768):
                return self.reply(413, {"error": "Request too large."})
            if recording:
                if not owner.busy.acquire(blocking=False):
                    return self.reply(409, {"error": "Another action is running."})
                try:
                    audio = self.rfile.read(n)
                    if len(audio) != n:
                        raise ValueError("Incomplete recording. Try again.")
                    transcript = transcribe_groq(
                        audio, self.headers.get("X-Language"), owner.groq
                    )
                    return self.reply(200, {"result": transcript})
                finally:
                    owner.busy.release()
            request = json.loads(self.rfile.read(n))
            if not isinstance(request, dict):
                return self.reply(400, {"error": "Invalid pad action."})
            if request.get("action") == "stop":
                owner.worker.stopped.set()
                owner.desktop.hide_grid()
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                result = "Stopped. You can close this pad."
            elif request.get("action") == "status":
                result = owner.action(request)
            elif owner.busy.acquire(blocking=False):
                try:
                    result = owner.action(request)
                finally:
                    owner.busy.release()
            else:
                return self.reply(409, {"error": "Another action is running."})
            self.reply(200, {"result": result})
        except (json.JSONDecodeError, RecursionError, UnicodeError):
            self.reply(400, {"error": "Invalid JSON."})
        except ValueError as exc:
            self.reply(400, {"error": str(exc)})
        except (OSError, KeyError, subprocess.SubprocessError):
            self.reply(
                500,
                {
                    "error": "Windows action failed. Check permissions and available apps."
                },
            )


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, owner, port=PORT):
        self.owner = owner
        super().__init__((HOST, port), Handler)
        self.authority = f"{HOST}:{self.server_port}"

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def show_pad(url):
    for name in ("chrome", "edge"):
        executable = windows_input.browser_path(name)
        if executable:
            subprocess.Popen([str(executable), "--app=" + url, "--window-size=510,690"])
            return
    webbrowser.open_new_window(url)


def main():
    if os.name == "nt":
        import ctypes

        # Match Win32 pointer and UIAutomation physical coordinates on scaled displays.
        user = ctypes.WinDLL("user32")
        if hasattr(user, "SetProcessDpiAwarenessContext"):
            user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        else:
            user.SetProcessDPIAware()
    root = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ManasCielOwner"
    owner = Owner(root)
    location = ORIGIN + "/#"
    session = root / "pad.session"
    try:
        server = LocalServer(owner)
    except OSError:
        # Reopen an active session after closing the browser window.
        if session.exists():
            saved = json.loads(session.read_text("utf-8"))

            connection = http.client.HTTPConnection(HOST, PORT, timeout=3)
            if saved.get("origin") != ORIGIN:
                if os.name == "nt":
                    import ctypes

                    ctypes.WinDLL("user32").MessageBoxW(
                        None,
                        "Click Stop kit in the previous voice pad. Then open this launcher again.",
                        "MANAS Voice Pad",
                        0x30,
                    )
                    return
                raise
            connection.request("GET", "/")
            if saved["title"].encode() in connection.getresponse().read(32000):
                show_pad(location + saved["token"])
                return
        raise
    with server:
        session.write_text(
            json.dumps({"token": owner.token, "title": owner.title, "origin": ORIGIN}),
            encoding="utf-8",
        )
        try:
            owner.start()
            show_pad(location + owner.token)
            server.serve_forever()
        finally:
            owner.worker.stopped.set()
            session.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, AttributeError) as exc:
        if os.name != "nt":
            raise
        import ctypes

        ctypes.WinDLL("user32").MessageBoxW(
            None,
            f"The local pad could not start ({type(exc).__name__}). Check write access to "
            "Local AppData and close any other service using port 8765, then reopen the launcher.",
            "MANAS Voice Pad",
            0x10,
        )
