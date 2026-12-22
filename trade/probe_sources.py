"""Looks at candidate sources of filed accounts: Romania, Denmark, Norway, Slovakia, Hungary, Bulgaria. Prints addresses, field names and counts only."""
import json, re, subprocess, collections
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"
def get(u, *a, t=120): return subprocess.run(["curl", "-sSL", "--compressed", "--max-time", str(t), "-A", UA, *a, u], capture_output=True)
def js(u, *a):
    r = get(u, *a)
    try: return json.loads(r.stdout)
    except Exception: print("P not json", u[:110], len(r.stdout), r.stdout[:140], r.stderr[:140]); return {}
for q in ("situatii financiare", "situatii_financiare", "bilant"):
    d = js(f"https://data.gov.ro/api/3/action/package_search?q={q.replace(' ', '%20')}&rows=40&sort=metadata_modified%20desc").get("result") or {}
    for x in d.get("results", []): print("P RO", x["name"][:60], "|", (x.get("organization") or {}).get("name"), "|", [(r.get("format"), (r.get("name") or "")[:50], r.get("url", "")[-90:], r.get("size")) for r in x.get("resources", [])[:6]], len(x.get("resources", [])))
B = "http://distribution.virk.dk/offentliggoerelser/_search"
q = {"size": 2, "query": {"bool": {"must": [{"term": {"offentliggoerelsestype": "regnskab"}}, {"range": {"offentliggoerelsesTidspunkt": {"gte": "2026-06-01", "lt": "2026-06-02"}}}]}}}
d = js(B, "-X", "POST", "-H", "content-type: application/json", "-d", json.dumps(q)); h = d.get("hits") or {}; print("P DK", h.get("total"), [sorted((x.get("_source") or {})) for x in h.get("hits", [])[:1]])
for x in h.get("hits", [])[:1]:
    D = x["_source"].get("dokumenter") or []; print("P DK docs", [(y.get("dokumentType"), y.get("dokumentMimeType"), re.sub(r"[^/]+$", "...", y.get("dokumentUrl", ""))) for y in D])
    for y in D:
        if "xml" in str(y.get("dokumentMimeType")) and "xhtml" not in str(y.get("dokumentMimeType")):
            t = get(y["dokumentUrl"]).stdout.decode("utf8", "replace"); print("P DK xbrl", len(t), collections.Counter(re.findall(r"<(\w+:[A-Z]\w+)[ >]", t)).most_common(90)); break
q["size"] = 0; q["query"] = {"range": {"offentliggoerelsesTidspunkt": {"gte": "2025-01-01", "lt": "2026-01-01"}}}; print("P DK 2025", (js(B, "-X", "POST", "-H", "content-type: application/json", "-d", json.dumps(q)).get("hits") or {}).get("total"))
d = js("https://data.brreg.no/regnskapsregisteret/regnskap/923609016"); print("P NO", type(d).__name__, len(d), json.dumps(d)[:900])
r = get("https://data.brreg.no/regnskapsregisteret/regnskap/923609016", "-I"); print("P NO head", r.stdout[:400])
for u in ("https://www.registeruz.sk/cruz-public/api/zostavy?zmenene-od=2026-12-20", "https://www.registeruz.sk/cruz-public/api/uctovne-jednotky?zmenene-od=2000-01-01&max-zaznamov=10"): r = get(u); print("P SK", u[-50:], r.stdout[:200])
