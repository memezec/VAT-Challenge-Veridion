"""
search_and_extract.py - shared helpers used by both pipelines:
  find_vat.py       (v1: search '"name" VAT', take numbers from any page)
  find_site_vat.py  (v2: website-first, confirm the site, then take numbers)

Contents: Diffbot search, page download, finding terms/contact links,
VAT-number extraction (regex + checksum), company-name normalisation.
"""

import re
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from vat_probe import is_valid  # checksum (+ stdnum range rules if installed)

DIFFBOT_URL = "https://llm.diffbot.com/api/v1/web_search"
UA = "Mozilla/5.0 (VAT research prototype; student project; contact via GitHub)"

# VAT patterns: "GB 123 4567 89" or "VAT No: 123456789" / "VAT Reg. No. GB123456789"
VAT_PATTERNS = [
    re.compile(r"\bGB\s?(\d{3})\s?(\d{4})\s?(\d{2})\b", re.I),
    re.compile(r"\bVAT\b[^0-9]{0,30}?(\d{3})\s?(\d{4})\s?(\d{2})\b", re.I),
]
LIKELY_PAGES = re.compile(r"terms|conditions|legal|privacy|contact|about|imprint|company-info", re.I)
SKIP_EXT = re.compile(r"\.(pdf|jpg|jpeg|png|gif|zip|docx?|xlsx?)$", re.I)

# ------------------------------------------------------------------ search
def diffbot_search(query, token, size=10):
    r = requests.get(DIFFBOT_URL, params={"text": query, "size": size},
                     headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                     timeout=30)
    if r.status_code == 429:
        time.sleep(10)
        return diffbot_search(query, token, size)
    r.raise_for_status()
    results = r.json().get("search_results", [])
    out = []
    for res in results:
        url = res.get("url") or res.get("pageUrl") or res.get("link") or ""
        text = " ".join(str(res.get(k, "")) for k in ("title", "snippet", "content", "text", "summary"))
        out.append({"url": url, "text": text, "score": res.get("score")})
    return out


# ------------------------------------------------------------------ fetching / extraction
def fetch(url, session, timeout=12):
    try:
        r = session.get(url, timeout=timeout, allow_redirects=True)
        if r.status_code != 200 or "html" not in r.headers.get("Content-Type", ""):
            return None, None
        html = r.text[:2_000_000]
        soup = BeautifulSoup(html, "html.parser")
        for t in soup(["script", "style", "noscript"]):
            t.decompose()
        return soup, soup.get_text(" ", strip=True)
    except Exception:  # bad URL, timeout, decode error... just skip the page
        return None, None


def likely_links(soup, base_url, limit=4):
    """Footer-ish links to terms/privacy/contact/about pages on the same site."""
    host = urlparse(base_url).netloc
    links = []
    for a in soup.find_all("a", href=True):
        try:
            href = urljoin(base_url, a["href"])
            if urlparse(href).netloc != host or SKIP_EXT.search(href):
                continue
        except ValueError:  # malformed link on the page (e.g. "Invalid IPv6 URL") -> skip it
            continue
        if LIKELY_PAGES.search(a.get_text(" ", strip=True) + " " + href):
            links.append(href.split("#")[0])
    return list(dict.fromkeys(links))[:limit]


def extract_vats(text):
    found = {}
    for pat in VAT_PATTERNS:
        for m in pat.finditer(text):
            vrn = "".join(m.groups())
            if is_valid(vrn):
                s = max(m.start() - 60, 0)
                found.setdefault(vrn, text[s:m.end() + 60].replace("\n", " "))
    return found


def norm(s):
    s = re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())
    s = re.sub(r"\b(limited|ltd|plc|llp|the|and|co|company)\b", " ", s)
    return " ".join(s.split())

