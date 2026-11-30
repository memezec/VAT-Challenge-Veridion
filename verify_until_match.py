"""
verify_until_match.py - for each company, check its VAT candidates on HMRC's public
checker one by one (most likely first) and STOP at the first one whose HMRC
registered name matches the company. Capped per company so it never becomes brute force.

Input:   candidates.csv            (all candidates, written by find_vat.py)
Cache:   hmrc_cache.csv            (every HMRC answer so far; also reads vat_probe_results.csv)
Output:  matches_until.csv         (one row per company: found number or not, and how many checks it took)

Ordering of candidates per company (most likely first):
  1. evidence level from the web page (strong > medium > weak > none)
  2. how many words of the company name appear in the text right around the number
  3. how often the number was seen

Usage:
  python verify_until_match.py                       # default: max 15 checks per company
  python verify_until_match.py --max-checks 10 --show-browser
"""

import argparse
import csv
import os
import random
import re
import time
from collections import defaultdict

from match import names_match, norm_name, norm_pc
from vat_probe import make_driver, web_lookup

RANK = {"strong": 3, "medium": 2, "weak": 1, "none": 0}
CACHE_FIELDS = ["vrn", "status", "name", "address", "postcode"]


def load_cache(paths):
    cache = {}
    for p in paths:
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if not row.get("status", "").startswith("error") and row.get("status") not in ("unknown", "throttled"):
                    cache[re.sub(r"\D", "", row["vrn"])] = row
    return cache


def context_score(company_name, context):
    """How many (normalised) words of the company name appear near the number."""
    words = set(norm_name(company_name).split())
    ctx = set(norm_name(context).split())
    return len(words & ctx)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidates", default="candidates.csv")
    ap.add_argument("--max-checks", type=int, default=15, help="max HMRC checks per company")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between HMRC checks (min 4)")
    ap.add_argument("--show-browser", action="store_true")
    ap.add_argument("--out", default="matches_until.csv")
    args = ap.parse_args()

    # group candidates per company, one entry per distinct number
    companies = {}
    cands = defaultdict(dict)
    with open(args.candidates, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            num = r["company_number"]
            companies[num] = r
            vrn = r["vrn"]
            score = (RANK.get(r["evidence"], 0), context_score(r["company_name"], r.get("context", "")))
            prev = cands[num].get(vrn)
            if prev is None:
                cands[num][vrn] = [score, 1]
            else:
                prev[0] = max(prev[0], score)
                prev[1] += 1

    cache = load_cache(["hmrc_cache.csv", "vat_probe_results.csv"])
    new_cache = not os.path.exists("hmrc_cache.csv")
    cache_f = open("hmrc_cache.csv", "a", newline="", encoding="utf-8")
    cache_w = csv.DictWriter(cache_f, fieldnames=CACHE_FIELDS, extrasaction="ignore")
    if new_cache:
        cache_w.writeheader()

    driver = None
    results = []
    delay = max(args.delay, 4.0)
    try:
        for i, (num, vrns) in enumerate(cands.items(), 1):
            c = companies[num]
            ordered = sorted(vrns.items(), key=lambda kv: (kv[1][0], kv[1][1]), reverse=True)
            ordered = ordered[: args.max_checks]
            print(f"[{i}/{len(cands)}] {c['company_name']}: {len(vrns)} candidate(s), "
                  f"checking up to {len(ordered)}", flush=True)

            found, checks, hmrc_calls, valid_seen = None, 0, 0, 0
            for vrn, (score, seen) in ordered:
                checks += 1
                if vrn in cache:
                    h = cache[vrn]
                    src = "cache"
                else:
                    if driver is None:
                        print("  starting Chrome...", flush=True)
                        driver = make_driver(headless=not args.show_browser)
                    try:
                        status, name, address, postcode, page = web_lookup(driver, vrn)
                    except Exception as e:
                        status, name, address, postcode, page = f"error:{type(e).__name__}", "", "", "", ""
                    if status == "unknown" and page:  # keep the page so the parser can be fixed
                        os.makedirs("debug_pages", exist_ok=True)
                        with open(f"debug_pages/unknown_{vrn}.txt", "w", encoding="utf-8") as dbg:
                            dbg.write(page)
                    h = {"vrn": vrn, "status": status, "name": name, "address": address, "postcode": postcode}
                    if not status.startswith("error") and status not in ("throttled", "unknown"):
                        cache[vrn] = h
                        cache_w.writerow(h)
                        cache_f.flush()
                    hmrc_calls += 1
                    src = "hmrc"
                    time.sleep(delay + random.uniform(0, 2))

                if h["status"] == "throttled":
                    print("\n  HMRC returned HTTP 429 (Too Many Requests). Stopping the run; "
                          "answers so far are saved. Wait before running again.")
                    raise KeyboardInterrupt
                if h["status"] == "valid":
                    valid_seen += 1
                nm = h["status"] == "valid" and names_match(c["company_name"], h.get("name"))
                pm = h["status"] == "valid" and norm_pc(h.get("postcode")) == norm_pc(c.get("postcode"))
                print(f"    [{checks}/{len(ordered)}] want: {c['company_name'][:40]:<40} | "
                      f"GB{vrn} [{src}] {h['status']}: {h.get('name', '') or '-'}"
                      + ("  <-- NAME MATCH" if nm else ""), flush=True)
                if nm:
                    found = (vrn, h.get("name", ""), h.get("postcode", ""), pm)
                    break

            results.append({
                "company_number": num, "company_name": c["company_name"], "group": c["group"],
                "ch_postcode": c.get("postcode", ""), "n_candidates": len(vrns),
                "checks_used": checks, "hmrc_calls": hmrc_calls, "valid_seen": valid_seen,
                "found_vrn": found[0] if found else "",
                "hmrc_name": found[1] if found else "",
                "hmrc_postcode": found[2] if found else "",
                "postcode_match": found[3] if found else "",
                "verdict": ("confirmed" if found and found[3] else "name_only") if found else
                           ("not_found_within_cap" if len(vrns) > args.max_checks else "no_match"),
            })
    except KeyboardInterrupt:
        pass
    finally:
        cache_f.close()
        if driver:
            driver.quit()
        if results:
            with open(args.out, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
                w.writeheader()
                w.writerows(results)

    n_found = sum(1 for r in results if r["found_vrn"])
    print(f"\nCompanies with candidates: {len(results)}")
    print(f"Matched by HMRC name:      {n_found}")
    print(f"HMRC lookups used:         {sum(r['hmrc_calls'] for r in results)}")
    print(f"Wrote {args.out} (and hmrc_cache.csv)")


if __name__ == "__main__":
    main()
