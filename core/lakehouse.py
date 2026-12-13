import threading
from pathlib import Path
from typing import Any

import duckdb

SCHEMA = {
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
        self.query("INSERT OR IGNORE INTO migrations VALUES (1),(2)")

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
