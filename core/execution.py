"""Time real work, retain labels only, and fail closed on incomplete runs."""

from contextlib import contextmanager
from dataclasses import dataclass
from time import perf_counter_ns
from uuid import uuid4

ROLES = (
    "Planner",
    "Researcher",
    "Builder/Coder",
    "Integrator",
    "Verifier/Tester",
    "Reviewer",
)


def all_pass(events):
    # A successful rebuild replaces superseded checks. Never reuse an earlier
    # verifier's verdict on a more recent draft.
    last = {}
    for role, _, ok, *_ in events:
        index = ROLES.index(role)
        last = {k: v for k, v in last.items() if k < index}
        last[index] = ok
    return len(last) == len(ROLES) and all(last.values())


@dataclass
class Step:
    label: str
    passed: bool = False

    def check(self, condition, issue=""):
        self.passed = bool(condition)
        if not self.passed and issue:
            self.label = issue
        return self.passed


class WorkflowPaused(ValueError):
    """A paused workflow does not count as a run."""


class Run:
    def __init__(self, lake, category, module):
        self.lake = lake
        self.category = category
        self.module = module
        self.id = uuid4().hex
        self.events = []
        self.passed = False

    def __enter__(self):
        if self.lake and self.lake.paused(self.category, self.module):
            raise WorkflowPaused(
                "Workflow paused. Resume it on the Command center leaderboard."
            )
        return self

    @contextmanager
    def step(self, number, label):
        role = ROLES[number - 1]
        check = Step(label)
        start = perf_counter_ns()
        try:
            yield check
        except BaseException:
            check.passed = False
            check.label = label + " · interrupted"
            raise
        finally:
            elapsed = (perf_counter_ns() - start) / 1e6
            self.events.append(
                (
                    role,
                    check.label,
                    check.passed,
                    elapsed,
                    round(100 * number / len(ROLES)),
                )
            )

    def __exit__(self, exc, *args):
        self.passed = exc is None and all_pass(self.events)
        if self.lake and self.events and not isinstance(exc, WorkflowPaused):
            self.lake.save_run(
                self.id, self.category, self.module, self.events, self.passed
            )
