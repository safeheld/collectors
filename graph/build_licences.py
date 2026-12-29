"""Regulated firms into the graph: every licence or registration in the Buckingham Licence Register (regulators' own
registers, refreshed weekly) becomes a 'holds_licence' link from the firm to its regulator, with licence type, reference,
status and source. The firm is joined to its permanent company ID by LEI, by French SIREN, or by a unique exact legal name
in the same country (shown as a Buckingham match); otherwise it stands as its own licensed-firm record."""
import csv, gzip, io, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key, abroad
from legalname import Names, stems, wanted
import groups
canon = groups.load(); lead = lambda b: canon.get(b, b)   # records already joined as one company count once
rows = list(csv.DictReader(io.StringIO(gzip.decompress(store.get("src/lic/snapshot.csv.gz")).decode()))); SEEN = store.stored("src/lic/snapshot.csv.gz")   # the day the registers were read, for each file of them
for r in rows: r["_seen"] = SEEN
REPLACES = {"ca_fintrac_msb": "FINTRAC MSB Registry", "ch_finma": "FINMA authorised banks and securities firms"}   # a fuller copy of a register replaces the main register's rows for it
for k, _ in store.ls("src/lic/extra/"):   # further registers collected by registers/regulatory.py
    if k.endswith(".csv.gz"):
        rep = REPLACES.get(k.split("/")[-1][:-7])
        if rep: rows = [r for r in rows if r.get("register") != rep]
        extra = list(csv.DictReader(io.StringIO(gzip.decompress(store.get(k)).decode()))); SEEN = store.stored(k)
        for r in extra: r["_seen"] = SEEN
        rows += extra; print("extra", k.split("/")[-1], len(extra), flush=True)
INTERNAL = ("VARA",)   # read for our own analysis only until the regulator permits republication: never enters the product
held = len(rows); rows = [r for r in rows if not (r.get("register") or "").startswith(INTERNAL)]; print("licences", len(rows), "kept internal", held - len(rows), flush=True)
need = {w[0] for r in rows for w in wanted((r.get("country") or "")[:2].upper(), r.get("name"))}
lei_bid, names, names_lei, names_us, lei_num = {}, Names(), Names(), {}, {}
# registers whose reference is the company's own registration number: join on the number itself
NUM = {"SK": "SK-ICO", "CZ": "CZ-ICO", "EE": "EE-REG", "LV": "LV-REG", "NO": "NO-ORG", "FI": "FI-YTUNNUS", "FR": "FR-SIREN", "BR": "BR-CNPJ"}
def number_bids(r):
    c = (r.get("country") or "")[:2].upper(); ref = re.sub(r"[^A-Z0-9]", "", (r.get("reference") or "").upper())
    if r.get("register") in ("EBA Central Register", "Banco Central do Brasil authorised institutions", "Securities Commission of Brazil registered participants") and c in NUM and ref:
        v = f"{ref[:-1]}-{ref[-1]}" if c == "FI" else ref.zfill(8) if c in ("SK", "CZ", "BR", "EE") else ref
        return [company_bid(NUM[c], v)]
    m = re.search(r"\bCRD (\d+)", r.get("reference") or "")
    if m and c == "US": return [company_bid("US-CRD", m.group(1))]
    j = json.loads(r["detail"]).get("jcn") if r.get("detail") else None
    return [company_bid("JP-CN", re.sub(r"\D", "", j))] if j and re.sub(r"\D", "", j) else []
