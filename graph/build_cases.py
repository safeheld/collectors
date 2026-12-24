"""Company conduct: articles in every language into events, and events into one running case per company and issue. Facts only (what is alleged, how far it has gone, who reports it,
where and since when); no score. Reads src/news (English) and src/news_x (65 other languages); names from src/names/wikidata.json.gz. Writes layer cases-v1. Prints counts only.
Usage: build_cases.py [first day YYYYMMDD]"""
import collections, datetime, gzip, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from news_lang import ISSUES, STAGE, nf, issues
from news_rules import judge
from case_match import Index, Trust, other, accused, confirmed, stories, tok, nospace, CORE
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
# famous private firms that carry no global ID on Wikidata, joined by hand to the company record they trade through (TikTok Technology Limited, Roadget Business for Shein)
for r in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "brands.json"))):
    x = items.setdefault(r["b"], {"n": [], "rank": 1_500}); x["n"] = x["n"] + [["en", n, 1] for n in r["n"]]; x["rank"] = max(x["rank"], 1_500)
IX = Index(items); TR = Trust(IX); print("names", len(IX.a), "names in scripts without spaces", sum(map(len, IX.z.values())), flush=True)
have = [k for p in ("src/news/", "src/news_x/") for k, _ in store.ls(p) if k.endswith(".jl.gz") and k.split("/")[-1][:8] >= first]
VER = "m3-" + str(len(IX.a)) + "-" + str(sum(map(len, IX.z.values())))   # a file read with the same names is never read again
def day(k):   # one day's file: the headlines that accuse, with the company named in them, and how often each name was heard as a company
    x = "/news_x/" in k; out, n, T = [], 0, {}; txt = gzip.decompress(store.get(k)).decode()
    seen = set()
    for line in txt.split("\n"):
        try: a = json.loads(line)
        except ValueError: continue
        n += 1; lang = a.get("lang") if x else "eng"; h = headline(a)
        if not h or (h, a["source"]) in seen: continue
        seen.add((h, a["source"])); F = IX.find(h, lang)
        if not F or len(F) > 4: continue
        acc = bool(issues(h, lang))
        for b, name, cap in F:
            he = TR.heard(b, a["orgs"]); t = T.setdefault((name, lang), [0, 0, 0]); t[0] += 1; t[1] += he; t[2] += not cap
            if acc: out.append((b, name, cap, lang, a["date"], h[:240], a["url"], a["source"], int(he), a["countries_fips"][:4]))
    return {"d": k.split("/")[-1][:8], "n": n, "r": out, "t": [[*q, *v] for q, v in T.items()]}
def month(u):   # what was found is kept a month to a file, so eleven years of news are 280 files and a new day rewrites two of them
    folder, m, K = u; ck = f"src/news_match/{folder}/{m}.jl.gz"; old = {}
    try:
        L = [json.loads(l) for l in gzip.decompress(store.get(ck)).decode().split("\n") if l]
        if L[0]["v"] == VER: old = {x["d"]: x for x in L[1:]}
    except BaseException: pass
    R, new = [], 0
    for k in K:
        d = k.split("/")[-1][:8]
        if d in old: R.append(old[d]); continue
        try: c = json.loads(gzip.decompress(store.get(f"src/news_match/{folder}/{d}.jl.gz") or b""))   # kept a day to a file until 24 December 2026
        except BaseException: c = {}
        try: R.append({"d": d, "n": c["n"], "r": c["r"], "t": c["t"]} if c.get("v") == VER else day(k)); new += 1
        except BaseException as e: print("not read", k, type(e).__name__, flush=True)
    if new: store.put(ck, gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in [{"v": VER}, *R]).encode(), 6))
    small = collections.defaultdict(lambda: [0, 0])   # how one-word names are written in headlines that have capitals
    for x in R:
        for r in x["r"]:
            if " " not in r[1] and any(w[0].isupper() for w in r[5].split()[1:]): z = small[r[1]]; z[0] += 1; z[1] += not r[2]
    return u, [(x["n"], x["t"], len(x["r"])) for x in R], dict(small)   # the headlines stay in the file: eleven years of them do not fit in memory
def keep(u):   # second reading, once it is known how far each name can be trusted: the headlines that really accuse the company
    out, n = [], 0
    for l in gzip.decompress(store.get(f"src/news_match/{u[0]}/{u[1]}.jl.gz")).decode().split("\n")[1:]:
        if l:
            for r in json.loads(l)["r"]:
                if not TR.ok(r[0], r[1], r[3], r[2], r[8]) or other(r[1], r[5]): continue
                n += 1; I = accused(r[5], r[3], r[1])
                if I and r[3] == "eng" and not judge(" ".join(norm(r[5])), " ".join(norm(r[1])))[0]: I = []
                out.append((r, I))
    return out
U = collections.defaultdict(list)
for k in sorted(have): U[(k.split("/")[1], k.split("/")[-1][:6])].append(k)
U = sorted(((f, m, K) for (f, m), K in U.items()), key=lambda u: (u[1], u[0]))
AT_ONCE, fork, rows = int(os.environ.get("BK_AT_ONCE") or 4), multiprocessing.get_context("fork"), 0
with ProcessPoolExecutor(AT_ONCE, mp_context=fork) as ex:
    for j, (u, R, small) in enumerate(ex.map(month, U)):
        for name, (a, b) in small.items(): TR.mix[name] += a; TR.small[name] += b
        for n, T, r in R:
            st["articles"] += n; st["days"] += 1; rows += r
            for name, lang, a, b, c in T: TR.n[(name, lang)] += a; TR.o[(name, lang)] += b; TR.all[name] += a; TR.low[name] += c
        if j % 10 == 9 or j + 1 == len(U): print(u[1], j + 1, "of", len(U), "months", st["articles"], "articles", rows, "accusing headlines that carry a company name", round(time.time() - t0), "s", flush=True)
