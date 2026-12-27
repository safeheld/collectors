"""Turkey: what larger companies must publish about themselves on the page "bilgi toplumu hizmetleri" of their own site (Commercial Code 6102, article 1524): trade name, central registration number (MERSIS), tax and register number, capital, the board with
its term, the auditor. Read from the company's own site, robots.txt first, one page each. Companies only (the name carries its legal form). Prints counts only.   Usage: tr_notice.py [file of addresses for a trial]"""
import collections, gzip, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H, os.path.join(H, "..", "obliged_entities")]
from imprint_read import get, allowed; from imprint_parse import text
UP = str.maketrans("iı", "İI"); CO = re.compile(r"(ANON[İI]M\s+[ŞS][İI]RKET[İI]?|L[İI]M[İI]TED\s+[ŞS][İI]RKET[İI]?|\bA\.?\s?[ŞS]\.?|LTD\.?\s?[ŞS]T[İI]\.?)", re.I)
MER = re.compile(r"(?i)mersis[^\d]{0,40}(\d[\d\s-]{14,22}\d)"); TAX = re.compile(r"(?i)verg[iı]\s*(?:k[iı]ml[iı]k\s*)?(?:no|numaras[ıi])[^\d]{0,20}(\d{10})(?!\d)"); REG = re.compile(r"(?i)t[iı]caret\s*s[iı]c[iı]l\s*(?:no|numaras[ıi])[^\d]{0,20}(\d{2,7}(?:-\d{1,6})?)")
NAME = re.compile(r"(?i)(?:t[iı]caret\s*[uüÜ]nvan[ıi]|[şŞ][iıİ]rket(?:[iı]n)?\s*(?:t[iı]caret\s*)?[uüÜ]nvan[ıi]|[uüÜ]nvan[ıi]?|firma ad[ıi])\s*[:\-]?\s*\n?\s*([^\n]{6,140})")
BOARD = re.compile(r"(?i)(y[öÖ]net[iıİ]m\s*kurulu(?:\s*(?:ba[şŞ]kan[ıi]?|[üÜ]yeler[iıİ]|[üÜ]yes[iıİ]|ba[şŞ]kan(?:\s*vek[iı]l[iı])?))*|[şŞ][iıİ]rket\s*m[üÜ]d[üÜ]r(?:[üÜ]|ler[iı])|m[üÜ]d[üÜ]rler\s*kurulu)"); ENDS = re.compile(r"(?i)denet[çÇ][iı]|ba[ğĞ][ıi]ms[ıi]z|sermaye|kom[iı]te|genel kurul|[iİ]nternet|adres|telefon|merkez|k[âa]r pay")
T = "A-ZÇĞİIÖŞÜÂÎÛ"; t = "a-zçğıiöşüâîû"; PER = re.compile(rf"^(?:(?:Sn|Dr|Prof|Av|Doç|Yrd|Mr|Ms)\.?\s+)*((?:[{T}][{t}]+|[{T}]{{2,}}|[{T}]\.)(?:\s+(?:[{T}][{t}]+|[{T}]{{2,}}|[{T}]\.)){{1,4}})(?=$|\s*[-–:(,/|]|\s+\d)")
BAD = re.compile(r"(?i)\b(kurul\w*|ba[şŞ]kan\w*|[üÜ]ye\w*|[şŞ][iİ]rket\w*|anon[iİ]m|l[iİ]m[iİ]ted|t[iİ]caret|sanay[iİ]\w*|hold[iİ]ng|yatır[ıi]m\w*|m[üÜ]d[üÜ]r\w*|genel|ad[ıi]|soyad[ıi]\w*|[iİ]s[iİ]m|s[üÜ]re\w*|g[öÖ]rev\w*|t[üÜ]rk[iİ]ye|[iİ]stanbul|ankara|[iİ]zm[iİ]r|tar[iİ]h\w*|unvan\w*|[üÜ]nvan\w*|temsil\w*|yetk[iİ]\w*|vekil\w*|bilg[iİ]\w*|toplum\w*|h[iİ]zmet\w*|sayfa\w*|ana|kurumsal|[iİ]let[iİ][şŞ][iİ]m|hakk[ıi]m[ıi]zda|menu|english|esas|s[öÖ]zle[şŞ]me\w*|pol[iİ]t[iİ]ka\w*|k[iİ][şŞ][iİ]sel|ver[iİ]\w*|as[iİ]l|t[üÜ]zel|ger[çÇ]ek|cumhur\w*|mah\w*|cad\w*|sok\w*|blok|kat|no|soyad|llc|se|hes|res|gmbh|metn[iİ]|f[iİ]lm[iİ]|defter[iİ]|s[iİ]stem[iİ]|[iİ]lanlar\w*|adres[iİ]|f[iİ]rma|merkez\w*|çerez|terc[iİ]h\w*|kal[iİ]te|denet\w*|yönet[iİ]m|enerj[iİ]\w*|grup|serma\w*|belge\w*)\b")
def nice(n): return " ".join(w[:1] + w[1:].replace("I", "ı").replace("İ", "i").lower() if len(w) > 1 else w for w in n.split()) if n.upper() == n else n
def parse(page):
    x = text(page); m = MER.search(x); mer = re.sub(r"\D", "", m[1]) if m else None; mer = mer if mer and len(mer) == 16 else None; tax = (TAX.search(x) or [None, None])[1]; reg = (REG.search(x) or [None, None])[1]; name = None
    for k in NAME.finditer(x):
        n = re.sub(r"\s+", " ", k[1]).strip(" :-.")
        c = CO.search(n)
        if c and c.start() >= 6 and not re.search(r"(?i)denet[iİ]m|yem[iİ]nl[iİ]|mal[iİ] m[üÜ][şŞ]av", n): name = n[:c.end()].strip(" :-"); break
    P = []
    at = min([k.start() for k in (m, TAX.search(x), REG.search(x)) if k] or [0])   # the facts of the company start here: what stands before is the site's menu
    for b in BOARD.finditer(x):
        if b.start() < at: continue
        post = "Manager" if re.search(r"(?i)m[üÜ]d[üÜ]r", b[1]) else "Board member"; miss = 0
        for line in x[b.end():b.end() + 1800].split("\n"):
            s = line.strip(" \t•·-–:|")
            if not s: continue
            if ENDS.search(s) and not PER.match(s): break
            for q in re.split(r"\s*[,;/|]\s*", s) if len(s) > 45 else [s]:
                g = PER.match(q); n = g and re.sub(r"\s+", " ", g[1]).strip()
                if n and not BAD.search(n) and 6 <= len(n) <= 40 and len(n.split()) >= 2:
                    miss = 0; n = nice(n); role = "Chairman of the board" if re.search(r"(?i)ba[şŞ]kan[ıi]?(?!\s*(?:vek|yard))", s[len(q[:0]):]) and "vek" not in s.lower() and post == "Board member" else post
                    if n not in [p[0] for p in P]: P.append((n, role))
                else: miss += 1
            if miss > 9 or len(P) > 15: break
    if not name or not (mer or tax or reg): return None
    return {k: v for k, v in {"name": name, "mersis": mer, "tax": tax, "reg": reg, "people": P[:16]}.items() if v}
