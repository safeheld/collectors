"""Ukraine EDR (Unified State Register of legal entities): find the open-data file and print its XML tag structure only."""
import json, urllib.request, urllib.parse, zipfile, io, re, os, tempfile
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u, t=600): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)
for pid in ("1c7f3815-3259-45e0-bdf1-64dca07ddc10",):
    try:
        d = json.loads(get(f"https://data.gov.ua/api/3/action/package_show?id={pid}").read())["result"]
        print("dataset", d.get("title")[:80])
        for r in d.get("resources", []): print("res", r.get("format"), r.get("size"), r.get("last_modified"), r.get("url"))
    except Exception as e: print("package error", type(e).__name__, str(e)[:120])
