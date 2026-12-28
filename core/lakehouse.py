import threading
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import duckdb

SCHEMA = {
    "run_events": """run_id VARCHAR, seq INTEGER, role VARCHAR, from_role VARCHAR, action VARCHAR,
        passed BOOLEAN, elapsed_ms DOUBLE, progress INTEGER, PRIMARY KEY(run_id,seq)""",
    "module_performance": """run_id VARCHAR PRIMARY KEY, category VARCHAR, module VARCHAR,
        passed BOOLEAN, steps INTEGER, elapsed_ms DOUBLE, replies INTEGER DEFAULT 0,
        conversions INTEGER DEFAULT 0, estimated_inr DECIMAL(18,2) DEFAULT 0,
        received_inr DECIMAL(18,2) DEFAULT 0, cost_inr DECIMAL(18,2) DEFAULT 0,
        measured BOOLEAN DEFAULT false""",
    "paused_modules": "category VARCHAR, module VARCHAR, PRIMARY KEY(category,module)",
    "sales_cases": """case_id VARCHAR PRIMARY KEY, alias VARCHAR, segment VARCHAR, score INTEGER,
        channel VARCHAR, run_id VARCHAR UNIQUE, payload VARCHAR, approved BOOLEAN DEFAULT false,
        stage VARCHAR DEFAULT 'New', replied BOOLEAN DEFAULT false, invoice VARCHAR UNIQUE,
        currency VARCHAR, amount DECIMAL(16,2), fx DECIMAL(16,6), opted_out BOOLEAN DEFAULT false""",
    "agent_runs": "goal_hash VARCHAR, trace VARCHAR, score INTEGER, retries INTEGER, latency_ms DOUBLE",
    "etl_signals": "id VARCHAR PRIMARY KEY, kind VARCHAR,title VARCHAR,source VARCHAR,velocity DOUBLE",
    "content_metrics": "title VARCHAR,score DOUBLE,seconds DOUBLE",
    "online_revenue": "ref VARCHAR PRIMARY KEY,client VARCHAR,service VARCHAR,platform VARCHAR,currency VARCHAR,gross DECIMAL(18,2),fees DECIMAL(18,2),costs DECIMAL(18,2),fx DECIMAL(18,8),net_inr DECIMAL(18,2),net_usd DECIMAL(18,2)",
    "business_ledger": "channel VARCHAR,amount DECIMAL(16,2),ref VARCHAR UNIQUE",
    "clinical_audits": "event VARCHAR,details VARCHAR",
    "telemetry": "provider VARCHAR,status VARCHAR,tokens INTEGER,latency_ms DOUBLE",
}


