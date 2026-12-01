"""
find_site_vat.py - WEBSITE-FIRST discovery (v2).

v1 (find_vat.py) searched '"name" VAT' and took numbers from any page -> mostly
directories full of other businesses' numbers (0/8 correct). v2 changes the order:

  1. Search the company (name + postcode), WITHOUT the word "VAT"
  2. Pick candidate websites: skip directories/social media, prefer domains that
     look like the company name; also try guessed domains (acmebakery.co.uk ...)
  3. CONFIRM the site belongs to the company: its pages must show the company
     number (strong) or the registered postcode (medium). Otherwise: no site.
  4. Only then extract VAT numbers - and only from that confirmed site.

Every company gets a funnel row (sites.csv), so you can report where it drops off:
  searched -> site candidates -> confirmed site -> VAT on site

Outputs:
  sites.csv        one row per company (the funnel)
  found_vrns_sites.csv  VAT numbers from confirmed sites (same format as v1's found_vrns.csv, so
                   vat_probe.py / match.py / verify_until_match.py work unchanged)

Usage (DIFFBOT_TOKEN must be set):
  python find_site_vat.py --sample sample.csv --limit 20 --shuffle
  python find_site_vat.py --sample sample.csv --groups micro,small,medium_large,subsidiary --limit 30 --shuffle
"""

import argparse
import csv
import os
import random
import re
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse

import pandas as pd
import requests

from search_and_extract import UA, diffbot_search, extract_vats, fetch, likely_links, norm

# Sites that talk ABOUT companies (directories, registries, social media) - never "the company's site"
DIRECTORY_HINTS = [
    "gov.uk", "opencorporates", "endole", "companycheck", "checkcompany", "bizdb", "companieslist",
    "company-information", "companyhub", "northdata", "dnb.com", "zoominfo", "bloomberg", "crunchbase",
    "linkedin", "facebook", "instagram", "twitter.com", "x.com", "youtube", "tiktok", "pinterest",
    "yell.com", "yelp", "thomsonlocal", "cylex", "freeindex", "scoot", "192.com", "trustpilot",
    "glassdoor", "indeed", "reed.co.uk", "wikipedia", "google.", "amazon.", "ebay.", "checkatrade",
    "vat-search", "vatsearch", "vatcheck", "vat-number", "companysearch", "ukcompany", "company-check",
    "find-and-update", "duedil", "creditsafe", "kompass", "bizstats", "companiesintheuk", "nestoria",
]
STOP = {"limited", "ltd", "plc", "llp", "the", "and", "co", "company", "uk", "services", "group",
        "holdings", "solutions", "management", "consultants", "consulting", "international"}


def is_directory(domain):
    d = domain.lower()
    return any(h in d for h in DIRECTORY_HINTS)


def name_key(name):
    """Distinctive part of the name, squashed: 'ACME BAKERY LIMITED' -> 'acmebakery'."""
    words = [w for w in norm(name).split() if w not in STOP]
    return "".join(words) or "".join(norm(name).split())


def domain_score(domain, name):
    """How much the domain looks like the company name (0 = not at all)."""
    host = domain.lower().removeprefix("www.").split(".")[0].replace("-", "")
    key = name_key(name)
    if not key or len(host) < 3:
        return 0
    if key == host:
        return 3
    if key in host or host in key:
        return 2
    first = (norm(name).split() or [""])[0]
    return 1 if len(first) >= 4 and first in host else 0


def guessed_domains(name):
    key = name_key(name)
    full = "".join(norm(name).split())
    out = []
    for k in dict.fromkeys([key, full]):
        if 3 <= len(k) <= 40:
            out += [f"{k}.co.uk", f"{k}.com", f"{k}.uk"]
    return out


def company_number_on(text, number):
    num = (number or "").strip().upper()
    core = num.lstrip("0")
    if len(core) < 5:  # too short to be a safe signal
        return False
    return bool(re.search(rf"(?<![0-9A-Z])0*{re.escape(core)}(?![0-9])", text.upper()))


def postcode_on(text, postcode):
    pc = (postcode or "").upper().replace(" ", "")
    return len(pc) >= 5 and pc in text.upper().replace(" ", "")


