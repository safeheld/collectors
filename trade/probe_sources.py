"""Looks at open data that this project's own workspace cannot reach: which yearly account files and registers are published, how large, which fields. Prints names, sizes and headings only."""
import json, subprocess, urllib.parse
UA = "Mozilla/5.0 (compatible; Buckingham-Intelligence/1.0; hello@safeheld.com)"
def get(u, n=None, t=90):
    a = ["curl", "-sSL", "-m", str(t), "-A", UA] + (["-r", f"0-{n}"] if n else []) + [u]
    r = subprocess.run(a, capture_output=True); return r.stdout[: n or None], r.returncode, r.stderr.decode()[:120]
def ckan(base, q, rows=12):
    b, c, e = get(f"{base}/api/3/action/package_search?q={urllib.parse.quote(q)}&rows={rows}&sort=metadata_modified%20desc"); print("==", base, "|", q, "|", c, e)
    try: R = json.loads(b)["result"]["results"]
    except Exception as x: print("   not read", type(x).__name__, b[:80]); return []
    out = []
    for p in R:
        print("  *", p.get("title", "")[:110] if isinstance(p.get("title"), str) else p.get("title"), "|", (p.get("organization") or {}).get("title"), "|", (p.get("metadata_modified") or "")[:10], "|", p.get("license_id"))
        for r in p.get("resources", [])[:14]: print("      ", str(r.get("name"))[:80], r.get("format"), r.get("size"), r.get("url")); out.append(r.get("url"))
    return out
L = ckan("https://data.gov.ro", "situatii financiare", 14); ckan("https://data.gov.ro", "bilant", 6)
f = [u for u in L if u and ("BL_BS_SL" in u.upper() or "2024" in u or "2025" in u) and u.lower().endswith((".txt", ".csv"))][:4]
for u in f: b, c, e = get(u, 1500); print("--", u, c, e); print(b.decode("utf-8", "replace")[:900])
ckan("https://data.gov.ua", "фінансова звітність підприємств", 8)
ckan("https://dataset.gov.md", "rapoarte financiare", 6); ckan("https://opendata.rks-gov.net", "biznes", 8)
for u in ("https://data.gov.sk/api/3/action/package_search?q=uctovne&rows=3", "https://www.registeruz.sk/cruz-public/api/uctovne-jednotky?zmenene-od=2026-12-20", "https://data.gov.hr/ckan/api/3/action/package_search?q=sudski%20registar&rows=3", "https://data.gov.gr/api/3/action/package_search?q=gemi&rows=3", "https://data.gov.bg/", "https://data.egov.bg/data/search?q=търговски+регистър"):
    b, c, e = get(u, 700, 40); print("--", u, c, e, b.decode("utf-8", "replace")[:500].replace("\n", " "))
