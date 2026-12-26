"""Bans, penalties and official lists against companies, one build per list, read by the readers in graph/conduct/ from the publisher's own file.
Each record is an event on the company it names. Official number given: it goes on that company's permanent ID. No number: it stays under the party as named, marked unresolved, and is joined to nothing.
People are left out of the lists that mix companies and private people, unless the word `people` is added (then: name and state or none, no reason, no number, joined to nothing). The disqualified directors register is about people by its nature and keeps them.
A party the publisher itself has cleared is not kept. Prints counts only.   Usage: build_conduct.py <list> [test] [people]"""
import collections, datetime, gzip, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
HERE = os.path.dirname(os.path.abspath(__file__))
# list -> reader, what the event is called, fewest events to accept, address of the list for a person to check
L = {"br-barred": ("read_br_cgu", "public_contract_ban", 12_000), "br-labour": ("read_br_labour", "labour_record", 150_000), "us-excluded": ("read_us_sam", "public_contract_ban", 5_000), "us-health-excluded": ("read_us_leie", "health_programme_ban", 2_000),
     "mx-fake-invoices": ("read_mx_sat69b", "tax_authority_list", 6_000), "uk-disqualified-directors": ("read_uk_disqualified", "director_ban", 4_000), "uk-illegal-working": ("read_uk_illegal_working", "illegal_working_penalty", 100), "uk-employment-tribunal": ("read_uk_tribunal", "employment_tribunal_decision", 60_000),
     "cz-unreliable-vat": ("read_cz_vat", "tax_authority_list", 2_500), "ee-tax-debt": ("read_ee_taxdebt", "tax_debt", 5_000), "us-recalls": ("read_us_recalls", "product_recall", 40_000)}
A = [a for a in ARGS if a != "people"]; PEOPLE = "people" in ARGS or A[:1] == ["uk-disqualified-directors"]
if len(A) != 1 or A[0] not in L: raise SystemExit("one list needed: " + " ".join(L))
CODE = A[0]; READER, EVENT, FLOOR = L[CODE]; st = collections.Counter(); TODAY = DAY
if CODE == "us-recalls": os.environ.setdefault("PARTS", "food,drug,device")   # the consumer goods commission's site refuses programs: only the Food and Drug Administration's open files are read
r = subprocess.run([sys.executable, "-I", f"{HERE}/conduct/{READER}.py"])
if r.returncode: raise SystemExit(f"{READER} stopped: nothing written")
HOLD = {}
if CODE == "us-health-excluded" and not TEST:   # an organisation with several provider numbers is one record in nppes-v1: use the ID it has there
    import gzip as gz
    for i in range(NS):
        d = store.get(f"src/graph/nppes-v1/ids/{i:03d}.jl.gz")
        for line in gz.decompress(d).decode().split("\n") if d else []:
            if line: e = json.loads(line); HOLD[e["id"]] = e["bid"]
    print("provider numbers held", len(HOLD), flush=True)
def official(i):   # the number as the house writes it
    s, n = i.split(":", 1)
    if s == "BR-CNPJ": return f"BR-CNPJ:{n[:8]}" if re.fullmatch(r"\d{14}", n) else None
    if s == "MX-RFC": return i if re.fullmatch(r"[A-ZÑ&]{3}\d{6}[A-Z0-9]{3}", n) else None
    if s == "US-UEI": return i if re.fullmatch(r"[A-Z0-9]{12}", n) else None
    if s == "US-NPI": return i if re.fullmatch(r"[12]\d{9}", n) else None
    return i
W = writer(CODE + "-v1"); done, have = set(), set(); src = CODE
def ent(b, rec):
    if b not in done: done.add(b); W.put("entities", b, no({"bid": b, **rec, "ev": {"src": src, "seen": DAY}})); return True
