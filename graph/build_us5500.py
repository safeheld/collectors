"""us5500-v1: who signs for American employers. Every company in the United States with a pension, 401(k) or health plan files a yearly return (Form 5500 and 5500-SF) with the Department of Labor, and a named person signs it for the employer
under penalty of perjury. The Department gives the returns away as whole files, renewed every month (US government work, public domain): https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets
Kept: the employer with its federal tax number, name, trading name, town, state, ZIP code and number of plan members, and the person who signed for it, with the day. Not kept: street, telephone, the plan's money. Left out: a signer who
works for an outside administrator, and anybody who signs for ten employers or more (payroll and pension firms sign for thousands). A signature is shown as a signature: the form does not say the person's title.
US banks and bank holding companies are tied to their federal record where name, state and town (or ZIP code) fit one bank only, or where no other bank in the state has the name. Prints counts only.   Usage: build_us5500.py [test] [year ...]  |  build_us5500.py test <zip files> [fdic.json]"""
import collections, csv, io, json, os, re, sys, time, urllib.parse, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); ZIPS = [a for a in ARGS if a.lower().endswith(".zip")]; BANKS = next((a for a in ARGS if a.lower().endswith(".json")), None); YEARS = [int(a) for a in ARGS if re.fullmatch(r"20\d\d", a)] or [int(DAY[:4]) - 2, int(DAY[:4]) - 1]; MANY = 10
LONG = dict(name="SPONSOR_DFE_NAME", ein="SPONS_DFE_EIN", dba="SPONS_DFE_DBA_NAME", city="SPONS_DFE_MAIL_US_CITY", state="SPONS_DFE_MAIL_US_STATE", zip="SPONS_DFE_MAIL_US_ZIP", adm="ADMIN_NAME", same="ADMIN_NAME_SAME_SPON_IND", s1="SPONS_SIGNED_NAME", s2="SPONS_MANUAL_SIGNED_NAME", d1="SPONS_SIGNED_DATE", d2="SPONS_MANUAL_SIGNED_DATE", a1="ADMIN_SIGNED_NAME", a2="ADMIN_MANUAL_SIGNED_NAME", e1="ADMIN_SIGNED_DATE", e2="ADMIN_MANUAL_SIGNED_DATE", n="TOT_PARTCP_BOY_CNT")
SHORT = dict(name="SF_SPONSOR_NAME", ein="SF_SPONS_EIN", dba="SF_SPONSOR_DFE_DBA_NAME", city="SF_SPONS_US_CITY", state="SF_SPONS_US_STATE", zip="SF_SPONS_US_ZIP", adm="SF_ADMIN_NAME", same="SF_ADMIN_NAME_SAME_SPON_IND", s1="SF_SPONS_SIGNED_NAME", s2="SF_SPONS_MANUAL_SIGNED_NAME", d1="SF_SPONS_SIGNED_DATE", d2="SF_SPONS_MANUAL_SIGNED_DATE", a1="SF_ADMIN_SIGNED_NAME", a2="SF_ADMIN_MANUAL_SIGNED_NAME", e1="SF_ADMIN_SIGNED_DATE", e2="SF_ADMIN_MANUAL_SIGN_DATE", n="SF_TOT_PARTCP_BOY_CNT")
F, P = {}, {}   # employer -> newest facts as one line; "employer|person" -> first day, last day, name as signed
tidy = lambda s: " ".join(norm(s)); SUFFIX = re.compile(r"[,\s]+(CPA|C\.P\.A\.|MD|M\.D\.|DDS|D\.D\.S\.|DMD|DO|ESQ|PHD|PH\.D\.|DVM|JR|SR|II|III|IV|PRESIDENT|OWNER|CEO|CFO|TRUSTEE)\.?$", re.I)
def signer(s):   # the name as signed, without degrees and titles; nothing if it is not one person's full name
    s = clean(re.split(r"\s+-\s+|;|/|&|\(|\bAS\b", clean(s))[0])
    for _ in range(3): s = SUFFIX.sub("", s).strip(" ,.")
    if s.count(",") == 1: s = person_name(s)
    w = norm(s); return s if 2 <= len(w) <= 5 and max(map(len, w)) > 2 and not re.search(r"[\d@]", s) and not is_org(s) else None
def read(path):
    z = zipfile.ZipFile(path); m = next(x for x in z.namelist() if x.lower().endswith(".csv")); R = csv.reader(io.TextIOWrapper(z.open(m), "utf-8", "replace", newline="")); H = {c: i for i, c in enumerate(next(R))}; M = LONG if "SPONS_DFE_EIN" in H else SHORT
    if [c for c in M.values() if c not in H]: raise SystemExit("columns missing, nothing written: " + str([c for c in M.values() if c not in H]))
    C = {k: H[c] for k, c in M.items()}
    for r in R:
        st["returns"] += 1
        if len(r) < len(H): st["short lines"] += 1; continue
        e = re.sub(r"\D", "", r[C["ein"]]).zfill(9); nm = clean(r[C["name"]])
        if e == "0" * 9 or len(nm) < 3: st["no tax number or name"] += 1; continue
        own = r[C["same"]] == "1" or not r[C["adm"]].strip() or tidy(r[C["adm"]]) == tidy(nm); who = r[C["s1"]] or r[C["s2"]]; d = (r[C["d1"]] if r[C["s1"]] else r[C["d2"]])[:10]
        if not who.strip() and own: who = r[C["a1"]] or r[C["a2"]]; d = (r[C["e1"]] if r[C["a1"]] else r[C["e2"]])[:10]
        elif not who.strip(): st["signed only by an outside administrator"] += 1
        d = iso(d) or ""; old = F.get(e); ct = re.sub(r"\D", "", r[C["n"]])
        if old is None or d >= old[:10]: F[e] = "\t".join([d.ljust(10), nm, clean(r[C["dba"]]), clean(r[C["city"]]), clean(r[C["state"]])[:2].upper(), re.sub(r"\D", "", r[C["zip"]])[:5], ct])
        if not who.strip(): continue
        s = signer(who)
        if not s: st["signature that is not one person's full name"] += 1; continue
        k = f"{e}|{' '.join(sorted(norm(s)))}"; o = P.get(k)
        if o is None: P[k] = f"{d.ljust(10)}\t{d.ljust(10)}\t{s}"
        else: a, b, x = o.split("\t"); P[k] = "\t".join([min(a, d.ljust(10)), max(b, d.ljust(10)), x])
    print(os.path.basename(path), "returns so far", st["returns"], "employers", len(F), "signers", len(P), flush=True)