class Lakehouse:
    def __init__(self, path: str = "data/lakehouse.duckdb") -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = duckdb.connect(str(path))
        self.query("SET memory_limit='200MB'")
        self.query("SET threads=2")
        self.query("CREATE TABLE IF NOT EXISTS migrations(version INTEGER PRIMARY KEY)")
        for name, columns in SCHEMA.items():
            self.query(f"CREATE TABLE IF NOT EXISTS {name} ({columns})")
            self.query(
                f"ALTER TABLE {name} ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT current_timestamp"
            )
        self.query("INSERT OR IGNORE INTO migrations VALUES (1),(2),(3)")

    def query(self, sql: str, args: tuple = ()) -> list[tuple]:
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def add(self, name: str, *values: Any) -> None:
        if name not in SCHEMA:
            raise ValueError("Unknown table")
        verb = (
            "INSERT OR IGNORE"
            if name in ("etl_signals", "business_ledger")
            else "INSERT"
        )
        self.query(
            f"{verb} INTO {name} VALUES ({','.join('?' for _ in values)},default)",
            values,
        )

    def parquet(self, name: str, path: str, restore: bool = False) -> None:
        if name not in SCHEMA:
            raise ValueError("Unknown table")
        if restore:
            self.query(
                f"INSERT INTO {name} BY NAME SELECT * FROM read_parquet(?)", (path,)
            )
        else:
            self.query(f"COPY {name} TO ? (FORMAT parquet)", (path,))

    def close(self) -> None:
        with self.lock:
            self.db.close()

    @contextmanager
    def transaction(self):
        with self.lock:
            self.query("BEGIN")
            try:
                yield
                self.query("COMMIT")
            except BaseException:
                self.query("ROLLBACK")
                raise

    def paused(self, category, module):
        return bool(
            self.query(
                "SELECT 1 FROM paused_modules WHERE category=? AND module=?",
                (category, module),
            )
        )

    def pause(self, category, module, paused=True):
        if category not in ("Content", "Outreach", "Micro-tools") or not module.strip():
            raise ValueError("Choose a tracked workflow.")
        self.query(
            "INSERT OR IGNORE INTO paused_modules(category,module) VALUES (?,?)"
            if paused
            else "DELETE FROM paused_modules WHERE category=? AND module=?",
            (category, module),
        )

    def save_run(self, run_id, category, module, events, passed):
        with self.transaction():
            self.query(
                """INSERT INTO module_performance(run_id,category,module,passed,steps,elapsed_ms)
                          VALUES (?,?,?,?,?,?)""",
                (
                    run_id,
                    category,
                    module,
                    passed,
                    len(events),
                    sum(e[3] for e in events),
                ),
            )
            self.db.executemany(
                "INSERT INTO run_events VALUES (?,?,?,?,?,?,?,?,default)",
                [
                    (run_id, i + 1, e[0], events[i - 1][0] if i else "Start", *e[1:])
                    for i, e in enumerate(events)
                ],
            )

    def traces(self, limit=30):
        return self.query(
            "SELECT run_id,category,module,passed,created_at FROM module_performance ORDER BY created_at DESC,run_id LIMIT ?",
            (limit,),
        )

    def replay(self, run_id=None):
        if run_id is None:
            last = self.traces(1)
            if not last:
                return []
            run_id = last[0][0]
        return [
            dict(
                zip(
                    ("seq", "role", "from_role", "action", "passed", "ms", "progress"),
                    row,
                )
            )
            for row in self.query(
                """SELECT seq,role,from_role,action,passed,elapsed_ms,progress
                FROM run_events WHERE run_id=? ORDER BY seq""",
                (run_id,),
            )
        ]

    def outcome(
        self, run_id, replies=0, conversions=0, estimated=0, received=0, cost=0
    ):
        """Replace the snapshot. Re-saving a form must never duplicate sales."""
        if any(
            type(v) is not int or not 0 <= v <= 10**7 for v in (replies, conversions)
        ):
            raise ValueError("Use nonnegative whole counts.")
        try:
            amounts = [
                Decimal(str(x)).quantize(Decimal(".01"))
                for x in (estimated, received, cost)
            ]
        except (ValueError, InvalidOperation) as exc:
            raise ValueError("Invalid amount.") from exc
        if any(not a.is_finite() or a < 0 or a >= 10**16 for a in amounts):
            raise ValueError("Enter finite nonnegative INR amounts.")
        updated = self.query(
            """UPDATE module_performance SET replies=?, conversions=?, estimated_inr=?,
            received_inr=?, cost_inr=?, measured=true WHERE run_id=? AND passed AND category IN
            ('Content','Micro-tools','Outreach') AND NOT EXISTS (SELECT 1 FROM sales_cases WHERE run_id=?)
            RETURNING run_id""",
            (replies, conversions, *amounts, run_id, run_id),
        )
        if not updated:
            raise ValueError("Choose a passed run. Record sales cases in the CRM.")

    def leaderboard(self):
        rows = self.query("""SELECT p.category,p.module,count(*),round(100*avg(p.passed::INT),1),
          sum(replies), sum(conversions),sum(estimated_inr),round(sum(elapsed_ms)/sum(steps),3),
          count(*) FILTER (WHERE measured),sum(received_inr),sum(cost_inr),count(m.module)>0
          FROM module_performance p LEFT JOIN paused_modules m USING(category,module)
          WHERE p.category IN ('Content','Outreach','Micro-tools')
          GROUP BY p.category,p.module ORDER BY sum(received_inr-cost_inr) DESC,
          sum(conversions) DESC, sum(replies) DESC, avg(p.passed::INT) DESC,p.module""")
        return [
            dict(
                category=c,
                module=m,
                runs=n,
                pass_rate=rate,
                replies=r,
                conversions=x,
                estimated_inr=est,
                avg_step_ms=ms,
                measured=observed,
                received_inr=paid,
                cost_inr=cost,
                net_inr=paid - cost,
                roi_pct=round((paid - cost) * 100 / cost, 1) if cost else None,
                paused=paused,
            )
            for c, m, n, rate, r, x, est, ms, observed, paid, cost, paused in rows
        ]
