"""
match.py - decide which (if any) of each company's top-k VAT candidates really belongs to it,
by comparing HMRC's registered name/postcode with the Companies House record.

Inputs (all produced by the other scripts):
  found_vrns.csv          top-k candidates per company      (find_vat.py)
  vat_probe_results.csv   HMRC check results per number     (vat_probe.py --web --input found_vrns.csv)

Per candidate verdict:
  confirmed       HMRC name matches AND HMRC postcode matches Companies House
  name_only       name matches, postcode differs (moved? trading address?)
  postcode_only   postcode matches, name differs (trading name? VAT group? renamed?)
  mismatch        valid number, but registered to someone else
  invalid         HMRC says the number is not registered
  not_checked     number not found in the HMRC results file

Output:
  matches.csv      one row per company with the chosen number (if any) and why
  printed summary  per size group
"""

import argparse
import csv
import re
from collections import Counter, defaultdict

ORDER = ["confirmed", "name_only", "postcode_only", "mismatch", "invalid", "not_checked"]
POSTCODE_RE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b")
NOISE = r"\b(limited|ltd|plc|llp|the|and|co|company|uk|t a|ta)\b"


def norm_name(s):
    s = (s or "").lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(NOISE, " ", s)
    return " ".join(s.split())


def norm_pc(s):
    return re.sub(r"\s", "", (s or "").upper())


def names_match(ch_name, hmrc_name):
    a, b = norm_name(ch_name), norm_name(hmrc_name)
    if not a or not b:
        return False
    # equal, or one contains the other ("ACME LTD" vs "ACME LTD T/A ACME CAKES")
    return a == b or a in b or b in a


def verdict(cand, hmrc):
    if hmrc is None:
        return "not_checked", False, False
    if hmrc["status"] != "valid":
        return "invalid", False, False
    nm = names_match(cand["company_name"], hmrc.get("name"))
    pc_h = norm_pc(hmrc.get("postcode")) or norm_pc(
        (POSTCODE_RE.search((hmrc.get("address") or "").upper()) or [""])[0])
    pm = bool(pc_h) and pc_h == norm_pc(cand["postcode"])
    if nm and pm:
        return "confirmed", nm, pm
    if nm:
        return "name_only", nm, pm
    if pm:
        return "postcode_only", nm, pm
    return "mismatch", nm, pm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--found", default="found_vrns.csv")
    ap.add_argument("--checked", default="vat_probe_results.csv")
    ap.add_argument("--out", default="matches.csv")
    args = ap.parse_args()

    hmrc = {}
    with open(args.checked, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            hmrc[re.sub(r"\D", "", row["vrn"])] = row

    per_company = defaultdict(list)
    with open(args.found, encoding="utf-8") as f:
        for cand in csv.DictReader(f):
            v, nm, pm = verdict(cand, hmrc.get(cand["vrn"]))
            h = hmrc.get(cand["vrn"]) or {}
            per_company[cand["company_number"]].append(
                {**cand, "verdict": v, "name_match": nm, "postcode_match": pm,
                 "hmrc_name": h.get("name", ""), "hmrc_postcode": h.get("postcode", "")})

    rows = []
    for num, cands in per_company.items():
        cands.sort(key=lambda c: (ORDER.index(c["verdict"]), int(c["k"])))
        best = cands[0]
        counts = Counter(c["verdict"] for c in cands)
        rows.append({
            "company_number": num, "company_name": best["company_name"], "group": best["group"],
            "ch_postcode": best["postcode"], "n_checked": len(cands),
            "n_valid": sum(c["verdict"] not in ("invalid", "not_checked") for c in cands),
            "verdict": best["verdict"],
            "chosen_vrn": best["vrn"] if best["verdict"] in ("confirmed", "name_only", "postcode_only") else "",
            "hmrc_name": best["hmrc_name"], "hmrc_postcode": best["hmrc_postcode"],
            "evidence_on_web": best["evidence"], "rank_k": best["k"],
            "all_verdicts": "; ".join(f"{k}={v}" for k, v in counts.items()),
        })

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["company_number"])
        w.writeheader()
        w.writerows(rows)

    # summary per group
    by_group = defaultdict(Counter)
    for r in rows:
        by_group[r["group"]][r["verdict"]] += 1
    print(f"{'group':<16}{'companies':>10}" + "".join(f"{v:>15}" for v in ORDER))
    for g in sorted(by_group):
        c = by_group[g]
        print(f"{g:<16}{sum(c.values()):>10}" + "".join(f"{c[v]:>15}" for v in ORDER))
    tot = Counter(r["verdict"] for r in rows)
    print(f"{'TOTAL':<16}{len(rows):>10}" + "".join(f"{tot[v]:>15}" for v in ORDER))
    print(f"\nWrote {args.out}. Companies without any candidate are in companies_searched.csv "
          "(include them in your coverage denominator).")


if __name__ == "__main__":
    main()