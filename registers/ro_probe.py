"""Looks at the Romanian Ministry of Finance's open balance sheets on data.gov.ro: names of the files, the note that explains the columns, and the first line of headings. No company's figures are printed."""
import json, random, subprocess, sys, time, urllib.parse
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; get = lambda u, t=60, n=None: subprocess.run(["curl", "-sSL", "--fail", "-m", str(t), "-A", UA, *(["-r", f"0-{n}"] if n else []), u], capture_output=True).stdout
if not get("https://data.gov.ro/api/3/action/site_read", 45): print("no route from this machine"); sys.exit(0)
for q in ("situatii financiare 2025", "situatii financiare 2024", "bilant 2024"):
    try: d = json.loads(get("https://data.gov.ro/api/3/action/package_search?rows=6&q=" + urllib.parse.quote(q), 120))["result"]
    except Exception as e: print(q, type(e).__name__); continue
    for p in d["results"]:
        print("##", p["title"], "|", p.get("license_title"), "|", (p.get("organization") or {}).get("title"), p.get("metadata_modified", "")[:10])
        for r in p["resources"]: print("   ", r.get("name"), r.get("format"), r.get("size"), r["url"])
        for r in p["resources"]:
            n = r["url"].rsplit("/", 1)[-1].lower()
            if n.endswith((".txt", ".csv")):
                t = get(r["url"], 120, 6000).decode("utf-8", "replace"); print("   >>", n, t[:1600] if any(x in n for x in ("struct", "explic", "legend", "camp", "bl_bs_sl_an")) and "bl_bs" not in n else t.split("\n")[0][:400])
