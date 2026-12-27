"""usnpo-v1: assets and revenue of every American tax-exempt organisation, from its last return, with the month its year ended. Source: Internal Revenue Service, exempt organisations master file (public domain, renewed monthly).
The organisations themselves stand in usx-v1 under their employer number. Prints counts only.   Usage: build_usnpo.py [test]"""
import calendar
from readkit import *
st = collections.Counter(); W = Trial("usnpo-v1", ["links"]) if TEST else core.Writer("usnpo-v1", ["links"]); seen = set()
for k in (1, 2, 3, 4):
    for r in csv.DictReader(io.StringIO(curl(f"https://www.irs.gov/pub/irs-soi/eo{k}.csv").decode("utf-8", "replace"))):
        i, y = (r["EIN"] or "").strip().zfill(9), r.get("TAX_PERIOD") or ""; st["organisations"] += 1; f = {}
        for a, b in (("total_assets", "ASSET_AMT"), ("turnover", "REVENUE_AMT")):
            v = (r.get(b) or "").strip()
            if re.fullmatch(r"-?\d+", v) and int(v): f[a] = int(v)
        if len(i) != 9 or i in seen or not f or not re.fullmatch(r"(19|20)\d\d(0[1-9]|1[0-2])", y): continue
        seen.add(i); b = company_bid("US-EIN", i); st["with figures"] += 1; st["year " + y[:4]] += 1
        W.put("links", b, {"from": b, "to": b, "type": "accounts", "status": "filed", "to_date": f"{y[:4]}-{y[4:]}-{calendar.monthrange(int(y[:4]), int(y[4:]))[1]:02d}", "currency": "USD", "standing": "not_graded", "figures": f, "basis": "source_states", "ev": {"src": "us-irs-exempt", "seen": DAY, "url": f"https://apps.irs.gov/app/eos/details/?ein={i}"}})
print(dict(st), flush=True)
if not TEST and st["with figures"] < 300_000: raise SystemExit("too few: nothing written")
W.close(dict(st))
