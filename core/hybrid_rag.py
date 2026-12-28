import hashlib
import io
import ipaddress
import json
import re
import socket
import sqlite3
import threading
from pathlib import Path
from typing import NamedTuple

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer

from core.config import LIMIT, bounded


class Citation(NamedTuple):
    source_id: str
    chunk_index: int
    rrf_score: float
    excerpt: str


def download(url: str) -> bytes:
    u = httpx.URL(url)
    if u.scheme not in ("https", "http") or u.userinfo or u.port not in (None, 80, 443):
        raise ValueError("Invalid URL")
    ip = socket.getaddrinfo(u.host, 443, type=socket.SOCK_STREAM)[0][4][0]
    if not ipaddress.ip_address(ip).is_global:
        raise ValueError("Public addresses only")
    data = bytearray()
    with (
        httpx.Client(trust_env=False) as client,
        client.stream(
            "GET",
            u.copy_with(host=ip),
            headers={"Host": u.host},
            extensions={"sni_hostname": u.host},
            timeout=12,
        ) as r,
    ):
        r.raise_for_status()
        for part in r.iter_bytes(65536):
            data.extend(part)
            if len(data) > LIMIT:
                raise ValueError("Too large")
    return bytes(data)


class Card(NamedTuple):
    subject: str
    question: str
    answer: str
    source: str


REFERENCES = {
    "Pharmacology": "https://www.ncbi.nlm.nih.gov/books/NBK430896/",
    "Pathology": "https://www.ncbi.nlm.nih.gov/books/NBK557627/",
    "Microbiology": "https://www.merckmanuals.com/professional/immunology-allergic-disorders/biology-of-the-immune-system/molecular-components-of-the-immune-system",
}
DECK = tuple(
    Card(subject, q, a, REFERENCES[subject])
    for subject, pairs in {
        "Pharmacology": [
            (
                "Which conversion is blocked by ACE inhibitors?",
                "Angiotensin I to angiotensin II.",
            ),
            (
                "Why can ACE inhibitors cause dry cough?",
                "Reduced bradykinin breakdown irritates the airways.",
            ),
            (
                "What happens to aldosterone secretion during ACE inhibition?",
                "It decreases as angiotensin II falls.",
            ),
            (
                "Which potassium disturbance can occur with ACE inhibitors?",
                "Hyperkalemia from reduced aldosterone activity.",
            ),
            (
                "Which glomerular arteriole preferentially dilates with ACE inhibition?",
                "The efferent arteriole. Intraglomerular pressure falls.",
            ),
        ],
        "Pathology": [
            (
                "Which necrosis pattern follows most myocardial infarctions?",
                "Coagulative necrosis. Cell outlines initially persist.",
            ),
            (
                "Which necrosis pattern follows cerebral infarction?",
                "Liquefactive necrosis due to enzymatic tissue digestion.",
            ),
            (
                "Which necrosis has a cheese-like appearance in tuberculosis?",
                "Caseous necrosis.",
            ),
            (
                "Which necrosis accompanies pancreatic enzyme injury to adipose tissue?",
                "Fat necrosis with saponification.",
            ),
            (
                "Which necrosis pattern produces bright pink deposits in vessel walls?",
                "Fibrinoid necrosis.",
            ),
        ],
        "Microbiology": [
            (
                "Which antibody typically appears first in a primary response?",
                "IgM, usually a pentamer in circulation.",
            ),
            (
                "Which antibody class normally crosses the placenta?",
                "IgG provides passive immunity to the fetus.",
            ),
            (
                "Which immunoglobulin predominates in mucosal secretions?",
                "Secretory IgA, usually a dimer.",
            ),
            (
                "Which antibody class mediates immediate allergic hypersensitivity?",
                "IgE bound to mast cells and basophils.",
            ),
            (
                "Which immunoglobulin has a delta heavy chain?",
                "IgD, a surface receptor on naive B cells.",
            ),
        ],
    }.items()
    for q, a in pairs
)


CATALOG = json.loads(
    (Path(__file__).resolve().parents[1] / "data/nodes_110_master.json").read_text(
        "utf8"
    )
)


