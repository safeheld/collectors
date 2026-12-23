"""Who owns and runs US hospitals, nursing homes, home health agencies, hospices and clinics: the Medicare enrolment files published by the
Centers for Medicare and Medicaid Services (US public domain). Each provider with its owners, their shares, officers and directors. Counts only."""
import collections, csv, io, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
csv.field_size_limit(10**8); DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); clean = lambda x: " ".join(str(x or "").split())
def curl(u):
    for t in range(6):
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "900", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", u], capture_output=True)
        if r.returncode == 0: return r.stdout
        time.sleep(10 * (t + 1))
    raise SystemExit("not reachable: " + u[:120])
KIND = {"Hospital": "Hospital", "Skilled Nursing Facility": "Nursing home", "Home Health Agency": "Home health agency", "Hospice": "Hospice", "Federally Qualified Health Center": "Community health centre", "Rural Health Clinic": "Rural health clinic"}
cat = json.loads(curl("https://data.cms.gov/data.json"))["dataset"]; FILES = {}
for d in cat:   # one entry per quarter: "Hospital All Owners : 2026-10-01"
    t, _, day_ = clean(d.get("title")).partition(" : "); k = next((k for k in KIND if t in (f"{k} All Owners", f"{k} Enrollments")), None)
    if not k: continue
    for x in d.get("distribution") or []:
        u = x.get("downloadURL") or ""
        if u.lower().endswith(".csv"): FILES[t] = max(FILES.get(t, ("", "")), (day_ or (x.get("title") or "").partition(" : ")[2] or x.get("modified") or "", u))
print("latest", {k: v[0] for k, v in FILES.items()}, flush=True); FILES = {k: v[1] for k, v in FILES.items()}
print("files", sorted(FILES), flush=True); assert sum("Owners" in t for t in FILES) >= 5, [d["title"] for d in cat if "Owner" in d["title"]][:20]
def rows(t): return csv.DictReader(io.StringIO(curl(FILES[t]).decode("utf-8-sig", "replace")))
def iso(s): m = re.match(r"(\d\d)/(\d\d)/(\d{4})", s or ""); return f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else (s or "")[:10] or None
no = lambda d: {k: v for k, v in d.items() if v not in (None, "", [])}
P, W = {}, Writer("uscare-v1", ["entities", "ids", "links"]); PAGE = "https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities"; shown = 0
for t in sorted(FILES):   # what each provider is, from the enrolment file
    if not t.endswith("Enrollments"): continue
    k = KIND[t[:-12]]
    for r in rows(t):
        if shown < 1: shown += 1; print(t, list(r), flush=True)
        a, nm = clean(r.get("ASSOCIATE ID")), clean(r.get("ORGANIZATION NAME"))
        if not a or not nm: continue
        p = P.setdefault(a, {"name": nm, "kinds": set(), "sites": 0, "formed": clean(r.get("INCORPORATION STATE")) or None, "since": iso(r.get("INCORPORATION DATE")), "form": clean(r.get("ORGANIZATION TYPE STRUCTURE")).capitalize() or None, "addr": clean(r.get("ADDRESS LINE 1")), "city": clean(r.get("CITY")), "state": clean(r.get("STATE") or r.get("ENROLLMENT STATE")), "zip": clean(r.get("ZIP CODE"))[:5], "dba": clean(r.get("DOING BUSINESS AS NAME"))})
        p["kinds"].add(k); p["sites"] += 1
