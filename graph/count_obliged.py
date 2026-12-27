"""How many firms we hold that the money laundering laws themselves cover (banks, lenders, insurers, investment firms, accountants, lawyers, estate agents, gambling firms, dealers in gold and jewels, car and art dealers):
the ones that must check their own clients. Read from the trade each register or directory gives; one firm in several files counts once, and only once among the trades (the first in the list).
Prints counts only, writes nothing but the totals (src/graph/obliged.json).   Usage: count_obliged.py"""
import collections, gzip, json, os, re, sys, time
from multiprocessing import get_context
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import store, NS; import groups
K = ["Banks and lenders", "Insurers and insurance agents", "Investment firms, funds and other finance", "Accountants, auditors and tax advisers", "Lawyers and notaries", "Estate agents and property managers", "Gambling", "Jewellers and dealers in precious metals", "Car dealers", "Art and antiques dealers"]
ISIC = [re.compile(x) for x in (r"64(1|9)", r"65|662", r"66[13]|643", r"692", r"691", r"683", r"9200|921|922", r"4648|4777|46485", r"4511", r"47791|47781")]   # European and international trade codes, by their first figures
NAICS = [re.compile(x) for x in (r"522", r"524", r"523|525", r"5412", r"5411", r"5312|5313", r"7132", r"42394|44831|45831", r"4411|42311", r"45392|45992|42392")]
WORDS = [re.compile(x, re.I) for x in (
    r"^(bank|credit union|mortgage (lender|broker)|loan agency|atm|banks?\b.*|money transfer service|currency exchange|financial service|banking|national bank|bank holding company)$|intermediacion financiera|intermediaci[oó]n monetaria|otros tipos de cr[eé]dito|casas? de cambio",
    r"^insurance( (agency|agent|company|broker))?$|seguros|assurance|versicherung", r"^(investment (management|banking)|venture capital & private equity|capital markets|financial services|financial advis(o|e)r|pooled investment fund|other investment fund|hedge fund.*|private equity.*|stock broker|fund.*)$|bolsa de valores|fondos de inversi",
    r"^(accounting|accountant|tax (service|consultant|advisor|preparation service)|bookkeeper|auditor)$|contabilidad|contadur[ií]a|teneduria de libros|auditor[ií]a", r"^(law (practice|firm)|legal services|lawyer|attorney|notary( public)?)$|actividades jur[ií]dicas|asesoramiento jur[ií]dico|notari",
    r"^(real estate( agent| agency)?|commercial real estate|property management( company)?)$|inmobiliarias|corredor(es)? de propiedades", r"^(casino|betting shop|gambling( &|.*casinos).*|bookmaker|lottery retailer)$|juegos de azar|apuestas", r"^(jewell?ry store|jewell?er|gold dealer|pawn shop)$|joyer[ií]a|metales preciosos",
    r"^(car dealer|used car dealer|automotive dealer.*)$|venta de veh[ií]culos automotores|venta de autom[oó]viles", r"^(art gallery|antique store|auction house)$|antig[uü]edades|galer[ií]as? de arte")]
