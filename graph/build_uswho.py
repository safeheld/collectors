"""uswho-v1: who runs the companies the United States government pays, and where each one stands (USAspending award archive, Department of the Treasury, a work of the US government). Each award names the firm, its town and,
where the firm must report them, up to five of its highest paid officers. Kept: the firm with its federal number, trading name, town, state and ZIP code, and the officers' names. Not kept: what they are paid, street, telephone.
Private persons who receive an award are left out. Prints counts only.   Usage: build_uswho.py part <year> <contracts|assistance> (reads one file and saves what it found),
then build_uswho.py merge (puts the parts together and writes the build) | build_uswho.py test <a zip file>"""
import collections, csv, gzip, io, json, os, re, sys, time, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
ASK = "https://api.usaspending.gov/api/v2/bulk_download/list_monthly_files/"; st = collections.Counter(); F, P = {}, {}
NEED = ["recipient_uei", "recipient_name", "action_date", "recipient_country_code", "recipient_city_name", "recipient_state_code"]; OFF = [f"highly_compensated_officer_{i}_name" for i in range(1, 6)]
def read(path):
    z = zipfile.ZipFile(path)
    for m in z.namelist():
        if not m.lower().endswith(".csv"): continue
        R = csv.reader(io.TextIOWrapper(z.open(m), "utf-8", "replace", newline="")); H = {n: i for i, n in enumerate(next(R))}
        if [n for n in NEED + OFF if n not in H]: raise SystemExit("columns missing, nothing written: " + str([n for n in NEED + OFF if n not in H]))
        u, n, d, c, t, s = (H[x] for x in NEED); o = [H[x] for x in OFF]; dba = H.get("recipient_doing_business_as_name"); zc = H.get("recipient_zip_4_code", H.get("recipient_zip_code")); raw = H.get("recipient_name_raw", n)
        for r in R:
            st["awards"] += 1
            if len(r) < len(H): st["short lines"] += 1; continue
            k = r[u]
            if len(k) != 12: continue
            x = F.get(k)
            if x is None or r[d] > x[0]: F[k] = (r[d], r[raw] or r[n], r[c], r[t], r[s], (r[zc] if zc is not None else "")[:5], r[dba] if dba is not None else "")
            for i in o:
                if r[i]:
                    w = (k, " ".join(sorted(norm(r[i])))); y = P.get(w)
                    if y is None: P[w] = [r[d], r[d], r[i]]
                    elif r[d] > y[1]: y[1] = r[d]
                    elif r[d] < y[0]: y[0] = r[d]
    print(os.path.basename(path), "firms", len(F), "officer names", len(P), flush=True)
def part(y, t):
    a = json.load(urllib.request.urlopen(urllib.request.Request(ASK, data=json.dumps({"agency": "all", "fiscal_year": y, "type": t}).encode(), headers={"content-type": "application/json", "User-Agent": UA}), timeout=120)); n = 0
    for f in a.get("monthly_files") or []:
        if f.get("fiscal_year") == y: curl(f["url"], 5000, "/tmp/award.zip"); read("/tmp/award.zip"); os.remove("/tmp/award.zip"); n += 1
    if not n: print("no file yet for", y, t); return
    b = gzip.compress("\n".join([json.dumps(["F", k, *v]) for k, v in F.items()] + [json.dumps(["P", *k, *v]) for k, v in P.items()]).encode(), 5); store.put(f"src/uswho/{y}-{t}.jl.gz", b); print("saved", y, t, "firms", len(F), "officer names", len(P), "bytes", len(b), dict(st))
def merge():
    have = sorted(k for k, _ in store.ls("src/uswho/")); print("parts", len(have), flush=True)
    for q in have:
        for l in gzip.decompress(store.get(q)).decode().split("\n"):
            r = json.loads(l) if l else None
            if not r: continue
            if r[0] == "F":
                if r[1] not in F or r[2] > F[r[1]][0]: F[r[1]] = tuple(r[2:])
            else:
                w = (r[1], r[2]); y = P.get(w)
                if y is None: P[w] = r[3:]
                else:
                    if r[4] > y[1]: y[1] = r[4]
                    if r[3] < y[0]: y[0] = r[3]
        print(q, "firms", len(F), "officer names", len(P), flush=True)
    if len(have) < 6 or len(F) < 300_000: raise SystemExit("too few parts or firms: nothing written")
if TEST: read(ARGS[0])
elif ARGS and ARGS[0] == "part": part(int(ARGS[1]), ARGS[2]); raise SystemExit(0)
else: merge()
W = writer("uswho-v1"); US = {"USA", "US", ""}; run = collections.defaultdict(list); recent = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 3 * 365 * 86400))
for (k, w), v in P.items(): run[k].append((w, *v))
for k, (d, nm, c, town, state, zp, dba) in F.items():
    nm = clean(nm); person = not is_org(nm) and len(norm(nm)) in (2, 3) and "," in nm
    if len(nm) < 2 or person or "REDACTED" in nm.upper() or "MISCELLANEOUS" in nm.upper(): st["private persons and hidden names left out"] += 1; continue
    b = company_bid("US-UEI", k); us = c.upper() in US and bool(state); ev = {"src": "us-usaspending", "seen": DAY, "as_of": d, "url": f"https://www.usaspending.gov/search/?hash=&keyword={k}"}
    if us:
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "trading_name": clean(dba) or None, "ids": [f"US-UEI:{k}"], "country": "US", "region": state, "city": clean(town).title(), "postcode": zp if zp.isdigit() else None, "ev": ev})); W.put("ids", b, {"id": f"US-UEI:{k}", "bid": b, "method": "official_id"}); st["US firms with their town"] += 1
    got = False
    for w, a, z, who in run.get(k, ()):
        if len(norm(who)) < 2 or len(norm(who)) > 6 or re.search(r"[\d@]", who) or is_org(who): st["officer left out"] += 1; continue
        x = person_bid(f"US-UEI-LOCAL:{k}|{w}"); live = z >= recent; got = True; who = clean(who)
        if "," in who and who.count(",") == 1: who = clean(who.split(",")[1] + " " + who.split(",")[0])
        W.put("entities", x, {"bid": x, "kind": "person", "name": who.title() if who.isupper() or who.islower() else who, "method": "unresolved_local"}); st["officers" if live else "past officers"] += 1
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Senior officer named to the US government", "from_date": a[:7], "to_date": None if live else z[:7], "as_of": z, "status": "active" if live else "historic", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev})
    st["firms with a named officer"] += got
print(dict(st)); W.close(dict(st))
