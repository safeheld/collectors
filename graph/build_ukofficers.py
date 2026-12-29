"""uk-officers-v1: directors, secretaries and LLP members of British companies, from what registers/uk_officers.py has read from Companies House and kept in src/ch-officers/raw/
(one line a company: number, day read, and for each officer: name, role, appointed, resigned, birth month, nationality, country of residence, occupation, officer number, registration number and register of a corporate officer).
A person with a birth month is the same record as an owner in the ownership register (uk-v1): the record's number is made in the same way, name and birth month. The newest reading of a company stands.
This job never contacts Companies House. No address is held. Prints counts only.
Usage: build_ukofficers.py <job> <jobs>   (each job keeps its own share, as a build of its own: uk-officers-v1-<job>) | build_ukofficers.py test <folder of .jl.gz files>"""
import collections, glob, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import foreign
JOB, JOBS = (int(ARGS[0]), int(ARGS[1])) if len(ARGS) > 1 else (0, 1); ROOT = f"uk-officers-v1-{JOB}" if JOBS > 1 else "uk-officers-v1"; st = collections.Counter()
FILES = sorted(glob.glob(ARGS[0] + "/*.jl.gz")) if TEST else sorted((k for p in ("src/ch-officers/raw/", "src/names/ch-officers/") for k, _ in store.ls(p) if k.endswith(".jl.gz")), key=lambda k: k.rsplit("/", 1)[-1])   # the whole file is saved in the second place
if not FILES: raise SystemExit("nothing in src/ch-officers/raw/ yet: nothing written")
STRIP = {"MR", "MRS", "MS", "MISS", "DR", "SIR", "LORD", "LADY", "DAME"}   # the titles build_uk.py leaves out of a person's number; any other ("Professor") stays in it
UK = re.compile(r"england|wales|scotland|northern ireland|united kingdom|great britain|companies house|cardiff|edinburgh|belfast|^\s*(uk|gb|e\s*&\s*w)\s*$", re.I); LAND = {"ENGLAND": "GB", "WALES": "GB", "SCOTLAND": "GB", "NORTHERN IRELAND": "GB", "UNITED KINGDOM": "GB", "UK": "GB", "GREAT BRITAIN": "GB", "BRITAIN": "GB", "ENGLAND UK": "GB", "IRELAND": "IE", "FRANCE": "FR", "GERMANY": "DE", "UNITED STATES": "US", "USA": "US", "SPAIN": "ES", "ITALY": "IT", "NETHERLANDS": "NL", "JERSEY": "JE", "GUERNSEY": "GG", "ISLE OF MAN": "IM", "INDIA": "IN", "CHINA": "CN", "HONG KONG": "HK", "SWITZERLAND": "CH", "POLAND": "PL", "ROMANIA": "RO", "PAKISTAN": "PK", "UNITED ARAB EMIRATES": "AE", "CYPRUS": "CY", "LUXEMBOURG": "LU", "BELGIUM": "BE", "SWEDEN": "SE", "DENMARK": "DK", "NORWAY": "NO", "PORTUGAL": "PT", "CANADA": "CA", "AUSTRALIA": "AU", "SINGAPORE": "SG", "JAPAN": "JP", "SOUTH AFRICA": "ZA", "TURKEY": "TR", "NIGERIA": "NG"}
ROLE = {"llp-member": "LLP member", "llp-designated-member": "LLP designated member", "judicial-factor": "Judicial factor", "cic-manager": "CIC manager"}
def role_of(r): r = re.sub(r"^corporate-", "", str(r or "")); return ROLE.get(r) or r.replace("-", " ").capitalize() or "Officer"
def named(n):   # "SMITH, John Alan, Dr" -> ("John Alan Smith", the words its number is made of)
    p = [clean(x) for x in str(n or "").split(",")]; sur, fore, title = p[0], p[1] if len(p) > 1 else "", " ".join(p[2:])
    show = clean(f"{fore} {sur.title() if sur.isupper() else sur}"); keep = [w for w in norm(title) if w not in STRIP]; return show, " ".join(keep + norm(f"{fore} {sur}"))
class Part:   # only the shards this job owns
    def __init__(self): self.w = writer(ROOT)
    def put(self, kind, bid, rec):
        if shard(bid) % JOBS == JOB: self.w.put(kind, bid, rec)