DEAD = re.compile(r"inactive|dissol|terminat|forfeit|withdraw|merg|cancel|delinq|revok|void|expired|noncompl|retired|lapsed|removed|struck", re.I)
want = {b for r in rows for b in number_bids(r)}; have_num = set()
US = {"PENNSYLVANIA": "PA", "NEW YORK": "NY", "TEXAS": "TX", "COLORADO": "CO", "CONNECTICUT": "CT", "OREGON": "OR"}
num = lambda c, x: (c, re.sub(r"[^A-Z0-9]", "", str(x).upper()).lstrip("0C" if c == "IE" else "0"))
BUILDS = ("uk-v1", "fr-v1", "ee-v1", "no-v1", "fi-v1", "lv-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "au-v1", "ca-v1", "jp-v1", "mx-v1", "es-v1", "ww-v1", "ro-v1", "co-v1", "pl-v1", "cysi-v1", "de-v1", "ua-v1", "ecmd-v1", "do-v1", "mn-v1", "hk-v1", "dk-v1", "usfin-v1", "reg3-v1", "reg5-v1", "reg2-v1", "reg4-v1", "reg6-v1", "reg7-v1", "reg8-v1", "reg9-v1", "lt-v1", "ge-v1", "in-v1", "in2-v1", "more-v1", "us-v1", "br-v1-0", "br-v1-1", "br-v1-2", "br-v1-3")
def scan(t):   # one shard of one register: what it says about the names and numbers wanted
    b, kind, i = t; d = store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz"); out = []
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if not line: continue
        if kind == "ids":
            if '"LEI:' in line: r = json.loads(line); out.append(("L", r["id"][4:], r["bid"]))
            continue
        if '"kind":"company"' not in line or '"unresolved"' in line: continue
        r = json.loads(line)
        if r.get("kind") != "company" or not r.get("ids"): continue
        if r["bid"] in want: out.append(("N", r["bid"]))
        ab = abroad(r)
        if ab == 1: continue
        c = (r.get("country") or "")[:2].upper(); gl = ab == 2 or (r.get("ev") or {}).get("src") == "gleif"
        if gl and not ab and re.search(r"inactive|annulled|merged|duplicate|retired", str(r.get("status") or ""), re.I): continue   # an old LEI record of a company that has ended is no rival for the name of the one that stands
        for nm in {r.get("name"), r.get("name_en")} - {None}:
            k = key(c, nm)
            if gl and not ab and len(r["ids"]) > 1: out.append(("G", num(c, r["ids"][1].partition(":")[2]), r["bid"], k))   # LEI holders by their own national number, kept with the name as a cross-check
            if b in ("us-v1", "reg2-v1"):
                if k and k in need: out.append(("U", (k, r.get("region")), r["bid"], not DEAD.search(str(r.get("status") or ""))))   # a US name only counts inside its own state: the same name can be another firm elsewhere
            else: out += [("E" if gl else "R", x, r["bid"]) for x in stems(c, nm) if x[0] in need]
    return out
from multiprocessing import get_context
with get_context("fork").Pool(int(os.environ.get("POOL") or 4), maxtasksperchild=64) as pool:
    for res in pool.imap_unordered(scan, [(b, kind, i) for b in BUILDS for kind in (("ids", "entities") if b in ("uk-v1", "fr-v1") else ("entities",)) for i in range(NS)], chunksize=4):
        for x in res:
            if x[0] == "L": lei_bid[x[1]] = x[2]
            elif x[0] == "N": have_num.add(x[1])
            elif x[0] == "G": lei_num[x[1]] = (x[2], x[3])
            elif x[0] == "U":
                ks, b2, live = x[1], lead(x[2]), x[3]; old = names_us.get(ks)
                if old is None or live and not old[1]: names_us[ks] = (b2, live)               # a live company takes the name from a dissolved one
                elif live == old[1] and old[0] != b2: names_us[ks] = (None, live)              # two equal claimants: no match
            else:
                (names_lei if x[0] == "E" else names).load(*x[1], lead(x[2]))                   # national register first, LEI record only as fallback
print("index: LEIs", len(lei_bid), "names", len(names.d), "US names", len(names_us), "numbers", len(have_num), flush=True)
LEI = re.compile(r"\b([A-Z0-9]{18}[0-9]{2})\b")
W = Writer("licences-v1", ["entities", "ids", "links"]); st = collections.Counter(); regs = set(); told = set()
for r in rows:
    c = (r.get("country") or "")[:2].upper(); ref = (r.get("reference") or "").strip()
    reg = company_bid("REGULATOR", r["register"])
    if reg not in regs:
        regs.add(reg); W.put("entities", reg, {"bid": reg, "kind": "regulator", "name": r["register"], "country": c or None, "ev": {"src": "buckingham-licence-register"}})
    det = json.loads(r["detail"]) if r.get("detail") else {}; m = LEI.search(ref.upper()) or LEI.search(str(det.get("lei") or "")); holder, method, conf = None, None, None
    if m and m.group(1) in lei_bid: holder, method, conf = lei_bid[m.group(1)], "lei", 1.0
    elif c == "FR" and re.fullmatch(r"\d{9}", ref): holder, method, conf = company_bid("FR-SIREN", ref), "siren", 1.0
    elif any(b in have_num for b in number_bids(r)): holder, method, conf = next(b for b in number_bids(r) if b in have_num), "registration_number", 1.0
    else:
        k = key(c, r.get("name")); t = names_us.get((k, US.get((r.get("state") or "").upper(), (r.get("state") or "").upper())), (None,))[0] if c == "US" and k else None
        nat = names.find(c, r.get("name")); nat = nat if nat is None or nat is False else nat[0]   # the one company of this name and form in its national register; False: the name is there, for more than one
        if t: holder, method, conf = t, "state+exact_legal_name_unique", 0.85
        x = (lei_num.get(num(c, det["company_number"])) if det.get("company_number") else None) or lei_num.get(num(c, ref)) if (ref or det.get("company_number")) and not t and not nat else None   # same number and same leading name word as an LEI holder
        if x and x[1] and k and x[1].split("|")[1].split()[0] == k.split("|")[1].split()[0]: holder, method, conf, t = x[0], "lei_registry_number", 0.97, x[0]
        lg = names_lei.find(c, r.get("name")) if nat is None else None; t = t or nat or (lg[0] if lg else None)
        if t and not holder: holder, method, conf = t, "country+exact_legal_name_unique", 0.8
    if holder: st["joined_" + method] += 1; st["joined, " + c] += 1; en = det.get("name_en")
    if holder and en and method == "registration_number" and norm(en) != norm(r.get("name")) and (holder, en) not in told:   # the regulator's own English name of the firm, by the company's number: a further name to find it by
        told.add((holder, en)); st["English names from the regulator"] += 1
        W.put("entities", holder, {"bid": holder, "kind": "company", "name": en, "alias": "other" if re.search("[A-Za-z]{3}", r.get("name") or "") else "en", "legal": r.get("name"), "country": c or None, "ev": {"src": "buckingham-licence-register", "register": r["register"], "url": r.get("source_url")}})
    if not holder:
        holder = company_bid("LICENSEE", r["key"]); method, conf = "register_record", 1.0; st["own_record"] += 1; st["own record, " + c] += 1
        W.put("entities", holder, {"bid": holder, "kind": "company", "name": r.get("name"), "country": c or None, "identity": "unresolved",
                                   "address": r.get("address") or None, "ev": {"src": "buckingham-licence-register", "register": r["register"]}})
    l = {"from": holder, "to": reg, "type": "holds_licence", "licence_type": r.get("licence_type"), "reference": ref or None,
         "status": r.get("status"), "state": r.get("state") or None, "basis": "source_states", "conf": conf, "method": method,
         "identity_basis": "buckingham_infers" if conf < 1 else "official_id", "detail": det or None,
         "ev": {"src": "buckingham-licence-register", "register": r["register"], "url": r.get("source_url"), "seen": r.get("_seen") or time.strftime("%Y-%m-%d")}}
    if det.get("person") and det.get("person_role") and len(norm(det["person"])) > 1:   # the register itself names who represents the firm
        x = person_bid(f"LICENCE-LOCAL:{holder}|{' '.join(sorted(norm(det['person'])))}"); o = {"from": x, "to": holder, "type": "officer_of", "role": det["person_role"][:80], "status": "active", "basis": "source_states", "conf": 0.8, "method": "unresolved_local", "ev": l["ev"]}
        W.put("entities", x, {"bid": x, "kind": "person", "name": det["person"], "method": "unresolved_local"}); W.put("links", x, o); W.put("links", holder, o); st["people who represent a firm"] += 1
    W.put("links", holder, l)   # kept with the firm only: one regulator can have tens of thousands
print("licences", len(rows), dict(st.most_common(90)), flush=True); W.close({"licences": len(rows), "regulators": len(regs), **dict(st)})
