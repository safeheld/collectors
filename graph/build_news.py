"""News risk events into the graph. Organisations named in risk-themed articles (src/news/<day>.jl.gz, last 90 days) are
matched to companies that hold an LEI or a financial licence, by their distinctive name words, only where exactly one such
company carries that name worldwide. Each article becomes a dated 'event' on the company with its risk categories, tone and
source URL. Every match is a Buckingham inference and labelled as such."""
import gzip, json, os, sys, collections, datetime
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key
GENERIC = {"BANK", "GROUP", "GOVERNMENT", "POLICE", "COURT", "MINISTRY", "UNIVERSITY", "COMPANY", "INTERNATIONAL", "NATIONAL", "UNITED", "GLOBAL", "HOLDINGS", "CAPITAL", "TRUST", "FUND"}
def gkey(n):
    k = key("ZZ", n)
    if not k: return None
    w = k.split("|", 1)[1]
    if len(w) < 5 or set(w.split()) <= GENERIC: return None
    return w
cut = (datetime.date.today() - datetime.timedelta(days=90)).strftime("%Y%m%d")
files = sorted(k for k, _ in store.ls("src/news/") if k.endswith(".jl.gz") and k.split("/")[-1][:8] >= cut)
arts = []
for f in files:
    for line in gzip.decompress(store.get(f)).decode().strip("\n").split("\n"):
        try: arts.append(json.loads(line))
        except ValueError: pass
need = {k for a in arts for o in a["orgs"] for k in [gkey(o)] if k}
print("articles", len(arts), "organisation names", len(need), flush=True)
lei_bids = set()   # UK companies joined to an LEI carry it in the ids table, not on the entity line
for i in range(NS):
    try: t = gzip.decompress(store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz")).decode()
    except BaseException: continue
    for line in t.strip("\n").split("\n"):
        if '"LEI:' in line:
            try: lei_bids.add(json.loads(line)["bid"])
            except (ValueError, KeyError): pass
print("LEI holders", len(lei_bids), flush=True)
names, lic = {}, {}
for b in ("uk-v1", "licences-v1"):
    for i in range(NS):
        try: t = gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode()
        except BaseException: continue
        for line in t.strip("\n").split("\n"):
            if b == "uk-v1" and '"LEI:' not in line and line[8:27] not in lei_bids and json.loads(line).get("bid") not in lei_bids: continue
            try: e = json.loads(line)
            except ValueError: continue
            if e.get("kind") != "company": continue
            k = gkey(e.get("name"))
            if k not in need: continue
            if b == "licences-v1":   # licensed-firm records only fill names the company registers do not already hold
                if k in names: continue
                lic[k] = None if (k in lic and lic[k] != e["bid"]) else e["bid"]; continue
            names[k] = None if (k in names and names[k] != e["bid"]) else e["bid"]
    print("named companies", b, len(names), flush=True)
for k, v in lic.items(): names.setdefault(k, v)
print("names after licences", len(names), "ambiguous", sum(1 for v in names.values() if v is None), flush=True)
W = Writer("news-v1", ["links"]); st = collections.Counter()
for a in arts:
    for o in a["orgs"]:
        k = gkey(o); b = names.get(k) if k else None
        if not b: st["unmatched" if k not in names else "ambiguous"] += 1; continue
        l = {"from": b, "to": b, "type": "event", "event": "adverse_media", "categories": a["categories"], "themes": a["themes"][:8], "tone": a["tone"],
             "from_date": f"{a['date'][:4]}-{a['date'][4:6]}-{a['date'][6:]}", "status": "reported", "basis": "buckingham_infers", "conf": 0.6,
             "method": "unique_distinctive_name", "named_as": o, "ev": {"src": "gdelt-gkg", "url": a["url"], "publisher": a["source"]}}
        W.put("links", b, l); st["events"] += 1
        for c in a["categories"]: st["events_" + c] += 1
W.close(dict(st))