def one(x):
    d, h, u = x
    try:
        if not allowed(h)(u): return d, u, "robots"
        v, p = get(u); return d, v, parse(p) or "no company and number"
    except Exception as e: return d, u, type(e).__name__
if __name__ == "__main__":
    st = collections.Counter(); DAY = time.strftime("%Y-%m-%d"); B = {}
    if len(sys.argv) > 1: B = {d: (d, u.split("/")[2], u) for d, u in json.load(open(sys.argv[1])).items()}
    else:
        import store
        for o, _ in sorted(store.ls("src/names/trnotice/urls/")):
            for l in gzip.decompress(store.get(o)).decode().split("\n"):
                if l: d, h, u = json.loads(l); B.setdefault(d, (d, h, u))
    B = {d: x for d, x in B.items() if not re.search(r"\.(gov|edu|k12|bel|av|dr|pol|tsk|mil)\.tr$", d)}; out = []
    with ThreadPoolExecutor(24) as ex:
        for d, u, r in ex.map(one, sorted(B.values())):
            if isinstance(r, str): st[r] += 1; continue
            st["companies"] += 1; st["with a board"] += bool(r.get("people")); st["people"] += len(r.get("people") or []); out.append({"d": d, "u": u, "day": DAY, **r})
            if len(sys.argv) > 1 and st["companies"] <= 25: print(d, r)
    print("sites", len(B), dict(st), flush=True)
    if len(sys.argv) == 1: store.put("src/names/trnotice/read.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in out).encode()))
