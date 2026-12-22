"""Regulated firms into the graph: every licence or registration in the Buckingham Licence Register (regulators' own
registers, refreshed weekly) becomes a 'holds_licence' link from the firm to its regulator, with licence type, reference,
status and source. The firm is joined to its permanent company ID by LEI, by French SIREN, or by a unique exact legal name
in the same country (shown as a Buckingham match); otherwise it stands as its own licensed-firm record."""
import csv, gzip, io, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key
import groups
canon = groups.load(); lead = lambda b: canon.get(b, b)   # records already joined as one company count once
rows = list(csv.DictReader(io.StringIO(gzip.decompress(store.get("src/lic/snapshot.csv.gz")).decode())))
REPLACES = {"ca_fintrac_msb": "FINTRAC MSB Registry"}   # a fuller copy of a register replaces the main register's rows for it
for k, _ in store.ls("src/lic/extra/"):   # further registers collected by registers/regulatory.py
    if k.endswith(".csv.gz"):
        rep = REPLACES.get(k.split("/")[-1][:-7])
        if rep: rows = [r for r in rows if r.get("register") != rep]
        extra = list(csv.DictReader(io.StringIO(gzip.decompress(store.get(k)).decode()))); rows += extra; print("extra", k.split("/")[-1], len(extra), flush=True)
print("licences", len(rows), flush=True)
need = {x for x in (key((r.get("country") or "")[:2].upper(), r.get("name")) for r in rows) if x}
lei_bid, names, names_lei, names_us, lei_num = {}, {}, {}, {}, {}
# registers whose reference is the company's own registration number: join on the number itself
NUM = {"SK": "SK-ICO", "CZ": "CZ-ICO", "EE": "EE-REG", "LV": "LV-REG", "NO": "NO-ORG", "FI": "FI-YTUNNUS", "FR": "FR-SIREN", "BR": "BR-CNPJ"}
def number_bids(r):
    c = (r.get("country") or "")[:2].upper(); ref = re.sub(r"[^A-Z0-9]", "", (r.get("reference") or "").upper())
    if r.get("register") in ("EBA Central Register", "Banco Central do Brasil authorised institutions") and c in NUM and ref:
        v = f"{ref[:-1]}-{ref[-1]}" if c == "FI" else ref.zfill(8) if c in ("SK", "CZ", "BR", "EE") else ref
        return [company_bid(NUM[c], v)]
    j = json.loads(r["detail"]).get("jcn") if r.get("detail") else None
    return [company_bid("JP-CN", re.sub(r"\D", "", j))] if j and re.sub(r"\D", "", j) else []
