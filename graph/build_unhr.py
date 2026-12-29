"""unhr-v1: companies NAMED in two kinds of official document of the United Nations Human Rights Council, each with its date, document and the exact ground.
1. The UN Human Rights Office database of business enterprises involved in listed activities in the occupied Palestinian territory: A/HRC/43/71 (28 February 2020) and A/HRC/60/19 (26 September 2025); the Office's update of 30 June 2023 is read only for which companies it took off.
   A later update, A/HRC/63/20 of 25 September 2026, stands only on hosts that turn programs away (ohchr.org answers 403, documents.un.org closes /doc and /api in its robots.txt), so it is NOT read: no record says that a listing is current.
2. The Independent International Fact-Finding Mission on Myanmar, "The economic interests of the Myanmar military", A/HRC/42/CRP.3 (5 August 2019), annexes V and VI: foreign companies with ties to the military's two holding companies, and suppliers of arms or of goods the military sought to buy.
Licence: UN Administrative Instruction ST/AI/189/Add.9/Rev.2 (17 September 1987), paragraph 2: official records and "United Nations documents", that is written material officially issued under a UN document symbol, "will, as at present, be left in the public domain" (text: https://en.wikisource.org/wiki/Administrative_Instruction_ST/AI/189/Add.9/Rev.2 ).
The update of 2023 bears no symbol of its own; only the fact of a removal is taken from it, which A/HRC/60/19 paragraph 9 confirms. The words of UN web pages are not used.
Read from www.un.org, whose robots.txt opens these files and asks for ten seconds between requests. To be named is not a finding of guilt: the database "does not purport to constitute a judicial or quasi-judicial process of any kind". People named in the Myanmar report are never kept.
Joining, see match(): whole legal name and country, one company only; a short name without a legal form never joins. The event stands on the joined company's own record; a company not joined gets a record of its own.
Prints counts only.   Usage: build_unhr.py [test] [folder with the four PDF files]     CHECK=hash,hash,...: how many of these name-and-number pairs, checked by hand, the job joined the same way"""
import collections, csv, difflib, gzip, hashlib, io, json, os, re, subprocess, sys, time, urllib.request, urllib.robotparser, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import council, foreign, unhr_parse as U
csv.field_size_limit(1 << 26); st = collections.Counter(); D = next((a for a in ARGS if os.path.isdir(a)), None); B = "https://www.un.org/"
FILES = {"2020": "unispal/sites/default/files/2020/02/A.HRC_.43.71-1.pdf", "2023": "unispal/sites/default/files/2023/06/OHCHRDATABASEOPT_300630.pdf", "2025": "unispal/sites/default/files/2025/09/a-hrc-60-19-aev.pdf",
         "mm": "sexualviolenceinconflict/wp-content/uploads/2019/08/report/the-economic-interests-of-the-myanmar-military/A_HRC_42_CRP_3.pdf"}
if not D:
    D = "/tmp/unhr"; os.makedirs(D, exist_ok=True); rp = urllib.robotparser.RobotFileParser(); rp.parse(curl(B + "robots.txt", 60).decode("utf8", "replace").splitlines())
    if not all(rp.can_fetch(UA, B + u) for u in FILES.values()): raise SystemExit("www.un.org closes these files now: nothing read, nothing written")
    for k, u in FILES.items():
        time.sleep(11); r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "180", "-A", UA, "-o", f"{D}/{k}.pdf", B + u])   # asked once: a refusal is an answer
        if r.returncode: raise SystemExit(f"the server did not give the {k} document ({r.returncode}): nothing written")
