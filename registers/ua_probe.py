"""Probe open bulk sources (prints dataset and file listings only): Australia ABN bulk extract, Czech public register (justice.cz)."""
import json, urllib.request
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u, t=120): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
try:
    d = json.loads(get("https://data.gov.au/data/api/3/action/package_show?id=abn-bulk-extract"))["result"]
    for r in d.get("resources", []): print("au res", r.get("format"), r.get("size"), r.get("url"))
except Exception as e: print("au error", type(e).__name__, str(e)[:120])
try:
    names = json.loads(get("https://dataor.justice.cz/api/3/action/package_list"))["result"]
    print("cz packages", len(names), names[:8], [n for n in names if "2025" in n or "2026" in n][:20])
    d = json.loads(get("https://dataor.justice.cz/api/3/action/package_show?id=" + next(n for n in names if "sro" in n and "2026" in n)))["result"]
    for r in d.get("resources", []): print("cz res", r.get("format"), r.get("size"), r.get("url"))
except Exception as e: print("cz error", type(e).__name__, str(e)[:160])