for line in gzip.open(f"{HERE}/out/{CODE}.jl.gz", "rt", encoding="utf-8"):
    date, auth, name, how, subject, amount, url, title, cur, parties, cc, to, x = json.loads(line); st["read"] += 1; kind = x.get("kind")
    if how == "withdrawn": st["cleared by the publisher: left out"] += 1; continue
    if CODE == "us-excluded" and "Health and Human" in auth: st["health exclusions, kept in us-health-excluded-v1"] += 1; continue
    if cc == "BR": name = clean(re.sub(r"(?:\bC\W?P\W?F\W*)?(?<!\d)\d{3}[ .]?\d{3}[ .]?\d{3}[ .\-]{0,3}\d{2}(?!\d)", "", name))   # a one-person business is often registered as its owner's name and personal tax number: the number is never kept
    cc = cc if re.fullmatch(r"[A-Z]{2}", str(cc or "")) else None; reg = x.get("region"); city = x.get("city")
    if kind == "person":
        if not PEOPLE: st["people left out"] += 1; continue
        b = person_bid(f"{CODE}-LOCAL:{x.get('ref') or ''}|{' '.join(norm(name))}|{reg or ''}|{url if CODE.startswith('uk-dis') else date or ''}"); m, conf = "unresolved_local", 1.0; nm = name.title() if name.isupper() else name
        if CODE == "uk-disqualified-directors": nm = " ".join(w.title() if w.isupper() and len(w) > 1 else w for w in name.split())
        else: title = title.split(":")[0] if "health" in EVENT else title
        st["people"] += bool(ent(b, {"kind": "person", "name": nm, "country": cc, "region": reg, "method": "unresolved_local"}))
    else:
        if not norm(name): st["no usable name"] += 1; continue
        i = official(x["id"]) if x.get("id") else None
        if i:
            b = HOLD.get(i) or company_bid(*i.split(":", 1)); m = "official_id"
            nm = None if x.get("name_from") == "register" else name
            if nm is None: st["on a company already in its register"] += 1   # the list gives no name: the company's own register holds the record
            else: st["companies with an official number"] += bool(ent(b, {"kind": "company", "name": nm or i, "ids": [i], "country": cc, "region": reg if CODE != "br-barred" else None, "city": city}))
            if nm and i not in have: have.add(i); W.put("ids", b, {"id": i, "bid": b, "method": "official_id"})
        else:
            m = "as_named"; key = f"{cc or 'ZZ'}|{' '.join(norm(name))}"
            b = company_bid("FOREIGN-NAME", key) if cc == "GB" else company_bid("NAMED-PARTY", f"{key}|{reg or ''}|{' '.join(norm(city))}")   # a British company name is unique in the register; elsewhere the same name may be another company, so state and town are part of it
            st["companies as named, joined to nothing"] += bool(ent(b, {"kind": "company", "name": name, "country": cc, "region": reg, "city": city, "identity": "unresolved"}))
    if how == "tax_debt": date = x.get("oldest_due") or None   # not the day of the list: that would make every debt look new at each reading
    over = bool(to and to < TODAY); ban = EVENT.endswith("_ban")
    if x.get("status") == "Presunto": state = "presumed"
    elif how in ("tax_debt", "labour_debt") or EVENT == "tax_authority_list" or x.get("register") == "slave labour": state = "active"
    elif ban and how in ("debarred", "suspended", "sanctioned"): state = "ended" if over else "active"
    else: state = "recorded"
    W.put("links", b, no({"from": b, "to": b, "type": "event", "event": EVENT if how != "labour_debt" else "labour_debt", "kind_of_action": how, "subject": subject, "headline": title, "authority": auth, "from_date": date, "to_date": to, "status": state, "penalty": amount, "currency": cur if amount else None,
                          "case": x.get("case") or x.get("ref"), "register": x.get("register"), "severity": x.get("severity"), "basis": "source_states", "conf": 1.0, "method": m, "ev": {"src": src, "seen": DAY, "url": url}})); st["events"] += 1; st["events " + state] += 1; st["events on an official number"] += m == "official_id"
    for c in x.get("companies") or []:   # the companies the banned director's conduct was about, as the register names them
        c = clean(c)
        if len(norm(c)) < 2 or not is_org(c): st["company named unclearly"] += 1; continue
        q = company_bid("FOREIGN-NAME", f"GB|{' '.join(norm(c))}"); ent(q, {"kind": "company", "name": c, "country": "GB", "identity": "unresolved"})
        link(W, {"from": b, "to": q, "type": "officer_of", "role": "Acted for the company (stated in the disqualification)", "status": "ended", "to_date": date, "basis": "source_states", "conf": 0.9, "method": "as_named", "ev": {"src": src, "seen": DAY, "url": url}}); st["companies tied to a banned director"] += 1
print(CODE, dict(st), flush=True)
if not TEST and st["events"] < FLOOR: raise SystemExit(f"only {st['events']} events, {FLOOR} expected: nothing written")
W.close(dict(st))
