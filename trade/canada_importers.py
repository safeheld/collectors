"""Canada: who imports what, from which country (Canadian Importers Database; Innovation, Science and Economic Development Canada, from border agency records). Yearly files, 2012 to 2024.
The list holds the major importers only: those that together make up to 80% of the imports of a product. It names the importer, its town, the product (6 digits) and the country of origin. It does NOT name the foreign supplier and gives no value.
Licence: Open Government Licence - Canada (https://open.canada.ca/en/open-government-licence-canada): free use "including for commercial purposes", with the source named.
Names without a sign of a firm are left out, as they may be private persons. Prints counts only. A year already held is not fetched again unless the word again is given. A dropped connection or a refusal stops the job at once: it is never tried again by itself.
About one importer in eight has its place in the United States: the state is kept, and its country is written as US. Usage: canada_importers.py YEAR [YEAR ...] [again] [test] [file=PATH of a file already fetched, one year only]"""
from kit import *
PROV = {"Ontario", "Quebec", "British Columbia", "Alberta", "Manitoba", "Saskatchewan", "Nova Scotia", "New Brunswick", "Newfoundland and Labrador", "Newfoundland", "Prince Edward Island", "Yukon", "Yukon Territory", "Northwest Territories", "Nunavut"}
FILE = next((a[5:] for a in ARGS if a.startswith("file=")), None)
if not TEST: from core import store; HELD = {k for k, _ in store.ls("oe/ca-importers-")}
for Y in [a for a in ARGS if a.isdigit()]:
    if not TEST and "again" not in ARGS and f"oe/ca-importers-{Y}.jl.gz" in HELD: print(Y, "held already", flush=True); continue
    st = collections.Counter(); A = {}; C = collections.Counter(); f = FILE
    if not f:
        R = json.loads(get("https://open.canada.ca/data/api/3/action/package_search?q=title:importers&rows=60"))["result"]["results"]
        d = next((x for x in R if re.fullmatch(rf"Canadian Importers Database \({Y}\)\s*", x["title"])), None)
        u = next((r["url"] for r in (d or {}).get("resources", []) if re.search(r"byhs6bycountry", r["url"], re.I)), None)
        if not u: print(Y, "no file by product and country"); continue
        f = tempfile.mktemp(prefix="ca" + Y); get(u, f)
    head = open(f, "rb").read(2)
    if head != b"PK": it = csv.reader(open(f, encoding="latin-1", newline=""))
    elif "xl/workbook.bin" in zipfile.ZipFile(f).namelist(): it = xlsb(f)
    else: it = (r for _, rows in sheets(f) for r in rows)
    m = None
    for r in it:
        if m is None:
            h = [clean(x).upper() for x in r]
            if any(x.startswith("HS6") for x in h) and "COUNTRY" in h: m = {"hs": next(i for i, x in enumerate(h) if x.startswith("HS6")), "nm": next(i for i, x in enumerate(h) if x.startswith("COMPANY")), "ct": h.index("COUNTRY"), "pr": next((i for i, x in enumerate(h) if x.startswith("PROVINCE")), None), "ci": next((i for i, x in enumerate(h) if x.startswith("CITY")), None)}
            continue
        g = lambda k: clean(r[m[k]]) if m[k] is not None and m[k] < len(r) else ""
        nm, hs, ct = g("nm"), re.sub(r"\D", "", g("hs").split(".")[0]).zfill(6), g("ct"); st["rows"] += 1
        if not nm or len(hs) != 6 or not ct: st["row without name, product or country"] += 1; continue
        if not firm(nm): st["name without a sign of a firm: left out"] += 1; continue
        a = A.setdefault((nm, g("ci"), g("pr")), {}); a.setdefault(ct, set()).add(hs); C[ct] += 1
    if m is None or st["rows"] < 50_000: raise SystemExit(f"{Y}: too few rows or no heading: {dict(st)}")
    L = [{"name": n, "city": c, "province": p, "country": "CA" if p in PROV else "US" if p else None, "year": int(Y), "from": ct, "hs6": sorted(h)} for (n, c, p), q in A.items() for ct, h in q.items()]
    print(Y, dict(st), "| importers", len(A), "| of them outside Canada", sum(bool(p) and p not in PROV for _, _, p in A), "| importer and country pairs", len(L), "| importers buying from China", sum("China" in q for q in A.values()), "| top countries by rows", C.most_common(6), flush=True)
    save(f"oe/ca-importers-{Y}.jl.gz", L)
    if not FILE: os.remove(f); time.sleep(3)
