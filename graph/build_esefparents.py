"""esefparents-v1: the company that directly owns, and the one at the very top of, each listed group, as the group itself marks them in its yearly report. European listed companies file the report in one electronic form (ESEF) in which two boxes are
marked by machine: NameOfParentEntity and NameOfUltimateParentOfGroup. (Counted on 34 real French reports of December 2025 to December 2026: 16 mark the parent, 13 the top. No mark of any kind names a director or the auditor who signs.)
Source read here: the French State's library of regulated information, https://www.info-financiere.gouv.fr , Etalab open licence 2.0, every yearly report filed as a zip or xhtml file since 2021.
esefparents-eu-v1, the word `eu`: the same two boxes for every other listed group of the European Union and the United Kingdom, from filings.xbrl.org (each report is the company's own regulated publication), over the list of newest reports that
registers/esef_groups.py keeps (src/esef/list.json). That site opens from our GitHub jobs, not from the workspace. What is read is stored (src/esef/parents-eu.jl.gz); a run stops after RUN_SECONDS (5 hours) and the next goes on.
Kept: listed company (LEI), name of parent and top company or person, day the year ended, link. General words ("the Group", "local banks") and the company's own name are left out. Prints counts only.
Usage: build_esefparents.py [eu] | build_esefparents.py test <how many reports> | build_esefparents.py eu test <folder of json files named by LEI>"""
import collections, gzip, html, io, json, os, re, subprocess, sys, time, urllib.parse, zipfile
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign, leibid, leinames; from whoiswhat import firm as firmlike; from legalname import legal
EU = "eu" in ARGS; ARGS = [a for a in ARGS if a != "eu"]; T0 = time.time(); st = collections.Counter(); API = "https://www.info-financiere.gouv.fr/api/explore/v2.1/catalog/datasets/flux-amf-new-prod/records?"; WANT = ("NameOfParentEntity", "NameOfUltimateParentOfGroup"); KEY = f"src/esef/parents-{'eu' if EU else 'fr'}.jl.gz"
text = lambda s: clean(html.unescape(re.sub(r"<[^>]*>", "", s)))
def element(t, i):   # the whole content of the marked element that opens at i, elements of the same kind inside it included
    k = t.find(">", i) + 1; n, p = 1, k
    for m in re.finditer(r"<(/?)ix:nonNumeric\b[^>]*?(/?)>", t[k:k + 200000]):
        n += -1 if m[1] else 0 if m[2] else 1
        if n == 0: return t[i:k], t[k:k + m.start()]
    return t[i:k], ""
def inline(t):   # from the report itself
    out = {}
    for m in re.finditer(r'<ix:nonNumeric\b[^>]*\bname="[\w-]+:(NameOfParentEntity|NameOfUltimateParentOfGroup)"', t):
        head, body = element(t, m.start()); v = text(body); c = re.search(r'continuedAt="([^"]+)"', head); hops = 0
        while c and hops < 6:
            j = re.search(r'<ix:continuation\b[^>]*\bid="%s"[^>]*>(.*?)</ix:continuation>' % re.escape(c[1]), t, re.S); hops += 1
            if not j: break
            v += " " + text(j[1]) if len(text(j[1])) < 200 else ""; c = re.search(r'continuedAt="([^"]+)"', j[0][:j[0].find(">")])
        v = clean(v)
        if v and len(v) > len(out.get(m[1], "")) and len(v) < 160: out[m[1]] = v
    d = re.findall(r"<xbrli:(?:endDate|instant)>\s*(\d{4}-\d\d-\d\d)", t); return out, collections.Counter(d).most_common(1)[0][0] if d else None
def facts(j):   # from the json of filings.xbrl.org, the form registers/esef_groups.py reads
    out = {}
    for x in j.get("facts", {}).values():
        c = str((x.get("dimensions") or {}).get("concept") or "").split(":")[-1]
        if c in WANT and isinstance(x.get("value"), str) and 2 < len(text(x["value"])) < 160: out[c] = text(x["value"])
    return out