class HybridRAG:
    def __init__(
        self,
        path: str = "data/memory.db",
        size: int = 800,
        overlap: int = 100,
        *,
        seed: bool = True,
    ) -> None:
        if not 0 <= overlap < size:
            raise ValueError("Invalid overlap")
        self.size, self.overlap = size, overlap
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.executescript("""PRAGMA journal_mode=WAL;
  CREATE TABLE IF NOT EXISTS docs(hash TEXT PRIMARY KEY,source TEXT,domain TEXT,stamp DEFAULT CURRENT_TIMESTAMP);
  CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5(doc UNINDEXED,idx UNINDEXED,body);
  CREATE TABLE IF NOT EXISTS nodes(label TEXT PRIMARY KEY);
  CREATE TABLE IF NOT EXISTS edges(a TEXT,relation TEXT,b TEXT,PRIMARY KEY(a,relation,b));""")
        self.version = -1
        if seed:
            self._retire_previous_guides()
            for key, node in CATALOG.items():
                label = f"Node {key} · {node['title']}"
                self.ingest(label, (" ".join(node.values())).encode(), node["category"])
            for i, card in enumerate(DECK, 1):
                source = f"MBBS-{i:02d} · {card.subject}"
                self.ingest(
                    source,
                    f"{card.subject}\nQ. {card.question}\nA. {card.answer}\nReference {card.source}".encode(),
                    card.subject,
                )
                self.link(source, "verified against", card.source)

    def _retire_previous_guides(self) -> None:
        previous = json.loads(
            Path(__file__).with_name("previous_nodes.json").read_text("utf8")
        )
        with self.lock, self.db:
            for index, digest in enumerate(previous):
                i = index % 110 + 1
                found = self.db.execute(
                    "SELECT source,domain FROM docs WHERE hash=?", (digest,)
                ).fetchone()
                if not found or not found[0].startswith(f"Node {i:03} · "):
                    continue
                source, domain = found
                self.db.execute("DELETE FROM chunks WHERE doc=?", (digest,))
                self.db.execute("DELETE FROM docs WHERE hash=?", (digest,))
                self.db.execute(
                    "DELETE FROM edges WHERE a=? AND relation='contains' AND b=?",
                    (domain, source),
                )
                for label in (source, domain):
                    self.db.execute(
                        "DELETE FROM nodes WHERE label=? AND NOT EXISTS (SELECT 1 FROM edges WHERE a=? OR b=?)",
                        (label, label, label),
                    )

    def link(self, a: str, relation: str, b: str) -> None:
        with self.lock, self.db:
            self.db.executemany("INSERT OR IGNORE INTO nodes VALUES (?)", [(a,), (b,)])
            self.db.execute(
                "INSERT OR IGNORE INTO edges VALUES (?,?,?)", (a, relation, b)
            )

    def ingest(
        self, source: str, data: bytes | None = None, domain: str = "notes"
    ) -> int:
        web = source.startswith(("http://", "https://"))
        if data is None:
            if web:
                data = download(source)
            else:
                with open(source, "rb") as f:
                    data = f.read(LIMIT + 1)
        bounded(data)
        if data.startswith(b"%PDF") or source.lower().endswith(".pdf"):
            pdf = PdfReader(io.BytesIO(data))
            if len(pdf.pages) > 500:
                raise ValueError("Split large PDF")
            text = "\n\n".join(p.extract_text() or "" for p in pdf.pages)
        else:
            text = data.decode("utf-8-sig")
            if source.endswith(".json"):
                text = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
            elif web:
                text = BeautifulSoup(text, "html.parser").get_text("\n", strip=True)
        text = text.strip()
        if not text or len(text) > 3000000:
            raise ValueError("Need 1 to 3,000,000 characters of extractable text")
        digest = hashlib.sha256(text.encode()).hexdigest()
        with self.lock, self.db:
            if not self.db.execute(
                "INSERT OR IGNORE INTO docs(hash,source,domain) VALUES (?,?,?)",
                (digest, source, domain),
            ).rowcount:
                return 0
            start = n = 0
            while start < len(text):
                end = min(start + self.size, len(text))
                if end < len(text):
                    low = start + max(self.size // 2, self.overlap + 1)
                    for sep in ("\n\n", "\n", ". ", " "):
                        cut = text.rfind(sep, low, end)
                        if cut >= low:
                            end = cut + len(sep)
                            break
                self.db.execute(
                    "INSERT INTO chunks VALUES (?,?,?)", (digest, n, text[start:end])
                )
                n += 1
                if end == len(text):
                    break
                start = end - self.overlap
            self.db.executemany(
                "INSERT OR IGNORE INTO nodes VALUES (?)", [(domain,), (source,)]
            )
            self.db.execute(
                "INSERT OR IGNORE INTO edges VALUES (?,?,?)",
                (domain, "contains", source),
            )
            return n

    def count(self) -> int:
        with self.lock:
            return self.db.execute("SELECT count(*) FROM chunks").fetchone()[0]

    def ranks(
        self, q: str, k: int = 60, domain: str | None = None
    ) -> list[tuple[Citation, int | None, int | None]]:
        terms = re.findall(r"[\wఀ-౿]+", q)[:32]
        if not terms or k < 1:
            return []
        with self.lock:
            version = self.count()
            if not version:
                return []
            if version != self.version:
                self.rows = self.db.execute(
                    "SELECT c.rowid,d.source,c.idx,c.body,d.domain FROM chunks c JOIN docs d ON c.doc=d.hash ORDER BY c.rowid DESC LIMIT 3000"
                ).fetchall()
                self.tf = TfidfVectorizer(
                    analyzer="char_wb", ngram_range=(3, 4), max_features=25000
                )
                self.matrix = self.tf.fit_transform([r[3] for r in self.rows])
                self.version = version
            scores = (self.matrix @ self.tf.transform([q]).T).toarray().ravel()
            rows = {r[0]: r for r in self.rows if domain is None or r[4] == domain}
            vec = [
                self.rows[i][0]
                for i in (-scores).argsort()
                if scores[i] > 0 and self.rows[i][0] in rows
            ][:100]
            lex = []
            for i, src, idx, body, tag in self.db.execute(
                "SELECT c.rowid,d.source,c.idx,c.body,d.domain FROM chunks c JOIN docs d ON d.hash=c.doc WHERE chunks MATCH ? AND (? IS NULL OR d.domain=?) ORDER BY bm25(chunks) LIMIT 100",
                (" OR ".join('"' + t + '"' for t in terms), domain, domain),
            ):
                rows[i] = (i, src, idx, body, tag)
                lex.append(i)
            a, b = ({x: r for r, x in enumerate(ls, 1)} for ls in (lex, vec))
            result = [
                (
                    Citation(
                        rows[i][1],
                        int(rows[i][2]),
                        sum(1 / (k + d[i]) for d in (a, b) if i in d),
                        rows[i][3],
                    ),
                    a.get(i),
                    b.get(i),
                )
                for i in a.keys() | b.keys()
            ]
            return sorted(
                result,
                key=lambda x: (-x[0].rrf_score, x[0].source_id, x[0].chunk_index),
            )

    def search(self, q: str, n: int = 5, domain: str | None = None) -> list[Citation]:
        return [c for c, _, _ in self.ranks(q, domain=domain)[:n]]
