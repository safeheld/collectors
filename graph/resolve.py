"""Cross-dataset entity resolution. Joins records with no official ID (foreign buyers in trade data, foreign owners named
without a registry number) to registered companies when exactly one registered company in the same country has the same
cleaned legal name. Output: probable same_as links (Buckingham inference, evidence attached), never silent merges."""
import re, unicodedata, gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key, skey, tight, domain_key, abroad, SUF
from legalname import Names, stems, wanted
BUYING = ("ocds-", "wb-awards-", "frpart-", "nlhold-", "cl-orders-", "ustm-", "ffi-", "noethics-", "euarms-", "ukncp-", "palmmills-", "cascalca-", "uknmw-", "usparentenv-", "jpfit-", "hklic-", "ininsol-", "twlabour-")   # purchasing and shareholder sources read since 26 December 2026: found by what is in storage
def buying(): return sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3 and k.split("/")[2].startswith(BUYING)})
PASS = sys.argv[1] if len(sys.argv) > 1 else 'all'   # run passes as separate parallel jobs: 1, 2, 3 or all
def _read(b, i):
    d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    return gzip.decompress(d).decode().split("\n") if d else []
def _unresolved(t):
    out = []
    for line in _read(*t):
        if '"unresolved"' not in line and not (t[0] in ("usfin-v1", "usfunds-v1") and '"country":"US"' not in line.replace('": "', '":"')): continue
        try: e = json.loads(line)
        except ValueError: continue
        adviser = t[0] in ("usfin-v1", "usfunds-v1") and str(e.get("country") or "US")[:2] != "US" and all(str(x).startswith(("US-CRD:", "SEC-CIK:")) for x in e.get("ids") or ["-"])   # a firm abroad that files in America: its home record lists no directors, the filing does
        if (e.get("identity") == "unresolved" or adviser) and e.get("kind") == "company": out.append((e["bid"], e.get("country"), "~" + str(e.get("website")) if e.get("method") == "web_domain" else e.get("name"), t[0]))
    return out
def _registered(t):
    out = []
    for line in _read(*t):
        if not line or '"kind":"company"' not in line or '"unresolved"' in line: continue
        e = json.loads(line)
        if e.get("kind") != "company" or not e.get("ids") or t[0] == "de-v1" and str(e.get("status")).startswith("Removed") or abroad(e) == 1: continue
        for nm in {e.get("name"), e.get("name_en")} - {None}:
            lei = abroad(e) == 2 or (e.get("ev") or {}).get("src") == "gleif"
            if lei and re.search(r"inactive|annulled|merged|duplicate|retired", str(e.get("status") or ""), re.I): continue   # an LEI record of a company that has ended is no rival for the name of the one that stands
            for k, f in stems((e.get("country") or "")[:2].upper(), nm):
                if k in NEED: out.append((k, f, e["bid"], lei))
                k = tight(k)
                if k in NEED: out.append((k, None, e["bid"], lei))
    return out
