"""Load UK companies (Companies House), their controllers (PSC, ownership bands as reported) and GLEIF entities
and parent links into the graph. Official numbers are the keys; GLEIF adds LEIs and parents, never replaces the UK number."""
import collections, gzip, json, sys, os, re
sys.path.insert(0, os.path.dirname(__file__)); from core import *; import foreign as foreign_ids
import pycountry; from resolve_keys import SUF
ISO_FIX = {"ENGLAND": "GB", "WALES": "GB", "SCOTLAND": "GB", "NORTHERN IRELAND": "GB", "ENGLAND AND WALES": "GB", "UNITED KINGDOM": "GB", "UK": "GB", "GREAT BRITAIN": "GB",
  "USA": "US", "UNITED STATES": "US", "DELAWARE": "US", "NEW YORK": "US", "CALIFORNIA": "US", "BRITISH VIRGIN ISLANDS": "VG", "BVI": "VG", "JERSEY": "JE", "GUERNSEY": "GG",
  "ISLE OF MAN": "IM", "HOLLAND": "NL", "THE NETHERLANDS": "NL", "UAE": "AE", "DUBAI": "AE", "RUSSIA": "RU", "HONG KONG": "HK", "SOUTH KOREA": "KR", "TURKEY": "TR"}
_isoc = {}
def iso(c):
    c = (c or "").strip().upper().rstrip(".")
    if not c: return None
    if c in _isoc: return _isoc[c]
    v = ISO_FIX.get(c)
    if not v:
        try: v = pycountry.countries.lookup(c).alpha_2
        except LookupError:
            try: v = pycountry.subdivisions.lookup(c).country_code   # e.g. Delaware -> US, Ontario -> CA
            except LookupError: v = None
    _isoc[c] = v; return v
def latest(prefix):
    keys = [k for k, _ in store.ls(prefix)]
    stamps = sorted(set(k.split("/")[2] for k in keys if k.count("/") >= 3))
    return stamps[-1], [k for k in keys if k.split("/")[2] == stamps[-1]]
def records(keys):
    for k in sorted(keys):
        if not k.endswith(".jl.gz"): continue
        for line in gzip.decompress(store.get(k)).decode().strip("\n").split("\n"):
            if line: yield k, json.loads(line)
W = Writer("uk-v1", ["entities", "ids", "links"])
# 1. Companies House
ch_stamp, ch_keys = latest("src/uk-ch/")
nums = set(); n = 0; byname = {}; called = {}   # called: number -> every name the register gives it, today and before
for k, r in records(ch_keys):
    num = (r.get("num") or "").strip().upper()
    if not num: continue
    nums.add(num); b = company_bid("GB-CH", num)
    _k = " ".join(norm(r.get("name")))
    if _k: byname[_k] = None if _k in byname else num   # None marks a name shared by several companies
    called[num] = "|".join([_k] + [" ".join(norm(x.get("name") if isinstance(x, dict) else x)) for x in (r.get("prev") or [])])
    W.put("entities", b, {"bid": b, "kind": "company", "name": r.get("name"), "ids": [f"GB-CH:{num}"], "country": "GB",
                          "status": r.get("status"), "legal_form": r.get("cat"), "activity": r.get("sic"), "founded": r.get("inc"),
                          "dissolved": r.get("diss"), "postcode": r.get("pc"), "address": r.get("a1"), "city": r.get("town"),
                          "former_names": r.get("prev"), "ev": {"src": "uk-companies-house", "file": k, "as_of": ch_stamp}})
    W.put("ids", b, {"id": f"GB-CH:{num}", "bid": b, "method": "official_id"}); n += 1
print("UK companies", n, flush=True)
# The number of a corporate owner is typed by hand: "16080891" for 16080981 makes a letting company the owner of an audit firm. A number is believed when the register's own name for it, today's or an earlier one,
# shares a word that tells companies apart with the name typed beside it; if not, the company of exactly the name typed is taken, or the number with one slip of the finger that bears that name
def same(a, num):
    A = {w for w in a.split() if w not in SUF and len(w) > 1}; N = called.get(num, "")
    if not A or not N: return True
    if any(A & set(x.split()) for x in N.split("|")): return True
    j = a.replace(" ", ""); return any(x.replace(" ", "")[:5] == j[:5] or j in x.replace(" ", "") for x in N.split("|"))   # "BIG CO" and "BIGCO"
def slips(n):
    for i in range(len(n) - 1):
        if n[i] != n[i + 1]: yield n[:i] + n[i + 1] + n[i] + n[i + 2:]
    if n.isdigit():
        for i in range(len(n)):
            for d in "0123456789":
                if d != n[i]: yield n[:i] + d + n[i + 1:]
