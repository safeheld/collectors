"""Company conduct: articles in every language into events, and events into one running case per company and issue. Facts only (what is alleged, how far it has gone, who reports it,
where and since when); no score. Reads src/news (English) and src/news_x (65 other languages); names from src/names/wikidata.json.gz. Writes layer cases-v1. Prints counts only.
Usage: build_cases.py [first day YYYYMMDD]"""
import collections, datetime, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from news_lang import ISSUES, STAGE, nf, issues
from news_rules import judge
from case_match import Index, Trust, accused, tok, CORE
from build_news_title import headline
first = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else "20250101"; st = collections.Counter(); t0 = time.time()
W = json.loads(gzip.decompress(store.get("src/names/wikidata.json.gz"))); lei = {l: q for q, r in W.items() for l in r["lei"]}
bid, kids, parent = {}, collections.Counter(), {}
for i in range(NS):
    try: t = gzip.decompress(store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz")).decode()
    except BaseException: t = ""
    for line in t.split("\n"):
        if '"LEI:' in line:
            m = re.search(r'"LEI:([A-Z0-9]{20})"', line); l = m and m.group(1)
            if l in lei: bid.setdefault(lei[l], json.loads(line)["bid"])
    try: t = gzip.decompress(store.get(f"src/graph/uk-v1/links/{i:03d}.jl.gz")).decode()
    except BaseException: t = ""
    for line in t.split("\n"):
        if '"type":"ultimate_parent_of"' in line:
            l = json.loads(line)
            if shard(l["from"]) == i and l["from"] != l["to"]: kids[l["from"]] += 1
print("named companies", len(W), "in our graph", len(bid), flush=True); assert len(bid) > 25_000
items = {bid[q]: {"n": r["n"], "rank": (1_000 if r["isin"] else 0) + min(900, kids[bid[q]])} for q, r in W.items() if q in bid}
IX = Index(items); TR = Trust(IX); print("names", len(IX.a), "names in scripts without spaces", sum(map(len, IX.z.values())), flush=True)
have = [k for p in ("src/news/", "src/news_x/") for k, _ in store.ls(p) if k.endswith(".jl.gz") and k.split("/")[-1][:8] >= first]
def day(k):
    x = "/news_x/" in k; out, n = [], 0
    try: txt = gzip.decompress(store.get(k)).decode()
    except BaseException: return k, out, 0
    seen = set()
    for line in txt.split("\n"):
        try: a = json.loads(line)
        except ValueError: continue
        n += 1; lang = a.get("lang") if x else "eng"; h = headline(a)
        if not h or (h, a["source"]) in seen: continue
        seen.add((h, a["source"])); F = IX.find(h, lang)
        if not F or len(F) > 4: continue
        for b, name, cap in F: out.append((b, name, cap, lang, a["date"], h[:240], a["url"], a["source"], a["orgs"][:12], a["countries_fips"][:4], bool(issues(h, lang))))
    return k, out, n
H = []
with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("fork")) as ex:
    for j, (k, o, n) in enumerate(ex.map(day, have, chunksize=2)):
        st["articles"] += n; st["days"] += 1
        for r in o:
            TR.see(r[0], r[1], r[3], r[8], r[2])
            if r[10]: H.append(r)
        if j % 200 == 199: print(j + 1, "files", st["articles"], "articles", len(H), "accusing headlines that carry a company name", round(time.time() - t0), "s", flush=True)
E = collections.defaultdict(list)
for b, name, cap, lang, d, h, u, src, orgs, cc, _ in H:
    if not TR.ok(b, name, lang, cap, orgs): st["name_not_trusted"] += 1; continue
    I = accused(h, lang, name)
    if I and lang == "eng":
        c, w = judge(" ".join(norm(h)), " ".join(norm(name)))
        if not c: I = []
    if not I: st["not_about_the_company"] += 1; continue
    E[b].append((d, I, lang, h, u, src, cc)); st["articles_about_a_company"] += 1; st["lang_" + lang] += 1
D = lambda s: datetime.date(int(s[:4]), int(s[4:6]), int(s[6:])); iso = lambda s: f"{s[:4]}-{s[4:6]}-{s[6:]}"
ORDER = ["workdeath", "forced", "laundering", "bribery", "greenwash", "cartel", "insider", "tax", "pollution", "breach", "recall", "insolvency", "fraud", "harass", "rights", "strike"]
STG = ["reported", "investigation", "court_case", "criminal_action", "penalty"]
w = Writer("cases-v1", ["links"])
for b, A in E.items():
    A.sort(key=lambda x: x[0]); open_ = {}; done = []
    for a in A:
        core = [i for i in ORDER if i in a[1]]; key = core[0] if core else None; when = D(a[0])
        if key is None:   # "fined 1bn", "sued": belongs to the matter already running, when there is one
            near = [c for c in open_.values() if (when - c["last"]).days <= 14]; c = max(near, key=lambda c: len(c["a"])) if near else open_.get("legal")
            key = c["key"] if c else "legal"
        c = open_.get(key)
        if not c or (when - c["last"]).days > 45:
            if c: done.append(c)
            c = open_[key] = {"key": key, "a": [], "first": when, "last": when, "st": {}}
        c["a"].append(a); c["last"] = when
        for i in a[1]:
            if i in STAGE and STAGE[i] not in c["st"]: c["st"][STAGE[i]] = a[0]
    for c in done + list(open_.values()):
        A_ = c["a"]; pubs = {x[5] for x in A_}; langs = collections.Counter(x[2] for x in A_); en = [x for x in A_ if x[2] == "eng"]
        if len(pubs) < 2: st["single_source_left_out"] += 1; continue
        lead = max(en or A_, key=lambda x: (len(x[1]), x[0])); stage = max(c["st"], key=STG.index) if c["st"] else "reported"
        ev, us = [], set()
        for x in [lead] + A_[:3] + A_[-5:]:
            if x[4] not in us and x[5] not in {e["publisher"] for e in ev}: us.add(x[4]); ev.append({"date": iso(x[0]), "language": x[2], "headline": x[3], "publisher": x[5], "url": x[4]})
        iss = c["key"]; fam, plain = ISSUES.get(iss, ("legal_action", "Legal action"))
        w.put("links", b, {"from": b, "to": b, "type": "event", "event": "conduct_case", "issue": iss, "issue_name": plain, "categories": [fam], "headline": lead[3], "headline_language": lead[2], "stage": stage, "stages": {k: iso(v) for k, v in c["st"].items()},
            "from_date": c["first"].isoformat(), "last_date": c["last"].isoformat(), "articles": len(A_), "publishers": len(pubs), "languages": len(langs), "language_list": [l for l, _ in langs.most_common(8)], "countries": [x for x, _ in collections.Counter(z for y in A_ for z in y[6]).most_common(6)],
            "sources": ev[:6], "status": "reported", "basis": "buckingham_infers", "conf": 0.7, "ev": {"src": "gdelt-gkg", "url": lead[4], "publisher": lead[5]}})
        st["cases"] += 1; st["case_" + iss] += 1; st["cases_in_3_languages_or_more"] += len(langs) >= 3
st["companies"] = len(E); print("cases", dict(st), round(time.time() - t0), "s", flush=True); w.close(dict(st))
