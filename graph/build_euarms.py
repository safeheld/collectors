"""euarms-v1: who sells weapons to public buyers in Europe, from the European Union's official procurement notices (TED, tenders electronic daily; open interface, no key; reuse allowed, commercial too, source named: https://ted.europa.eu/en/legal-notice , Commission Decision 2011/833/EU).
Only award notices of defence bodies in which half or more of the product codes are for weapons: 353xxxxx (weapons, ammunition and parts), 3541 and 3542 (armoured vehicles and their parts), 3551 (warships), 3561 (military aircraft), 3562 (missiles). Codes for police kit, uniforms and electronics (351, 352, 358, 357) are not asked for.
A company joins by the register number the notice gives, where the notice gives one; else by country and name. A notice can hold several lots and several codes: then the record lists the codes and does not say which firm sold which. Prints counts only.   Usage: build_euarms.py [test] [first year] [saved.jl]"""
import collections, json, os, re, sys, time
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *; import foreign, pycountry; from firmname import firm
st = collections.Counter(); FIRST = next((a for a in ARGS if re.fullmatch(r"20\d\d", a)), "2016"); SAVED = next((a for a in ARGS if a.endswith(".jl")), None); URL = "https://api.ted.europa.eu/v3/notices/search"
KIND = {"3531": "firearms", "3532": "firearms", "35322": "firearms above small calibre", "35310": "weapons, not further said", "35311": "swords and bayonets", "35312": "gas guns", "3533": "ammunition", "35331": "bombs, grenades, torpedoes, mines and missiles", "3534": "parts of firearms and ammunition", "3530": "weapons, ammunition and parts", "3541": "armoured vehicles", "3542": "parts of armoured vehicles", "3551": "warships", "3561": "military aircraft", "3562": "missiles"}
DROP = {"35311", "35312"}
CODES = [f"{x:08d}" for x in (35300000, 35310000, 35320000, 35321000, 35321100, 35321200, 35321300, 35322000, 35322100, 35322200, 35322300, 35322400, 35322500, 35330000, 35331000, 35331100, 35331200, 35331300, 35331400, 35331500, 35340000, 35341000, 35341100, 35342000, 35343000, 35400000, 35410000, 35411000, 35411100, 35411200, 35412000, 35412100, 35412200, 35412300, 35412400, 35412500, 35420000, 35421000, 35421100, 35422000, 35510000, 35511000, 35511100, 35511200, 35511300, 35511400, 35512000, 35512100, 35512200, 35512300, 35512400, 35513000, 35513100, 35513200, 35513300, 35513400, 35610000, 35611100, 35611200, 35611300, 35611400, 35611500, 35611600, 35611700, 35611800, 35612100, 35612200, 35612300, 35612400, 35612500, 35620000, 35621000, 35621100, 35621200, 35621300, 35621400, 35622000)]
def kind(c): return next((KIND[c[:n]] for n in (5, 4) if c[:n] in KIND and c[:n] not in DROP), "armoured vehicles" if c[:3] == "354" else None)
def ask(body):
    for t in range(6):
        r = subprocess.run(["curl", "-sS", "--max-time", "120", "-A", UA, "-H", "content-type: application/json", "-d", json.dumps(body), URL], capture_output=True); time.sleep(.4)
        try: d = json.loads(r.stdout)
        except ValueError: d = {}
        if "notices" in d: return d
        time.sleep(8 * (t + 1))
    raise SystemExit("no answer from TED, nothing written: " + r.stdout[:200].decode("utf8", "replace"))
def notices():
    if SAVED: yield from (json.loads(l) for l in open(SAVED)); return
    keep = open(os.environ["SAVE"], "w") if os.environ.get("SAVE") else None
    for y in range(int(FIRST), int(DAY[:4]) + 1):
        tok = None
        while True:
            b = {"query": f"classification-cpv IN ({' '.join(CODES)}) AND publication-date>={y}0101 AND publication-date<={y}1231 AND notice-type IN (can-standard can-social can-desg can-tran veat)", "fields": ["publication-number", "publication-date", "winner-name", "winner-country", "winner-identifier", "buyer-name", "buyer-country", "classification-cpv", "total-value", "total-value-cur"], "limit": 250, "paginationMode": "ITERATION"}
            if tok: b["iterationNextToken"] = tok
            d = ask(b); tok = d.get("iterationNextToken")
            for n in d["notices"]:
                n.pop("links", None); keep and keep.write(json.dumps(n) + "\n"); yield n
            if not tok or not d["notices"]: break
        print(y, "notices so far", st["notices"], flush=True)
one = lambda v: clean(v[0] if isinstance(v, list) and v else v) if v else ""
def flat(v):   # {"deu": ["A GmbH", "B AG"]} -> the names in the notice's own language
    if isinstance(v, dict): v = next(iter(v.values()), [])
    return [clean(x) for x in (v if isinstance(v, list) else [v]) if clean(x)]
