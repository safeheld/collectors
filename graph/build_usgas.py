"""usgas-v1: natural gas over the United States border: who sold the gas to the company that brought it in or sent it out, in which months, and to or from which country (see trade/us_gas_trades.py).
US Department of Energy, natural gas imports and exports, monthly detail from 2023 and every ship of liquefied gas from 2016: https://www.energy.gov/hgeo/listings/natural-gas-imports-and-exports-monthly-reports . Public domain, the Department asks to be named.
For imports the seller is usually abroad. For exports the seller is the one who sold the gas to the exporter: the buyer abroad is not named, only the country the gas went to. The file does not say where a company is registered, so no country is given to it.
Names that differ only in dots, commas or the way the legal form is written are one company (legalname.py); another legal form stays another company. Left out: names with no sign of an organisation, and lines that name several companies at once. Prints counts only."""
import collections, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
import country_names; from firmname import firm; from legalname import legal; from readkit import is_org
SRC = "us-doe-natural-gas"; URL = "https://www.energy.gov/hgeo/listings/natural-gas-imports-and-exports-monthly-reports"; DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); NAME, PAIR, OWN, strange = {}, {}, {}, set()
TRADE = re.compile(r"\b(GAS|ENERGY|ENERGIA|LNG|GNL|OIL|PIPELINES?|PETROL\w*|PETRO|COMMODITIES|MARKETING|TRADING|RESOURCES|TRANSMISSION|POWER|S E C)\b"); FORM = r"(?:L\.?L\.?C|INC|L\.?P|LTD|LIMITED|CORP)\b\.?"
MANY = re.compile(rf"\bet al\b|\b{FORM}.*\b{FORM}", re.I); FLOW = {"Imports": "import", "Exports": "export", "Re-Exports": "re-export"}
def who(n):   # the record of a company, or None
    if not n: return None
    w = " ".join(norm(n))
    if MANY.search(n): st["several companies in one name: left out"] += 1; return None
    if not (firm(n) or is_org(n) or TRADE.search(w)): st["no sign of an organisation: left out"] += 1; return None
    k, f = legal("US", n)
    if not k: return None
    b = company_bid("US-GAS-TRADER", f"{k}|{f or ''}"); NAME.setdefault(b, collections.Counter())[n] += 1; return b
R = [json.loads(x) for x in gzip.decompress(store.get("oe/us-gas-trades.jl.gz")).decode().split("\n") if x]; assert len(R) >= 1000, f"only {len(R)} lines"
def add(o, r, flow, c):
    o["n"] += r["n"]; o["v"] += r["mmcf"]; o["m"] |= set(r["months"]); o["f"][flow] += r["n"]; o["d"] += [x for x in (r["first"], r["last"]) if x]
    o["c"][(flow, c)] += r["n"]
def lands(o):   # trades by country, goods sent on again included
    q = collections.Counter()
    for (_, c), n in o["c"].items():
        if c: q[c] += n
    return q
new = lambda: {"n": 0, "v": 0.0, "m": set(), "d": [], "f": collections.Counter(), "c": collections.Counter()}
for r in R:
    st["lines"] += 1; flow = FLOW.get(r["activity"]); b = who(r["company"]); s = who(r["supplier"])
    if not flow: st["neither import nor export"] += 1; continue
    c = country_names.code(r["partner_country"])
    if not c and r["partner_country"]: strange.add(r["partner_country"])
    if not b: continue
    add(OWN.setdefault((b, "import" if flow == "import" else "export"), new()), r, flow, c)
    if not s: st["lines without a named seller"] += 1; continue
    if s == b: st["seller is the company itself"] += 1; continue
    add(PAIR.setdefault((s, b), new()), r, flow, c)
print("country names not known", sorted(strange)[:20], flush=True)
newest = max(m for o in OWN.values() for m in o["m"]); y, m = int(newest[:4]), int(newest[5:]); recent = f"{y - 1}-{m:02d}"; D = json.loads(store.get("src/ref/hs4.json") or b"{}"); W = Writer("usgas-v1", ["entities", "links"])
for b in sorted({b for b, _ in OWN} | {s for s, _ in PAIR}): W.put("entities", b, {"bid": b, "kind": "company", "name": NAME[b].most_common(1)[0][0], "identity": "unresolved", "activity": "Trades natural gas over the United States border", "ev": {"src": SRC, "seen": DAY, "url": URL}}); st["companies"] += 1
for (s, b), o in PAIR.items():
    l = {"from": s, "to": b, "type": "shipped_to", "class": "shipment_evidence", "shipments": o["n"], "count_basis": "one for each ship or truck cargo, one a month by pipeline", "volume_mmcf": round(o["v"], 2), "first_seen": min(o["d"], default=None), "last_seen": max(o["d"], default=None), "months": sorted(o["m"]), "products": ["Natural gas"],
         "flows": [{"direction": f, "country": c, "shipments": n} for (f, c), n in o["c"].most_common(12)], "note": "Gas sold to the company that " + (" and ".join([*(["brought it into"] if "import" in o["f"] else []), *(["sent it out of"] if set(o["f"]) - {"import"} else [])])) + " the United States.",
         "basis": "source_states", "conf": 0.9, "method": "name_as_published", "ev": {"src": SRC, "seen": DAY, "url": URL}}
    W.put("links", s, l); st["seller and buyer links"] += 1; st["links with imports"] += "import" in o["f"]; st["links with exports"] += bool(set(o["f"]) - {"import"})
    if shard(s) != shard(b): W.put("links", b, l)
for (b, flow), o in OWN.items():
    W.put("links", b, {"from": b, "to": b, "type": "goods_trade", "flow": flow, "from_date": min(o["d"], default=None), "to_date": max(o["d"], default=None), "months": len(o["m"]), "status": "active" if max(o["m"], default="") >= recent else "ended", "product_lines": 1, "volume_mmcf": round(o["v"], 2),
                       "products": [{"hs4": "2711", "name": (D.get("2711") or "Natural gas")[:110], "months": len(o["m"]), "last": max(o["m"], default=None)}], "origins" if flow == "import" else "destinations": [{"country": c, "shipments": n} for c, n in lands(o).most_common(8)],
                       "basis": "source_states", "conf": 1.0, "method": "own_record", "ev": {"src": SRC, "seen": DAY, "url": URL}}); st["companies by direction"] += 1
print("us gas", dict(st), flush=True); W.close(dict(st))
