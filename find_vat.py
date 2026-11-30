"""
find_vat.py - discovery step: for a sample of Companies House companies,
search the web (Diffbot Web Search), fetch the likely pages, and extract
checksum-valid VAT number candidates plus evidence linking them to the company.

Pipeline:
  1. Stratified random sample from a Companies House CSV (full file or one split part)
  2. Diffbot Web Search: '"<company name>" VAT'  (1 credit per query)
  3. Look for VAT numbers in the search snippets
  4. Fetch the top result pages + the site's terms/privacy/contact/about pages
  5. Extract VAT candidates (checksum-filtered) and evidence:
       - company number shown on the same page   -> strong
       - registered postcode shown on the page    -> medium
       - company name shown on the page           -> weak
  6. Write candidates.csv, companies_searched.csv and found_vrns.csv
     (found_vrns.csv feeds straight into: python vat_probe.py --web --input found_vrns.csv)

Usage:
  set DIFFBOT_TOKEN first (environment variable), then:
  python find_vat.py --companies BasicCompanyData-part1.csv --per-group 40
  python find_vat.py --sample sample.csv          # reuse an existing sample
  python find_vat.py --companies X.csv --per-group 40 --sample-only   # just draw the sample

Credits: 1 Diffbot query per company (2 with --second-query). 200 companies = 200-400 credits.
"""

import argparse
import csv
import os
import random
import re
import sys
import time
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup

from vat_probe import is_valid  # checksum (+ stdnum range rules if installed)

DIFFBOT_URL = "https://llm.diffbot.com/api/v1/web_search"
UA = "Mozilla/5.0 (VAT research prototype; student project; contact via GitHub)"

# Companies House columns we need (header names get whitespace-stripped)
CH_COLS = {
    "CompanyName", "CompanyNumber", "CompanyStatus", "Accounts.AccountCategory",
    "RegAddress.PostCode", "RegAddress.PostTown", "SICCode.SicText_1",
}

GROUPS = {
    "DORMANT": "dormant",
    "NO ACCOUNTS FILED": "new_or_unknown",
    "MICRO ENTITY": "micro",
    "TOTAL EXEMPTION FULL": "small", "TOTAL EXEMPTION SMALL": "small",
    "UNAUDITED ABRIDGED": "small", "SMALL": "small", "PARTIAL EXEMPTION": "small",
    "FULL": "medium_large", "GROUP": "medium_large", "MEDIUM": "medium_large",
    "AUDITED ABRIDGED": "medium_large",
    "AUDIT EXEMPTION SUBSIDIARY": "subsidiary", "FILING EXEMPTION SUBSIDIARY": "subsidiary",
}

# VAT patterns: "GB 123 4567 89" or "VAT No: 123456789" / "VAT Reg. No. GB123456789"
VAT_PATTERNS = [
    re.compile(r"\bGB\s?(\d{3})\s?(\d{4})\s?(\d{2})\b", re.I),
    re.compile(r"\bVAT\b[^0-9]{0,30}?(\d{3})\s?(\d{4})\s?(\d{2})\b", re.I),
]
LIKELY_PAGES = re.compile(r"terms|conditions|legal|privacy|contact|about|imprint|company-info", re.I)
SKIP_EXT = re.compile(r"\.(pdf|jpg|jpeg|png|gif|zip|docx?|xlsx?)$", re.I)


# ------------------------------------------------------------------ sampling
def draw_sample(path, per_group, seed):
    """Stratified random sample of ACTIVE companies, streaming the file in chunks."""
    rng = random.Random(seed)
    kept = None
    total = 0
    for chunk in pd.read_csv(path, dtype=str, chunksize=300_000, encoding="utf-8",
                             usecols=lambda c: c.strip() in CH_COLS):
        chunk.columns = chunk.columns.str.strip()
        total += len(chunk)
        print(f"  read {total:,} rows...", flush=True)
        chunk = chunk[chunk["CompanyStatus"].str.strip().str.lower() == "active"].copy()
        chunk["group"] = chunk["Accounts.AccountCategory"].str.strip().map(GROUPS).fillna("other")
        chunk["_r"] = [rng.random() for _ in range(len(chunk))]
        kept = chunk if kept is None else pd.concat([kept, chunk])
        # keep only the N lowest random keys per group (= uniform random sample per group)
        kept = kept.sort_values("_r").groupby("group", group_keys=False).head(per_group)
    kept = kept.drop(columns="_r").sort_values(["group", "CompanyName"])
    print("Sample per group:\n" + kept["group"].value_counts().to_string())
    return kept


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
def fetch(url, session):
    try:
        r = session.get(url, timeout=12, allow_redirects=True)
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


