"""
vat_probe.py - small experiment: generate checksum-valid UK VAT numbers,
check them against HMRC's "Check a UK VAT number" API (v2), save results.

Purpose: measure the hit rate and what the returned names look like
(company vs personal name), as evidence for the brute-force debate topic.
Keep N small (hundreds, not millions).

Usage:
  python vat_probe.py --dry-run -n 20          # only generate numbers, no API
  python vat_probe.py -n 300 --env sandbox     # sandbox (only HMRC test numbers exist)
  python vat_probe.py -n 300 --env production  # needs approved production credentials

  # Public web checker via Selenium (no credentials), human pace:
  python vat_probe.py --web --input found_vrns.csv --show-browser
  python vat_probe.py --web -n 10              # random checksum-valid numbers

Credentials via environment variables:
  HMRC_CLIENT_ID, HMRC_CLIENT_SECRET
"""

import argparse
import csv
import os
import random
import re
import sys
import time

import requests

WEIGHTS = [8, 7, 6, 5, 4, 3, 2]
BASE_URLS = {
    "sandbox": "https://test-api.service.hmrc.gov.uk",
    "production": "https://api.service.hmrc.gov.uk",
}
COMPANY_HINT = re.compile(r"\b(LTD|LIMITED|PLC|LLP|L\.T\.D)\b", re.IGNORECASE)


# ---------------------------------------------------------------- checksum
def check_endings(base7: str) -> dict:
    """Return the valid 2-digit endings for a 7-digit base, per scheme."""
    s = sum(int(d) * w for d, w in zip(base7, WEIGHTS))
    return {
        "mod97": (-s) % 97,        # old scheme: sum + ending == 0 (mod 97)
        "9755": (-s - 55) % 97,    # new scheme: sum + ending + 55 == 0 (mod 97)
    }


def is_valid(vrn: str) -> bool:
    """Validate a 9-digit VRN against either scheme."""
    if not re.fullmatch(r"\d{9}", vrn):
        return False
    endings = check_endings(vrn[:7])
    return int(vrn[7:]) in endings.values()


try:
    from stdnum.gb import vat as stdvat  # also applies HMRC's range rules
except ImportError:
    stdvat = None


def generate_candidates(n: int, seed: int) -> list:
    """Random bases, one random scheme each -> n distinct candidates.
    If python-stdnum is installed, numbers outside HMRC's issued ranges are skipped."""
    rng = random.Random(seed)
    out = {}
    while len(out) < n:
        base = f"{rng.randrange(1, 10**7):07d}"
        scheme, ending = rng.choice(list(check_endings(base).items()))
        vrn = base + f"{ending:02d}"
        if stdvat and not stdvat.is_valid(vrn):
            continue
        out[vrn] = scheme
    return list(out.items())


def self_test():
    # Hand-verified vectors (old scheme, new scheme), plus a bad one
    assert is_valid("333289454"), "old-scheme vector failed"
    assert is_valid("123456727"), "new-scheme vector failed"
    assert not is_valid("333289453"), "bad check digit accepted"
    for vrn, _ in generate_candidates(200, seed=1):
        assert is_valid(vrn)
    if stdvat:
        print("self-test ok (python-stdnum found: range rules applied)")
    else:
        print("self-test ok (tip: pip install python-stdnum to also apply range rules)")