def listing():
    out = []
    for y in range(2021, int(DAY[:4]) + 1):
        for e in ("zip", "xhtml"):
            off = 0
            while True:
                d = json.loads(curl(API + urllib.parse.urlencode({"limit": 100, "offset": off, "order_by": "uin_idt_uin", "select": "uin_idt_uin,uin_dat_amf,identificationsociete_iso_nom_soc,identificationsociete_iso_cd_lei,url_de_recuperation", "where": f'informationdeposee_inf_stp_pri="003000" and url_de_recuperation like "{e}" and uin_dat_amf>="{y}-01-01" and uin_dat_amf<"{y + 1}-01-01"'}), 120))
                out += d["results"]; off += 100
                if off >= d["total_count"]: break
                time.sleep(.3)
    return out
def europe():   # {lei: (record, x)}
    out, have = {}, {}; get = lambda u: subprocess.run(["curl", "-sSL", "--compressed", "--fail", "-m", "240", "--retry", "3", "--retry-all-errors", "-A", UA, "https://filings.xbrl.org" + urllib.parse.quote(u, safe="/")], capture_output=True).stdout
    if TEST: G = {f[:20]: ["", f, None] for f in sorted(os.listdir(ARGS[0])) if re.match(r"[A-Z0-9]{18}\d\d\.json$", f)}
    else:
        G = {k: v for k, v in (json.loads(store.get("src/esef/list.json") or b"{}").get("groups") or {}).items() if v[2] != "FR"}
        if len(G) < 1500: raise SystemExit(f"only {len(G)} groups on the list of reports: nothing written")
        d = store.get(KEY); have = {r["lei"]: r for r in (json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l)} if d else {}
    keep = lambda: TEST or store.put(KEY, gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in have.values()).encode()))
    for n, (lei, (end, u, c)) in enumerate(sorted(G.items())):
        r = have.get(lei)
        if not r or r["day"] != end:
            try: j = json.loads(open(os.path.join(ARGS[0], u), "rb").read() if TEST else get(u))
            except ValueError: st["reports that did not open"] += 1; continue
            r = have[lei] = {"lei": lei, "day": end or None, "v": facts(j), "n": next((text(x["value"]) for x in j["facts"].values() if str((x.get("dimensions") or {}).get("concept")).endswith(":NameOfReportingEntityOrOtherMeansOfIdentification")), ""), "c": c, "u": "https://filings.xbrl.org" + (u if u[0] == "/" else "/" + u)}
            if n % 200 == 199: keep()
            if time.time() - T0 > float(os.environ.get("RUN_SECONDS", "18000")): keep(); raise SystemExit(f"time is up: {len(have)} of {len(G)} groups read and stored; start it again and it goes on from there. Nothing written")
        out[lei] = (r, {"identificationsociete_iso_nom_soc": r["n"][:160], "url_de_recuperation": r["u"], "land": r["c"]}); st["reports read"] += 1; st["with a parent marked"] += WANT[0] in r["v"]; st["with the top of the group marked"] += WANT[1] in r["v"]
    keep(); return out
have = {}
if EU: R = europe()
else:
    NEW = collections.defaultdict(list)
    for x in sorted(listing(), key=lambda x: x["uin_dat_amf"], reverse=True):
        if re.fullmatch(r"[A-Z0-9]{18}\d\d", x["identificationsociete_iso_cd_lei"] or ""): NEW[x["identificationsociete_iso_cd_lei"]].append(x); st["electronic yearly reports"] += 1
    st["listed companies with one"] = len(NEW); have = {}
    if not TEST:
        d = store.get(KEY)
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if l: r = json.loads(l); have[r["id"]] = r
    TODO = list(NEW.items())[:int(ARGS[0]) if TEST and ARGS else None]; R = {}
    def read(x):
        if x["uin_idt_uin"] in have: return have[x["uin_idt_uin"]]
        q = subprocess.run(["curl", "-sS", "--fail", "-m", "240", "--max-filesize", "250000000", "-A", UA, x["url_de_recuperation"]], capture_output=True); b = q.stdout; time.sleep(.4)
        if q.returncode: st["files that did not come: " + ("missing on the State's server" if b"404" in q.stderr else "too large" if q.returncode == 63 else "other")] += 1; return None
        try:
            if b[:2] == b"PK":
                z = zipfile.ZipFile(io.BytesIO(b)); n = sorted((i for i in z.namelist() if re.search(r"\.x?html?$", i, re.I) and not i.startswith("__")), key=lambda i: -z.getinfo(i).file_size); b = z.read(n[0]) if n else b""
        except zipfile.BadZipFile: b = b""
        if len(b) < 10000 or b"nonNumeric" not in b: st["files without marked boxes"] += 1; return None
        v, day = inline(b.decode("utf-8", "replace")); r = have[x["uin_idt_uin"]] = {"id": x["uin_idt_uin"], "v": v, "day": day}; return r
    for lei, xs in TODO:   # the newest report that opens and is marked; at most three are tried
        for x in xs[:3]:
            r = read(x)
            if r: R[lei] = (r, x); st["reports read"] += 1; st["with a parent marked"] += WANT[0] in r["v"]; st["with the top of the group marked"] += WANT[1] in r["v"]; break
