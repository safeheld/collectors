"""World news tied to every company we hold, not only to the well-known ones (build_cases.py does those).
find <job> <jobs>: reads its share of the stored news (src/news, src/news_x) and keeps each headline that accuses an organisation which the headline itself names: an organisation the news feed heard and whose name of two words or more stands in the headline, or a name followed by its legal form (Ltd, GmbH, S.p.A. and so on).
Output src/names/smallnews/find/NN.jl.gz: [name key, language, day, headline, address, publisher, countries, issues, legal form seen]. Prints counts only. Which company it is, and whether two publishers bear it out, is decided afterwards."""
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