# ---------------------------------------------------------------- HMRC API
def get_token(base_url: str) -> str:
    cid = os.environ.get("HMRC_CLIENT_ID")
    secret = os.environ.get("HMRC_CLIENT_SECRET")
    if not cid or not secret:
        sys.exit("Set HMRC_CLIENT_ID and HMRC_CLIENT_SECRET first.")
    r = requests.post(
        f"{base_url}/oauth/token",
        data={
            "client_id": cid,
            "client_secret": secret,
            "grant_type": "client_credentials",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


class RateLimiter:
    """Guarantees at least `interval` seconds between the START of two requests
    (counting retries too), so we stay safely under HMRC's 3 requests/second."""

    def __init__(self, interval):
        self.interval = interval
        self.last = 0.0

    def wait(self):
        gap = time.monotonic() - self.last
        if gap < self.interval:
            time.sleep(self.interval - gap)
        self.last = time.monotonic()


def lookup(session, base_url, vrn, limiter, max_retries=5):
    """Returns (status, name, postcode). status: valid / not_found / error:<code>."""
    url = f"{base_url}/organisations/vat/check-vat-number/lookup/{vrn}"
    for attempt in range(max_retries):
        limiter.wait()
        r = session.get(url, timeout=30)
        if r.status_code == 200:
            t = r.json().get("target", {})
            addr = t.get("address", {})
            return "valid", t.get("name", ""), addr.get("postcode", "")
        if r.status_code == 404:
            return "not_found", "", ""
        if r.status_code == 429:  # throttled: back off and retry
            wait = r.headers.get("Retry-After")
            pause = float(wait) if wait and wait.isdigit() else 2 ** (attempt + 1)
            print(f"  429 throttled, pausing {pause:.0f}s")
            time.sleep(pause)
            continue
        return f"error:{r.status_code}", "", ""
    return "error:429", "", ""


# ---------------------------------------------------------------- public web checker (Selenium)
WEB_START = "https://www.tax.service.gov.uk/check-vat-number/enter-vat-details"
POSTCODE_RE = re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b")


def make_driver(headless: bool):
    from selenium import webdriver
    opts = webdriver.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    return webdriver.Chrome(options=opts)  # Selenium 4.6+ fetches the driver itself


def parse_result(text: str):
    """Very defensive parser for the result page text.
    Returns (status, name, address, postcode)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    low = text.lower()
    if "429" in low[:500] or "too many requests" in low:
        return "throttled", "", "", ""

    def value_after(label):
        for i, ln in enumerate(lines):
            if ln.lower().startswith(label):
                rest = ln[len(label):].strip(" :")
                return rest or (lines[i + 1] if i + 1 < len(lines) else "")
        return ""

    name = value_after("registered business name")
    if name:
        # address: lines after the address label until the next known label
        addr = []
        for i, ln in enumerate(lines):
            if ln.lower().startswith("registered business address"):
                for nxt in lines[i + 1:i + 8]:
                    if nxt.lower().startswith(("vat registration", "search", "check", "date", "time")):
                        break
                    addr.append(nxt)
                break
        address = ", ".join(addr)
        m = POSTCODE_RE.search(address.upper())
        return "valid", name, address, m.group(0) if m else ""

    if "not valid" in low or "invalid" in low or "not found" in low or "no match" in low:
        return "not_found", "", "", ""
    return "unknown", "", "", ""


def web_lookup(driver, vrn, timeout=20):
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    from selenium.webdriver.common.keys import Keys

    driver.get(WEB_START)
    box = WebDriverWait(driver, timeout).until(EC.presence_of_element_located((By.ID, "target")))

    # GOV.UK cookie banner: its buttons look like the Search button, so get rid of it first
    for label in ("Reject additional cookies", "Hide cookie message", "Hide this message"):
        for btn in driver.find_elements(By.XPATH, f"//button[contains(normalize-space(.), '{label}')]"):
            try:
                if btn.is_displayed():
                    btn.click()
            except Exception:
                pass

    box = driver.find_element(By.ID, "target")
    box.clear()
    box.send_keys(vrn)
    # submit THIS form: the button inside the same <form> as the VAT box (never the cookie banner)
    form = box.find_element(By.XPATH, "./ancestor::form")
    buttons = form.find_elements(By.CSS_SELECTOR, "button[type=submit], button.govuk-button, input[type=submit]")
    if buttons:
        buttons[0].click()
    else:
        box.send_keys(Keys.RETURN)
    # wait until we have left the form page
    WebDriverWait(driver, timeout).until(lambda d: "enter-vat-details" not in d.current_url
                                         or d.find_elements(By.CSS_SELECTOR, ".govuk-error-summary"))
    text = driver.find_element(By.TAG_NAME, "body").text
    return parse_result(text) + (text,)


def read_vrns(path):
    """Read VAT numbers from a CSV (column 'vrn') or a plain text file, one per line."""
    vrns = []
    with open(path, encoding="utf-8") as f:
        sample = f.read(2048)
        f.seek(0)
        if "vrn" in sample.splitlines()[0].lower():
            for row in csv.DictReader(f):
                vrns.append(row.get("vrn") or row.get("VRN") or "")
        else:
            vrns = f.read().split()
    clean = []
    for v in vrns:
        v = re.sub(r"[^0-9]", "", v.upper().replace("GB", ""))
        if len(v) == 9 and is_valid(v):
            clean.append(v)
        elif v:
            print(f"skipping {v}: fails checksum or wrong length")
    return list(dict.fromkeys(clean))  # dedupe, keep order


def run_web(vrns, out, delay, headless):
    print("Starting Chrome (first run can take ~30s while Selenium downloads the driver)...", flush=True)
    driver = make_driver(headless)
    print("Chrome started.", flush=True)
    counts = {}
    debug_saved = set()
    try:
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["vrn", "status", "name", "address", "postcode", "looks_like_company"])
            for i, vrn in enumerate(vrns, 1):
                print(f"[{i}/{len(vrns)}] checking GB{vrn}...", end=" ", flush=True)
                try:
                    status, name, address, postcode, page = web_lookup(driver, vrn)
                except Exception as e:  # timeout, layout change, block page...
                    status, name, address, postcode, page = f"error:{type(e).__name__}", "", "", "", ""
                # save the page text the first time we see each status, to fix the parser if needed
                if status not in debug_saved and page:
                    with open(f"debug_{status.replace(':', '_')}.txt", "w", encoding="utf-8") as dbg:
                        dbg.write(page)
                    debug_saved.add(status)
                company = bool(COMPANY_HINT.search(name)) if name else ""
                w.writerow([vrn, status, name, address, postcode, company])
                f.flush()
                counts[status] = counts.get(status, 0) + 1
                if status == "throttled":
                    print("\nHMRC returned HTTP 429 (Too Many Requests). Stopping. Wait before trying again.")
                    break
                print(f"{status} {name}", flush=True)
                time.sleep(delay + random.uniform(0, 2))  # human pace
    finally:
        driver.quit()
    print("\nSummary:", counts)
    print(f"Results saved to {out}")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=150, help="number of candidates")
    ap.add_argument("--env", choices=BASE_URLS, default="sandbox")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="vat_probe_results.csv")
    ap.add_argument("--delay", type=float, default=0.5,
                    help="min seconds between requests (HMRC limit is 3/s; 0.5 = 2/s, safe margin)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--web", action="store_true",
                    help="use HMRC's public web checker via Selenium instead of the API")
    ap.add_argument("--input", help="file of VAT numbers to check (CSV with 'vrn' column, or one per line)")
    ap.add_argument("--show-browser", action="store_true", help="web mode: show the browser window")
    args = ap.parse_args()

    self_test()

    if args.web:
        if args.input:
            vrns = read_vrns(args.input)
        else:
            vrns = [v for v, _ in generate_candidates(args.n, args.seed)]
        if args.n and len(vrns) > args.n:
            vrns = vrns[:args.n]
        delay = max(args.delay, 4.0)  # never faster than one check every ~4-6 s
        print(f"Web mode: {len(vrns)} numbers, ~{delay + 1:.0f}s each")
        run_web(vrns, args.out, delay, headless=not args.show_browser)
        return

    candidates = generate_candidates(args.n, args.seed)

    if args.dry_run:
        for vrn, scheme in candidates:
            print(f"GB{vrn}  ({scheme})")
        return

    base_url = BASE_URLS[args.env]
    session = requests.Session()
    session.headers.update({
        "Authorization": f"Bearer {get_token(base_url)}",
        "Accept": "application/vnd.hmrc.2.0+json",
    })

    limiter = RateLimiter(max(args.delay, 0.34))  # never faster than ~3/s
    counts = {}
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["vrn", "scheme", "status", "name", "postcode", "looks_like_company"])
        for i, (vrn, scheme) in enumerate(candidates, 1):
            status, name, postcode = lookup(session, base_url, vrn, limiter)
            company = bool(COMPANY_HINT.search(name)) if name else ""
            w.writerow([vrn, scheme, status, name, postcode, company])
            f.flush()  # keep partial results if you stop it
            counts[status] = counts.get(status, 0) + 1
            print(f"[{i}/{len(candidates)}] GB{vrn} {status} {name}")

    valid = counts.get("valid", 0)
    print("\nSummary:", counts)
    print(f"Hit rate: {valid}/{len(candidates)} = {valid / len(candidates):.1%}")
    print(f"Results saved to {args.out}")


if __name__ == "__main__":
    main()
