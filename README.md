## How to run

### Requirements
- Python 3
- Google Chrome (for the Selenium checker)
- Packages: `pip install pandas requests beautifulsoup4 selenium python-stdnum`
- Environment variable `DIFFBOT_TOKEN` (Diffbot API token)
- Companies House Free Company Data Product CSV (see Sources). It is about 2.6 GB, so it is not in the repo.

### Pipeline

1. **Sample.** `sample.csv` is the exact sample used in the results: 1,001 live companies, 143 from each of the 7 groups, seed 2026. To draw a new one:
   ```
   python find_vat.py --companies BasicCompanyDataAsOneFile-2026-11-01.csv --per-group 143 --sample-only
   ```
   This overwrites `sample.csv`, and a different Companies House snapshot gives a different sample.

2. **Find websites and VAT numbers.** One Diffbot search per company. Saves `sites_1000.csv` and `found_vrns_sites_1000.csv`.
   ```
   python find_site_vat.py --sample sample.csv --shuffle --tag 1000
   ```

3. **Check the numbers on the HMRC web checker.** HMRC stops answering after about 25-30 lookups per session, so run this in batches and merge the output files into `checked_1000.csv`.
   ```
   python vat_probe.py --web --input found_vrns_sites_1000.csv --out checked1_1000.csv --delay 4
   ```

4. **Match HMRC's name and postcode against Companies House.** Prints a summary per group and saves `matches_1000.csv`.
   ```
   python match.py --found found_vrns_sites_1000.csv --checked checked_1000.csv --out matches_1000.csv
   ```

### Earlier experiments
- Brute-force probe (random checksum-valid numbers): `python vat_probe.py --web -n 150 --delay 4`
- Search with "VAT" and check up to 15 candidates per company: `python find_vat.py --sample sample.csv`, then `python verify_until_match.py`

### Output files
- `sample.csv`: the sampled companies
- `sites_1000.csv`: website candidates per company
- `found_vrns_sites_1000.csv`: VAT numbers found on websites
- `checked_1000.csv`: HMRC results
- `matches_1000.csv`: final verdict per company