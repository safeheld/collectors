"""World news tied to every company we hold, not only to the well-known ones (build_cases.py does those).
find <job> <jobs>: reads its share of the stored news (src/news, src/news_x) and keeps each headline that accuses an organisation which the headline itself names: an organisation the news feed heard and whose name of two words or more stands in the headline, or a name followed by its legal form (Ltd, GmbH, S.p.A. and so on).
Output src/names/smallnews/find/NN.jl.gz: [name key, language, day, headline, address, publisher, countries, issues, legal form seen]. Prints counts only. Which company it is, and whether two publishers bear it out, is decided afterwards.
match <job> <jobs>: reads every record we hold and keeps the companies whose cleaned name is one of those names (at least two publishers wrote it). One-person businesses are never looked at. Output src/names/smallnews/match/NN.jl.gz: [name key, country, record, name, build, held in a register, closed]."""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *
from news_lang import nf, issues
from news_rules import judge
from build_news_title import headline
from case_match import tok, cut, stem, nospace, accused, NOTCO, VAGUE, NOTONE, TOWN, WORDS, FORMS, COMMON
LEGAL = re.compile(r"(?<!\w)((?:[A-ZÀ-ÞŁŚŻŹĆ0-9&][\w&'’.-]*\s+){1,6}?)(Ltd|Limited|LLC|Inc|Corp|Corporation|PLC|plc|LLP|Pty Ltd|Pte Ltd|Pvt Ltd|Private Limited|GmbH|AG|KG|SE|S\.?p\.?A|S\.?r\.?l|SRL|S\.?A|SAS|SARL|B\.?V|N\.?V|A/S|ApS|AB|Oy|Oyj|ASA|S\.L|SL|Ltda|S\.A\.S|Sp\. z o\.o|Kft|Zrt|d\.o\.o|a\.s|s\.r\.o|Tbk|Bhd|Sdn Bhd|A\.Ş|AŞ)\b\.?")
norm_ = lambda s: " ".join(stem(x) for x in cut(tok(nf(s))))
PLAIN = {x for k in ("place", "w") for x in WORDS.get(k, ())} if isinstance(WORDS, dict) else set()
def good(k): t = k.split(); return len(t) >= 2 and len(k) >= 7 and len(t) <= 7 and not k.replace(" ", "").isdigit() and k not in VAGUE and k not in NOTONE and not TOWN.search(k) and not NOTCO.search(k) and k not in PLAIN and not all(x in PLAIN for x in t)
def day(k):
    x = "/news_x/" in k; st, out, seen = collections.Counter(), [], set()
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        try: a = json.loads(line)
        except ValueError: continue
        st["articles"] += 1; lang = a.get("lang") if x else "eng"; h = headline(a)
        if not h or (h, a["source"]) in seen or not issues(h, lang): continue
        seen.add((h, a["source"])); st["accusing headlines"] += 1; flat = " " + " ".join(stem(y) for y in tok(nf(h))) + " "; C = {}
        for m in LEGAL.finditer(h):
            q = norm_(m[1])
            if q and len(q) >= 4 and not NOTCO.search(q): C[q] = m[2]
        for o in a.get("orgs") or ():
            q = norm_(o)
            if q not in C and good(q) and f" {q} " in flat: C[q] = None
        for q in [q for q in C if any(q != r and f" {q} " in f" {r} " for r in C)]: C.pop(q)      # the longest name wins
        if not C or len(C) > 4: continue
        for q, form in C.items():
            I = accused(h, lang, q)
            if I and lang == "eng" and not judge(" ".join(norm(h)), " ".join(norm(q)))[0]: I = []
            if I: out.append([q, lang, a["date"], h[:240], a["url"], a["source"], a["countries_fips"][:6], sorted(I), form]); st["kept"] += 1; st["kept with its legal form"] += bool(form)
    return out, st
if __name__ == "__main__" and sys.argv[1] == "find":
    j, n = int(sys.argv[2]), int(sys.argv[3]); K = sorted(k for p in ("src/news/", "src/news_x/") for k, _ in store.ls(p) if k.endswith(".jl.gz"))[j::n]; st, O, t0 = collections.Counter(), [], time.time(); print("files", len(K), flush=True)
    with get_context("fork").Pool(4, maxtasksperchild=40) as pool:
        for i, (o, s) in enumerate(pool.imap_unordered(day, K, chunksize=2)):
            O += o; st.update(s)
            if i % 100 == 99: print(i + 1, dict(st), "names", len({x[0] for x in O}), round(time.time() - t0), "s", flush=True)
    store.put(f"src/names/smallnews/find/{j:02d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in O).encode(), 6)); print("DONE", dict(st), "names", len({x[0] for x in O}), round(time.time() - t0), "s", flush=True)

def tails(q, form):   # "cbi books pune buildtech" + Ltd: the name may start later
    t = q.split(); return [" ".join(t[i:]) for i in range(1, len(t) - 1)] if form and len(t) > 2 else []
def found():
    P = collections.defaultdict(set)
    for k, _ in store.ls("src/names/smallnews/find/"):
        for l in gzip.decompress(store.get(k)).decode().split("\n"):
            if l:
                r = json.loads(l)
                for q in [r[0], *tails(r[0], r[8])]: P[q].add(r[5])
    return {q for q, p in P.items() if len(p) > 1}
SHUT = re.compile(r"(?i)^(removed|struck|dissol|ended|closed|deregist|cancel|terminat|inactive|expired|withdrawn|revoked|forfeit|merged|liquidated|amalgamated|annulled|not active)")
def holds(i):
    out, st = [], collections.Counter()
    for b in BUILDS:
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else ():
            if '"kind":"company"' not in line and '"kind": "company"' not in line or '"one_person":true' in line: continue
            try: e = json.loads(line)
            except ValueError: continue
            if e.get("kind") != "company" or e.get("one_person"): continue
            st["companies read"] += 1; got = set()
            for f in ("name", "name_en", "trading_name"):
                n = e.get(f)
                if not n or not isinstance(n, str) or len(n) < 5: continue
                t = tok(nf(n))
                if len(t) > 14: continue
                q = " ".join(stem(x) for x in cut(t))
                if q in NEED and q not in got: got.add(q); out.append([q, str(e.get("country") or "")[:2].upper(), e["bid"], n[:160], b, int(e.get("identity") != "unresolved" and not e.get("historic")), int(bool(e.get("ended")) or bool(SHUT.match(str(e.get("status") or ""))))])
    st["kept"] = len(out); return out, st
if __name__ == "__main__" and sys.argv[1] == "match":
    j, n = int(sys.argv[2]), int(sys.argv[3]); t0 = time.time(); NEED = found(); SOLO = re.compile(r"^(br-one-|(?:au|ru|ua|cz|sk|ro|dk)-one-|[a-z]{2}-trader-|udyam-|named$|resolve-)")
    BUILDS = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3 and not SOLO.match(k.split("/")[2])}); st, O = collections.Counter(), []; print("names wanted", len(NEED), "builds", len(BUILDS), flush=True)
    with get_context("fork").Pool(4, maxtasksperchild=4) as pool:
        for i, (o, s) in enumerate(pool.imap_unordered(holds, list(range(NS))[j::n])): O += o; st.update(s); print(i + 1, dict(st), "names", len({x[0] for x in O}), round(time.time() - t0), "s", flush=True)
    store.put(f"src/names/smallnews/match/{j:02d}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in O).encode(), 6)); print("DONE", dict(st), "names", len({x[0] for x in O}), round(time.time() - t0), "s", flush=True)