text = lambda k: subprocess.run(["pdftotext", "-layout", f"{D}/{k}.pdf", "-"], capture_output=True, check=True).stdout.decode("utf8", "replace")
T = {k: text(k) for k in ("2020", "2023", "2025")}; H1 = r"^\s*Annex I$"; H2 = r"^\s*Annex II$"
ok = lambda R: [r for r in R if r[3] in U.CC]
R20 = ok(U.rows(U.cut(T["2020"], r"Business enterprises involved in listed activities"))); GONE23 = ok(U.rows(U.cut(T["2023"], r"A\. Business enterprises no longer", r"B\. Business enterprises involved"))); KEPT23 = ok(U.rows(U.cut(T["2023"], r"B\. Business enterprises involved"))); R25 = ok(U.rows(U.cut(T["2025"], H1, H2))); GONE25 = ok(U.rows(U.cut(T["2025"], H2)))
for n, R, want in (("2020", R20, 112), ("2023 removed", GONE23, 15), ("2023 kept", KEPT23, 97), ("2025", R25, 158), ("2025 removed", GONE25, 7)):
    st[f"rows {n}"] = len(R)
    if [r[0] for r in R] != list(range(1, want + 1)): raise SystemExit(f"the table {n} was read as {len(R)} rows, the document says {want}: nothing written")
MM = U.myanmar(U.annexes(f"{D}/mm.pdf")); st["Myanmar: rows with a company"] = len({r[:2] for r in MM}); st["Myanmar: companies named"] = len({r[2] for r in MM})
if len(MM) < 100: raise SystemExit("the Myanmar annexes were not read whole: nothing written")
# ---- which rows of the lists are one entry: the documents' own footnotes, then a name spelt a letter apart
plain = lambda n: U.mark(U.mark(n, "digit")[0], "letter")[0]; k_ = lambda n: re.sub(r"[^A-Z0-9]", "", council.core(re.sub(r"\([^)]*\)", " ", plain(n)))[0]); NEXT = {}
for n, *_ in ((r[1],) for r in R25):
    a, m = U.mark(n, "letter")
    if m: NEXT[k_(U.notes(T["2025"])[m])] = k_(a)
for m, v in re.findall(r"^(\d{1,2})\n\s*Formerly listed as “([^”]+)”", T["2023"], re.M):
    n = next((r[1] for r in KEPT23 if U.mark(r[1], "digit")[1] == m), None)
    if n: NEXT[k_(v.strip("."))] = k_(n)
NEXT.update({"ANGELBAKERIES": "ANGELBAKERY", "SUPERBUS": "SUPERBUSTRANSPORTATIONTOURISM", "NOFYAMSECURITY": "NATOONNOFYAMSECURITY", "MORDECHAIAVIVTAASIOTBENIYAH1973": "MORDECHAIAVIV1973", "MORDECHAIAVIVTASSIOTBENIYAH1973": "MORDECHAIAVIV1973"})   # the entries the 2025 list prints under a longer name without a footnote
KEYS = {k_(r[1]) for r in R25 + GONE25 + GONE23}
def entry(n):
    k = k_(n)
    for _ in range(4): k = NEXT.get(k, k)
    return k if k in KEYS else next(iter(difflib.get_close_matches(k, sorted(KEYS), 1, .93)), k)
E23, E25, X25 = {entry(r[1]) for r in GONE23}, {entry(r[1]): r for r in R25}, {entry(r[1]) for r in GONE25}; st["2023 entries found in neither table of 2025"] = len({entry(r[1]) for r in KEPT23} - set(E25) - X25)
SAID = {"2020": ("A/HRC/43/71", "2020-02-28"), "2025": ("A/HRC/60/19", "2025-09-26")}; WHAT = {"a": "supply of equipment and materials facilitating the construction and the expansion of settlements and the wall", "b": "supply of surveillance and identification equipment for settlements, the wall and checkpoints", "c": "supply of equipment for the demolition of housing and property", "d": "supply of security services, equipment and materials to enterprises operating in settlements",
    "e": "provision of services and utilities supporting the maintenance and existence of settlements, including transport", "f": "banking and financial operations helping to develop, expand or maintain settlements", "g": "use of natural resources, in particular water and land, for business purposes", "h": "pollution, and the dumping of waste in or its transfer to Palestinian villages", "i": "captivity of the Palestinian financial and economic markets", "j": "use of benefits and reinvestments of enterprises owned by settlers for developing, expanding and maintaining the settlements"}
