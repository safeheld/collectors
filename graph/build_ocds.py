"""ocds-v1: who each public body buys from, in every country whose own procurement authority publishes its awards in the Open Contracting standard
under a licence that allows business use (list with each licence line: ocds_publishers.json; publishers already held through TED, AusTender, Contracts Finder and Find a Tender are not in it; the yearly files are served by the
Open Contracting Partnership's data registry, which copies each authority's own publication unchanged).
One link per supplier and public buyer: number of awards, total value, first and last date. A supplier carries its national number when the record
gives one. Private persons are left out: a supplier is kept only when its number is of a kind issued to organisations, or its name carries an
organisation word. Subcontractors named in a record are linked to the main supplier. Prints counts only.
Run: python3 build_ocds.py <publisher id> [year ...] [--max-mb N]     e.g. python3 build_ocds.py italy_anac 2026"""
import json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supply_shape import *
PUB = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ocds_publishers.json")))
A = [a for a in ARGS if not a.startswith("--")]; MAX = float(sys.argv[sys.argv.index("--max-mb") + 1]) if "--max-mb" in sys.argv else None
if not A or A[0] not in PUB: raise SystemExit("publisher id needed, one of: " + " ".join(sorted(PUB)))
SID = A[0]; P = PUB[SID]; C = P["country"]
if not P["commercial_reuse"]: raise SystemExit(f"{SID}: licence does not allow business use ({P['licence']}); nothing read")
YEARS = [y for y in A[1:] if y in P["years"]] or P["years"]
# which national numbers belong to organisations and which to private persons (a person's number is never kept)
def cnpj(i):   # 14 digits with both check digits right
    i = i.zfill(14)
    for n in (12, 13):
        t = sum(int(c) * w for c, w in zip(i[:n], ([6] if n == 13 else []) + [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])) % 11
        if int(i[n]) != (0 if t < 2 else 11 - t): return None
    return i[:8] if len(set(i)) > 1 else None
def org_number(scheme, raw, name):
    """(scheme, number) as the house writes it, or None when the number is a private person's, unclear or of an unknown kind."""
    raw = str(raw or ""); s = (scheme or "").upper(); i = re.sub(r"[^0-9A-Z]", "", re.sub(r"^[A-Z]{2}-[A-Z]{2,4}-", "", raw.upper())); num_ = lambda p: re.fullmatch(p, i)
    if s == "IT-CF": i = re.sub(r"^IT", "", i); return ("IT-CF", i) if re.fullmatch(r"\d{11}", i) and int(i) else None   # 11 digits: organisation; 16 letters and digits: person
    if s == "BR-CNPJ": n = cnpj(i) if num_(r"\d{12,14}") else None; return ("BR-CNPJ", n) if n else None                 # 11 digits: a person
    if s == "EC-RUC": m = re.search(r"(?<!\d)\d{13}(?!\d)", raw); return ("EC-RUC", m[0]) if m and m[0][2] in "69" else None   # third digit 9 private company, 6 public body; 0 to 5 a person
    if s == "PE-RUC": return ("PE-RUC", i) if num_(r"20\d{9}") else None          # begins 20: organisation; 10: person
    if s == "PY-RUC": return ("PY-RUC", i[:8]) if num_(r"80\d{7}") else None     # begins 80: organisation; the last digit is a check digit
    if s == "HN-RTN": return ("HN-RTN", i) if num_(r"\d{4}9\d{9}") else None     # fifth digit 9: organisation; otherwise built on a person's identity number
    if s == "GR-VAT": return ("GR-AFM", i) if num_(r"(9|8|09)\d+") and len(i) == 9 else None   # numbers beginning 8, 9 and 09 are issued to legal persons
    if s == "BG-EIK": return ("BG-EIK", i[:9]) if num_(r"\d{9}(\d{4})?") and not re.match(r"(ЕТ|ET)\b", clean(name).strip('"„“ ')) else None   # ET: a sole trader under the owner's name
    if s in ("FR-RCS", "FR-SIRET"): return ("FR-SIREN", i[:9]) if num_(r"\d{14}|\d{9}") and is_org(name) else None
    if s == "GT-NIT": return ("GT-NIT", i) if num_(r"\d{4,9}[0-9K]") and is_org(name) else None
    if s == "ZM-PCR": return ("ZM-PACRA", i) if num_(r"1\d{11}") and is_org(name) else None
    if not s and C == "UY": return ("UY-RUT", i[1:]) if num_(r"R\d{12}") and is_org(name) else None   # R: tax number; C: a person's identity card
    if not s and C == "SI": return ("SI-MAT", i[:7]) if num_(r"\d{10}") and is_org(name) else None
    return None
SEEN = set(); S, B, PAIR, SUB, st = {}, {}, {}, {}, collections.Counter()   # supplier key -> (name, scheme, number, country); buyer key -> name; (supplier, buyer, currency) -> totals
def party_key(ref, parties):
    """Returns the key of an organisation named in a record, or None for a private person or an empty name."""
    p = parties.get(ref.get("id")) or {}; idn = p.get("identifier") or {}; name = clean(idn.get("legalName") or p.get("name") or ref.get("name")).split(" | ")[0]
    if len(name) < 3: return None
    if C == "BR": name = clean(re.sub(r"(?:\bC\W?P\W?F\W*)?(?<!\d)\d{3}[ .]?\d{3}[ .]?\d{3}[ .\-]{0,3}\d{2}(?!\d)", "", name))   # a one-person business is often named after its owner with the personal tax number: never kept
    n = org_number(clean(idn.get("scheme")) or None, idn.get("id"), name)
    if not n and (not is_org(name) or not norm(name)): return None
    k = n or ("NAME", C + "|" + " ".join(norm(name))); scheme, n, cc = (n[0], n[1], C) if n else (None, None, C)
    if k not in S: S[k] = (name, scheme, n, cc)
    return k
