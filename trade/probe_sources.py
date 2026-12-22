"""Looks at candidate sources: what is there, how it is laid out, how large it is. Prints headers, field names and counts only."""
import csv, io, json, re, subprocess, collections
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def get(u, *a, t=200): return subprocess.run(["curl", "-sSgL", "--compressed", "--max-time", str(t), "-A", UA, *a, u], capture_output=True).stdout
for s in ("1516", "1718", "1920", "2122", "2324", "2526"):
    try: d = json.loads(get("https://data.gov.hk/en-data/api/3/action/package_show?id=hk-cr-crdata-list-newly-registered-companies-" + s)).get("result") or {}
    except Exception as e: print("P set", s, "none"); continue
    R = d.get("resources", []); print("P set", s, len(R), collections.Counter((r.get("format"), bool(re.search(r"\d{8}\.(xls|csv)$", r.get("url", "")))) for r in R), [r["url"] for r in R[:2]], [r["url"] for r in R[-2:]])
    for u in [r["url"] for r in R if r["url"].endswith(".csv")][:2] + [r["url"] for r in R if r["url"].endswith(".csv")][-2:]:
        b = get(u); t = None
        for enc in ("utf-8-sig", "utf-16", "big5hkscs"):
            try: t = b.decode(enc); break
            except Exception: pass
        L = list(csv.reader(io.StringIO(t or ""))); print("P file", u.split("/")[-1], enc, len(L), L[0] if L else None, [bool(x) for x in L[1]] if len(L) > 1 else None, len(L[1]) if len(L) > 1 else None)
# Thailand, Iowa, Texas, Serbia
for u in ("https://opendata.dbd.go.th/", "https://opendata.dbd.go.th/api/3/action/package_list", "https://data.go.th/api/3/action/package_search?q=juristic&rows=20", "https://data.gov.rs/api/1/datasets/?q=privredna+dru%C5%A1tva&page_size=20", "https://catalogodatos.gub.uy/api/3/action/package_search?q=empresas&rows=30", "https://data.gov.hr/ckan/api/3/action/package_search?q=sudski+registar&rows=10", "https://datos.gob.bo/api/3/action/package_search?q=empresas&rows=10", "https://datos.gob.gt/api/3/action/package_search?q=empresas&rows=10", "https://data.gov.ge/api/3/action/package_search?q=company&rows=10", "https://www.data.gov.my/api/3/action/package_search?q=companies&rows=10", "https://data.gov.gr/api/v1/", "https://data.public.lu/api/1/datasets/?q=rcs&page_size=20", "https://opendata.minjust.gov.kg/"):
    b = get(u, t=60).decode("utf8", "replace")
    try:
        d = json.loads(b); x = (d.get("result") or d) if isinstance(d, dict) else d; x = x if isinstance(x, list) else x.get("results") or x.get("data") or []
        print("P cat", u[:60], len(x), [(str(y.get("name") or y.get("slug"))[:50], str(y.get("title"))[:70]) if isinstance(y, dict) else str(y)[:60] for y in x[:25]])
    except Exception: print("P cat", u[:60], len(b), repr(re.sub(r"<[^>]+>|\s+", " ", b)[:120]))