LATER = {"document": "A/HRC/63/20", "date": "2026-09-25", "note": "61 companies added and five removed; this entry has not been checked against it"}
PRESS = lambda r: r[3] in ("Canada", "Portugal") or r[3] == "Spain" and not re.search(r"\((?:CAF|Ineco)\)", r[1])   # press reports of the update of 2026: removed were two Spanish companies and one each from Canada, Portugal and Israel. The 2025 list has one Canadian and one Portuguese company; of its four Spanish ones two are reported to remain. The Israeli one is not known to us
F = []   # (names to look for, country, event, shown name)
newest = {e: plain(r[1]) for e, r in E25.items()} | {entry(r[1]): plain(r[1]) for r in GONE25}
for year, R in (("2020", R20), ("2025", R25)):
    doc, day = SAID[year]
    for no_, n, L, land in R:
        n = plain(n); e = entry(n); gone = ("2023-06-30", "Human Rights Office update of 30 June 2023") if e in E23 else ("2025-09-26", "A/HRC/60/19") if e in X25 else None; L = sorted(set(L)); swapped = re.match(r"Altice Europe|Re/Max Israel", n)   # there the later list names another legal company in its place
        state = "removed" if gone else "named again in 2025" if year == "2020" and e in E25 else "removal indicated by press reports" if year == "2025" and PRESS((no_, n, L, land)) else "named in the latest report read" if year == "2025" else "not in the list of 2025"
        F.append(([n] + ([newest[e]] if e in newest and newest[e] != n and not swapped else []), U.CC[land], {"list": "UN Human Rights Office database of business enterprises, occupied Palestinian territory", "list_code": "opt-database", "document": doc, "from_date": day, "year": int(day[:4]), "row": no_, "activities": L, "ground": "; ".join(f"({x}) {WHAT[x]}" for x in L), "state": state, "to_date": gone[0] if gone else None, "removed_by": gone[1] if gone else None, "later_update": LATER if state in ("named in the latest report read", "named again in 2025", "removal indicated by press reports", "not in the list of 2025") else None, "url": B + FILES[year]}))
FULL = {m[1]: r[2] for r in MM if (m := re.search(r"\(([A-Z]{4,})\)$", r[2]))}; ANNEX = {"V.A": "foreign partner in a joint venture with a holding company of the military", "V.B": "foreign company with contractual or commercial ties to a holding company of the military", "VI.A": "enterprise that transfers conventional arms and related items to the military", "VI.B": "private company from which the military has sought to procure dual-use goods and technology"}
for annex, no_, n, c, own, via, rel, w, sec in MM:
    F.append(([n] + ([FULL[n]] if n in FULL else []), c, {"list": "UN Fact-Finding Mission on Myanmar: the economic interests of the Myanmar military", "list_code": "myanmar-military", "document": "A/HRC/42/CRP.3", "from_date": "2019-08-05", "year": 2019, "annex": annex, "row": no_, "ground": ANNEX[annex], "relation": clean(rel)[:400], "holding": {"MEHL": "Myanmar Economic Holdings Limited (MEHL)", "MEC": "Myanmar Economic Corporation (MEC)"}.get(w), "through": via, "trade": sec, "state": "as reported in 2019", "url": B + FILES["mm"]}))
st["namings"] = len(F)
# ---- which company it is
place = {entry(r[1]): U.CC[r[3]] for r in R25 + GONE25}
for i, (ns, c, ev) in enumerate(F):   # the countries to look in: the row's own, and the one the later list gives for the same entry
    cs = {c} | ({place[entry(ns[0])]} if ev["list_code"] == "opt-database" and entry(ns[0]) in place else set()) - {None}; ev["home"] = c; cs = {x for x in cs if x and x not in ("MM", "KP")}; F[i] = (ns, cs | {"HK"} if cs == {"CN"} else cs, ev)