for y in YEARS:
    url = f"https://data.open-contracting.org/en/publication/{P['id']}/download?name={y}.jsonl.gz"; n0 = st["records"]
    for line in gz_lines(url, MAX):
        try: r = json.loads(line)
        except ValueError: st["line_not_read"] += 1; continue
        st["records"] += 1; parties = {x.get("id"): x for x in r.get("parties") or [] if isinstance(x, dict)}
        b = r.get("buyer") or (r.get("tender") or {}).get("procuringEntity") or next((x for x in parties.values() if "buyer" in (x.get("roles") or [])), None)
        bn = clean((b or {}).get("name")).split(" | ")[0]
        if len(bn) < 3: st["no_buyer"] += 1; continue
        bk = " ".join(norm(bn)) or bn; B.setdefault(bk, bn)
        signed = {c.get("awardID"): (c.get("dateSigned") or "")[:10] for c in r.get("contracts") or [] if isinstance(c, dict)}
        subs = [k for x in parties.values() if "subcontractor" in (x.get("roles") or []) for k in [party_key(x, parties)] if k]
        for a in r.get("awards") or []:
            if not isinstance(a, dict) or (a.get("status") or "active") in ("cancelled", "unsuccessful", "pending"): continue
            sup = [x for x in a.get("suppliers") or [] if isinstance(x, dict)]
            if not sup: continue
            if len(sup) > 25: st["awards_listing_over_25_suppliers_left_out"] += 1; continue   # a supplier panel or a faulty join, not a purchase
            u = hash((r.get("ocid"), a.get("id")))   # the same award can stand in two yearly files
            if u in SEEN: st["award already read"] += 1; continue
            SEEN.add(u); st["awards"] += 1; d = (a.get("date") or signed.get(a.get("id")) or r.get("date") or "")[:10]; d = d if re.fullmatch(r"(19|20)\d\d-\d\d-\d\d", d) else None
            v = a.get("value") or {}; amt = num(v.get("amount")) if len(sup) == 1 else 0.0; cur = clean(v.get("currency"))[:3].upper() or None
            for x in sup:
                k = party_key(x, parties)
                if not k: st["supplier_a_person_or_unclear_left_out"] += 1; continue
                add(PAIR, (k, bk, cur), amt, 1, d, d); st["supplier_awards_kept"] += 1
                for s2 in subs:
                    if s2 != k: add(SUB, (k, s2), 0.0, 1, d, d)
    print(SID, y, "records", st["records"] - n0, "pairs so far", len(PAIR), flush=True)
if not TEST and not MAX and len(PAIR) < P["awards_with_supplier"] // 60: raise SystemExit(f"only {len(PAIR)} supplier and buyer pairs: nothing written")
if MAX and not TEST: raise SystemExit("--max-mb is for tests only")
W = writer("ocds-" + SID.replace("_", "-") + "-v1"); ev = {"src": "ocds-" + SID, "url": P["source_url"], "seen": DAY}; done = set()
def sup_bid(k):
    name, scheme, n, cc = S[k]; b = company_bid(scheme, n) if n else company_bid("FOREIGN-NAME", k[1])
    if b not in done:
        done.add(b); W.put("entities", b, {kk: vv for kk, vv in {"bid": b, "kind": "company", "name": name, "ids": [f"{scheme}:{n}"] if n else None, "country": cc or None, "identity": None if n else "unresolved", "ev": ev}.items() if vv})
        if n: W.put("ids", b, {"id": f"{scheme}:{n}", "bid": b, "method": "official_id"})
        st["suppliers_with_number" if n else "suppliers_by_name"] += 1
    return b
def body(bk):
    b = company_bid("GOV-BODY", f"{C}|{bk}")
    if b not in done: done.add(b); W.put("entities", b, {"bid": b, "kind": "government_body", "name": B[bk], "country": C, "ev": {"src": "public-contract-awards", "seen": DAY}}); st["buyers"] += 1
    return b
for (k, bk, cur), v in PAIR.items():
    t = sup_bid(k); idd = bool(S[k][2])
    W.put("links", t, {"from": t, "to": body(bk), "type": "government_contract", "status": "awarded", "value": round(v[0]) or None, "currency": cur, "awards": v[1], "from_date": v[2], "to_date": v[3],
                       "basis": "source_states", "conf": 1.0 if idd else 0.8, "method": "registration_number" if idd else "name_as_published", "ev": ev}); st["supplier_buyer_links"] += 1
for (k, s2), v in SUB.items():
    a, c = sup_bid(k), sup_bid(s2)
    W.put("links", a, {"from": a, "to": c, "type": "buys_from", "class": "government_subcontract", "status": "awarded", "awards": v[1], "from_date": v[2], "to_date": v[3], "basis": "source_states", "conf": 1.0, "method": "named_in_award", "ev": ev}); st["subcontract_links"] += 1
W.close({"publisher": SID, "licence": P["licence"], "years": YEARS, "sample_mb": MAX, **dict(st)}); print(dict(st))
