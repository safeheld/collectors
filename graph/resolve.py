"""Cross-dataset entity resolution. Joins records with no official ID (foreign buyers in trade data, foreign owners named
without a registry number) to registered companies when exactly one registered company in the same country has the same
cleaned legal name. Output: probable same_as links (Buckingham inference, evidence attached), never silent merges."""
import re, gzip, json, os, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "SAS", "SL", "GMBH", "BV", "CO", "CORP", "CORPORATION", "SRL", "SPA", "AG", "NV", "DE", "CV",
       "THE", "PLC", "LLP", "AB", "AS", "OY", "SARL", "LTDA", "PTY", "KG", "SE", "BVBA", "SPRL", "SOCIEDAD", "ANONIMA", "COMPANY", "INCORPORATED"}
def key(c, n):
    w = [x for x in norm(n) if x not in SUF]
    return f"{c}|{' '.join(w)}" if c and len(w) >= 1 and len(" ".join(w)) >= 4 else None
PASS = sys.argv[1] if len(sys.argv) > 1 else 'all'   # run passes as separate parallel jobs: 1, 2, 3 or all
def pass1():
    global reg, reg_lei, todo
    reg, reg_lei, todo = {}, {}, []
    REG_BUILDS = ["uk-v1", "fr-v1", "ee-v1", "no-v1", "fi-v1", "lv-v1", "cz-v1", "se-v1", "ch-v1", "sk-v1", "au-v1", "us-v1", "br-v1-0", "br-v1-1", "br-v1-2", "br-v1-3", "jp-v1"]
    def shards(b):
        for i in range(NS):
            try: yield gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode()
            except BaseException: continue
    # 1) everything named without a usable number: foreign owners and trade buyers, from every build that has them
    for b in REG_BUILDS + ["co-trade-v1"]:
        for t in shards(b):
            for line in t.strip("\n").split("\n"):
                if '"unresolved"' not in line: continue
                try: e = json.loads(line)
                except ValueError: continue
                if e.get("identity") == "unresolved" and e.get("kind") == "company": todo.append((e["bid"], e.get("country"), e.get("name"), b))
    need = {k for k in (key((c or "")[:2].upper(), n) for _, c, n, _ in todo) if k}
    print("to resolve", len(todo), "distinct names", len(need), flush=True)
    import groups
    canon = groups.load(); lead = lambda b: canon.get(b, b)   # records already joined as one company are not rivals for its name
    # 2) registered companies in every national register (official ID present), kept only where a name is wanted
    for b in REG_BUILDS:
        for t in shards(b):
            for line in t.strip("\n").split("\n"):
                try: e = json.loads(line)
                except ValueError: continue
                if e.get("kind") != "company" or e.get("identity") == "unresolved" or not e.get("ids"): continue
                k = key((e.get("country") or "")[:2].upper(), e.get("name"))
                if k not in need: continue
                # national register records first; an LEI record only fills a name no national record holds
                d = reg_lei if (e.get("ev") or {}).get("src") == "gleif" else reg
                d[k] = None if (k in d and d[k] != lead(e["bid"])) else lead(e["bid"])
        print("registered names found", b, len(reg), flush=True)
    W = Writer("resolve-v1", ["links"]); st = collections.Counter()
    for bid, c, n, src in todo:
        k = key((c or "")[:2].upper(), n)
        if not k: st["no_key"] += 1; continue
        tgt = reg.get(k, "missing")
        if tgt == "missing": tgt = reg_lei.get(k, "missing")
        if tgt == "missing": st["no_match"] += 1; continue
        if tgt is None: st["ambiguous"] += 1; continue
        if tgt == bid: continue
        st["matched_" + src] += 1
        l = {"from": bid, "to": tgt, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.8,
             "method": "country+exact_legal_name_unique", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "key": k}}
        W.put("links", bid, l); W.put("links", tgt, l)
    W.close(dict(st))

def pass2():
    global reg, reg_lei, todo
    # Pass 2: the same person across countries (UK, France, Norway, Latvia). Linked when every name word and the birth month
    # agree and that combination is unique in each register. Probable only: shown as a Buckingham match.
    TITLES = {"MR", "MRS", "MS", "MISS", "DR", "SIR", "LORD", "LADY", "DAME", "M", "MME", "MLLE"}
    def pkey(name, birth):
        w = sorted(set(x for x in norm(name) if x not in TITLES and len(x) > 1))
        return f"{' '.join(w)}|{birth}" if len(w) >= 2 and birth and len(birth) == 7 else None
    PB = ["uk-v1", "fr-v1", "no-v1", "lv-v1", "cz-v1"]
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

