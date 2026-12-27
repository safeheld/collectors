"""inllp-v1: India's limited liability partnerships. Source: Ministry of Corporate Affairs' monthly lists, gathered by the India Data Portal of the Indian School of Business (https://ckandev.indiadataportal.com/dataset/company-registrations),
Open Data Commons Attribution License. Two files: everything up to early 2024 with state of the partnership, and the months since. Kept: name, number, state, day formed, trade, how many partners. Never kept: e-mail, address. Prints counts only.   Usage: build_inllp.py [test]"""
import collections, csv, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
U = "https://ckandev.indiadataportal.com/api/3/action/package_show?id=company-registrations"; URL = "https://ckandev.indiadataportal.com/dataset/company-registrations"; st = collections.Counter(); forms = collections.Counter(); T = os.environ.get("RUNNER_TEMP") or "/tmp"
P = json.loads(curl(U, 200))["result"]; R = [r for r in P["resources"] if "LLP" in (r.get("name") or "") and str(r.get("url")).lower().endswith(".csv")]; print("files", len(R), [str(r.get("license") or P.get("license_title")) for r in R], flush=True)
if len(R) != 2 or any("Attribution" not in str(r.get("license") or P.get("license_title")) for r in R): raise SystemExit("the files or the licence line have changed: nothing written")
W = writer("inllp-v1"); G = {}
for r in sorted(R, key=lambda r: "New" not in r["name"]):   # the newer file first: the older one adds the state of the partnership and its partners
    p = f"{T}/llp.csv"; curl(r["url"], 1800, p); day = str(r.get("last_modified"))[:10]
    for x in csv.DictReader(open(p, encoding="utf-8-sig", errors="replace", newline="")):
        x = {k.lower().strip(): clean(v) for k, v in x.items() if k}; st["read"] += 1; n = re.sub(r"\s", "", x.get("llpin", "")).upper(); nm = x.get("llp_name", "")
        if not re.fullmatch(r"[A-Z]{3}-?\d{4}", n) or len(nm) < 3: st["no number of the usual form, or no name"] += 1; forms[re.sub(r"[A-Z]", "A", re.sub(r"\d", "9", n))[:14]] += 1; continue
        n = n if "-" in n else n[:3] + "-" + n[3:]; e = G.setdefault(n, {"day": day}); act = x.get("act_description") or x.get("activity_description") or ""
        for k, v in (("name", nm), ("founded", iso(x.get("incorporation_date") or x.get("registration_date") or "")), ("region", (x.get("state_name") or x.get("state") or "").title()), ("status", x.get("llp_status")), ("partners", x.get("total_partners")), ("activity", act)):
            if v and v.upper() not in ("NA", "N/A", "NAN") and k not in e: e[k] = v
for n, e in G.items():
    b = company_bid("IN-LLPIN", n); s = (e.get("status") or "").capitalize(); s = "" if s == "Not available" else s; q = re.match(r"\d+", str(e.get("partners") or ""))
    W.put("entities", b, no({"bid": b, "kind": "company", "name": e["name"], "ids": [f"IN-LLPIN:{n}"], "country": "IN", "region": e.get("region"), "legal_form": "Limited liability partnership", "status": s or None, "founded": e.get("founded"), "partners": int(q[0]) if q and 0 < int(q[0]) < 1000 else None, "activity": e.get("activity", "").capitalize()[:120] or None, "ev": {"src": "in-mca-llp", "seen": e["day"], "url": URL}}))
    W.put("ids", b, {"id": f"IN-LLPIN:{n}", "bid": b, "method": "official_id"}); st["partnerships"] += 1; st["state " + (s or "not given")] += 1; st["formed " + str(e.get("founded"))[:4]] += 1
print(dict(st), forms.most_common(6), flush=True)
if not TEST and st["partnerships"] < 100_000: raise SystemExit("too few: nothing written")
W.close(dict(st))
