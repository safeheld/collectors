"""What the Global LEI Foundation knows about a company beyond its name, from the daily golden copy: when it was created, liquidation and bankruptcy anywhere in the world,
mergers with the company that took over, name changes with their dates, and whether the company still confirms its record each year. One fact line per LEI holder,
plus one proceeding line where the foundation records an insolvency or liquidation. Great Britain and France are left to their gazettes for proceedings. Prints counts only."""
import collections, csv, gzip, io, json, os, sys, time, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(__file__)); from core import *
UA = {"User-Agent": "Buckingham-Intelligence/1.0"}; DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); BID = {}; TEST = int(os.environ.get("TEST_ROWS") or 0)
for i in range(0 if TEST else NS):   # LEI holders filed under a national number
    d = store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"id":"LEI:' in line or '"id": "LEI:' in line:
            r = json.loads(line); v = r["id"][4:]
            if r["bid"] != company_bid("LEI", v): BID[v] = r["bid"]
if not os.path.exists("/tmp/lei.zip"):
    u = json.load(urllib.request.urlopen(urllib.request.Request("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest", headers=UA), timeout=60))["data"]["lei2"]["full_file"]["csv"]["url"]; urllib.request.urlretrieve(u, "/tmp/lei.zip")
z = zipfile.ZipFile("/tmp/lei.zip"); fh = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")); h = next(fh); I = {k: i for i, k in enumerate(h)}; V = "Entity.LegalEntityEvents.LegalEntityEvent.%d."
EV = [(I[(V % k) + "LegalEntityEventType"], I[(V % k) + "LegalEntityEventEffectiveDate"], I[(V % k) + "event_status"], I.get((V % k) + "AffectedFields.1.AffectedField"), I.get((V % k) + "AffectedFields.1.field_xpath")) for k in range(1, 9) if (V % k) + "LegalEntityEventType" in I]
PROC = {"LIQUIDATION": "liquidation", "BANKRUPTCY": "insolvency_proceeding", "INSOLVENCY": "insolvency_proceeding", "VOLUNTARY_ARRANGEMENT": "court_reorganisation"}; GONE = {"MERGERS_AND_ACQUISITIONS": "merged", "ABSORPTION": "merged", "DISSOLUTION": "dissolved", "BREAKUP": "split up", "DEMERGER": "split up"}
c = lambda k: I.get(k); LEI, NM, CR, XD, SU, SN, RS, NR, ES, LJ = (c(k) for k in ("LEI", "Entity.LegalName", "Entity.EntityCreationDate", "Entity.EntityExpirationDate", "Entity.SuccessorEntity.1.SuccessorLEI", "Entity.SuccessorEntity.1.SuccessorEntityName", "Registration.RegistrationStatus", "Registration.NextRenewalDate", "Entity.EntityStatus", "Entity.LegalJurisdiction")); IR = c("Registration.InitialRegistrationDate")
if SU is None: SU, SN = c("Entity.SuccessorEntity.SuccessorLEI"), c("Entity.SuccessorEntity.SuccessorEntityName")
print("columns", {k: v is not None for k, v in dict(created=CR, expired=XD, successor=SU, successor_name=SN, events=EV or None).items()}, [k for k in h if "uccessor" in k][:6], flush=True)
day = lambda s: s[:10] if s and s[:4].isdigit() and "1500" < s[:4] <= DAY[:4] and s[:10] <= DAY else None
def again():   # the file once more from the top
    r = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")); next(r); return r
want = {x[SU] for x in again() if x[SU]}; NAMES = {x[LEI]: " ".join(x[NM].split())[:140] for x in again() if x[LEI] in want}; print("successors named", len(NAMES), "of", len(want), flush=True)
W = None if TEST else Writer("leifacts-v1", ["links"]); show = []
for n, x in enumerate(fh):
    if TEST and n > TEST: break
    if x[ES] == "NULL" or x[RS] in ("ANNULLED", "DUPLICATE"): continue
    v = x[LEI]; b = BID.get(v) or company_bid("LEI", v); st["lei"] += 1; ev = {"src": "gleif", "url": "https://search.gleif.org/#/record/" + v, "seen": DAY}; f = {}; old = []; proc = []; gone = None
    for t, d, s, a, p in EV:
        if not x[t] or x[s] in ("WITHDRAWN_CANCELLED", "IN_PROGRESS") and x[t] not in PROC or x[s] == "WITHDRAWN_CANCELLED": continue
        if x[t] in PROC: proc.append((PROC[x[t]], day(x[d]), x[s]))
        elif x[t] in GONE and x[ES] == "INACTIVE" and (not gone or gone[0] == "dissolved"): gone = (GONE[x[t]], day(x[d]))
        elif x[t] == "CHANGE_LEGAL_NAME" and day(x[d]): old.append(day(x[d]))
    if day(x[CR]) and x[CR][:7] != x[IR][:7] and x[CR][5:10] != "01-01": f["created"] = day(x[CR]); st["created"] += 1
    if x[ES] == "INACTIVE": f["ended"] = (gone or (0, 0))[1] or day(x[XD]); f["how"] = (gone or ("closed",))[0]; st["ended"] += 1
    if SU is not None and x[SU] and x[SU] != v: f["successor"] = BID.get(x[SU]) or company_bid("LEI", x[SU]); f["successor_lei"] = x[SU]; f["successor_name"] = NAMES.get(x[SU]); st["successor"] += 1
    if SN is not None and x[SN] and not f.get("successor_name"): f["successor_name"] = x[SN][:140]
    if old: f["renamed"] = sorted(set(old))[-3:]; st["renamed"] += 1
    if x[RS] == "LAPSED" and x[ES] == "ACTIVE" and day(x[NR]): f["not_confirmed_since"] = day(x[NR]); st["not_confirmed"] += 1
    if f:
        l = {"from": b, "to": b, "type": "event", "event": "lei_facts", "from_date": f.get("ended") or f.get("created") or f.get("not_confirmed_since"), "status": "recorded", **{k: q for k, q in f.items() if q}, "basis": "source_states", "ev": ev}; st["facts"] += 1
        if W: W.put("links", b, l)
        elif len(show) < 4 or "successor" in f and len(show) < 8: show.append((x[NM], l))
    if proc and x[LJ][:2] not in ("GB", "FR"):
        for k in {p[0] for p in proc}:
            q = sorted((p for p in proc if p[0] == k), key=lambda p: p[1] or ""); d0 = q[0][1]; over = x[ES] == "INACTIVE"; end = f.get("ended") if over else None; st["proc_" + k] += 1
            l = {"from": b, "to": b, "type": "event", "event": k, "from_date": d0, "to_date": end, "status": "ended" if over else "active", "outcome": (f.get("how") or "closed") if over else None, "basis": "source_states", "ev": ev}
            if W: W.put("links", b, l)
            elif len(show) < 12: show.append((x[NM], l))
print("lei facts", dict(st), flush=True)
if W: W.close(dict(st))
else: [print(a, json.dumps(l, ensure_ascii=False)[:420]) for a, l in show]