def pass1():
    global reg, reg_lei, todo
    reg, reg_lei, todo = Names(), Names(), []
    REG_BUILDS = ["uk-v1", "fr-v1", "ee-v1", "no-v1", "fi-v1", "lv-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "au-v1", "us-v1", "reg2-v1", "reg3-v1", "reg4-v1", "reg5-v1", "reg6-v1", "reg7-v1", "reg8-v1", "reg9-v1", "br-v1-0", "br-v1-1", "br-v1-2", "br-v1-3", "jp-v1", "es-v1", "mx-v1", "ww-v1", "ro-v1", "co-v1", "pl-v1", "cysi-v1", "de-v1", "ua-v1", "icij-v1", "more-v1", "ecmd-v1", "do-v1", "mn-v1", "hk-v1", "dk-v1", "ru-v1", "live-v1", "in-v1", "in2-v1", "lt-v1", "ge-v1", "us2-v1"]
    # 1) everything named without a usable number: foreign owners and trade buyers, from every build that has them
    from multiprocessing import get_context
    ctx = get_context("fork"); tasks = lambda bs: [(b, i) for b in bs for i in range(NS)]
    with ctx.Pool(4, maxtasksperchild=64) as pool:
        for r in pool.imap_unordered(_unresolved, tasks(REG_BUILDS + ["co-trade-v1", "pe-trade-v1", "co-imports-v1", "usfin-v1", "usfunds-v1", "licences-v1", "itrui-v1", "jpfund-v1", "uksign-v1", "catm-v1", "sec-v1"]), chunksize=4): todo += r
        for r in pool.imap_unordered(_unresolved, tasks(buying()), chunksize=4): todo += [x for x in r if str(x[1] or "")[:2].upper() != "US"]   # an American name can belong to a company in a state whose register is not held: not joined by name alone
    def want(c, n):   # (key, form) pairs; a supplier known by its web domain has one key and no form
        c = (c or "")[:2].upper(); d = domain_key(c, n[1:]) if str(n or "").startswith("~") else None; return [(d, None)] if d else [] if str(n or "").startswith("~") else [x[:2] for x in wanted(c, n)]
    need = {k for _, c, n, _ in todo for k, _ in want(c, n)}
    print("to resolve", len(todo), "distinct names", len(need), flush=True)
    import groups
    canon = groups.load(skip=("resolve-v1",)); lead = lambda b: canon.get(b, b)   # records already joined as one company are not rivals for its name
    # 2) registered companies in every national register (official ID present), kept only where a name is wanted
    global NEED; NEED = need
    with ctx.Pool(4, maxtasksperchild=64) as pool:
        for r in pool.imap_unordered(_registered, tasks(REG_BUILDS), chunksize=4):
            for k, f, b, is_lei in r: (reg_lei if is_lei else reg).load(k, f, lead(b))   # national register records first; an LEI record only fills a name no national record holds
    print("registered names found", len(reg.d), "LEI", len(reg_lei.d), flush=True)
    W = Writer("resolve-v1", ["links"]); st = collections.Counter(); alone = collections.defaultdict(list)
    for bid, c, n, src in todo:
        q = want(c, n); c2 = (c or "")[:2].upper(); web = str(n or "").startswith("~")
        if not q: st["no_key"] += 1; continue
        k = q[0][0]
        if web: h = [o for D in (reg, reg_lei) for o in [D.d.get(k)] if o]; hit = (h[0][None], "web", .7) if h and h[0][None] else False if h else None
        else:
            hit = reg.find(c2, n)
            if hit is None: hit = reg_lei.find(c2, n)
        if hit is None: st["no_match"] += 1; alone[k].append((bid, n, src)) if not web else None; continue
        if hit is False: st["ambiguous"] += 1; continue
        tgt, how, sure = hit
        if tgt == bid: continue
        st["matched_" + src] += 1; st["matched by " + how] += 1
        l = {"from": bid, "to": tgt, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": sure,
             "method": "country+web_domain_name_unique" if web else "country+exact_legal_name_unique", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "key": k, "matched_on": None if how in ("name", "web") else how}}
        if not l["ev"]["matched_on"]: l["ev"].pop("matched_on")
        W.put("links", bid, l); W.put("links", tgt, l)
    # companies of countries whose register is not held (Canada's insurers, Italy's firms): no register knows the name, but two of our own sources do. The regulator's record leads, then stock exchange filings, then purchases and trademarks
    first = {"licences-v1": 0, "sec-v1": 1, "usfin-v1": 1, "itrui-v1": 1, "jpfund-v1": 1, "uksign-v1": 2}
    for k, L in alone.items():
        w = k.split("|", 1)[1].split(); own = {b: (first.get(s_, 5), b, n, s_) for b, n, s_ in L}
        if len(own) < 2 or k.startswith("US|") or "|=" not in k and (len(w) < 2 or len(w) == 2 and not any(x in SUF - {"S", "A", "DE", "THE"} for x in norm(L[0][1]))): st["alone_or_too_short_a_name"] += len(own); continue
        O = sorted(own.values()); tgt = O[0][1]
        if len({s_ for *_, s_ in O}) < 2: st["one_source_only"] += len(O); continue
        for _, b, n, s_ in O[1:]:
            l = {"from": b, "to": tgt, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.75, "method": "country+legal_name_unique", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "key": k}}
            W.put("links", b, l); W.put("links", tgt, l); st["joined_among_unregistered_" + s_] += 1
    W.close(dict(st))

