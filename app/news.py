"""Research news: PubMed papers and news-RSS headlines, cached in SQLite.

Nothing is invented: if a feed fails, stale cache is served (flagged) or the list is empty with status "unavailable".
"""
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

TTL = 6 * 3600
UA = "umt-hub/1.0 (SEATRU research dashboard)"
TOPIC = '("sea turtle"[Title/Abstract] OR "marine turtle"[Title/Abstract] OR "Chelonia mydas"[Title/Abstract] OR "green turtle"[Title/Abstract])'
FOCUS = '(genom*[Title/Abstract] OR genetic*[Title/Abstract] OR conservation[Title/Abstract] OR population[Title/Abstract])'
MY = '(Malaysia[Title/Abstract] OR Terengganu[Title/Abstract] OR Sabah[Title/Abstract] OR Sarawak[Title/Abstract] OR Redang[Title/Abstract] OR "South China Sea"[Title/Abstract])'
QUERIES = {
    ("papers", "global"): f"{TOPIC} AND {FOCUS}",
    ("papers", "malaysia"): f"{TOPIC} AND {MY}",
    ("headlines", "global"): ("sea turtle research OR \"sea turtles\" genetics OR \"sea turtle\" scientists when:120d", "en-US", "US", "US:en"),
    ("headlines", "malaysia"): ("penyu OR \"sea turtle\" Malaysia research OR penyelidikan when:365d", "en-MY", "MY", "MY:en"),
}
TURTLE = re.compile(r"turtle|penyu|chelon|eretmochelys|caretta|dermochelys|lepidochelys", re.I)
RESEARCHY = re.compile(r"research|study|studies|scientist|genom|dna|genetic|satellite|tracking|tagged|conservation|universit|kajian|penyelidik|survey|biolog|population|nesting|hatchling", re.I)


def http_get(url, timeout=8, limit=1_500_000):
    if not url.startswith("https://"):
        raise ValueError("https only")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("response too large")
    return data


def safe_url(u):
    return u if isinstance(u, str) and re.match(r"^https?://", u) else ""


def fetch_papers(scope, get=http_get):
    q = QUERIES[("papers", scope)]
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
    ids = json.loads(get(base + "esearch.fcgi?" + urllib.parse.urlencode(dict(db="pubmed", term=q, retmax=10, sort="pub_date", retmode="json"))))["esearchresult"]["idlist"]
    if not ids:
        return []
    res = json.loads(get(base + "esummary.fcgi?" + urllib.parse.urlencode(dict(db="pubmed", id=",".join(ids), retmode="json"))))["result"]
    out = []
    for i in ids:
        r = res.get(i)
        if not r or not r.get("title"):
            continue
        doi = next((a["value"] for a in r.get("articleids", []) if a.get("idtype") == "doi"), "")
        au = [a["name"] for a in r.get("authors", [])[:3]]
        out.append(dict(title=r["title"].rstrip("."), source=r.get("fulljournalname") or r.get("source", ""), date=r.get("pubdate", ""),
                        authors=", ".join(au) + (" et al." if len(r.get("authors", [])) > 3 else ""), url=f"https://pubmed.ncbi.nlm.nih.gov/{i}/", doi=doi))
    return out


def fetch_headlines(scope, get=http_get):
    q, hl, gl, ceid = QUERIES[("headlines", scope)]
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(dict(q=q, hl=hl, gl=gl, ceid=ceid))
    raw = get(url)
    if b"<!DOCTYPE" in raw[:2000].upper() or b"<!ENTITY" in raw.upper():  # no DTDs: blocks entity-expansion tricks
        raise ValueError("unexpected DTD in feed")
    root = ET.fromstring(raw)
    out, seen = [], set()
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src = (it.findtext("source") or "").strip()
        link = safe_url((it.findtext("link") or "").strip())
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        if not title or not link or title.lower() in seen or not TURTLE.search(title) or not RESEARCHY.search(title):
            continue
        seen.add(title.lower())
        try:
            date = parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
        except Exception:
            date = ""
        out.append(dict(title=title, source=src, date=date, url=link))
        if len(out) >= 12:
            break
    return out


FETCHERS = {"papers": fetch_papers, "headlines": fetch_headlines}


def _cached(conn, key):
    r = conn.execute("SELECT fetched,payload FROM news_cache WHERE key=?", (key,)).fetchone()
    return (r["fetched"], json.loads(r["payload"])) if r else (0, None)


def build(conn, scope, fetchers=None, now=None):
    """Fetch papers and headlines, store successes, return both feeds. Cache reads happen here, network calls run in threads."""
    fetchers = fetchers or {}
    cached = {k: _cached(conn, f"{k}:{scope}") for k in ("papers", "headlines")}
    now = now or time.time()

    def one(k):
        ts, items = cached[k]
        if items is not None and now - ts < TTL:
            return dict(status="fresh", items=items, fetched=ts)
        try:
            fresh = (fetchers.get(k) or FETCHERS[k])(scope)
            return dict(status="fresh", items=fresh, fetched=now, _store=(f"{k}:{scope}", now, fresh))
        except Exception:
            if items is not None:
                return dict(status="stale", items=items, fetched=ts)
            return dict(status="unavailable", items=[], fetched=None)

    with ThreadPoolExecutor(2) as ex:
        out = dict(zip(("papers", "headlines"), ex.map(one, ("papers", "headlines"))))
    for v in out.values():
        st = v.pop("_store", None)
        if st:
            conn.execute("INSERT OR REPLACE INTO news_cache VALUES(?,?,?)", (st[0], st[1], json.dumps(st[2])))
    conn.commit()
    return out