HELD = set()   # this job's companies that already have a record of their own
if not TEST:
    for bld in ("uk-v1", "ukgone-v1"):
        for i in range(NS):
            if i % JOBS != JOB: continue
            d = store.get(f"src/graph/{bld}/entities/{i:03d}.jl.gz")
            HELD.update(re.findall(r'"bid":\s?"(co_[0-9a-f]{16})"', gzip.decompress(d).decode()) if d else [])
    print("companies already held, this share", len(HELD), flush=True)
    if len(HELD) < 500000: raise SystemExit("too few companies held: the register builds could not be read, nothing written")
W = Part(); done, seen = set(), set()
for f in reversed(FILES):   # newest first
    for line in reversed(gzip.decompress(open(f, "rb").read() if TEST else store.get(f)).decode().split("\n")):
        if not line: continue
        num, day, L, who, stat = (json.loads(line) + [None, None])[:5]; num = str(num).strip().upper(); gone = str(stat or "").startswith(("dissolved", "converted"))
        if num in done: st["older reading of the same company"] += 1; continue
        done.add(num); b = company_bid("GB-CH", num); st["companies read"] += 1; st["companies with an officer"] += bool(L); ev = {"src": "uk-ch-officers", "seen": day, "company": num, "url": f"https://find-and-update.company-information.service.gov.uk/company/{num}/officers"}; now = False
        if who and shard(b) % JOBS == JOB and b not in HELD:   # a company neither the live register file nor the lists of companies gone gives: closed long ago, or formed since that file stood still (18 November 2026)
            abroad = num[:2] in ("FC", "SF", "NF"); st["companies new to the graph: " + ("from abroad" if abroad else stat or "active")] += 1
            W.put("entities", b, no({"bid": b, "kind": "company", "name": who, "ids": [f"GB-CH:{num}"], "country": None if abroad else "GB", "registered_with": "Companies House, as a company from abroad with a place of business here" if abroad else None, "status": (stat or "active").capitalize(), "as_of": day, "ev": ev}))
        for r in L:
            name, role, a, z, birth, nat, res, occ, oid, reg, place = (list(r) + [None] * 11)[:11]
            if not clean(name): st["no name"] += 1; continue
            corp = str(role or "").startswith("corporate-") or bool(reg)
            if corp:
                n = re.sub(r"\s+", "", str(reg or "")).upper(); n = n.zfill(8) if n.isdigit() else n
                if re.fullmatch(r"\d{8}|[A-Z]{2}\d{6}", n) and UK.search(str(place or "")): x, meth, conf = company_bid("GB-CH", n), "official_id", 1.0
                else:
                    x, meth, conf = foreign.bid(None, None, name)[0], "country+name", 0.6
                    if x not in seen: seen.add(x); W.put("entities", x, no({"bid": x, "kind": "company", "name": clean(name), "reg_no": clean(reg), "registered_with": clean(place), "identity": "unresolved", "ev": ev}))
                st["companies as officers"] += 1
            else:
                show, key = named(name); m = re.fullmatch(r"(\d{4})-(\d{1,2})", str(birth or ""))
                if m: x, meth, conf = person_bid(f"GB-PERSON:{key}|{m.group(1)}-{int(m.group(2))}"), "name+dob", 0.8   # month without a leading nought, as the ownership register's file writes it
                elif oid: x, meth, conf = person_bid(f"GB-CH-OFFICER:{oid}"), "official_id", 0.9
                else: x, meth, conf = person_bid(f"GB-PERSON-LOCAL:{num}|{key}"), "unresolved_local", 0.5
                if x not in seen: seen.add(x); W.put("entities", x, no({"bid": x, "kind": "person", "name": show, "birth": core.birth7(birth), "nationality": clean(nat), "residence": clean(res), "country": LAND.get(" ".join(norm(res))), "method": meth}))
                st["people"] += 1
            if x == b: continue
            l = no({"from": x, "to": b, "type": "officer_of", "role": role_of(role), "from_date": iso(a), "to_date": iso(z), "company_standing": stat if gone else None, "occupation": clean(occ), "status": "ended" if z or gone else "active", "basis": "source_states", "conf": conf, "method": meth, "ev": ev}); now |= not (z or gone)
            W.put("links", b, l); st["officers of a company that has closed" if gone else "officers in post" if not z else "officers who have left"] += 1
            if shard(x) != shard(b): W.put("links", x, l)
        st["companies with an officer in post"] += now
if not TEST and st["companies read"] < 1000: raise SystemExit(f"only {st['companies read']} companies read: nothing written")
W.w.close(dict(st)); print(dict(st))
