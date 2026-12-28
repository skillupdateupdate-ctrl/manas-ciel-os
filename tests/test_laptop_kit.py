"""The laptop package must also run unpacked, without the web app environment."""

import http.client
import io
import json
import os
import shutil
import subprocess
import sys
import threading
from zipfile import ZipFile

import pytest
from docx import Document

from core.laptop_export import FILES, kit_zip
from laptop_kit import autonomous_daemon as daemon
from laptop_kit import documents
from laptop_kit import laptop_voice_bridge as bridge


def test_zip_is_reproducible_and_standalone(tmp_path):
    content = kit_zip()
    assert content == kit_zip()
    with ZipFile(io.BytesIO(content)) as archive:
        assert archive.testzip() is None
        assert sorted(archive.namelist()) == sorted(
            "laptop_kit/" + name for name in FILES
        )
        for name in FILES:
            if name.endswith(".bat"):
                assert b"\r\n" in archive.read("laptop_kit/" + name)
        archive.extractall(tmp_path)
    kit = tmp_path / "laptop_kit"
    subprocess.run(
        [
            sys.executable,
            "-E",
            "-S",
            "-c",
            "import laptop_voice_bridge as b; assert b.PORT == 8765",
        ],
        cwd=kit,
        check=True,
    )
    assert "te-IN" in (kit / "README.md").read_text("utf-8")
    assert "SpeechRecognition" in (kit / "voice_pad.html").read_text("utf-8")


def test_private_batch(tmp_path):
    owner = bridge.Owner(tmp_path)
    sample = owner.inbox / "notes.csv"
    value = " name , count\n తెలుగు , 003\nతెలుగు,003\n,\na,<b>,extra\n"
    sample.write_text(value, encoding="utf-8")
    assert "Saved 1" in owner.action({"action": "clean"})
    assert sample.read_text("utf-8") == value
    result = "\n".join(p.text for p in Document(owner.out / "notes.docx").paragraphs)
    assert result.count("తెలుగు") == 1 and "003" in result and "<b>" in result
    assert all(x in result for x in ("duplicates 1", "uneven 1", "blank 1"))
    (owner.inbox / "invalid.csv").write_bytes(b"\xff")
    assert "1 skipped" in owner.action({"action": "clean"})


def test_untrusted_text_and_actions(tmp_path):
    assert "&lt;script&gt;" in documents.asset("lead", "<script>alert(1)</script>")
    assert bridge.local_text({"text": "line\r\nsecond"}) == "line second"
    owner = bridge.Owner(tmp_path)
    for action in ("cmd.exe", "../screenshot", "https://example.org", [], None):
        with pytest.raises(ValueError):
            owner.action({"action": action})
    with pytest.raises(ValueError):
        owner.action({"action": "paste", "text": "hello", "target": []})


@pytest.fixture()
def local(tmp_path):
    owner = bridge.Owner(tmp_path)
    with bridge.LocalServer(owner, 0) as server:
        thread = threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.01}
        )
        thread.start()
        try:
            yield owner, server
        finally:
            server.shutdown()
            thread.join()


def test_loopback_access_controls(local):
    owner, server = local
    assert server.server_address[0] == "127.0.0.1"

    def request(path="/action", body=b'{"action":"status"}', **kwargs):
        conn = http.client.HTTPConnection("localhost", server.server_port, timeout=4)
        headers = {
            "X-Owner-Key": owner.token,
            "Origin": "http://" + server.authority,
            "Content-Type": "application/json",
            **kwargs,
        }
        conn.request("POST" if body else "GET", path, body=body, headers=headers)
        res = conn.getresponse()
        content = res.read()
        conn.close()
        return res, content

    pad, body = request("/", None)
    assert pad.status == 200 and owner.token.encode() not in body
    assert b"__NONCE__" not in body and "frame-ancestors 'none'" in pad.getheader(
        "Content-Security-Policy"
    )
    assert request("/", None, Host="rebound.example")[0].status == 403
    for changes in (
        {"Origin": "null"},
        {"Origin": "https://example.org"},
        {"X-Owner-Key": ""},
        {"X-Owner-Key": "fake"},
        {"Host": "localhost"},
        {"Host": f"127.0.0.1:{server.server_port}"},
        {"Content-Type": "text/plain"},
    ):
        assert request(**changes)[0].status == 403
    assert request("/run")[0].status == 403
    assert request(body=b"[" * 1000)[0].status == 400
    assert request(body=b"a" * 33000)[0].status == 413
    assert request(body=b'{"action":"shell"}')[0].status == 400
    status, content = request()
    assert status.status == 200 and "worker" in json.loads(content)["result"]


def test_restricted_github_queue_and_idempotence(tmp_path, monkeypatch):
    captured = []
    jobs = [
        {"id": "a1", "action": "lead"},
        {"id": "a2", "action": "shorts"},
        {"id": "bad", "action": "screenshot"},
        {"id": "bad", "action": "push"},
        {"id": "bad", "action": "brief", "text": "private"},
        {"id": "../key", "action": "brief"},
        {"id": 4, "action": "paste"},
        {"id": "bad", "action": ["brief"]},
        None,
        {},
    ]
    monkeypatch.setattr(daemon, "fetch_json", lambda url: jobs)
    monkeypatch.setattr(daemon, "sync", lambda *args: captured.append(args))
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    worker = daemon.Worker(tmp_path)
    worker.tick()
    assert sorted(p.name for p in worker.outputs.iterdir()) == [
        "daily_suggestions.html",
        "lead.html",
        "shorts.html",
    ]
    assert worker.state["done"] == ["gh-a1", "gh-a2"]
    assert not captured
    worker.publish(True)
    worker.tick()
    assert len(captured) == 1
    new = daemon.Worker(tmp_path)
    new.tick()
    assert "0 new" in new.status and len(captured) == 1


