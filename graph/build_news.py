"""News into the graph. A company gets an event only when the headline itself names it. Copies of one story across many papers
count once (with the number of copies kept). Headlines with accusing words become 'adverse_media' in the category those words
belong to, with the words kept as evidence; other headlines about the company are 'news_mention' and never add risk.
Names match three ways, all labelled as Buckingham inferences: the only LEI or licence holder with that name worldwide; the
group parent when several group companies share it; or a one-word brand that belongs mostly to one group (HSBC, Toyota).
Usage: build_news.py [last day to include, YYYYMMDD]"""
import gzip, json, os, re, sys, collections, datetime, urllib.parse
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import SUF
from news_rules import judge
SUF = SUF | {"PUBLIC", "ASA", "OYJ", "PJSC", "JSC", "KK", "SAB", "SAA"}
FORM = {"HOLDINGS", "HOLDING", "GROUP", "GROUPE", "GRUPO", "GRUPPE", "BANK", "BANCO", "BANQUE", "MOTOR", "MOTORS", "INTERNATIONAL", "GLOBAL", "INDUSTRIES"}
GENERIC = {"CREDIT", "BANK", "GROUP", "GOVERNMENT", "POLICE", "COURT", "MINISTRY", "UNIVERSITY", "COMPANY", "INTERNATIONAL", "NATIONAL", "UNITED", "GLOBAL", "HOLDINGS", "HOLDING", "CAPITAL", "TRUST", "FUND", "CENTRAL",
           "FIRST", "GENERAL", "AMERICAN", "EUROPEAN", "WORLD", "STATE", "PUBLIC", "SERVICES", "MEDIA", "NEWS", "TIMES", "POST", "PRESS", "PARLIAMENT", "CONGRESS", "SENATE", "COUNCIL", "COMMISSION", "UNION", "PARTY", "CLUB", "SCHOOL",
           "HOSPITAL", "INSURANCE", "ENERGY", "HEALTH", "FINANCE", "INVESTMENT", "INVESTMENTS", "PROPERTIES", "PARTNERS", "MANAGEMENT", "CITY", "ROYAL", "SUPREME", "HIGH"}
def words(n): return [x for x in norm(n) if x not in SUF]
def gkey(n):
    w = words(n); j = " ".join(w)
    return None if len(j) < 5 or set(w) <= GENERIC or norm(n)[0] == "A" and len(norm(n)) <= 3 else j
last = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else "99999999"
cut = (datetime.date.today() - datetime.timedelta(days=90)).strftime("%Y%m%d")
files = sorted(k for k, _ in store.ls("src/news/") if k.endswith(".jl.gz") and cut <= k.split("/")[-1][:8] <= last)
def headline(a):
    if a.get("title"): a["title"] = re.sub(r"\((?:NASDAQ|NYSE|LSE|TSX|ASX|OTC\w*|NSE|BSE)[^)]*\)", " ", a["title"], flags=re.I)   # a stock code is not a mention of the exchange
    if a.get("title"):   # drop the paper's own name at the end: "... | The Straits Times"
        h = re.split(r"\s[|\u2013\u2014-]\s", a["title"]); keep = " - ".join(h[:-1]) if len(h) > 1 and len(h[-1].split()) <= 6 else a["title"]
        return keep if len(keep.split()) >= 4 else a["title"]
    parts = [x for x in urllib.parse.unquote(urllib.parse.urlparse(a["url"]).path).split("/") if x]
    s = max(parts, key=len) if parts else ""
    return re.sub(r"[-_.+]+", " ", re.sub(r"\.\w{2,5}$|\b[0-9a-f]{8,}\b|\d{4,}", " ", s)).strip()
need, brand_need, n_art = set(), set(), 0
for f in files:
    for line in gzip.decompress(store.get(f)).decode().split("\n"):
        try: a = json.loads(line)
        except ValueError: continue
        n_art += 1
        for o in a["orgs"]:
            k = gkey(o)
            if k: need.add(k)
            w = words(o)
            if len(w) == 1 and len(w[0]) >= 3: brand_need.add(w[0])
