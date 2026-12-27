"""usmines-v1: who controls the mine operators of the United States, from the Mine Safety and Health Administration (Department of Labor, a work of the US government): Controller and Operator History, whole file, renewed weekly:
https://arlweb.msha.gov/OpenGovernmentData/OGIMSHA.asp . The controller is the person or company at the top that the operator itself must state under the law (30 CFR 41): a person here is the owner. Kept: operator, its mines' state and town of the
office where printed, controller, first and last day. Prints counts only.   Usage: build_usmines.py [test]"""
import collections, csv, io, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
from firmname import firm
B = "https://arlweb.msha.gov/OpenGovernmentData/DataSets/"; st = collections.Counter(); ev = {"src": "us-msha-controllers", "seen": DAY, "url": "https://arlweb.msha.gov/OpenGovernmentData/OGIMSHA.asp"}
def table(f):
    z = zipfile.ZipFile(io.BytesIO(curl(B + f + ".zip"))); yield from csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "latin-1", newline=""), delimiter="|")
STATE = {}   # mine -> state, what it digs
for r in table("Mines"): STATE[r["MINE_ID"]] = (clean(r.get("STATE")).upper()[:2], clean(r.get("PRIMARY_SIC") or "").capitalize(), clean(r.get("CURRENT_MINE_STATUS")))
OP, P = {}, {}
for r in table("ControllerOperatorHistory"):
    st["rows"] += 1; o, on, cn = clean(r["OPERATOR_ID"]), clean(r["OPERATOR_NAME"]), clean(r["CONTROLLER_NAME"])
    if not o or len(on) < 3 or len(cn) < 4: st["no name"] += 1; continue
    a, b = iso(r["CONTROLLER_START_DT"]), iso(r["CONTROLLER_END_DT"]); oe = iso(r["OPERATOR_END_DT"]); end = min(filter(None, (b, oe)), default=None); s, dig, mine = STATE.get(r["MINE_ID"], ("", "", "")); shut = mine.lower().startswith("abandoned")
    x = OP.setdefault(o, {"n": on, "s": collections.Counter(), "dig": dig, "live": False}); x["s"][s] += 1; x["live"] |= not end and not shut
    people = r["CONTROLLER_TYPE"] == "PERSON" and not firm(cn); k = (o, people, " ".join(sorted(norm(cn)))); y = P.get(k)
    if y is None: P[k] = [cn, a, end]
    else:
        y[1] = min(filter(None, (y[1], a)), default=None); y[2] = max(y[2], end) if y[2] and end else None
W = writer("usmines-v1"); seen = set(); named, namednow, held = set(), set(), set(); num = {}
for o, x in OP.items():   # an operator is a firm by its name, or a person trading alone; one without a firm's name is kept only where somebody else controls it
    s = next((c for c, _ in x["s"].most_common() if c), None); b = company_bid("US-MSHA-OP", o); num[o] = b
    W.put("entities", b, no({"bid": b, "kind": "company", "name": x["n"], "ids": [f"US-MSHA-OP:{o}"], "country": "US", "region": s, "activity": "Mine operator" + (f" ({x['dig'].lower()})" if x["dig"] else ""), "status": "Operating a mine" if x["live"] else "No longer operating a mine", "ev": ev})); W.put("ids", b, {"id": f"US-MSHA-OP:{o}", "bid": b, "method": "official_id"}); st["operators"] += 1
for (o, people, k), (cn, a, end) in P.items():
    if k == " ".join(sorted(norm(OP[o]["n"]))): st["trades in the same name as its controller"] += 1; continue
    who = clean(re.sub(r"(?i)[;,]?\s*(et al\.?|estate of)\b", "", cn)).strip(" ,;")
    if people:
        i = person_bid(f"US-MSHA-LOCAL:{o}|{k}"); m = "unresolved_local"; rec = {"bid": i, "kind": "person", "name": who, "method": m}; named.add(o); namednow.add(o) if not end and OP[o]["live"] else None
    else: i, m = foreign.bid("US", None, cn); rec = {"bid": i, "kind": "company", "name": cn, "country": "US", "identity": "unresolved", "ev": ev}; held.add(o)
    if i == num[o]: continue
    if i not in seen: seen.add(i); W.put("entities", i, rec)
    link(W, {"from": i, "to": num[o], "type": "controls", "role": "Controller stated to the mine safety authority (owner, share not stated)" + ("; with others" if re.search(r"(?i)et al", cn) else ""), "from_date": a, "to_date": end, "status": "ended" if end else "active" if OP[o]["live"] else "historic", "basis": "source_states", "conf": 0.9, "method": m, "ev": ev}); st["links, " + ("people" if people else "firms")] += 1
st["operators with a person in control, ever"] = len(named); st["operators with a person in control today"] = len(namednow); st["operators with a firm above them"] = len(held)
if not TEST and st["operators"] < 45000: raise SystemExit("too few operators read: nothing written")
W.close(dict(st))
