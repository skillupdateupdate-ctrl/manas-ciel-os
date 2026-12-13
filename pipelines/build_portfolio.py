from pathlib import Path

from agents.ops_and_defensive_swarm import OnlineEmpireOps


def build(destination: Path = Path("docs/index.html")) -> Path:
    page = OnlineEmpireOps.landing()
    destination.parent.mkdir(exist_ok=True, parents=True)
    destination.write_text(page, encoding="utf8")
    return destination


if __name__ == "__main__":
    print(build())