KOREA = [re.compile(x) for x in (r"은행|대부|신용협동|상호저축|환전", r"보험", r"증권|투자|신탁|자산 ?운용", r"회계|세무", r"변호사|법무사|공증|변리사", r"부동산 (중개|자문|관리|감정)", r"카지노|복권|경마|사행", r"귀금속|보석", r"자동차 (신품 )?판매|중고 ?자동차", r"골동품|예술품")]
NORTH = {"US", "MX", "CA"}
def trade(e):
    c = str(e.get("country") or "")[:2]; T = [e.get("activity_code"), e.get("activity"), e.get("sector")]; T = [str(y) for x in T if x for y in (x if isinstance(x, list) else [x])]
    for t in T:
        m = re.match(r"(?:NAICS )?([A-U]?)(\d[\d.]*)", t); code = m[2].replace(".", "") if m else ""
        # older editions of the same codes mean other trades (45.11 was demolition, 92 culture, 64.1 the post): a code is read only where its form shows the present edition
        raw = m[2].rstrip(".") if m else ""
        if c == "GB" and code and len(code) != 5 or c == "FR" and code and not re.match(r"\d\d\.\d\d[A-Z]", t) or c == "CO" and code and m[1] or c == "FR" and re.match(r"66\.19A|68\.32B", t): continue
        if c == "RU" and re.match(r"64\.?1|92|45\.?11", raw) and str(e.get("dissolved") or e.get("ended") or "2030") < "2017": continue
        if len(code) >= 3:
            L = NAICS if t.startswith("NAICS") or c in NORTH and len(code) == 6 else None if c in ("JP", "TW", "AU", "CN", "US", "CA", "KR") else ISIC
            if L is ISIC and c in ("CO", "PE", "EC") and code.startswith("6820"): return 5
            if L:
                for i, r in enumerate(L):
                    if r.match(code): return i
                continue
        w = re.sub(r"^\d+ - ", "", t).strip()
        if c == "KR":
            for i, r in enumerate(KOREA):
                if r.search(w): return i
            continue
        for i, r in enumerate(WORDS):
            if r.search(w): return i
    return None
def one(t):
    b, i = t; out = []; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else ():
        if '"kind":"company"' not in l and '"kind": "company"' not in l or '"activity' not in l and '"sector' not in l or '"alias"' in l: continue
        e = json.loads(l); k = trade(e)
        if k is not None: out.append((int(e["bid"][3:], 16), k, str(e.get("country") or "??")[:2], bool(e.get("one_person"))))
    return b, out
if __name__ == "__main__":
    have = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("/entities/007.jl.gz")}); rich = []
    for b in have:   # only the files whose records state a trade
        d = store.get(f"src/graph/{b}/entities/007.jl.gz"); s = gzip.decompress(d)[:3_000_000] if d else b""
        if b'"activity' in s or b'"sector' in s: rich.append(b)
    print("files that state a trade", len(rich), "of", len(have), rich, flush=True); I, T, C, O = [], [], [], []; names = {}; by = collections.Counter()
    with get_context("fork").Pool(4) as pool:
        for b, o in pool.imap_unordered(one, [(b, i) for b in rich for i in range(NS)], chunksize=8):
            by[b] += len(o)
            for x, k, c, p in o: I.append(x); T.append(k); C.append(names.setdefault(c, len(names))); O.append(p)
    print("records of such firms", len(I), by.most_common(30), flush=True)
    I, T, C, O = np.array(I, "u8"), np.array(T, "u1"), np.array(C, "u2"), np.array(O, "?"); canon = groups.load(); A, L = canon.arrays("co_"); p = np.minimum(np.searchsorted(A, I), len(A) - 1); I = np.where(A[p] == I, L[p], I)
    o = np.lexsort((T, I)); I, T, C, O = I[o], T[o], C[o], O[o]; f = np.r_[True, I[1:] != I[:-1]]; T, C, O = T[f], C[f], O[f]; back = {v: k for k, v in names.items()}
    print("DIFFERENT FIRMS", len(T), "of them one-person", int(O.sum()), "countries", len(set(C.tolist())), flush=True); out = {}
    for i, k in enumerate(K): n = int((T == i).sum()); top = [(back[c], m) for c, m in collections.Counter(C[T == i].tolist()).most_common(8)]; out[k] = n; print(f"  {k}: {n}  {top}", flush=True)
    top = [(back[c], m) for c, m in collections.Counter(C.tolist()).most_common(40)]; print("by country", top, flush=True)
    store.put("src/graph/obliged.json", json.dumps({"as_of": time.strftime("%Y-%m-%d"), "firms": len(T), "one_person": int(O.sum()), "by_trade": out, "by_country": dict(top)}).encode())