def test_telegram_rejects_forwarded_stale_group_and_wrong_sender():
    msg = {
        "date": 99,
        "chat": {"type": "private", "id": 7},
        "from": {"id": 7},
        "text": "/brief",
    }
    assert daemon.telegram_job(msg, "7", 100) == "brief"
    assert daemon.telegram_job(msg, "8", 100) is None
    assert daemon.telegram_job(msg, "", 100) is None
    assert daemon.telegram_job(msg, "7", 1100) is None
    for change in (
        {"forward_origin": {}},
        {"chat": {"type": "group", "id": 7}},
        {"from": {"id": 8}},
        {"text": "/brief more"},
        {"text": "/paste"},
        {"text": "/screenshot"},
        {"text": "/git"},
        {"text": "/cmd"},
    ):
        assert daemon.telegram_job({**msg, **change}, "7", 100) is None


def test_worker_keeps_local_brief_on_network_error(tmp_path, monkeypatch):
    def offline(_):
        raise OSError("offline")

    monkeypatch.setattr(daemon, "fetch_json", offline)
    worker = daemon.Worker(tmp_path)
    worker.tick()
    assert (worker.outputs / "daily_suggestions.html").exists()
    assert "retrying GitHub" in worker.status


@pytest.mark.skipif(not shutil.which("git"), reason="Git unavailable")
def test_push_uses_public_templates_only(tmp_path, monkeypatch):
    def git(path, *args):
        return subprocess.check_output(
            ["git", "-C", str(path), *args], text=True
        ).strip()

    # A throwaway repository exercises the actual Git path without network access.
    git(tmp_path, "init", "-b", "main", "seed")
    seed = tmp_path / "seed"
    git(
        seed,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=noreply@localhost",
        "commit",
        "--allow-empty",
        "-m",
        "seed",
    )
    git(tmp_path, "clone", "--bare", "seed", "origin.git")
    bare = tmp_path / "origin.git"
    monkeypatch.setattr(daemon, "ORIGIN", os.fspath(bare))
    worker = daemon.Worker(tmp_path)
    worker.generate(["brief", "shorts"])
    (worker.outputs / "shorts.html").write_text("private content", encoding="utf-8")
    worker.git(False)
    mirror = tmp_path / "public-mirror"
    (mirror / "secret").write_text("private content", encoding="utf-8")
    git(mirror, "add", "secret")
    worker.git(True)
    assert git(bare, "ls-tree", "-r", "--name-only", "main").splitlines() == [
        "outputs/owner/daily_suggestions.html",
        "outputs/owner/shorts.html",
    ]
    assert "private content" not in git(bare, "show", "main:outputs/owner/shorts.html")
    assert "already current" in worker.git(True)


def test_local_settings_do_not_leave_memory(tmp_path):
    import secrets

    owner = bridge.Owner(tmp_path)
    marker = secrets.token_urlsafe(30)
    raw = "GEMINI_API_KEYS=" + marker + ",ignored"
    result = owner.action({"action": "load-settings", "text": raw})
    assert owner.gemini == marker
    assert marker not in result + json.dumps(owner.action({"action": "status"}))
    assert all(
        marker.encode() not in f.read_bytes()
        for f in tmp_path.rglob("*")
        if f.is_file()
    )
    with pytest.raises(ValueError):
        owner.action({"action": "load-settings", "text": "TELEGRAM_CHAT_ID=-3"})


def test_paste_revalidates_focus_and_never_presses_enter(monkeypatch):
    desktop = bridge.windows_input.Desktop("pad")
    desktop.target, desktop.pad = (45, 300, "winword.exe"), 60
    changed = []
    sent = []
    monkeypatch.setattr(
        desktop, "current", lambda: 45 if changed else 60, raising=False
    )
    monkeypatch.setattr(desktop, "_is_pad", lambda hwnd: hwnd == 60)
    monkeypatch.setattr(desktop, "_identity", lambda hwnd: desktop.target)
    monkeypatch.setattr(desktop, "copy", lambda text: 11)
    monkeypatch.setattr(desktop, "sequence", lambda: 11, raising=False)
    monkeypatch.setattr(desktop, "change", changed.append, raising=False)

    def capture(count, events, _):
        sent.extend((e.data.keyboard.vk, e.data.keyboard.flags) for e in events)
        return count

    monkeypatch.setattr(desktop, "send", capture, raising=False)
    with pytest.raises(ValueError):
        desktop.interact([44, 301, "winword.exe"], text="hello")
    assert not (changed or sent)
    desktop.interact(list(desktop.target), text="తెలుగు")
    assert changed == [45] and sent == [(17, 0), (86, 0), (86, 2), (17, 2)]
    changed.clear()
    monkeypatch.setattr(desktop, "sequence", lambda: 99)
    with pytest.raises(ValueError):
        desktop.interact(list(desktop.target), text="hello")
    assert len(sent) == 4