def crawl_site(base_url, session, max_pages, timeout=6):
    """Homepage + terms/privacy/contact/about pages. Returns [(url, text)]."""
    soup, text = fetch(base_url, session, timeout)
    if not soup:
        return []
    pages = [(base_url, text)]
    for link in likely_links(soup, base_url, limit=max_pages - 1):
        _, t = fetch(link, session, timeout)
        if t:
            pages.append((link, t))
        time.sleep(0.3)
    return pages


def process_company(c, token, session, max_sites, max_pages, timeout=6, reuse=None):
    name, postcode = c["CompanyName"].strip(), c.get("RegAddress.PostCode", "")
    row = {"company_number": c["CompanyNumber"], "company_name": name, "group": c.get("group", ""),
           "postcode": postcode, "n_results": 0, "site_candidates": "", "confirmed_site": "",
           "confirmed_by": "", "site_source": "", "pages_on_site": 0, "vat_on_site": "",
           "n_vats_on_site": 0, "vat_url": "", "vat_context": "", "stage": "searched"}

    if reuse is not None:
        # re-use the site candidates from an earlier run: no new search, no credits
        guessed = set(guessed_domains(name))
        sites = [(d, "guessed" if d in guessed else "search") for d in reuse["site_candidates"].split()]
        row["n_results"] = reuse.get("n_results", "")
        row["site_candidates"] = reuse["site_candidates"]
        if sites:
            row["stage"] = "site_candidates"
    else:
        # 1. search WITHOUT "VAT"
        try:
            results = diffbot_search(f'"{name}" {postcode}'.strip(), token)
        except requests.RequestException as e:
            results = []
            print(f"    search error: {e}")
        row["n_results"] = len(results)

        # 2. candidate sites: non-directory domains, name-like first, then search rank; plus guesses
        seen, cands = set(), []
        for rank, res in enumerate(results):
            dom = urlparse(res["url"]).netloc.lower()
            if not dom or dom in seen or is_directory(dom):
                continue
            seen.add(dom)
            cands.append((domain_score(dom, name), -rank, dom, "search"))
        cands.sort(reverse=True)
        sites = [(d, src) for _, _, d, src in cands][:max_sites]
        for g in guessed_domains(name):
            if g not in seen and len(sites) < max_sites + 3:
                sites.append((g, "guessed"))
        row["site_candidates"] = " ".join(d for d, _ in sites)
        if sites:
            row["stage"] = "site_candidates"

    # 3. confirm ownership, 4. extract VAT from the confirmed site only
    for dom, src in sites:
        pages = crawl_site(f"https://{dom}/", session, max_pages, timeout)
        if not pages:
            continue
        all_text = " ".join(t for _, t in pages)
        if company_number_on(all_text, c["CompanyNumber"]):
            how = "company_number"
        elif postcode_on(all_text, postcode):
            how = "postcode"
        else:
            continue  # not provably theirs -> skip, don't guess
        row.update(confirmed_site=dom, confirmed_by=how, site_source=src,
                   pages_on_site=len(pages), stage="confirmed_site")
        vats = Counter()
        where = {}
        for url, text in pages:
            for vrn, ctx in extract_vats(text).items():
                vats[vrn] += 1
                where.setdefault(vrn, (url, ctx))
        if vats:
            vrn = vats.most_common(1)[0][0]
            row.update(vat_on_site=vrn, n_vats_on_site=len(vats), vat_url=where[vrn][0],
                       vat_context=where[vrn][1], stage="vat_found")
            row["_all_vats"] = vats
        break
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default="sample.csv")
    ap.add_argument("--groups", help="comma-separated groups to keep, e.g. micro,small,medium_large,subsidiary")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--shuffle", action="store_true")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--max-sites", type=int, default=3, help="search-result sites to try per company")
    ap.add_argument("--max-pages", type=int, default=6, help="pages per site (homepage + terms/contact/...)")
    ap.add_argument("--workers", type=int, default=6, help="companies processed in parallel")
    ap.add_argument("--timeout", type=float, default=6, help="seconds to wait for a website before giving up")
    ap.add_argument("--reuse-sites", help="sites.csv from an earlier run: re-check its site candidates "
                                          "without new searches (no Diffbot credits)")
    ap.add_argument("--tag", help="suffix for output files, e.g. --tag novpn -> sites_novpn.csv")
    args = ap.parse_args()

    token = os.environ.get("DIFFBOT_TOKEN")
    if not token and not args.reuse_sites:
        sys.exit("Set DIFFBOT_TOKEN first.")
    tag = args.tag or ""  # no tag -> overwrite sites.csv / found_vrns_sites.csv
    suffix = f"_{tag}" if tag else ""
    sites_out, vrns_out = f"sites{suffix}.csv", f"found_vrns_sites{suffix}.csv"
    reuse = None
    if args.reuse_sites:
        with open(args.reuse_sites, encoding="utf-8") as f:
            reuse = {r["company_number"]: r for r in csv.DictReader(f)}
        print(f"Re-using site candidates for {len(reuse)} companies from {args.reuse_sites} (no searches)")

    rows = pd.read_csv(args.sample, dtype=str).fillna("").to_dict("records")
    if args.groups:
        keep = {g.strip() for g in args.groups.split(",")}
        rows = [r for r in rows if r.get("group") in keep]
    if args.shuffle:
        random.Random(args.seed).shuffle(rows)
    if reuse is not None:  # exactly the companies of the earlier run
        rows = [r for r in rows if r["CompanyNumber"] in reuse]
    elif args.limit:
        rows = rows[: args.limit]

    out_rows, found = [], []
    local = threading.local()
    print_lock = threading.Lock()

    def get_session():  # one HTTP session per worker thread
        if not hasattr(local, "s"):
            local.s = requests.Session()
            local.s.headers["User-Agent"] = UA
        return local.s

    def work(c):
        r = reuse.get(c["CompanyNumber"]) if reuse is not None else None
        return c, process_company(c, token, get_session(), args.max_sites, args.max_pages, args.timeout,
                                  reuse=r)

    print(f"Processing {len(rows)} companies with {args.workers} workers...")
    done = 0
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(work, c) for c in rows]
            for fut in as_completed(futures):
                done += 1
                try:
                    c, r = fut.result()
                except Exception as e:
                    with print_lock:
                        print(f"[{done}/{len(rows)}] !! error, skipping: {type(e).__name__}: {e}")
                    continue
                vats = r.pop("_all_vats", Counter())
                out_rows.append(r)
                with print_lock:  # print each company's result as one block
                    print(f"[{done}/{len(rows)}] {c['CompanyName']} ({c.get('group', '')})")
                    if r["confirmed_site"]:
                        print(f"    site: {r['confirmed_site']} (confirmed by {r['confirmed_by']}, "
                              f"{r['site_source']})" + (f" -> VAT GB{r['vat_on_site']}" if r["vat_on_site"]
                                                        else " -> no VAT on site"), flush=True)
                    else:
                        print(f"    no confirmed site (tried: {r['site_candidates'] or '-'})", flush=True)
                for k, (vrn, n) in enumerate(vats.most_common(), 1):
                    found.append([r["company_number"], r["company_name"], r["postcode"], r["group"],
                                  vrn, f"site_{r['confirmed_by']}", k, n])
    except KeyboardInterrupt:
        print("\nStopped early - saving what's done so far.")
    finally:
        if out_rows:
            with open(sites_out, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
                w.writeheader()
                w.writerows(out_rows)
        with open(vrns_out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["company_number", "company_name", "postcode", "group", "vrn", "evidence", "k", "times_seen"])
            w.writerows(found)

    # funnel summary
    st = Counter(r["stage"] for r in out_rows)
    n = len(out_rows)
    confirmed = st["confirmed_site"] + st["vat_found"]
    print("\nFunnel:")
    print(f"  companies searched        {n}")
    print(f"  with a site candidate     {n - st['searched']}")
    print(f"  confirmed own website     {confirmed}")
    print(f"  VAT number on that site   {st['vat_found']}")
    print(f"Wrote {sites_out} and {vrns_out}")
    print(f"Next: python vat_probe.py --web --input {vrns_out} --out site_results{suffix}.csv")
    print(f"Then: python match.py --found {vrns_out} --checked site_results{suffix}.csv")


if __name__ == "__main__":
    main()