def pass2():
    global reg, reg_lei, todo
    # Pass 2: the same person across countries (UK, France, Norway, Latvia). Linked when every name word and the birth month
    # agree and that combination is unique in each register. Probable only: shown as a Buckingham match.
    TITLES = {"MR", "MRS", "MS", "MISS", "DR", "SIR", "LORD", "LADY", "DAME", "M", "MME", "MLLE"}
    def pkey(name, birth):
        w = sorted(set(x for x in norm(name) if x not in TITLES and len(x) > 1))
        birth = birth7(birth); return f"{' '.join(w)}|{birth}" if len(w) >= 2 and birth else None
    PB = ["uk-v1", "fr-v1", "no-v1", "lv-v1", "cz-v1", "ro-v1"]
    side = {b: {} for b in PB}
    for b in PB:
        for i in range(NS):
            try: t = gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode()
            except BaseException: continue
            for line in t.strip("\n").split("\n"):
                try: e = json.loads(line)
                except ValueError: continue
                if e.get("kind") != "person": continue
                k = pkey(e.get("name"), e.get("birth"))
                if k: side[b][k] = None if (k in side[b] and side[b][k] != e["bid"]) else e["bid"]
        print("people keys", b, len(side[b]), flush=True)
    P = Writer("resolve-people-v1", ["links"]); ps = collections.Counter()
    for ai, a in enumerate(PB):
        for bb in PB[ai + 1:]:
            for k, x in side[a].items():
                y = side[bb].get(k, "missing")
                if y == "missing": continue
                if x is None or y is None: ps[f"ambiguous_{a}_{bb}"] += 1; continue
                ps[f"matched_{a}_{bb}"] += 1
                l = {"from": x, "to": y, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.75,
                     "method": "all_name_words+birth_month_unique", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d")}}
                P.put("links", x, l); P.put("links", y, l)
    P.close(dict(ps))

SCHEME_C = {"CA-CORP": "CA", "EE-REG": "EE", "NO-ORG": "NO", "FI-YTUNNUS": "FI", "LV-REG": "LV", "GB-CH": "GB", "FR-SIREN": "FR", "CZ-ICO": "CZ", "AU-ACN": "AU", "SE-ORGNR": "SE", "CH-UID": "CH", "SK-ICO": "SK", "AU-ABN": "AU", "BR-CNPJ": "BR", "JP-CN": "JP", "SG-UEN": "SG", "TW-BAN": "TW", "IE-CRO": "IE", "IL-RC": "IL", "PE-RUC": "PE", "CL-RUT": "CL", "AR-CUIT": "AR", "RO-CUI": "RO", "RO-ONRC": "RO", "CO-NIT": "CO", "PL-KRS": "PL", "CY-HE": "CY", "SI-MAT": "SI", "UA-EDR": "UA", "EC-RUC": "EC", "EC-EXP": "EC", "MD-IDNO": "MD", "DO-RNC": "DO", "MN-REG": "MN", "PY-RUC": "PY", "HK-CR": "HK", "HK-BR": "HK", "DK-CVR": "DK", "RU-OGRN": "RU", "RU-INN": "RU", "BG-EIK": "BG", "KZ-BIN": "KZ", "IN-CIN": "IN", "LT-REG": "LT", "GE-ID": "GE", "KR-BRN": "KR",
            "AT-FN": "AT", "NL-KVK": "NL", "BE-KBO": "BE", "LU-RCS": "LU", "PT-NIF": "PT", "HR-OIB": "HR", "CN-USCC": "CN", "IT-CF": "IT"}   # countries whose register is not held: their companies stand in purchasing and grant records under the same number the LEI record gives
def _numbered(t):   # one file of official numbers against the foreign owners and the global IDs that name the same number
    import foreign as foreign_ids
    fs, L, sev = collections.Counter(), [], {}; seen = time.strftime("%Y-%m-%d"); d = store.get(f"src/graph/{t[0]}/ids/{t[1]:03d}.jl.gz")
    for line in gzip.decompress(d).decode().strip("\n").split("\n") if d else []:
        try: r = json.loads(line)
        except ValueError: continue
        sch, _, v = (r.get("id") or "").partition(":"); c = SCHEME_C.get(sch)
        if not c: continue
        ks = foreign_ids.keys(c, foreign_ids.num(v)); cand = next((LREG[(c, k)] for k in ks if LREG.get((c, k))), None) or []; lb = cand[0][0] if len(cand) == 1 else None
        if len(cand) > 1: sev[r["bid"]] = (c, r.get("id"), cand)
        if lb and lb != r["bid"]:
            fs[f"lei_joined_{c}"] += 1; l = {"from": lb, "to": r["bid"], "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.97, "method": "lei_registry_number", "ev": {"src": "buckingham-resolver", "seen": seen, "id": r.get("id")}}
            L += [(lb, l), (r["bid"], l)]
        for fb in {x for k in ks if len(k) >= 5 for x in FOREIGN.get((c, k), {})}:
            fs[f"joined_{c}"] += 1; l = {"from": fb, "to": r["bid"], "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.95, "method": "country+registration_number", "ev": {"src": "buckingham-resolver", "seen": seen, "id": r.get("id")}}
            L += [(fb, l), (r["bid"], l)]
    return t, fs, L, sev
def pass3():
    global reg, reg_lei, todo
    # Pass 3: foreign owners named with a registration number (in the UK and Estonian ownership registers) joined to the
    # company's own record in its home register: Estonia, Norway, Finland, Latvia, UK, France.
    import foreign as foreign_ids
    foreign = foreign_ids.index(); lei_reg = {}; several = {}   # one register number can stand behind several LEIs (a company and its branches or funds): the one of the same name is the company
    for b in ("uk-v1",):
        for i in range(NS):
            try: t = gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode()
            except BaseException: continue
            for line in t.strip("\n").split("\n"):
                if b == "uk-v1" and '"LEI:' in line and '"src":"gleif"' in line:
                    # Pass 4 input: LEI records outside the UK and France that carry a national registry number
                    try: e = json.loads(line)
                    except ValueError: continue
                    c = (e.get("country") or "").upper()[:2]; ids = e.get("ids") or []
                    if c in ("GB", "FR") or len(ids) < 2 or not e["bid"].startswith("co_"): continue
                    ra = (ids[1].partition(":")[2] if ":" in ids[1] else "")
                    if c == "CA" and not ids[1].startswith("RA000072:"): continue   # a provincial number is not a federal one
                    for n in foreign_ids.keys(c, foreign_ids.num(ra)) if foreign_ids.num(ra) else (): lei_reg.setdefault((c, n), []).append((e["bid"], e.get("name")))
                    continue
    global FOREIGN, LREG; FOREIGN, LREG = foreign, lei_reg; import gc; gc.freeze()   # shared with the four workers, not copied
    from multiprocessing import get_context
    F = Writer("resolve-foreign-v1", ["links"]); fs = collections.Counter()
    HOME = ("ee-v1", "no-v1", "fi-v1", "lv-v1", "uk-v1", "fr-v1", "cz-v1", "au-v1", "ca-v1", "se-v1", "ch-v1", "sk-v1", "br-v1-0", "br-v1-1", "br-v1-2", "br-v1-3", "jp-v1", "ww-v1", "ro-v1", "co-v1", "pl-v1", "cysi-v1", "ua-v1", "ecmd-v1", "do-v1", "mn-v1", "hk-v1", "dk-v1", "reg4-v1", "reg5-v1", "ru-v1", "live-v1", "reg9-v1", "in-v1", "in2-v1", "lt-v1", "ge-v1", "krins-v1", "reg3-v1", "contracts-v1", "eucoh-v1", "cnlisted-v1", "cnplant-v1", "cnepr-v1", "ar-trade-v1", "co-trade-v1", "co-imports-v1", "pe-trade-v1", "reg2-v1", "more-v1", *buying())
    with get_context("fork").Pool(4) as pool:   # four files at a time: one after another took an hour and a half
        for t, st, L, sev in pool.imap(_numbered, [(b, i) for b in HOME for i in range(NS)], chunksize=2):
            fs.update(st)
            if sev: several[t] = sev
            for x, l in L: F.put("links", x, l)
    from resolve_keys import key as nkey
    for (b, i), M in several.items():
        for line in gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode().split("\n"):
            x = line[line.find('"bid":"') + 7:][:19] if line else None
            if x not in M: continue
            e = json.loads(line); c, rid, cand = M[x]; k = nkey(c, e.get("name")); same = [y for y, nm in cand if k and nkey(c, nm) == k]
            same = [y for y in same if y != x]
            if e.get("kind") != "company" or not 1 <= len(same) <= 12: fs["lei_several_not_settled"] += 1; continue
            fs[f"lei_joined_by_number_and_name_{c}"] += 1; fs["of_which_two_or_more_LEIs_of_one_company"] += len(same) > 1; M.pop(x)
            for y in same:   # one number and one name: every LEI issued to it is the same company (ZTE holds two)
                l = {"from": y, "to": x, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.97, "method": "lei_registry_number", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "id": rid}}
                F.put("links", y, l); F.put("links", x, l)
    F.close(dict(fs))

# Pass 4: a company also registered abroad (a Norwegian branch unit, a foreign company filing with the SEC) joined to its own home register:
# the same cleaned legal name, and the home register's postcode printed in the foreign record's address, for exactly one home company.
def _place(e): return " " + re.sub(r"[^A-Z0-9]+", " ", " ".join(str(e.get(k) or "") for k in ("address", "city", "postcode")).upper()) + " "
def _pc(c, p):
    p = re.sub(r"[^A-Z0-9]+", " ", str(p or "").upper()).strip(); q = p.replace(" ", "")
    return q if (len(q) >= 5 and any(x.isalpha() for x in q) if c in ("GB", "IE", "NL", "CA", "MT") else sum(x.isdigit() for x in q) >= 4) else None
FORM = {"LIMITED": "LTD", "INCORPORATED": "INC", "CORPORATION": "CORP", "COMPANY": "CO"}
def _full(n): return " ".join(FORM.get(x, x) for x in norm(n))   # the whole name, legal form included
def _abroad(t):
    out = []
    for line in _read(*t):
        if '"kind":"company"' not in line or '"unresolved"' in line: continue
        e = json.loads(line); c = (e.get("country") or "")[:2].upper(); s = {str(x).split(":")[0] for x in e.get("ids") or []}
        if not c or not s or "LEI" in s: continue
        at = {SCHEME_C.get(x) or x[:2] if x != "SEC-CIK" else "US" for x in s}
        if c in at: continue
        k = key(c, e.get("name"))
        if k: out.append((k, e["bid"], _place(e), t[0], _full(e.get("name")), (re.search(r"filing (\d{4}-\d\d-\d\d)", str(e.get("status") or "")) or [None, None])[1]))
    return out
def _home(t):
    out = []
    if t[0] == "znames-v1":   # English names of LEI holders whose legal name is in another script
        for line in _read(*t):
            if '"alias":"en"' not in line: continue
            e = json.loads(line); k = key(str(e.get("country") or "")[:2].upper(), e.get("name"))
            if k in NEED: out.append((k, e["bid"], None, True, "", None))
        return out
    for line in _read(*t):
        if '"kind":"company"' not in line or '"unresolved"' in line: continue
        e = json.loads(line); c = (e.get("country") or "")[:2].upper()
        if not any(SCHEME_C.get(str(x).split(":")[0]) == c or str(x).startswith("LEI:") for x in e.get("ids") or []): continue   # its own register, or its global company ID
        for nm in {e.get("name"), e.get("name_en")} - {None}:
            k = key(c, nm)
            if k in NEED:
                p = _pc(c, e.get("postcode")) or (lambda m: m and m.group(1).replace(" ", ""))(re.search(r"\b([A-Z]{1,2}[0-9][A-Z0-9]? ?[0-9][A-Z]{2})\b", _place(e)) if c == "GB" else None)
                out.append((k, e["bid"], p, not re.search(r"dissol|closed|ceased|struck|removed|no longer|inactive", str(e.get("status") or ""), re.I), _full(e.get("name")) if any(SCHEME_C.get(str(x).split(":")[0]) == c for x in e.get("ids") or []) else "", str(e.get("founded") or "")[:10]))
    return out
def pass4():
    from multiprocessing import get_context
    import groups
    ctx = get_context("fork"); tasks = lambda bs: [(b, i) for b in bs for i in range(NS)]; canon = groups.load(skip=("resolve-abroad-v1",)); lead = lambda b: canon.get(b, b)
    HB = ["uk-v1", "ukgone-v1", "fr-v1", "ee-v1", "no-v1", "fi-v1", "lv-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "au-v1", "ca-v1", "jp-v1", "ww-v1", "ro-v1", "co-v1", "pl-v1", "cysi-v1", "ua-v1", "ecmd-v1", "do-v1", "mn-v1", "hk-v1", "dk-v1", "reg5-v1", "br-v1-0", "br-v1-1", "br-v1-2", "br-v1-3"]
    todo, homes, st = [], collections.defaultdict(dict), collections.Counter()
    with ctx.Pool(4, maxtasksperchild=64) as pool:
        for r in pool.imap_unordered(_abroad, tasks(HB + ["sec-v1", "usfin-v1", "more-v1", "es-v1", "mx-v1"]), chunksize=4): todo += r
    global NEED; NEED = {x[0] for x in todo}; print("registered abroad", len(todo), collections.Counter(x[3] for x in todo).most_common(12), "names", len(NEED), flush=True)
    with ctx.Pool(4, maxtasksperchild=64) as pool:
        for r in pool.imap_unordered(_home, tasks(HB + ["znames-v1"]), chunksize=4):
            for k, b, p, live, full, born in r: o = homes[k].get(lead(b), (b, None, False, "", "")); homes[k][lead(b)] = (b if p or not o[1] else o[0], p or o[1], live or o[2], full or o[3], born or o[4])   # full: its name in its own national register, empty when only a global ID is held
    W = Writer("resolve-abroad-v1", ["links"])
    for k, bid, place, src, full, filed in todo:
        H = homes.get(k)
        if not H: st["no_home_company_of_that_name"] += 1; continue
        flat = place.replace(" ", ""); L = [h for h in H.values() if h[1] and (h[1] in flat if any(x.isalpha() for x in h[1]) else f" {h[1]} " in place or f"{h[1][:3]} {h[1][3:]}" in place)]
        if len(L) > 1: L = [h for h in L if h[2]]
        meth, conf = "country+exact_legal_name+postcode", 0.95
        if not L and src in ("sec-v1", "usfin-v1") and k[:2] == "GB" and re.search(r" (?:LTD|PLC|LLP)$", " " + full):   # two companies cannot stand on the British register under one name (Companies Act 2006, section 66), so the full name written with its legal form is one company at any one time: the live one if it was formed before the filing, or the only closed one
            h = [x for x in H.values() if x[3] == full and (not filed or not x[4] or x[4] <= filed)]; now = [x for x in h if x[2]]
            if len(now) == 1 or not now and len(h) == 1: L = now or h; meth, conf = "country+full_name_unique_on_the_uk_register", 0.9
        if not L and src == "sec-v1" and len(H) == 1 and len(k[3:].split()) >= 2:   # one company of that name at home: the same postal area, or a name of three words or more
            h = next(iter(H.values())); area = bool(h[1]) and re.search(rf" {re.escape(h[1][:3])}\d*( \d+)? ", place)
            if h[2] and (area or len(k[3:].split()) >= 3): L = [h]; meth, conf = "country+exact_legal_name_unique" + ("+postal_area" if area else ""), 0.9
        if not L and src != "sec-v1" and len(H) == 1:   # a branch abroad carries its head office's name: the home register holds exactly one company of that name, and it is live
            h = next(iter(H.values()))
            if h[2] and h[3] and (h[3] == full or len(k[3:].split()) >= 2 and len(k) >= 11): L = [h]; meth, conf = "country+exact_legal_name_unique", 0.85
        if len(L) != 1 or lead(L[0][0]) == lead(bid): st["same_name_other_place" if not L else "several" if len(L) > 1 else "already_joined"] += 1; continue
        st["joined_" + k[:2]] += 1
        l = {"from": bid, "to": L[0][0], "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": conf, "method": meth, "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "key": k}}
        st["by_" + meth] += 1; W.put("links", bid, l); W.put("links", L[0][0], l)
    W.close(dict(st))

for n, f in (('1', pass1), ('2', pass2), ('3', pass3), ('4', pass4)):
    if PASS in ('all', n): f()
