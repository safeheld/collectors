"""HMRC supervised businesses into the graph.
Each HMRC registration gets its own permanent ID from its official MLR number, with a 'supervised_by HMRC' link.
Matching to a Companies House company is a Buckingham inference: proposed only when exactly one UK company has the
same cleaned legal name and the same postcode district; otherwise left unresolved (several candidates are listed)."""
import gzip, json, sys, os, re
sys.path.insert(0, os.path.dirname(__file__)); from core import *
SUFFIX = {"LTD", "LIMITED", "PLC", "LLP", "LP", "CO", "COMPANY", "THE"}
def key(name): return " ".join(w for w in norm(name) if w not in SUFFIX)
# Companies House index: cleaned name -> [(number, postcode district)]
keys = [k for k, _ in store.ls("src/uk-ch/")]
stamp = sorted(set(k.split("/")[2] for k in keys))[-1]
idx = {}
for k in sorted(x for x in keys if x.split("/")[2] == stamp and x.endswith(".jl.gz")):
    for line in gzip.decompress(store.get(k)).decode().strip("\n").split("\n"):
        r = json.loads(line); nm = key(r.get("name"))
        if nm: idx.setdefault(nm, []).append((r["num"], (r.get("pc") or "").split(" ")[0].upper()))
print("CH names indexed", len(idx), flush=True)
hm = [k for k, _ in store.ls("oe/") if k.startswith("oe/uk-hmrc-") and k.endswith(".jl.gz")]
src = sorted(hm)[-1]
W = Writer("uk-hmrc-v1", ["entities", "ids", "links"])
seen = set(); stats = {"registrations": 0, "probable": 0, "competing": 0, "unresolved": 0}
SECT = ["Money Service Businesses", "High Value Dealer", "Accountancy Service Provider", "Trust or Company Service Provider", "Estate Agency Business",
        "Bill Payment Service Providers", "IT and Digital Payment Service Providers", "Art Market Participant", "Letting Agency Businesses"]
sup = company_bid("GB-REGULATOR", "HMRC-AML")
W.put("entities", sup, {"bid": sup, "kind": "regulator", "name": "HM Revenue & Customs (anti-money laundering supervision)", "country": "GB"})
for line in gzip.decompress(store.get(src)).decode().strip("\n").split("\n"):
    r = json.loads(line); reg = (r.get("MLR Registration Number") or "").strip()
    if not reg or reg in seen: continue
    seen.add(reg); stats["registrations"] += 1
    b = company_bid("GB-MLR", reg)
    sectors = [s for s in SECT if r.get(s) == "Yes"]
    ev = {"src": "hmrc-supervised-business-register", "file": src, "mlr": reg}
    W.put("entities", b, {"bid": b, "kind": "registration", "name": r.get("Business Name"), "trading_name": r.get("Trading Name"),
                          "ids": [f"GB-MLR:{reg}"], "country": "GB", "postcode_district": r.get("Postcode"), "status": r.get("Status"), "ev": ev})
    W.put("ids", b, {"id": f"GB-MLR:{reg}", "bid": b, "method": "official_id"})
    rec = {"from": b, "to": sup, "type": "supervised_by", "sectors": sectors, "status": r.get("Status"), "legal_basis": "Money Laundering Regulations 2017 reg 54",
           "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}
    W.put("links", b, rec); W.put("links", sup, rec)
    cands = [n for n, pc in idx.get(key(r.get("Business Name")), []) if pc and pc == (r.get("Postcode") or "").split(" ")[0].upper()]
    if len(cands) == 1:
        cb = company_bid("GB-CH", cands[0]); stats["probable"] += 1
        m = {"from": b, "to": cb, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.85, "method": "name+postcode_district", "ev": ev}
        W.put("links", b, m); W.put("links", cb, m)
    elif len(cands) > 1:
        stats["competing"] += 1
        W.put("links", b, {"from": b, "to": None, "type": "same_as", "basis": "buckingham_infers", "state": "competing", "candidates": [company_bid("GB-CH", c) for c in cands], "method": "name+postcode_district", "ev": ev})
    else:
        stats["unresolved"] += 1
W.close(stats)