# The document's short or older name and the legal name of the same company, read one by one on 29 December 2026 against the document's own footnotes and the row's facts. A group, a brand or a name that could be two companies is not here and stays unjoined (Yutong, Viettel, Schiebel, Newtec, Rostec).
ALSO = {"Altice International Ltd.": "Altice International S.à r.l.", "Infosys": "Infosys Limited", "Olam": "Olam International Limited", "LafargeHolcim": "LafargeHolcim Ltd", "COSCO": "China COSCO Shipping Corporation Limited", "Siam Cement Group": "The Siam Cement Public Company Limited", "Kirin Holdings": "Kirin Holdings Company, Limited",
        "Jotron": "Jotron AS", "Dejero": "Dejero Labs Inc.", "Japan Credit Bureau": "JCB Co., Ltd.", "Irkutsk Corporation": "Irkut Corporation", "Hexacon Construction Ltd": "Hexacon Construction Pte Ltd"}
HAND = {"Egis": "969500Q6Z7W28PINQW67", "Egis S.A.": "969500Q6Z7W28PINQW67", "Bezeq, the Israeli Telecommunications Corp. Ltd.": "213800XCGZCFSWY9U863", "Bezeq, the Israel Telecommunication Corp Ltd.": "213800XCGZCFSWY9U863", "Ingeniería y Economía del Transporte S.M.E. M.P, S.A. (Ineco)": "95980020140005563224", "LafargeHolcim": "529900EHPFPYHV6IQO98",
        "Amot Investments Ltd.": "520026683", "Israel Railways Corporation Ltd.": "520043613", "Mekorot Water Company Ltd.": "520010869", "Electra Afikim Ltd.": "510917388", "Dan Public Transportation Company Ltd.": "513183046", "Kavim Public Transportation Ltd.": "513000877", "Export Investment Company Ltd.": "520025156", "Comasco Ltd.": "510407869", "Villar International Ltd.": "520038910",
        "Modi’in Ezrachi Group Ltd.": "510421027", "Bank Otsar Ha-Hayal Ltd.": "520016106", "Motorola Solutions Israel Ltd.": "510180029", "Ashtrom Industries Ltd.": "520037151", "Ashtrom Properties Ltd.": "520036617", "C. Mer Industries Ltd.": "520037805"}   # the global ID (LEI) or, nine digits, the number in Israel's register, read by hand on 29 December 2026: the record prints no legal form, an older or no English name, and its own name says the same
def BM(f):   # B.M. is the Hebrew for Ltd; "Company Ltd" and "Ltd" are one form
    f = {"LTD" if x == "BM" else x for x in f}; return frozenset(f - {"CO"} if len(f) > 1 else f)
near = lambda f, g: bool(f) and (f == g or f < g and g - f <= {"LTD"})   # "... Corporation" printed for "... Corporation Limited"
def asked(n):
    out = []
    for x in ([ALSO[n]] if n in ALSO else [n, re.sub(r"\([^)]*\)", " ", n), re.sub(r"^The ", "", re.sub(r"\([^)]*\)", " ", n))]):
        k, f = council.core(re.sub(r"[–—]", " ", x)); f = BM(f)
        if k and (k, f) not in out: out.append((k, f))
    return out
WANT = collections.defaultdict(set); [WANT[k].add(c) for ns, cs, _ in F for n in ns for k, _f in asked(n) for c in cs]; st["names looked for"] = len(WANT)
HAVE = {False: {}, True: {}}   # is it a former name -> name -> record -> {forms, countries, traded, live, numbers}
def note(past, k, key, f, lands, traded, live, ids):
    if k in WANT and WANT[k] & lands: r = HAVE[past].setdefault(k, {}).setdefault(key, {"forms": set(), "traded": traded, "live": live, "ids": set(), "lands": lands}); r["forms"].add(BM(f)); r["ids"] |= ids