def pass3():
    global reg, reg_lei, todo
    # Pass 3: foreign owners named with a registration number (in the UK and Estonian ownership registers) joined to the
    # company's own record in its home register: Estonia, Norway, Finland, Latvia, UK, France.
    foreign = set(); lei_reg = {}
    for b in ("uk-v1", "ee-v1", "cz-v1"):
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
                    n = re.sub(r"[^A-Z0-9]", "", ra.upper()).lstrip("0")
                    if n: lei_reg[(c, n)] = None if (c, n) in lei_reg else e["bid"]
                    continue
                if '"FOREIGN' not in line and "country+reg_no" not in line: continue
                try: e = json.loads(line)
                except ValueError: continue
                if e.get("identity") == "unresolved" and e.get("method") == "country+reg_no": foreign.add(e["bid"])
    print("foreign owners with registration numbers", len(foreign), flush=True)
    SCHEME_C = {"EE-REG": "EE", "NO-ORG": "NO", "FI-YTUNNUS": "FI", "LV-REG": "LV", "GB-CH": "GB", "FR-SIREN": "FR", "CZ-ICO": "CZ", "AU-ACN": "AU", "SE-ORGNR": "SE", "CH-UID": "CH", "SK-ICO": "SK", "AU-ABN": "AU", "BR-CNPJ": "BR", "JP-CN": "JP"}
    F = Writer("resolve-foreign-v1", ["links"]); fs = collections.Counter()
    for b in ("ee-v1", "no-v1", "fi-v1", "lv-v1", "uk-v1", "fr-v1", "cz-v1", "au-v1", "se-v1", "ch-v1", "sk-v1", "br-v1-0", "br-v1-1", "br-v1-2", "br-v1-3", "jp-v1"):
        for i in range(NS):
            try: t = gzip.decompress(store.get(f"src/graph/{b}/ids/{i:03d}.jl.gz")).decode()
            except BaseException: continue
            for line in t.strip("\n").split("\n"):
                try: r = json.loads(line)
                except ValueError: continue
                sch, _, v = (r.get("id") or "").partition(":"); c = SCHEME_C.get(sch)
                if not c: continue
                vs = {v.upper(), v.replace("-", "").upper(), v.lstrip("0").upper(), f"{v[:3]} {v[3:6]} {v[6:]}" if c == "AU" else v.upper()}
                if c == "GB": vs |= {v.lstrip("0")}
                if c == "BR": vs |= {v[:8], re.sub(r"[^0-9]", "", v)[:8]}
                if c == "CH": vs |= {f"CHE-{v[3:6]}.{v[6:9]}.{v[9:]}", f"CHE{v[3:]}", f"CHE-{v[3:6]}.{v[6:9]}.{v[9:]}".replace("-", "")}
                if c == "SE": vs |= {f"{v[:6]}-{v[6:]}"}
                if c == "NO": vs |= {f"{v[:3]} {v[3:6]} {v[6:]}".replace(" ", "")}
                n = re.sub(r"[^A-Z0-9]", "", v.upper()).lstrip("0"); lb = lei_reg.get((c, n))
                if lb and lb != r["bid"]:
                    fs[f"lei_joined_{c}"] += 1
                    l = {"from": lb, "to": r["bid"], "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.97,
                         "method": "lei_registry_number", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "id": r.get("id")}}
                    F.put("links", lb, l); F.put("links", r["bid"], l)
                for x in vs:
                    fb = company_bid("FOREIGN-REG", f"{c}|{x}")
                    if fb in foreign:
                        fs[f"joined_{c}"] += 1
                        l = {"from": fb, "to": r["bid"], "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.95,
                             "method": "country+registration_number", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "id": r.get("id")}}
                        F.put("links", fb, l); F.put("links", r["bid"], l); break
    F.close(dict(fs))

for n, f in (('1', pass1), ('2', pass2), ('3', pass3)):
    if PASS in ('all', n): f()