ARMY = re.compile(r"(?i)defen[cs]|défense|verteidig|bundeswehr|wehrtechn|obran|obron|wojsk|zbroj|militar|militær|militair|militaire|\barm[ée]es?\b|armement|armament|armed forces|streitkr|heer\b|forsvar|försvar|puolustus|kaitse|aizsardz|krašto apsaug|kariuomen|ginklu|obramb|honvéd|védel|ap[ăa]r[ăa]r|armat|отбран|воен|άμυν|αμυν|στρατ|ναυτικ|πολεμικ|armada\b|ej[ée]rcito|ej[ée]rcit|\baire\b|apoyo log[íi]stico|difesa|esercito|marina militare|aeronautica|força a[ée]rea|marinha|nato\b|nspa\b|occar|materielverk|baza logistyczna|oddzia. gospodarczy|lotnic|marynar|navy|air force|army")
W = writer("euarms-v1"); done, R = {}, {}; NUMB = {"FR": ("FR-SIREN", 9), "DK": ("DK-CVR", 8), "NO": ("NO-ORG", 9), "PL": None}; by = collections.Counter(); ks = collections.Counter()
for n in notices():
    st["notices"] += 1; C = sorted({c for c in n.get("classification-cpv") or [] if kind(c) and c[:5] != "35613"}); N = flat(n.get("winner-name")); L = flat(n.get("winner-country")); I = flat(n.get("winner-identifier")); K = sorted({kind(c) for c in C})
    A_ = {c for c in n.get("classification-cpv") or []}
    if not ARMY.search(" ".join(flat(n.get("buyer-name")))): st["the buyer is not a defence body: left out"] += 1; continue
    if len(C) * 2 < len(A_): st["weapons are a minor part of what the notice buys: left out"] += 1; continue
    if not N: st["no winner in the notice"] += 1; continue
    if len(set(L)) == 1 and len(L) != len(N): L = [L[0]] * len(N) if len(set(N)) == 1 else [None] * len(N)
    if len(L) != len(N): L = [None] * len(N); st["countries do not line up with winners: left empty"] += 1
    if len(I) != len(N): I = [None] * len(N)
    d = (n.get("publication-date") or "")[:10]; many = len(set(N))
    for nm, c3, i in {(a, b, c) for a, b, c in zip(N, L, I)}:
        c = pycountry.countries.get(alpha_3=c3 or ""); cc = c.alpha_2 if c else None
        if len(nm) < 3 or len(nm) > 150 or re.fullmatch(r"[\W\d]+", nm): st["no usable name"] += 1; continue
        if not (firm(nm) or is_org(nm)) and len(norm(nm)) in (2, 3) and not re.search(r"\d|[A-Z]{4}", nm): st["may be a person's name: left out"] += 1; continue
        b = foreign.bid(cc, i, nm)[0]; o = R.setdefault(b, {"n": nm, "c": cc, "i": i if i and foreign.usable(i) else None, "k": collections.Counter(), "buy": collections.Counter(), "d": [], "u": None}); o["k"].update(K); o["buy"].update(flat(n.get("buyer-name"))[:1]); o["d"].append(d)
        if not o["u"] or d >= max(o["d"]): o["u"] = n["publication-number"]
        st["company and notice pairs"] += 1; st["the notice names several winners"] += many > 1
for b, o in R.items():
    ev = {"src": "eu-ted-weapons", "url": f"https://ted.europa.eu/en/notice/-/detail/{o['u']}", "as_of": max(o["d"]), "seen": DAY}; by[o["c"]] += 1; ks.update(o["k"].keys())
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "country": o["c"], "reg_no": o["i"], "identity": "unresolved", "ev": ev}))
    link(W, {"from": b, "to": b, "type": "event", "event": "weapons_supply", "from_date": min(o["d"]), "last_date": max(o["d"]), "status": "won public contracts", "weapon_kinds": [k for k, _ in o["k"].most_common()], "contracts": len(o["d"]), "buyers": [x for x, _ in o["buy"].most_common(4)], "basis": "source_states", "conf": .9, "method": "country+reg_no" if o["i"] else "country+name", "ev": ev}); st["with a register number"] += bool(o["i"])
st["COMPANIES"] = len(R); print("countries", by.most_common(30)); print("kinds", ks.most_common())
if TEST and os.environ.get("SHOW"):
    import random; random.seed(2); [print("  ", o["c"], o["n"], "|", dict(o["k"].most_common(2)), "|", [x for x, _ in o["buy"].most_common(1)]) for o in random.sample(list(R.values()), min(40, len(R)))]
if not TEST and len(R) < 500: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