UA_ = {"User-Agent": "Buckingham-Intelligence/1.0"}; grab = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA_), timeout=90))["data"]
urllib.request.urlretrieve(grab("https://isinmapping.gleif.org/api/v2/isin-lei")[0]["attributes"]["downloadLink"], "/tmp/isin.zip"); z = zipfile.ZipFile("/tmp/isin.zip"); TRADED = {r[0] for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")) if len(r) >= 2 and len(r[0]) == 20}
urllib.request.urlretrieve(grab("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest")["lei2"]["full_file"]["csv"]["url"], "/tmp/lei.zip"); z = zipfile.ZipFile("/tmp/lei.zip"); R = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8", errors="replace")); head = {n: i for i, n in enumerate(next(R))}
NM = [(head[f], head.get(f + ".type")) for f in ["Entity.LegalName"] + [f"Entity.{a}.{b}.{k}" for k in range(1, 6) for a, b in (("OtherEntityNames", "OtherEntityName"), ("TransliteratedOtherEntityNames", "TransliteratedOtherEntityName"))] if f in head]
A = [head[x] for x in ("LEI", "Entity.LegalJurisdiction", "Entity.LegalAddress.Country", "Entity.HeadquartersAddress.Country", "Entity.EntityStatus", "Entity.RegistrationAuthority.RegistrationAuthorityEntityID")]; NEED = {c for s in WANT.values() for c in s}
for r in R:
    lands = {r[A[1]][:2], r[A[2]], r[A[3]]} & NEED
    if not lands: continue
    for i, t in NM:
        if not r[i] or not r[i].isascii() and council.other_script(r[i]): continue
        k, f = council.core(r[i])
        if k in WANT: note(t is not None and r[t] == "PREVIOUS_LEGAL_NAME", k, ("LEI", r[A[0]]), f, lands, r[A[0]] in TRADED, r[A[4]] == "ACTIVE", {r[A[0]], r[A[5]]})
import groups, leibid; canon = groups.load(); of = leibid.load(); lead = lambda b: canon.get(b, b)
print("group records read", flush=True)
for rb, lands in (("ww-v1", {"IL", "SG", "TW"}), ("hk-v1", {"HK"}), ("jp-v1", {"JP"}), ("cnlisted-v1", {"CN"}), ("sec-v1", {"US"}), ("uk-v1", {"GB"}), ("in-v1", {"IN"})):   # national registers that write names in Latin letters
    W_ = {k for k, c in WANT.items() if c & lands}; first = re.compile("|".join(sorted({re.escape(max(k.split(), key=len)) for k in W_}) or ["$^"]))
    for i in range(NS):
        d = store.get(f"src/graph/{rb}/entities/{i:03d}.jl.gz")
        for x in gzip.decompress(d).decode().split("\n") if d else []:
            if not first.search(x.upper()): continue
            x = json.loads(x); c = str(x.get("country") or "")[:2]
            if x.get("kind") != "company" or x.get("one_person") or c not in lands or any(str(q).startswith("IL-RC:56") for q in x.get("ids") or []): continue   # a foreign company's branch in Israel is not the company
            for n in {x.get("name"), x.get("name_en")} - {None, ""}:
                if council.other_script(n): continue
                k, f = council.core(n)
                if k in W_: note(False, k, ("REG", x["bid"]), f, {c}, bool(x.get("tickers") or x.get("listed")), not re.search(r"(?i)dissol|struck|liquidat|closed|inactive", str(x.get("status") or "")), {str(q).split(":", 1)[-1] for q in x.get("ids") or []})
    st[f"register names found, {rb}"] = sum(1 for k in W_ for z in HAVE[False].get(k, {}) if z[0] == "REG"); print("read", rb, flush=True)
rec = lambda key: of(key[1]) if key[0] == "LEI" else key[1]
def match(names, cs):   # (records, numbers, the way) or (None, None, why not)
    why = "nobody of that name and country held"
    if not cs: return None, None, "no register held for that country, or none stated"
    for n in names:
        if n in HAND: r = company_bid("IL-RC", HAND[n]) if HAND[n].isdigit() else of(HAND[n]); return sorted({r, lead(r)}), {HAND[n]}, "official number read by hand"
        for past in (False, True):
            for k, f in asked(n):
                C = {i: v for i, v in HAVE[past].get(k, {}).items() if v["lands"] & cs and (cs != {"CN", "HK"} or "CN" in v["lands"] or v["traded"])}; C = {i: v for i, v in C.items() if v["live"]} or C   # a Chinese group's listed company is often a Hong Kong one
                if not C: continue
                long = len(k.split()) >= 2; E = {i: v for i, v in C.items() if any(x == f for x in v["forms"]) and f or not f and long} or {i: v for i, v in C.items() if long and any(near(f, x) for x in v["forms"]) or v["traded"] and frozenset() in v["forms"]}   # the same form, or a name of two words or more printed without one; or a traded company whose record prints no form ("ALSTOM")
                if not E: why = "the legal form differs, or the name is one short word"; continue
                G = collections.defaultdict(list); [G[lead(rec(i))].append(i) for i in E]
                if len(G) == 2 and len(P := [g for g, L in G.items() if all(i[0] == "LEI" and E[i]["ids"] == {i[1]} or not any(E[i]["ids"] - {i[1], ""}) and i[0] == "LEI" for i in L)]) == 1: q = next(g for g in G if g != P[0]); G = {q: G[q] + G[P[0]]}   # an LEI record without a register number and the one registered company of the same name: one company
                if len(G) > 1 and len(T_ := [g for g, L in G.items() if any(E[i]["traded"] for i in L)]) == 1: G = {T_[0]: G[T_[0]]}   # two companies of the name: the one whose securities are traded
                if len(G) > 1: why = "two or more fit"; continue
                g, L = next(iter(G.items())); return sorted({g, *(rec(i) for i in L if i[0] == "LEI")}), set().union(*(E[i]["ids"] for i in L)), "former name" if past else "legal name read by hand" if n in ALSO else "legal name and country"
    return None, None, why
W = writer("unhr-v1"); joined, single, HASH, made = {}, {}, set(), set(); h_ = lambda n, i: hashlib.sha256(f"{n}|{i}".encode()).hexdigest()[:10]
SEEN = {}
for names, c, ev in F:
    key = (tuple(names), tuple(sorted(c))); SEEN.setdefault(key, match(names, c)); to, ids, how = SEEN[key]; doc = ev["document"]; n = names[0]; e = {k: v for k, v in ev.items() if k not in ("url", "home")}
    HASH |= {h_(n, i) for i in (ids or {"NONE"}) if i}
    src = {"src": "un-hrc-documents", "url": ev["url"], "document": doc, "published": ev["from_date"], "seen": DAY}
    if to: joined.setdefault(key, how); st[f"{doc}: joined"] += 1
    else:
        single.setdefault(key, how); st[f"{doc}: not joined"] += 1; home = ev["home"]; b = foreign.bid(home, None, n)[0]; to = [b]
        if b not in made: made.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": n, "names": names[1:] or None, "country": home, "identity": "unresolved", "ev": src}))
    for b in to: link(W, {"from": b, "to": b, "type": "event", "event": "un_human_rights_listing", **e, "named_as": n, "authority": "United Nations Human Rights Council", "status": "named in an official document, not a court's finding", "basis": "source_states", "conf": .92, "method": f"named_in_the_document; company found by {how}" if n and joined.get(key) else "named_in_the_document", "ev": src})
st["companies joined"], st["companies not joined"] = len(joined), len(single)
print("joined by", collections.Counter(joined.values()).most_common()); print("not joined", collections.Counter(single.values()).most_common()); print("not joined by country", collections.Counter("/".join(c) for _, c in single).most_common())
if os.environ.get("CHECK"): X = [x for x in re.split(r"[,\s]+", os.environ["CHECK"]) if x]; miss = [i for i, x in enumerate(X, 1) if x not in HASH]; print(f"HAND CHECK: {len(X) - len(miss)} of {len(X)} pairs joined the same way; places in the list that differ: {miss}")
W.close(dict(st)); print(dict(st))