DEAD = re.compile(r"inactive|dissol|terminat|forfeit|withdraw|merg|cancel|delinq|revok|void|expired|noncompl|retired|lapsed", re.I)
want = {b for r in rows for b in number_bids(r)}; have_num = set()
US = {"PENNSYLVANIA": "PA", "NEW YORK": "NY", "TEXAS": "TX", "COLORADO": "CO", "CONNECTICUT": "CT", "OREGON": "OR"}
num = lambda c, x: (c, re.sub(r"[^A-Z0-9]", "", str(x).upper()).lstrip("0C" if c == "IE" else "0"))
for b in ("uk-v1", "fr-v1", "ee-v1", "no-v1", "fi-v1", "lv-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "au-v1", "ca-v1", "jp-v1", "mx-v1", "us-v1", "br-v1-0", "br-v1-1", "br-v1-2", "br-v1-3"):
    for kind in (("ids", "entities") if b in ("uk-v1", "fr-v1") else ("entities",)):
        for i in range(NS):
            try: t = gzip.decompress(store.get(f"src/graph/{b}/{kind}/{i:03d}.jl.gz")).decode()
            except BaseException: continue
            for line in t.strip("\n").split("\n"):
                try: r = json.loads(line)
                except ValueError: continue
                if kind == "ids":
                    if r.get("id", "").startswith("LEI:"): lei_bid[r["id"][4:]] = r["bid"]
                elif r.get("kind") == "company" and r.get("ids") and r.get("identity") != "unresolved":
                    if r["bid"] in want: have_num.add(r["bid"])
                    c = (r.get("country") or "")[:2].upper(); k = key(c, r.get("name"))
                    if (r.get("ev") or {}).get("src") == "gleif" and len(r["ids"]) > 1:   # LEI holders by their own national number, kept with the name as a cross-check
                        lei_num[num(c, r["ids"][1].partition(":")[2])] = (r["bid"], k)
                    if not (k and k in need): continue
                    if b == "us-v1":   # a US name only counts inside its own state: the same name can be another firm elsewhere
                        ks = (k, r.get("region")); live = not DEAD.search(str(r.get("status") or "")); old = names_us.get(ks); b2 = lead(r["bid"])
                        if old is None or live and not old[1]: names_us[ks] = (b2, live)               # a live company takes the name from a dissolved one
                        elif live == old[1] and old[0] != b2: names_us[ks] = (None, live)              # two equal claimants: no match
                        continue
                    d = names_lei if (r.get("ev") or {}).get("src") == "gleif" else names   # national register first, LEI record only as fallback
                    d[k] = None if (k in d and d[k] != lead(r["bid"])) else lead(r["bid"])
    print("index", b, "LEIs", len(lei_bid), "names", len(names), flush=True)
LEI = re.compile(r"\b([A-Z0-9]{18}[0-9]{2})\b")
W = Writer("licences-v1", ["entities", "ids", "links"]); st = collections.Counter(); regs = set()
for r in rows:
    c = (r.get("country") or "")[:2].upper(); ref = (r.get("reference") or "").strip()
    reg = company_bid("REGULATOR", r["register"])
    if reg not in regs:
        regs.add(reg); W.put("entities", reg, {"bid": reg, "kind": "regulator", "name": r["register"], "country": c or None, "ev": {"src": "buckingham-licence-register"}})
    m = LEI.search(ref.upper()); holder, method, conf = None, None, None
    if m and m.group(1) in lei_bid: holder, method, conf = lei_bid[m.group(1)], "lei", 1.0
    elif c == "FR" and re.fullmatch(r"\d{9}", ref): holder, method, conf = company_bid("FR-SIREN", ref), "siren", 1.0
    elif any(b in have_num for b in number_bids(r)): holder, method, conf = next(b for b in number_bids(r) if b in have_num), "registration_number", 1.0
    else:
        k = key(c, r.get("name")); t = names_us.get((k, US.get((r.get("state") or "").upper(), (r.get("state") or "").upper())), (None,))[0] if c == "US" and k else None
        if t: holder, method, conf = t, "state+exact_legal_name_unique", 0.85
        x = lei_num.get(num(c, ref)) if ref and not t and not (k and names.get(k)) else None   # same number and same leading name word as an LEI holder
        if x and x[1] and k and x[1].split("|")[1].split()[0] == k.split("|")[1].split()[0]: holder, method, conf, t = x[0], "lei_registry_number", 0.97, x[0]
        t = t or (names.get(k) if k in names else names_lei.get(k)) if k else None
        if t and not holder: holder, method, conf = t, "country+exact_legal_name_unique", 0.8
    if holder: st["joined_" + method] += 1
    else:
        holder = company_bid("LICENSEE", r["key"]); method, conf = "register_record", 1.0; st["own_record"] += 1
        W.put("entities", holder, {"bid": holder, "kind": "company", "name": r.get("name"), "country": c or None, "identity": "unresolved",
                                   "address": r.get("address") or None, "ev": {"src": "buckingham-licence-register", "register": r["register"]}})
    l = {"from": holder, "to": reg, "type": "holds_licence", "licence_type": r.get("licence_type"), "reference": ref or None,
         "status": r.get("status"), "state": r.get("state") or None, "basis": "source_states", "conf": conf, "method": method,
         "identity_basis": "buckingham_infers" if conf < 1 else "official_id", "detail": json.loads(r["detail"]) if r.get("detail") else None,
         "ev": {"src": "buckingham-licence-register", "register": r["register"], "url": r.get("source_url"), "seen": time.strftime("%Y-%m-%d")}}
    W.put("links", holder, l); W.put("links", reg, l)
W.close({"licences": len(rows), "regulators": len(regs), **dict(st)})
