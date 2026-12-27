"""Kazakhstan: every legal entity on the state register, with its director (Ministry of Justice, through the state open-data portal data.egov.kz, set gbd_ul).
The portal shows twenty companies a page; pages are read gently, a few at a time, and kept in blocks of 250 pages, so a run that is cut off goes on where it stopped.
Telephone numbers written into addresses are cut out. Prints counts only.
Usage: kz.py FIRST_BLOCK LAST_BLOCK [folder]   (201 or so blocks; without a folder each block goes to storage as src/reg/kz/NNN.jl.gz)"""
import gzip, json, os, re, sys, time, threading, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
A, B = int(sys.argv[1]), int(sys.argv[2]); OUT = sys.argv[3] if len(sys.argv) > 3 else None; N = int(os.environ.get("READERS") or 4); T0 = time.time(); OUT and os.makedirs(OUT, exist_ok=True)
H = {"Referer": "https://data.egov.kz/datasets/view?index=gbd_ul", "X-Requested-With": "XMLHttpRequest", "User-Agent": "Buckingham-Intelligence/1.0 (hello@safeheld.com)"}; TEL = re.compile(r"[,;\s]*(?:тел|факс|моб|т)\.?\s*:?\s*[\d+()\-\s,;]{5,}.*$", re.I)
def page(n):
    u = "https://data.egov.kz/datasets/getdata?" + urllib.parse.urlencode({"index": "gbd_ul", "version": "v1", "page": n, "count": 20, "text": "", "column": "id", "order": "ascending"})
    for t in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=90) as r: d = json.loads(r.read())
            return d["totalPages"], [{k: v for k, v in {"b": x.get("bin"), "i": x.get("id"), "n": x.get("nameru"), "k": x.get("namekz"), "p": x.get("director"), "d": (x.get("datereg") or "")[:10], "a": TEL.sub("", x.get("addressru") or ""), "o": x.get("okedru"), "s": x.get("statusru")}.items() if v} for x in d["elements"]]
        except Exception as e: err = type(e).__name__; time.sleep(3 * (t + 1))
    return None, err
total = None
HAVE = set() if OUT or os.environ.get('KZ_AFRESH') else {k for k, _ in store.ls('src/reg/kz/')}
for b in range(A, B + 1):
    name = f"{b:03d}.jl.gz"; f = os.path.join(OUT, name) if OUT else None
    if f and os.path.exists(f): continue
    if not OUT and f'src/reg/kz/{name}' in HAVE: print('block', b, 'held already', flush=True); continue   # a run that was stopped goes on where it was; to read all afresh, set KZ_AFRESH=1
    P = [p for p in range(b * 250 + 1, b * 250 + 251) if total is None or p <= total]
    if not P: break
    with ThreadPoolExecutor(N) as ex: R = list(ex.map(page, P))
    bad = [r[1] for r in R if r[0] is None]; total = next((r[0] for r in R if r[0]), total)
    if len(bad) > 3: print("block", b, "not read:", len(bad), bad[:3], flush=True); time.sleep(60); continue
    L = [x for r in R if r[0] for x in r[1]]; z = gzip.compress(("\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in L) + "\n").encode())
    if f: open(f + ".part", "wb").write(z); os.rename(f + ".part", f)
    else: store.put("src/reg/kz/" + name, z)
    print("block", b, "companies", len(L), "with director", sum("p" in x for x in L), "pages in all", total, round(time.time() - T0), "s", flush=True)
