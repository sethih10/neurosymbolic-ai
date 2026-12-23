"""Check that each reference exists and matches its identifier (arXiv API, Crossref, OpenReview).

Usage:  python -I refs/verify_refs.py refs/candidates.json refs/verification.json
Input:  JSON list of {"key", "title", "first_author", "year", "identifier", ...}
Output: the same records with "status" in {confirmed, confirmed-by-title, check, not-found} and the
        metadata found ("found_title", "found_authors", "found_year", "found_venue", "found_id").
Rules:  title similarity >= 0.90 and first-author surname found -> confirmed; 0.75-0.90 -> check;
        otherwise a Crossref/arXiv title search is tried; nothing found -> not-found.
Sends only paper titles/identifiers, with a generic User-Agent; no personal data.
"""
from __future__ import annotations

import difflib
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = {"User-Agent": "lit-scan/1.0"}
ARXIV_RE = re.compile(r"(?:arxiv[:/ ]|abs/|pdf/)?(\d{4}\.\d{4,5})(?:v\d+)?", re.I)
DOI_RE = re.compile(r"(10\.\d{4,9}/[^\s\"<>]+)", re.I)
OR_RE = re.compile(r"openreview\.net/(?:forum|pdf)\?id=([A-Za-z0-9_\-]+)")
NS = {"a": "http://www.w3.org/2005/Atom"}


def get(url: str, tries: int = 3, pause: float = 3.0) -> bytes | None:
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read()
        except Exception as exc:  # noqa: BLE001
            if "404" in str(exc):
                return None
            time.sleep(pause * (k + 1))
    return None


def norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def sim(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def surname(name: str) -> str:
    name = (name or "").replace(" et al.", "").replace(" et al", "").strip()
    if "," in name:
        return norm(name.split(",")[0]).split(" ")[-1] if name.split(",")[0] else ""
    parts = norm(name).split()
    return parts[-1] if parts else ""


def arxiv_batch(ids: list[str]) -> dict[str, dict]:
    out = {}
    for i in range(0, len(ids), 40):
        chunk = ids[i:i + 40]
        raw = get("https://export.arxiv.org/api/query?id_list=" + ",".join(chunk) + "&max_results=50")
        time.sleep(3.1)
        if not raw:
            continue
        root = ET.fromstring(raw)
        for e in root.findall("a:entry", NS):
            aid = (e.findtext("a:id", default="", namespaces=NS) or "").rsplit("/", 1)[-1]
            aid = re.sub(r"v\d+$", "", aid)
            title = " ".join((e.findtext("a:title", default="", namespaces=NS) or "").split())
            if not title or title.lower() == "error":
                continue
            out[aid] = {"title": title,
                        "authors": [a.findtext("a:name", default="", namespaces=NS) for a in e.findall("a:author", NS)],
                        "year": int((e.findtext("a:published", default="0", namespaces=NS) or "0")[:4] or 0),
                        "venue": "arXiv", "id": "arXiv:" + aid}
    return out


def crossref_doi(doi: str) -> dict | None:
    raw = get("https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/:"))
    time.sleep(0.3)
    if not raw:
        return None
    m = json.loads(raw).get("message", {})
    return crossref_rec(m)


def crossref_rec(m: dict) -> dict:
    yr = 0
    for k in ("published-print", "published-online", "issued", "created"):
        dp = (m.get(k) or {}).get("date-parts") or [[0]]
        if dp and dp[0] and dp[0][0]:
            yr = int(dp[0][0]); break
    return {"title": " ".join((m.get("title") or [""])[0].split()),
            "authors": [((a.get("given") or "") + " " + (a.get("family") or "")).strip() for a in m.get("author", [])],
            "year": yr, "venue": (m.get("container-title") or [""])[0] or m.get("publisher", ""),
            "id": "doi:" + m.get("DOI", "")}


def crossref_search(title: str, author: str) -> list[dict]:
    q = urllib.parse.urlencode({"query.bibliographic": title + " " + (author or ""), "rows": 5,
                                "select": "DOI,title,author,issued,published-print,published-online,created,container-title,publisher"})
    raw = get("https://api.crossref.org/works?" + q)
    time.sleep(0.3)
    if not raw:
        return []
    return [crossref_rec(m) for m in json.loads(raw).get("message", {}).get("items", [])]


