"""New York, second layer: the chief executive that each active corporation files with the Department of State, and every earlier name a
New York company has used. Both are joined to the company by its Department of State number. Prints counts only."""
import collections, csv, io, os, re, subprocess, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(__file__)); from core import *
DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); W = Writer("ny-v1", ["entities", "links"])
def pages(ds, sel, where):
    off, n = 0, 400000
    while True:
        u = f"https://data.ny.gov/resource/{ds}.csv?" + urllib.parse.urlencode({"$select": sel, "$where": where, "$order": ":id", "$limit": n, "$offset": off})
        for a in range(6):
            r = subprocess.run(["curl", "-sSfL", "--retry", "4", "--max-time", "900", "-A", "Buckingham-Intelligence/1.0", u], capture_output=True)
            if r.returncode == 0: break
            time.sleep(20 * (a + 1))
        else: raise SystemExit(f"NY {ds} page {off}: {r.stderr[-200:]}")
        L = list(csv.DictReader(io.StringIO(r.stdout.decode("utf8", "replace")))); yield from L; off += n
        if len(L) < n: return
ORG = re.compile(r"\b(LLC|INC|CORP|CORPORATION|COMPANY|LTD|LIMITED|LP|LLP|TRUST|HOLDINGS?|GROUP|PARTNERS|FOUNDATION|ENTERPRISES|ASSOCIATION|BANK|FUND|ESTATE|SERVICES|MANAGEMENT|REALTY|C O|ATTN)\b"); BAD = re.compile(r"^(NONE|NOT|SAME|N A|VACANT|UNKNOWN|THE|SEE|CHIEF|PRESIDENT|TO BE)\b")
for r in pages("n9v6-gdp6", "dos_id,current_entity_name,chairman_name", "chairman_name is not null"):
    n, nm = re.sub(r"\D", "", r["dos_id"]), " ".join(r["chairman_name"].split()).strip(" ,.;:-"); nk = " ".join(norm(re.sub(r"(?i),?\s*\b(president|ceo|chairman|chief executive officer|director|esq|cpa|md|m\.d\.|pres)\b\.?", "", nm)))
    if not n or len(nk.split()) < 2 or BAD.match(nk) or re.search(r"\d", nk): st["not_a_name"] += 1; continue
    if ORG.search(nk): st["organisation_left_out"] += 1; continue
    b = company_bid("US-NY", n); x = person_bid(f"US-NY-LOCAL:{n}|{nk}"); W.put("entities", x, {"bid": x, "kind": "person", "name": nm.title() if nm.isupper() else nm, "method": "unresolved_local"})
    l = {"from": x, "to": b, "type": "officer_of", "role": "Chief executive officer", "status": "active", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": {"src": "us-ny-dos", "seen": DAY}}; W.put("links", b, l); st["chief_executives"] += 1
    if shard(x) != shard(b): W.put("links", x, l)
print("ny", dict(st), flush=True); H = collections.defaultdict(list); kinds = collections.Counter()
for r in pages("ekwr-p59j", "corpid_num,corp_name,name_type,name_status,date_filed", "corp_name is not null"):
    kinds[(r["name_type"], r["name_status"])] += 1; H[re.sub(r"\D", "", r["corpid_num"])].append((r["date_filed"][:10], r["name_type"], r["name_status"], " ".join(r["corp_name"].split())))
print("name kinds", kinds.most_common(12), flush=True)
for n, L in H.items():
    L.sort(); act = [x for x in L if x[2].lower().startswith("a") and "ACTUAL" in x[1].upper()] or [x for x in L if x[2].lower().startswith("a")]; cur = (act or L)[-1][3]; have = {" ".join(norm(cur))}; b = company_bid("US-NY", n)
    for d, t, s, nm in reversed(L):
        k = " ".join(norm(nm))
        if not k or k in have or len(have) > 6: continue
        have.add(k); a = "trading" if re.search("(?i)fict|assum", t) else "former"; st["name_" + a] += 1
        W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "alias": a, "legal": cur, "country": "US", "region": "NY", "ev": {"src": "us-ny-dos", "seen": DAY}})
print("ny", dict(st), flush=True); W.close(dict(st))