print("providers", len(P), flush=True)
OW, X, L = {}, {}, {}
bid = lambda a: company_bid("US-PECOS", a); BIG = re.compile(r"\b(LLC|L L C|INC|CORP|LP|LLP|LTD|TRUST|HOLDINGS?|FOUNDATION|COMPANY|PARTNERS)\b")
for t in sorted(FILES):
    if not t.endswith("All Owners"): continue
    for r in rows(t):
        a, on = clean(r.get("ASSOCIATE ID")), clean(r.get("ORGANIZATION NAME")); o = clean(r.get("ASSOCIATE ID - OWNER")); role = clean(r.get("ROLE TEXT - OWNER")).upper()
        if not a or not on or not o or a == o: continue
        P.setdefault(a, {"name": on, "kinds": {KIND[t[:-11]]}, "sites": 1})
        try: pct = float(r.get("PERCENTAGE OWNERSHIP") or 0)
        except ValueError: pct = 0
        since = iso(r.get("ASSOCIATION DATE - OWNER")); st["rows"] += 1
        if (r.get("TYPE - OWNER") or "").strip() == "I":
            nm = " ".join(clean(r.get(k)) for k in ("FIRST NAME - OWNER", "MIDDLE NAME - OWNER", "LAST NAME - OWNER")); nm = clean(nm)
            if len(nm.split()) < 2: continue
            x = person_bid("US-PECOS-PERSON:" + o); X[x] = nm.title()
        else:
            nm = clean(r.get("ORGANIZATION NAME - OWNER"))
            if len(nm) < 3: continue
            x = bid(o); fl = [w for c, w in (("PRIVATE EQUITY COMPANY - OWNER", "Private equity company"), ("REIT - OWNER", "Real estate investment trust"), ("HOLDING COMPANY - OWNER", "Holding company"), ("INVESTMENT FIRM - OWNER", "Investment firm"), ("CHAIN HOME OFFICE - OWNER", "Chain home office"), ("MANAGEMENT SERVICES COMPANY - OWNER", "Management company"), ("TRUST OR TRUSTEE - OWNER", "Trust")) if (r.get(c) or "").strip() == "Y"]
            OW.setdefault(o, {"name": nm, "city": clean(r.get("CITY - OWNER")), "state": clean(r.get("STATE - OWNER")), "zip": clean(r.get("ZIP CODE - OWNER"))[:5], "activity": ", ".join(fl)})
        b = bid(a)
        if "MORTGAGE" in role or "SECURITY INTEREST" in role: st["lenders left out"] += 1; continue
        if "OWNERSHIP" in role or "PARTNER" in role: k, e = "controls", {"share_pct": round(pct, 2) if 0 < pct <= 100 else None, "control": "Indirect owner" if "INDIRECT" in role else "General partner" if "GENERAL PARTNER" in role else None}
        elif "OFFICER" in role or "DIRECTOR" in role: k, e = "officer_of", {"role": role.capitalize()}
        elif "MANAGERIAL" in role or "MANAGING" in role or "OPERATIONAL" in role: k, e = ("officer_of", {"role": "Managing employee or manager"}) if x[:2] == "pe" else ("controls", {"control": "Operational or managerial control"})
        else: st["other roles left out"] += 1; continue
        q = L.setdefault((x, b, k, e.get("control") or e.get("role")), {**e, "since": since}); q["since"] = min(filter(None, (q["since"], since)), default=None)
        if e.get("share_pct"): q["share_pct"] = max(q.get("share_pct") or 0, e["share_pct"])
    print(t, "owners", len(OW), "people", len(X), "links", len(L), flush=True)
ev = {"src": "us-cms-pecos", "seen": DAY, "url": PAGE}
for a, p in P.items():
    o = OW.pop(a, {}); W.put("entities", bid(a), no({"bid": bid(a), "kind": "company", "name": p["name"], "ids": [f"US-PECOS:{a}"], "country": "US", "region": "CMS", "formed_in": p.get("formed"), "legal_form": p.get("form"), "founded": p.get("since"), "address": p.get("addr"), "city": p.get("city") or o.get("city"), "state": p.get("state") or o.get("state"), "postcode": p.get("zip") or o.get("zip"),
        "trading_name": p["dba"] if p.get("dba") and p["dba"].upper() != p["name"].upper() else None, "activity": ", ".join(sorted(p["kinds"])), "status": "Enrolled in Medicare" + (f", {p['sites']} sites" if p["sites"] > 1 else ""), "ev": ev})); W.put("ids", bid(a), {"id": f"US-PECOS:{a}", "bid": bid(a)}); st["providers"] += 1
for a, o in OW.items():
    W.put("entities", bid(a), no({"bid": bid(a), "kind": "company", "name": o["name"], "ids": [f"US-PECOS:{a}"], "country": "US", "region": "CMS", "city": o["city"], "state": o["state"], "postcode": o["zip"], "activity": o["activity"], "status": "Named as an owner or manager of Medicare providers", "ev": ev})); W.put("ids", bid(a), {"id": f"US-PECOS:{a}", "bid": bid(a)}); st["owner companies"] += 1
for x, nm in X.items(): W.put("entities", x, {"bid": x, "kind": "person", "name": nm, "method": "official_person_id", "ev": ev}); st["people"] += 1
for (x, b, k, _), e in L.items():
    l = no({"from": x, "to": b, "type": k, "share_pct": e.get("share_pct"), "control": e.get("control"), "role": e.get("role"), "status": "active", "from_date": e["since"], "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}); W.put("links", b, l); st[k] += 1
    if shard(x) != shard(b): W.put("links", x, l)
print(dict(st), flush=True); assert st["providers"] > 20000; W.close(dict(st))
