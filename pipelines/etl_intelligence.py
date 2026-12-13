import asyncio
import hashlib
import math
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx
from defusedxml.ElementTree import fromstring

from core.config import bounded
from core.hybrid_rag import HybridRAG
from core.lakehouse import Lakehouse

RSS = "https://feeds.bbci.co.uk/news/technology/rss.xml"
NCBI = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
KEV = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"


class Intelligence:
    def __init__(
        self, rag: HybridRAG, lake: Lakehouse, client: httpx.AsyncClient
    ) -> None:
        self.rag, self.lake, self.client = rag, lake, client

    def save(
        self, kind: str, title: str, source: str, body: str, velocity: float = 0
    ) -> None:
        ident = hashlib.sha256((kind + source + title).encode()).hexdigest()
        self.rag.ingest(source, (title + "\n" + body).encode(), kind)
        self.lake.add("etl_signals", ident, kind, title, source, velocity)

    async def pubmed(
        self,
        term: str = "pharmacology AND (randomized controlled trial[pt] OR meta-analysis[pt])",
    ) -> None:
        async def get(method: str, **params: str) -> httpx.Response:
            r = await self.client.get(
                NCBI + method + ".fcgi", params={"db": "pubmed", **params}
            )
            return r.raise_for_status()

        ids = (
            await get("esearch", term=term, retmode="json", sort="pub date", retmax="6")
        ).json()["esearchresult"]["idlist"]
        if not ids:
            return
        await asyncio.sleep(0.36)
        titles = (await get("esummary", id=",".join(ids), retmode="json")).json()[
            "result"
        ]
        await asyncio.sleep(0.36)
        xml = fromstring(
            bounded((await get("efetch", id=",".join(ids), retmode="xml")).content)
        )
        for article in xml.findall(".//PubmedArticle"):
            pmid = article.findtext(".//PMID")
            abstract = " ".join(
                "".join(a.itertext()) for a in article.findall(".//AbstractText")
            )
            self.save(
                "PubMed",
                titles[pmid]["title"],
                "https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/",
                abstract,
            )

    async def kev(self) -> None:
        items = (
            (await self.client.get(KEV)).raise_for_status().json()["vulnerabilities"]
        )
        for v in sorted(items, key=lambda x: x["dateAdded"], reverse=True)[:10]:
            self.save(
                "KEV",
                v["cveID"] + " · " + v["vulnerabilityName"],
                "https://nvd.nist.gov/vuln/detail/" + v["cveID"],
                v["requiredAction"],
            )

    async def rss(self, url: str = RSS) -> None:
        feed = fromstring(
            bounded((await self.client.get(url)).raise_for_status().content)
        )
        for e in (feed.findall(".//item") + feed.findall(".//{*}entry"))[:30]:
            title = e.findtext("{*}title", "").strip()
            link = e.find("{*}link")
            if not title or link is None:
                continue
            stamp = e.findtext("{*}published") or e.findtext("pubDate")
            age = 24.0
            if stamp:
                try:
                    dt = datetime.fromisoformat(stamp)
                except ValueError:
                    dt = parsedate_to_datetime(stamp)
                age = max(
                    1,
                    (
                        datetime.now(timezone.utc) - dt.astimezone(timezone.utc)
                    ).total_seconds()
                    / 3600,
                )
            views = int(
                next((s.get("views", "0") for s in e.findall(".//{*}statistics")), "0")
            )
            self.save(
                "RSS",
                title,
                link.get("href") or link.text or url,
                e.findtext("description", ""),
                (1 + math.log1p(views) + ("?" in title)) / age,
            )

    async def run(self, url: str = RSS) -> dict[str, str]:
        status = {}
        for fn, args in [(self.pubmed, ()), (self.kev, ()), (self.rss, (url,))]:
            try:
                await fn(*args)
                status[fn.__name__] = "ok"
            except Exception as err:
                status[fn.__name__] = type(err).__name__
        return status
