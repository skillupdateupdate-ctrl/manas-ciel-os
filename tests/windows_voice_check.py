"""Native smoke checks for the released ZIP on a disposable Windows runner."""

import ctypes
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from zipfile import ZipFile


def smoke(root):
    with ZipFile("docs/laptop-kit.zip") as package:
        package.extractall(root)
    kit = root / "laptop_kit"
    sys.path.insert(0, str(kit))
    import laptop_voice_bridge as bridge
    import windows_input as native

    # Exercise the TEMP branch without starting a browser, installing Python
    # or changing the runner's actual desktop.
    launcher = kit / "START_VOICE_LAPTOP.bat"
    source = launcher.read_text("ascii")
    test_batch = source.split('start "" "%MANAS_DESKTOP%')[0]
    assert test_batch != source
    launcher.write_text(test_batch + "exit /b 0\n:failed\nexit /b 1\n", "ascii")
    subprocess.run(
        ["cmd.exe", "/d", "/c", launcher.name],
        env={
            **os.environ,
            "USERPROFILE": str(root),
            "TEMP": str(root),
            "TMP": str(root),
        },
        cwd=kit,
        timeout=30,
        check=True,
    )
    dest = root / "Desktop/ManasVoiceKit"
    assert (dest / "voice_pad.html").read_bytes() == (
        kit / "voice_pad.html"
    ).read_bytes()
    print("TEMP folder staging passed")
    owner = bridge.Owner(root / "local")
    assert owner.desktop.active
    assert native.parse_command("ఓపెన్ క్రోమ్") == ("open", "chrome")
    with bridge.LocalServer(owner) as server:
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            assert server.authority == "localhost:8765"
            client = http.client.HTTPConnection(server.authority, timeout=5)
            client.request(
                "POST",
                "/action",
                json.dumps({"action": "status"}),
                {
                    "X-Owner-Key": owner.token,
                    "Origin": bridge.ORIGIN,
                    "Content-Type": "application/json",
                },
            )
            assert json.loads(client.getresponse().read())["result"]["windows"]
            client.close()
        finally:
            server.shutdown()
            server_thread.join(3)
    print("Windows localhost session passed")
    # The native overlay must start and release all its HWNDs. No clicks or
    # system keystrokes are injected into a CI desktop.
    stop, ready = threading.Event(), threading.Event()
    thread = threading.Thread(
        target=native.overlay, args=((0, 0, 800, 600), stop, ready), daemon=True
    )
    thread.start()
    try:
        assert ready.wait(5)
        ps = (
            Path(os.environ["SystemRoot"])
            / "System32/WindowsPowerShell/v1.0/powershell.exe"
        )
        # Check that the actual lookup script loads both UIA assemblies and
        # searches the test window without executing dictated text.
        find = ctypes.windll.user32.FindWindowW
        find.restype = ctypes.c_void_p
        handle = find("STATIC", "6")
        assert handle
        subprocess.run(
            [
                str(ps),
                "-NoProfile",
                "-NonInteractive",
                "-STA",
                "-Command",
                native.LOOKUP,
            ],
            env={**os.environ, "MANAS_HWND": str(handle), "MANAS_LABEL": "No match"},
            timeout=15,
            check=True,
        )
        working = int(
            subprocess.check_output(
                [
                    str(ps),
                    "-NoProfile",
                    "-Command",
                    f"(Get-Process -Id {os.getpid()}).WorkingSet64",
                ],
                timeout=15,
            )
        )
        print(
            f"Bridge process with native grid open: {working / 1e6:.2f} MB (browser and separate PowerShell process excluded)"
        )
        assert working < 50_000_000
    finally:
        stop.set()
        thread.join(3)
    assert not thread.is_alive()
    print("Native overlay and UIAutomation lookup completed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        smoke(Path(folder))