print("days", len(files), files[-1:] , "articles", n_art, "organisation names", len(need), flush=True)
lei_bids, kids, parent, direct = set(), collections.Counter(), {}, collections.Counter()
for i in range(NS):
    try: t = gzip.decompress(store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz")).decode()
    except BaseException: t = ""
    for line in t.split("\n"):
        if '"LEI:' in line:
            try: lei_bids.add(json.loads(line)["bid"])
            except (ValueError, KeyError): pass
    try: t = gzip.decompress(store.get(f"src/graph/uk-v1/links/{i:03d}.jl.gz")).decode()
    except BaseException: t = ""
    for line in t.split("\n"):
        if '"type":"ultimate_parent_of"' in line:
            l = json.loads(line)
            if shard(l["from"]) == i and l["from"] != l["to"]: kids[l["from"]] += 1; parent[l["to"]] = l["from"]
        elif '"type":"parent_of"' in line:
            l = json.loads(line)
            if shard(l["from"]) == i and l["from"] != l["to"]: direct[l["from"]] += 1
print("LEI holders", len(lei_bids), "group parents", len(kids), flush=True)
cand, lic, first, fam, face = collections.defaultdict(set), {}, collections.Counter(), collections.Counter(), {}
for b in ("uk-v1", "licences-v1"):
    for i in range(NS):
        try: t = gzip.decompress(store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")).decode()
        except BaseException: continue
        for line in t.strip("\n").split("\n"):
            if b == "uk-v1" and '"LEI:' not in line and line[8:27] not in lei_bids: continue
            try: e = json.loads(line)
            except ValueError: continue
            if e.get("kind") != "company": continue
            bid, w = e["bid"], words(e.get("name"))
            if not w: continue
            if b == "uk-v1" and w[0] in brand_need:
                first[w[0]] += 1; p = parent.get(bid) or (bid if bid in kids else None)
                if p:
                    fam[(w[0], p)] += 1; m = (0 if bid == p else 1, -direct[bid], len(w), len(" ".join(w)), bid)   # who speaks for the brand in this group: the parent if it carries the name, else the company of that name with the most companies under it
                    if m < face.get((w[0], p), (9,)): face[(w[0], p)] = m
            k = gkey(e.get("name"))
            if k not in need: continue
            if b == "licences-v1":
                if k not in cand: lic[k] = None if (k in lic and lic[k] != bid) else bid
            else: cand[k].add(bid)
names, st = {}, collections.Counter()
for k, c in cand.items():
    if len(c) == 1:
        x = next(iter(c)); p = parent.get(x); top = face.get((k, p)) if p else None   # "Iveco" is Iveco Group N.V., not Iveco Limited in Watford
        names[k] = (top[-1] if top else x, "unique_distinctive_name", 0.7); st["names_unique"] += 1; st["names_lifted_to_group"] += bool(top and top[-1] != x); continue
    r = sorted(c, key=lambda x: -kids[x]); ps = {parent.get(x, x) for x in c}
    if len(ps) == 1: pp = next(iter(ps)); names[k] = (pp if pp in c else r[0], "group_parent_of_all_holders", 0.65); st["names_group"] += 1
    elif kids[r[0]] >= 5 and kids[r[0]] >= 3 * kids[r[1]]: names[k] = (r[0], "leading_group_parent", 0.6); st["names_group"] += 1
    else: st["names_ambiguous"] += 1
for k, v in lic.items():
    if v and k not in cand: names[k] = (v, "unique_licence_holder", 0.65); st["names_licence"] += 1
best, second = {}, collections.Counter()
for (w, p), n in sorted(fam.items(), key=lambda x: -x[1]):
    if w not in best: best[w] = (n, p)
    elif not second[w]: second[w] = n
for w, (n, p) in best.items():   # one-word brands: mostly one group's companies carry the word, or that group dwarfs the next one using it
    if (n >= 8 and n >= 0.5 * first[w] or n >= 20 and n >= 4 * second[w] and n >= 0.15 * first[w]) and w not in GENERIC and w not in FORM: names[w] = (face[(w, p)][-1], "brand_of_group", 0.65); st["names_brand"] += 1
print("names", dict(st), flush=True)
def hit(k, hw, t):   # the company's own words, in order, in the headline
    core = [x for x in k.split() if x not in FORM] or k.split()
    j = " ".join(core); return j if f" {j} " in f" {t} " else None
stories, recent = {}, collections.defaultdict(list)
for f in files:
    for line in gzip.decompress(store.get(f)).decode().split("\n"):
        try: a = json.loads(line)
        except ValueError: continue
        t = None
        for o in a["orgs"]:
            w = words(o); k = gkey(o); m = names.get(k) if k else None
            if not m and len(w) == 1: k = w[0]; m = names.get(k)
            if not m: continue
            if t is None: t = " ".join(norm(headline(a)))
            j = hit(k, w, t) if t else None
            if not j: st["not_in_headline"] += 1; continue
            tw = frozenset(x for x in t.split() if len(x) > 2); sk = (m[0], " ".join(t.split()[:9])); s = stories.get(sk)
            if not s:   # the same story reworded by another paper: most words shared, a few days apart
                for sk2 in recent[m[0]][-150:]:
                    s2 = stories[sk2]
                    if abs(int(s2["date"]) - int(a["date"])) <= 3 and len(tw & s2["tw"]) >= 0.6 * min(len(tw), len(s2["tw"])) and len(tw & s2["tw"]) >= 4: s = s2; break
            if s:
                if a["url"] not in s["urls"]: s["n"] += 1; s["urls"] = (s["urls"] + [a["url"]])[:3]
                continue
            c, wd = judge(t, j)
            recent[m[0]].append(sk); stories[sk] = {"tw": tw, "n": 1, "urls": [a["url"]], "date": a["date"], "tone": a["tone"], "src": a["source"], "title": headline(a)[:240], "c": c, "w": wd, "m": m, "o": o}
W = Writer("news-v1", ["links"])
for (b, _), s in stories.items():
    adverse = bool(s["c"])
    l = {"from": b, "to": b, "type": "event", "event": "adverse_media" if adverse else "news_mention", "headline": s["title"], "categories": s["c"], "matched_words": s["w"], "tone": s["tone"], "copies": s["n"],
         "from_date": f"{s['date'][:4]}-{s['date'][4:6]}-{s['date'][6:]}", "status": "reported", "basis": "buckingham_infers", "conf": s["m"][2], "method": s["m"][1], "named_as": s["o"],
         "ev": {"src": "gdelt-gkg", "url": s["urls"][0], "publisher": s["src"]}}
    W.put("links", b, l); st["stories_adverse" if adverse else "stories_mention"] += 1
    for c in s["c"]: st["adverse_" + c] += 1
st["companies_with_news"] = len({b for b, _ in stories}); st["companies_with_adverse"] = len({b for (b, _), s in stories.items() if s["c"]})
print("news", dict(st), flush=True)
W.close(dict(st))