if not TEST and not EU: store.put(KEY, gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in have.values()).encode()))
VAGUE = re.compile(r"(?i)^(?:(?:the|le|la|les|l['’])\s*)?(?:groupe?|group|soci[ée]t[ée]|company|caisses? locales?.*|soci[ée]taires|n/?a|none|aucune?|non applicable|sans objet|ultimate|parent|[ée]metteur|public|the company|not? (?:parent|ultimate parent).*|ist nicht vorhanden|keine?r?|geen|nessuna?|ninguna?|no aplica|no aplicable|non applicabile|nicht zutreffend|not applicable|-+)\W*$")
fix = lambda v: re.sub(r"(?i)^(?:la |le |l['’])?(?:soci[ée]t[ée](?: anonyme| holding| m[èe]re)?|holding|groupe familial)\s+(?=[A-Z])", "", re.sub(r"\s*\((?:[^()]*(?:SAS|SA|SCA|soci[ée]t[ée]|ci-apr[èe]s|holding)[^()]*)\)$", "", v)).strip(" .,;:«»\"'“”")
same = lambda a, b, c: legal(c, a)[0] == legal(c, b)[0]
P = [(lei, k, fix(r["v"][k]), r, x) for lei, (r, x) in R.items() for k in WANT if k in r["v"]]
P = [p for p in P if len(p[2]) > 2 and not VAGUE.match(p[2]) and not same(p[2], p[4]["identificationsociete_iso_nom_soc"], p[4].get("land") or "FR") and len(p[2].split()) < 11]; st["names that say who it is"] = len(P)
N = leinames.load(leinames.everywhere({p[2] for p in P})); of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v)); W = writer("esefparents-eu-v1" if EU else "esefparents-v1"); seen = set(); got = set()
for lei, k, name, r, x in P:
    b = of(lei); ev = {"src": "eu-esef-parents" if EU else "fr-esef-parents", "seen": DAY, "as_of": r["day"], "url": x["url_de_recuperation"], "marked_as": k}; hit = leinames.anywhere(N, name, x.get("land") or "FR")
    if b not in seen: seen.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": clean(x["identificationsociete_iso_nom_soc"]), "ids": [f"LEI:{lei}"], "listed_note": "Its securities are listed in the European Union or the United Kingdom" if EU else "Shares traded in Paris", "ev": ev})
    if hit: a, how, sure = of(hit[0]), hit[1], .85; st["owners joined to an LEI"] += 1
    elif firmlike(name): a, how, sure = foreign.bid(None, None, name)[0], "name_only", .7; a in seen or (seen.add(a), W.put("entities", a, {"bid": a, "kind": "company", "name": name, "identity": "unresolved", "ev": ev}))
    else: a, how, sure = person_bid(f"FR-ESEF-LOCAL:{b}|{' '.join(norm(name))}"), "unresolved_local", .7; a in seen or (seen.add(a), W.put("entities", a, {"bid": a, "kind": "person", "name": name, "method": how, "ev": ev}))
    if a == b: continue
    got.add(b); t = "parent_of" if k == WANT[0] else "ultimate_parent_of"; st[t] += 1; link(W, {"from": a, "to": b, "type": t, "as_of": r["day"], "status": "active", "basis": "source_states", "conf": sure, "method": how, "ev": ev})
st["listed companies with an owner named"] = len(got)
if not TEST and st["reports read"] < (1200 if EU else 140): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