if ZIPS:
    for f in ZIPS: read(f)
else:
    for y in YEARS:
        for f in ("F_5500", "F_5500_SF"):
            t = f"/tmp/{f}_{y}.zip"; curl(f"https://askebsa.dol.gov/FOIA%20Files/{y}/Latest/{f}_{y}_Latest.zip", 3600, t); read(t); os.remove(t)
many = collections.Counter(k.split("|")[1] for k in P); drop = {k for k, c in many.items() if c >= MANY}; st["people who sign for ten employers or more, left out"] = len(drop); del many
FIRM = re.compile(r"\b(THE|NA|N A|NATIONAL ASSOCIATION|INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY)\b"); short = lambda s: " ".join(FIRM.sub(" ", " ".join(norm(s))).split())
def banks():   # name + state + town, and name + state + ZIP code, of every bank open today and of the holding company above it; only where one fits
    if BANKS: L = json.load(open(BANKS))
    else:
        L, off = [], 0
        while True:
            d = json.loads(curl("https://api.fdic.gov/banks/institutions?" + urllib.parse.urlencode({"filters": "ACTIVE:1", "fields": "NAME,CERT,CITY,STALP,ZIP,NAMEHCR,RSSDHCR,CITYHCR,STALPHCR", "limit": 1000, "offset": off, "format": "json", "sort_by": "CERT"}))); x = [y["data"] for y in d["data"]]; L += x; off += len(x)
            if not x or off >= d["meta"]["total"]: break
    B = collections.defaultdict(set)
    for r in L:
        i = ("US-FDIC", str(r["CERT"])); s = clean(r.get("STALP")).upper(); B[short(r["NAME"]), s, tidy(r.get("CITY"))].add(i); B[short(r["NAME"]), s, clean(r.get("ZIP"))[:5]].add(i); B[short(r["NAME"]), s, "*"].add(i); h = re.sub(r"\D", "", str(r.get("RSSDHCR") or "")).lstrip("0")
        if h and clean(r.get("NAMEHCR")): B[short(r["NAMEHCR"]), clean(r.get("STALPHCR")).upper(), tidy(r.get("CITYHCR"))].add(("US-RSSD", h))
    if len(L) < 3500: raise SystemExit(f"only {len(L)} banks read: nothing written")
    return {k: next(iter(v)) for k, v in B.items() if len(v) == 1}
BANK = banks(); W = writer("us5500-v1"); RECENT = f"{int(DAY[:4]) - 2}{DAY[4:]}"; ids = collections.defaultdict(list)
for k in P: ids[k[:9]].append(k)
for e, f in F.items():
    d, nm, dba, city, state, zp, ct = f.split("\t"); d = d.strip(); st["employers"] += 1; ks = [k for k in ids.get(e, ()) if k.split("|")[1] not in drop]
    if not ks: st["employers without a person of their own"] += 1; continue   # the employer itself is already held by usx-v1
    b = company_bid("US-EIN", e); ev = no({"src": "us-dol-5500", "as_of": d, "seen": DAY, "url": "https://www.efast.dol.gov/5500Search/"})
    W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "trading_name": dba if dba and norm(dba) != norm(nm) else None, "ids": [f"US-EIN:{e}"], "country": "US", "region": state, "city": city.title(), "postcode": zp if len(zp) == 5 else None, "plan_participants": int(ct) if ct and int(ct) else None, "ev": ev}))
    W.put("ids", b, {"id": f"US-EIN:{e}", "bid": b, "method": "official_id"}); st["employers with a named signer"] += 1
    q = short(nm); t = BANK.get((q, state, tidy(city))) or BANK.get((q, state, zp)); exact = bool(t); t = t or (BANK.get((q, state, "*")) if re.search(r"BANK|SAVINGS", q) else None)   # the last: the only bank of that name in the state
    if t: link(W, {"from": b, "to": company_bid(*t), "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.95 if exact else 0.85, "method": "name+state+town" if exact else "only bank of the name in the state", "ev": ev}); st["tied to a " + ("bank" if t[0] == "US-FDIC" else "bank holding company")] += 1
    last = max(P[k].split("\t")[1] for k in ks)
    for k in ks:
        a, z, s = P[k].split("\t"); z = z.strip(); live = z >= RECENT and P[k].split("\t")[1] == last; x = person_bid(f"US-EIN-LOCAL:{e}|{k.split('|')[1]}"); st["signers, newest return" if live else "signers, earlier return"] += 1
        W.put("entities", x, {"bid": x, "kind": "person", "name": s.title() if s.isupper() or s.islower() else s, "method": "unresolved_local"})
        link(W, {"from": x, "to": b, "type": "signatory_of", "role": "Signed the employer's benefit plan return", "as_of": z, "status": "active" if live else "stated_on_date" if z >= RECENT else "historic", "basis": "source_states", "conf": 0.5, "method": "unresolved_local", "ev": ev})
if not TEST and st["employers with a named signer"] < 400_000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