def arxiv_search(title: str) -> list[dict]:
    t = re.sub(r"[^A-Za-z0-9 ]+", " ", title)
    q = urllib.parse.quote('ti:"' + " ".join(t.split()[:14]) + '"')
    raw = get(f"https://export.arxiv.org/api/query?search_query={q}&max_results=5")
    time.sleep(3.1)
    if not raw:
        return []
    root = ET.fromstring(raw)
    res = []
    for e in root.findall("a:entry", NS):
        aid = re.sub(r"v\d+$", "", (e.findtext("a:id", default="", namespaces=NS) or "").rsplit("/", 1)[-1])
        res.append({"title": " ".join((e.findtext("a:title", default="", namespaces=NS) or "").split()),
                    "authors": [a.findtext("a:name", default="", namespaces=NS) for a in e.findall("a:author", NS)],
                    "year": int((e.findtext("a:published", default="0", namespaces=NS) or "0")[:4] or 0),
                    "venue": "arXiv", "id": "arXiv:" + aid})
    return res


def openreview(fid: str) -> dict | None:
    for base in ("https://api2.openreview.net/notes?id=", "https://api.openreview.net/notes?id="):
        raw = get(base + fid, tries=2)
        time.sleep(0.5)
        if not raw:
            continue
        notes = json.loads(raw).get("notes", [])
        if notes:
            c = notes[0].get("content", {})
            title = c.get("title", {}).get("value") if isinstance(c.get("title"), dict) else c.get("title")
            auth = c.get("authors", {}).get("value") if isinstance(c.get("authors"), dict) else c.get("authors")
            venue = c.get("venue", {}).get("value") if isinstance(c.get("venue"), dict) else c.get("venue")
            return {"title": title or "", "authors": auth or [], "year": 0, "venue": venue or "OpenReview",
                    "id": "openreview:" + fid}
    return None


def judge(rec: dict, found: dict | None) -> tuple[str, float, bool]:
    if not found or not found.get("title"):
        return "not-found", 0.0, False
    s = sim(rec.get("title", ""), found["title"])
    sn = surname(rec.get("first_author", ""))
    au_ok = (not sn) or any(sn and sn in norm(a) for a in found.get("authors", [])) or not found.get("authors")
    if s >= 0.90 and au_ok:
        return "confirmed", s, au_ok
    if s >= 0.75:
        return "check", s, au_ok
    return "mismatch", s, au_ok


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    recs = json.load(open(src))
    ax_ids = {}
    for r in recs:
        ident = str(r.get("identifier", ""))
        m = ARXIV_RE.search(ident) if ("arxiv" in ident.lower() or re.fullmatch(r"\s*\d{4}\.\d{4,5}(v\d+)?\s*", ident)) else None
        if m:
            ax_ids[r["key"]] = m.group(1)
    ax = arxiv_batch(sorted(set(ax_ids.values()))) if ax_ids else {}
    for n, r in enumerate(recs, 1):
        ident = str(r.get("identifier", ""))
        found = None
        if r["key"] in ax_ids:
            found = ax.get(ax_ids[r["key"]])
        elif DOI_RE.search(ident):
            found = crossref_doi(DOI_RE.search(ident).group(1).rstrip(".,;)"))
        elif OR_RE.search(ident):
            found = openreview(OR_RE.search(ident).group(1))
        status, s, au = judge(r, found)
        if status != "confirmed":
            best = (status, s, au, found)
            for cand in crossref_search(r.get("title", ""), surname(r.get("first_author", ""))) + \
                    (arxiv_search(r.get("title", "")) if status in ("not-found", "mismatch") else []):
                st2, s2, au2 = judge(r, cand)
                if st2 == "confirmed" or s2 > best[1]:
                    best = ("confirmed-by-title" if st2 == "confirmed" else st2, s2, au2, cand)
                if st2 == "confirmed":
                    break
            status, s, au, found = best
        r.update({"status": status, "title_similarity": round(s, 3), "author_found": au,
                  "found_title": (found or {}).get("title"), "found_authors": (found or {}).get("authors", [])[:6],
                  "found_year": (found or {}).get("year"), "found_venue": (found or {}).get("venue"),
                  "found_id": (found or {}).get("id")})
        if n % 20 == 0:
            print(f"{n}/{len(recs)}", flush=True)
    json.dump(recs, open(dst, "w"), indent=1)
    from collections import Counter
    print(Counter(r["status"] for r in recs))


if __name__ == "__main__":
    main()