E, T = collections.defaultdict(list), []
with ProcessPoolExecutor(AT_ONCE, mp_context=fork) as ex:
    for L in ex.map(keep, U):
        for r, I in L:
            T.append(json.dumps([*r, IX.main[r[0]]], ensure_ascii=False)); b, name, cap, lang, d, h, url, src, _, cc = r
            if I: E[b].append((d, I, lang, h, url, src, cc, name)); st["articles_about_a_company"] += 1
            else: st["not_about_the_company"] += 1
st["trusted"] = len(T); print("trusted", len(T), round(time.time() - t0), "s", flush=True)
store.put("src/names/cases_trusted.jl.gz", gzip.compress("\n".join(T).encode(), 6)); del T
def sure(q): return q[0], confirmed(q[1])
with ProcessPoolExecutor(AT_ONCE, mp_context=fork) as ex: E = {b: C for b, C in ex.map(sure, E.items(), chunksize=40) if C}
print("borne out", len(E), "companies", round(time.time() - t0), "s", flush=True); st["borne_out_by_another_publisher"] = sum(map(len, E.values()))
for A in E.values():
    for a in A: st["lang_" + a[2]] += 1
norm_ = lambda h: re.sub(r"\W", "", h.lower())
D = lambda s: datetime.date(int(s[:4]), int(s[4:6]), int(s[6:])); iso = lambda s: f"{s[:4]}-{s[4:6]}-{s[6:]}"
ORDER = ["workdeath", "forced", "laundering", "bribery", "greenwash", "cartel", "insider", "tax", "pollution", "breach", "recall", "insolvency", "fraud", "harass", "rights", "strike"]
STG = ["reported", "investigation", "court_case", "criminal_action", "penalty"]
def own_failure(x):   # "Wirecard files for insolvency" and "insolvency of Wirecard", not "mass bankruptcies feared after Lukoil closes a refinery"
    t = nf(x[3], x[2]); w = next((m for k, m in issues(x[3], x[2]) if k == "insolvency"), None); n, i = t.find(x[7]), t.find(w) if w else -1
    return n >= 0 and i >= 0 and (n < i or n - (i + len(w)) <= 9)
CJK_LEAD = re.compile(r"^\s*(?:[\[【\(（<《「][^\]】\)）>》」]{1,14}[\]】\)）>》」]\s*|(?:快讯|快訊|独家|獨家|突发|突發|速报|速報|단독|속보|美|日|韩|韓|中|英|法|德)\s*[:：|,，·]?\s*)+")
w = Writer("cases-v1", ["links"]); w.allow_shrink = True; assert st["articles"] > 30_000_000 and len(E) > 500, "too little was read"
for b, A in E.items():
    for c in stories(A):
        A_ = c["a"]; pubs = {x[5] for x in A_}; langs = collections.Counter(x[2] for x in A_)
        if len(pubs) < 2 or len(pubs) < 3 and len({norm_(x[3]) for x in A_}) < 2: st["single_source_left_out"] += 1; continue
        K = [x for x in A_ if c["key"] in x[1]] or A_; lead = max(K, key=lambda x: (x[8] * (1.5 if x[2] == "eng" else 1), len(x[1])))   # the headline most other articles agree with
        c["st"] = {}; c["first"], c["last"] = D(A_[0][0]), D(A_[-1][0])
        for x in A_:
            for i in x[1]:
                if i in STAGE: c["st"].setdefault(STAGE[i], x[0])
        stage = max(c["st"], key=STG.index) if c["st"] else "reported"
        ev, us = [], set()
        eng = next((x for x in sorted(K, key=lambda x: -x[8]) if x[2] == "eng"), None)   # one English headline is always kept where there is one
        for x in [lead] + ([eng] if eng else []) + A_[:3] + A_[-5:]:
            if x[4] not in us and x[5] not in {e["publisher"] for e in ev}: us.add(x[4]); ev.append({"date": iso(x[0]), "language": x[2], "headline": x[3], "publisher": x[5], "url": x[4]})
        # in a script without spaces the company a headline is about stands at its start: "Huawei convicted" and not "insider trading at Changan before its deal with Huawei"
        about = any(not nospace(x[3]) or -1 < CJK_LEAD.sub("", nf(x[3], x[2])).find(x[7]) <= 6 for x in K)
        if c["key"] == "insolvency": about = any(own_failure(x) for x in K if "insolvency" in x[1])
        iss = c["key"]; fam, plain = ISSUES.get(iss, ("legal_action", "Legal action"))
        w.put("links", b, {"from": b, "to": b, "type": "event", "event": "conduct_case", "issue": iss, "issue_name": plain, "categories": [fam], "headline": lead[3], "headline_language": lead[2], "stage": stage, "stages": {k: iso(v) for k, v in c["st"].items()},
            "from_date": c["first"].isoformat(), "last_date": c["last"].isoformat(), "articles": len(A_), "publishers": len(pubs), "languages": len(langs), "language_list": [l for l, _ in langs.most_common(8)], "countries": [x for x, _ in collections.Counter(z for y in A_ for z in y[6]).most_common(6)],
            "sources": ev[:6], **({} if about else {"about": False}), "status": "reported", "basis": "buckingham_infers", "conf": 0.8, "q": 2 if len(pubs) >= 3 else 0, "ev": {"src": "gdelt-gkg", "url": lead[4], "publisher": lead[5]}})
        st["cases"] += 1; st["case_" + iss] += 1; st["cases_in_3_languages_or_more"] += len(langs) >= 3
st["companies"] = len(E); print("cases", dict(st), round(time.time() - t0), "s", flush=True); w.close(dict(st))