def number_of(reg, name):   # -> number, how it was settled
    a = " ".join(norm(name))
    if same(a, reg): return reg, None
    if byname.get(a): return byname[a], "name"
    hit = {x for x in slips(reg) if x in called and a in called[x].split("|")}
    return (next(iter(hit)), "digit") if len(hit) == 1 else (reg, "differs")
num_st = collections.Counter()
# 2. PSC controllers
BAND = re.compile(r"ownership-of-shares-(\d+)-to-(\d+)-percent|ownership-of-shares-(more-than-25|75-to-100)")
psc_stamp, psc_keys = latest("src/uk-psc/"); pl = 0; foreign = collections.defaultdict(dict)
for k, r in records(psc_keys):
    num = (r.get("num") or "").strip().upper(); cb = company_bid("GB-CH", num)
    kind = r.get("kind") or ""; ctrl = [c for c in (r.get("control") or []) if isinstance(c, str)]
    band = next((c.replace("ownership-of-shares-", "").replace("-percent", "") for c in ctrl if c.startswith("ownership-of-shares")), None)
    ev = {"src": "uk-psc", "file": k, "as_of": psc_stamp, "company": num}
    rec = {"to": cb, "type": "controls", "share_band": band, "control": ctrl, "from_date": r.get("from"), "to_date": r.get("to"),
           "status": "ended" if r.get("to") else "active", "basis": "source_states", "ev": ev}
    if "corporate" in kind or "legal-person" in kind:
        reg = re.sub(r"\s+", "", (r.get("reg_no") or "")).upper()
        uk = (r.get("reg_country") or "").lower() in ("england and wales", "england & wales", "united kingdom", "england", "wales", "scotland", "northern ireland", "uk", "")
        if reg and uk and (reg in nums or reg.zfill(8) in nums):
            reg = reg if reg in nums else reg.zfill(8); real, how = number_of(reg, r.get("name")); num_st[how or "number and name agree"] += 1
            rec.update({"from": company_bid("GB-CH", real), "conf": 1.0, "method": "official_id"} if not how else {"from": company_bid("GB-CH", real), "conf": 0.8 if how == "differs" else 0.9, "method": "official_id_name_differs" if how == "differs" else "name_exact_unique", "stated_name": r.get("name"), "stated_reg_no": r.get("reg_no"),
                "note": "The filing gives this company number under another name; the owner may have been typed wrongly." if how == "differs" else f"The filing gives the number {r.get('reg_no')}, which belongs to another company. The owner is taken by its name.", **({} if how == "differs" else {"identity_basis": "buckingham_infers"})})
        elif uk and byname.get(" ".join(norm(r.get("name")))):
            # UK owner given without a usable number: matched only when exactly one UK company has that exact name
            rec.update({"from": company_bid("GB-CH", byname[" ".join(norm(r.get("name")))]), "conf": 0.9, "method": "name_exact_unique", "identity_basis": "buckingham_infers"})
        else:
            c = None if uk else iso(r.get("reg_country"))
            if c == "FR" and reg.isdigit() and len(reg) in (9, 14):
                rec.update({"from": company_bid("FR-SIREN", reg[:9]), "conf": 1.0, "method": "official_id_crossref"})
            elif c and (reg or r.get("name")):
                # foreign corporate owner: identity minted from its home country + registration number (or name if none given)
                fb, how = foreign_ids.bid(c, reg, r.get("name"))
                W.put("entities", fb, {"bid": fb, "kind": "company", "name": r.get("name"), "country": c, "reg_no": r.get("reg_no") or None,
                                       "identity": "unresolved", "method": how, "ev": ev})
                if how == "country+reg_no":
                    for x in foreign_ids.keys(c, foreign_ids.num(reg)): foreign[(c, x)][fb] = foreign_ids.word(r.get("name"))
                rec.update({"from": fb, "conf": 0.9 if how == "country+reg_no" else 0.6, "method": how})
            else:
                rec.update({"from": None, "conf": 0.0, "method": "unresolved", "name": r.get("name"), "reg_no": r.get("reg_no"), "reg_country": r.get("reg_country")})
    elif "individual" in kind:
        nm = " ".join(norm(re.sub(r"^(MR|MRS|MS|MISS|DR|SIR|LORD|LADY|DAME)\.?\s+", "", (r.get("name") or "").upper())))
        dob = r.get("dob") or ""
        if re.match(r"^\d{4}-\d{1,2}$", dob):
            pb = person_bid(f"GB-PERSON:{nm}|{dob}"); rec.update({"from": pb, "conf": 0.8, "method": "name+dob"})
            W.put("entities", pb, {"bid": pb, "kind": "person", "name": r.get("name"), "birth": birth7(dob), "nationality": r.get("nat"), "residence": r.get("res"), "country": iso(r.get("res")), "method": "name+dob"})
        else:
            rec.update({"from": None, "conf": 0.0, "method": "unresolved", "name": r.get("name")})
    else:
        rec.update({"from": None, "conf": 0.0, "method": "unresolved", "name": r.get("name"), "kind": kind, **({"statement": r["statement"]} if r.get("statement") else {})})
    W.put("links", cb, rec)
    if rec.get("from"): W.put("links", rec["from"], rec)
    pl += 1
