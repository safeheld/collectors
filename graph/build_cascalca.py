"""cascalca-v1: companies that filed Canada's yearly report on forced labour and child labour in their supply chains (Fighting Against Forced Labour and Child Labour in Supply Chains Act, S.C. 2023, c. 9; duty since 1 January 2024 for larger firms with a place of business, sales or assets in Canada).
Source: Public Safety Canada's own catalogue of the reports, one file a year, Open Government Licence - Canada (https://open.canada.ca/en/open-government-licence-canada : reuse for any lawful purpose, commercial too, source named). The firm may be of any country: the file does not say, so none is given; `reports_in` is CA.
One event per company and year with the link to the report, late or revised as the catalogue says. Government bodies are left out. No report is not a breach by itself: the duty has size limits. Prints counts only.   Usage: build_cascalca.py [test] [csv files]"""
import collections, csv, io, json, os, re, sys
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *; import foreign; from firmname import firm
st = collections.Counter(); FILES = [a for a in ARGS if a.endswith(".csv")]; R = {}
def files():
    if FILES:
        for f in FILES: yield open(f, "rb").read()
        return
    for y in range(2024, int(DAY[:4]) + 1):
        d = json.loads(curl(f"https://open.canada.ca/data/api/action/package_search?q=title:%22S-211%22%20title:{y}&rows=20")); P = [x for x in d["result"]["results"] if x["title"].startswith(f"{y} S-211")]
        if not P: raise SystemExit(f"no catalogue for {y}: nothing written")
        u = next(r["url"] for r in P[0]["resources"] if r["format"] == "CSV"); yield curl(u if u.startswith("http") else "https://open.canada.ca/data/dataset/" + u.split("/data/dataset/")[-1], 600)
ROLE = re.compile(r"(?i)[,\s]*\b(authors?|auteure?s?|associated names?|noms? associ\S*|issuing body|organisme de publication|éditeur|publisher)\b\.?\s*$")
GOV = re.compile(r"(?i)\b(government of|gouvernement|department of|minist(?:ry|ère|er)|agency of canada|canada (?:border|revenue)|public safety canada|sécurité publique|city of|ville de|municipal\w*|town of|county of|regional district|school (?:board|division|district)|university|université|college|polytechnic|hospital|health authority|tribunal|commission(?:er)?\b|statistics canada|parks canada|library|museum|police)\b")
def names(x):
    for p in re.split(r"[\r\n;|]+", x or ""):
        n = clean(p); 
        for _ in range(3): n = ROLE.sub("", n).strip(" ,.;") if ROLE.search(n) else n
        n = re.sub(r"[\s,;]+$", "", n)
        if n: yield n
for b in files():
    try: t = b.decode("utf-8-sig")
    except UnicodeDecodeError: t = b.decode("cp1252", "replace")
    L = list(csv.DictReader(io.StringIO(t, newline=""))); H = list(L[0]); h = lambda *w: next((c for c in H if any(c.lower().startswith(x) for x in w)), None); T, A, J, V, U, S, Q, D_ = h("title"), h("main author", "authors"), h("joint authors"), h("government"), h("url"), h("subject"), h("submission date"), h("disclaimer")
    if not (T and A and U): raise SystemExit("columns have changed: " + str(H)[:200])
    for r in L:
        st["rows"] += 1; y = re.search(r"\((202[4-9]|203\d)\)\s*$", r[T] or "") or re.search(r"(?:Annual Reports|Rapports? annuels?): (202[4-9]|203\d)", r[S] or ""); y = y[1] if y and int(y[1]) <= int(DAY[:4]) else None
        if (V and clean(r[V]).lower() == "yes") or not y: st["government bodies, or no year"] += 1; continue
        dis = r.get(D_) or ""; day = "20" + r[Q][:8] if Q and re.match(r"\d\d-\d\d-\d\d", r[Q] or "") else None; fr = bool(re.search(r"(?i)rapport annuel", r[T] or ""))
        if fr and re.search(r"(?i)en anglais sous", dis): st["the French copy of an English report"] += 1; continue
        S_ = [clean(x) for x in re.split(r"[|\n]+", r[S] or "") if clean(x) and not re.search(r"(?i)forced|forcé|annual report|rapports? annuel|labour standards|normes|working conditions|conditions de travail|scalca|^other$|^autre", x)]
        for n in list(names(r[A])) + list(names(r.get(J) if J else "")):
            if GOV.search(n) or len(n) < 3 or len(n) > 150: st["public bodies"] += 1; continue
            if not (firm(n) or is_org(n)) and len(norm(n)) in (2, 3) and not re.search(r"[A-Z]{3}|\d|&", n): st["may be a person's name or a brand, left out"] += 1; continue
            if not norm(n): continue
            k = (" ".join(norm(n)), y); o = R.setdefault(k, {"n": n, "u": clean(r[U]), "d": day, "late": False, "rev": False, "ind": [], "fr": fr})
            if o["fr"] and not fr: o.update(n=n, u=clean(r[U]), fr=False)
            o["late"] |= bool(re.search(r"(?i)after the .{0,30}deadline|après la date limite", dis)); o["rev"] |= bool(re.search(r"(?i)revised report|rapport révisé", dis)); o["ind"] = o["ind"] or [x for x in S_ if " ".join(norm(x)) != k[0]][:2]
W = writer("cascalca-v1"); done = {}; yrs = collections.Counter()
for (k, y), o in sorted(R.items()):
    b = foreign.bid(None, None, o["n"])[0]; ev = {"src": "ca-supply-chains-act", "url": o["u"], "as_of": o["d"], "seen": DAY}
    if b not in done: done[b] = o["n"]; W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "reports_in": "CA", "identity": "unresolved", "ev": ev}))
    link(W, {"from": b, "to": b, "type": "event", "event": "forced_labour_report_filed", "from_date": o["d"] or f"{y}-05-31", "year": int(y), "status": "filed", "filed_late": o["late"] or None, "revised": o["rev"] or None, "industry": o["ind"] or None, "law": "Fighting Against Forced Labour and Child Labour in Supply Chains Act, Canada", "basis": "source_states", "conf": .95, "method": "named_by_the_ministry", "ev": ev}); st["reports"] += 1; yrs[y] += 1; st["filed late"] += o["late"]
st["COMPANIES"] = len(done); print("by year", dict(yrs))
if TEST and os.environ.get("SHOW"):
    import random; random.seed(int(os.environ["SHOW"])); [print("  ", x) for x in random.sample(sorted(done.values()), 45)]
if not TEST and len(done) < 3000: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
