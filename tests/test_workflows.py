from pathlib import Path

import yaml


def test_actions_workflows_parse() -> None:
    base = Path(__file__).resolve().parents[1] / ".github/workflows"
    for name, events in (
        ("ci", {"push", "pull_request"}),
        ("autonomous_daily_autopilot", {"schedule", "workflow_dispatch"}),
    ):
        config = yaml.load(
            (base / f"{name}.yml").read_text("utf8"), Loader=yaml.BaseLoader
        )
        assert set(config["on"]) == events
        for job in config["jobs"].values():
            commands = [step["run"] for step in job["steps"] if "run" in step]
            assert all(isinstance(cmd, str) for cmd in commands)
            assert any(
                "pip install --only-binary=:all: -r requirements.txt" in cmd
                for cmd in commands
            )