print("PSC links", pl, "| corporate owners' numbers", dict(num_st), flush=True)
# 3. GLEIF entities and parents
g_stamp = latest("src/gleif/")[0]
lei_keys = [k for k, _ in store.ls(f"src/gleif/{g_stamp}/lei/")]; rr_keys = [k for k, _ in store.ls(f"src/gleif/{g_stamp}/rr/")]
lei_bid = {}; gl = 0; fr_joined = 0; same = 0
for k, r in records(lei_keys):
    lei = r.get("lei"); ra_id = re.sub(r"\s+", "", (r.get("ra_id") or "")).upper()
    if r.get("country") == "GB" and (ra_id in nums or ra_id.zfill(8) in nums):
        b = company_bid("GB-CH", ra_id if ra_id in nums else ra_id.zfill(8)); method = "official_id_crossref"
    elif r.get("country") == "FR" and ra_id.isdigit() and len(ra_id) in (9, 14):
        # French LEIs carry the SIREN (or SIRET) as their registry number: join to the French company ID.
        b = company_bid("FR-SIREN", ra_id[:9]); method = "official_id_crossref"; fr_joined += 1
        W.put("entities", b, {"bid": b, "kind": "company", "name": r.get("name"), "ids": [f"LEI:{lei}", f"FR-SIREN:{ra_id[:9]}"], "country": "FR",
                              "status": r.get("status"), "ev": {"src": "gleif", "file": k, "as_of": g_stamp}})
    else:
        b = company_bid("LEI", lei); method = "official_id"
        W.put("entities", b, {"bid": b, "kind": "company", "name": r.get("name"), "ids": [f"LEI:{lei}"] + ([f"{r.get('ra')}:{r.get('ra_id')}"] if r.get("ra_id") else []),
                              "country": r.get("juris") or r.get("country"), "status": r.get("status"), "city": r.get("city"), "postcode": r.get("pc"),
                              "ev": {"src": "gleif", "file": k, "as_of": g_stamp}})
    W.put("ids", b, {"id": f"LEI:{lei}", "bid": b, "method": method})
    # join a foreign owner named in the UK ownership register to its LEI record when country and registry number agree
    c2 = (r.get("country") or "").upper()
    if ra_id and c2 and c2 not in ("GB", "FR"):
        for fb, w in {x: w for k2 in foreign_ids.keys(c2, foreign_ids.num(ra_id)) for x, w in foreign.get((c2, k2), {}).items()}.items():
            if w != foreign_ids.word(r.get("name")): continue   # same number, another company (German courts reuse numbers)
            m = {"from": fb, "to": b, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.95,
                 "method": "country+registry_number", "ev": {"src": "gleif", "file": k, "as_of": g_stamp, "lei": lei}}
            W.put("links", fb, m); W.put("links", b, m); same += 1
    lei_bid[lei] = b; gl += 1
rl = 0
for k, r in records(rr_keys):
    a, p = lei_bid.get(r.get("from")), lei_bid.get(r.get("to"))
    if not a or not p: continue
    t = {"IS_DIRECTLY_CONSOLIDATED_BY": "parent_of", "IS_ULTIMATELY_CONSOLIDATED_BY": "ultimate_parent_of",
         "IS_INTERNATIONAL_BRANCH_OF": "branch_of", "IS_FUND-MANAGED_BY": "manages_fund"}.get(r.get("type"), (r.get("type") or "").lower())
    rec = {"from": p, "to": a, "type": t, "status": (r.get("status") or "").lower(), "from_date": r.get("start"), "pct": r.get("pct"),
           "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": {"src": "gleif-rr", "file": k, "as_of": g_stamp}}
    W.put("links", p, rec); W.put("links", a, rec); rl += 1
W.close({"uk_companies": n, "psc_links": pl, "lei_entities": gl, "gleif_links": rl, "lei_joined_fr": fr_joined, "foreign_owner_lei_matches": same})