def evidence(text, company):
    t = text.upper()
    num = company["CompanyNumber"].strip()
    num_found = bool(re.search(rf"\b0*{re.escape(num.lstrip('0'))}\b", t)) if num else False
    pc = (company.get("RegAddress.PostCode") or "").upper().replace(" ", "")
    pc_found = bool(pc) and pc in t.replace(" ", "")
    name_found = bool(norm(company["CompanyName"])) and norm(company["CompanyName"]) in norm(text)
    level = "strong" if num_found else "medium" if pc_found else "weak" if name_found else "none"
    return level, num_found, pc_found, name_found


# ------------------------------------------------------------------ per company
def process_company(company, token, session, second_query, max_pages):
    name = company["CompanyName"].strip()
    queries = [f'"{name}" VAT']
    if second_query:
        queries.append(f'"{name}" {company.get("RegAddress.PostCode") or ""}'.strip())

    results = []
    for q in queries:
        try:
            results += diffbot_search(q, token)
        except requests.RequestException as e:
            print(f"    search error: {e}")
    candidates = []

    # (a) VAT numbers straight from search snippets
    for res in results:
        vats = extract_vats(res["text"])
        for vrn, ctx in vats.items():
            lvl, n, p, nm = evidence(res["text"], company)
            candidates.append((vrn, res["url"], "snippet", lvl, n, p, nm, ctx, len(vats)))

    # (b) fetch top result pages + their terms/contact/... pages
    seen, pages = set(), 0
    for res in results[:3]:
        url = res["url"]
        if not url or url in seen:
            continue
        seen.add(url)
        soup, text = fetch(url, session)
        pages += 1
        if not soup:
            continue
        to_visit = [(url, text)]
        for link in likely_links(soup, url):
            if link in seen or pages >= max_pages:
                continue
            seen.add(link)
            _, t2 = fetch(link, session)
            pages += 1
            if t2:
                to_visit.append((link, t2))
            time.sleep(0.5)
        for page_url, page_text in to_visit:
            vats = extract_vats(page_text)
            for vrn, ctx in vats.items():
                lvl, n, p, nm = evidence(page_text, company)
                candidates.append((vrn, page_url, "page", lvl, n, p, nm, ctx, len(vats)))
        if pages >= max_pages:
            break
    return results, candidates, pages


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--companies", help="Companies House CSV (full file or a split part)")
    ap.add_argument("--sample", help="existing sample CSV to reuse instead of drawing one")
    ap.add_argument("--per-group", type=int, default=40, help="companies per size group")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--sample-only", action="store_true", help="only draw and save the sample")
    ap.add_argument("--second-query", action="store_true", help="also search name+postcode (2 credits)")
    ap.add_argument("--max-pages", type=int, default=8, help="max pages fetched per company")
    ap.add_argument("--limit", type=int, help="only process the first N companies (for testing)")
    ap.add_argument("--top-k", type=int, default=3,
                    help="how many candidates per company go to found_vrns.csv for HMRC checking")
    ap.add_argument("--min-evidence", type=int, default=0, choices=[0, 1, 2, 3],
                    help="min evidence for found_vrns.csv: 0=none 1=weak(name) 2=medium(postcode) 3=strong(company no.)")
    ap.add_argument("--shuffle", action="store_true", help="process the sample in random order (mix groups)")
    args = ap.parse_args()

    if args.sample:
        sample = pd.read_csv(args.sample, dtype=str).fillna("")
    elif args.companies:
        print("Drawing stratified sample...")
        sample = draw_sample(args.companies, args.per_group, args.seed).fillna("")
        sample.to_csv("sample.csv", index=False)
        print(f"Saved sample.csv ({len(sample)} companies)")
    else:
        sys.exit("Give --companies <CH csv> or --sample <sample.csv>")
    if args.sample_only:
        return

    token = os.environ.get("DIFFBOT_TOKEN")
    if not token:
        sys.exit("Set DIFFBOT_TOKEN first.")

    rows = sample.to_dict("records")
    if args.shuffle:
        random.Random(args.seed).shuffle(rows)
    if args.limit:
        rows = rows[: args.limit]
    session = requests.Session()
    session.headers["User-Agent"] = UA

    cand_f = open("candidates.csv", "w", newline="", encoding="utf-8")
    comp_f = open("companies_searched.csv", "w", newline="", encoding="utf-8")
    cw, sw = csv.writer(cand_f), csv.writer(comp_f)
    cw.writerow(["company_number", "company_name", "group", "postcode", "vrn", "source_url",
                 "source_domain", "found_in", "evidence", "company_number_on_page",
                 "postcode_on_page", "name_on_page", "context", "vats_on_page"])
    sw.writerow(["company_number", "company_name", "group", "n_results", "pages_fetched",
                 "n_candidates", "best_vrn", "best_evidence"])

    rank = {"strong": 3, "medium": 2, "weak": 1, "none": 0}
    topk_rows = []          # (company_number, company_name, postcode, vrn, evidence, k, times_seen)
    n_with_cands = 0
    try:
        for i, c in enumerate(rows, 1):
            print(f"[{i}/{len(rows)}] {c['CompanyName']} ({c['group']})", flush=True)
            try:
                results, cands, pages = process_company(c, token, session, args.second_query, args.max_pages)
            except Exception as e:  # never let one company crash the whole run
                print(f"    !! error, skipping: {type(e).__name__}: {e}")
                sw.writerow([c["CompanyNumber"], c["CompanyName"], c["group"], "error", "", "", "", ""])
                continue
            for vrn, url, where, lvl, n, p, nm, ctx, nv in cands:
                cw.writerow([c["CompanyNumber"], c["CompanyName"], c["group"],
                             c.get("RegAddress.PostCode", ""), vrn, url, urlparse(url).netloc,
                             where, lvl, n, p, nm, ctx, nv])

            # rank DISTINCT numbers: best evidence first, then how often we saw them
            per_vrn = {}
            for x in cands:
                vrn, lvl = x[0], x[3]
                best_lvl, count = per_vrn.get(vrn, ("none", 0))
                per_vrn[vrn] = (lvl if rank[lvl] > rank[best_lvl] else best_lvl, count + 1)
            ranked = sorted(per_vrn.items(), key=lambda kv: (rank[kv[1][0]], kv[1][1]), reverse=True)
            ranked = [kv for kv in ranked if rank[kv[1][0]] >= args.min_evidence][: args.top_k]

            if per_vrn:
                n_with_cands += 1
                print(f"    -> {len(cands)} hit(s), {len(per_vrn)} distinct; checking top "
                      + ", ".join(f"GB{v} [{l}]" for v, (l, _) in ranked))
            for k, (vrn, (lvl, count)) in enumerate(ranked, 1):
                topk_rows.append([c["CompanyNumber"], c["CompanyName"], c.get("RegAddress.PostCode", ""),
                                  c["group"], vrn, lvl, k, count])
            best = ranked[0] if ranked else None
            sw.writerow([c["CompanyNumber"], c["CompanyName"], c["group"], len(results), pages,
                         len(per_vrn), best[0] if best else "", best[1][0] if best else ""])
            cand_f.flush(); comp_f.flush()
    finally:
        cand_f.close(); comp_f.close()
        # top-k candidates per company -> input for: python vat_probe.py --web --input found_vrns.csv
        with open("found_vrns.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["company_number", "company_name", "postcode", "group", "vrn",
                        "evidence", "k", "times_seen"])
            w.writerows(topk_rows)

    print(f"\nCompanies with at least one candidate: {n_with_cands}/{len(rows)}")
    print(f"Numbers to check with HMRC: {len(set(r[4] for r in topk_rows))}")
    print("Wrote candidates.csv, companies_searched.csv, found_vrns.csv")
    print("Next: python vat_probe.py --web --input found_vrns.csv")
    print("Then: python match.py")


if __name__ == "__main__":
    main()