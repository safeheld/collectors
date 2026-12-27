"""Albania, National Business Center (QKB): the trade register, read through its own public search, no account, no human check: https://format.qkb.gov.al/kerko-per-subjekt/
`list`: every subject with its number, name, form, status, day, town and the names the register shows as administrator, partner or shareholder (one list, roles not told apart).
`extracts`: for each company, the official "Ekstrakt i thjeshte": administrators with their term, partners and shareholders with their percentage, capital, status. Telephone, e-mail and address are not kept.
The search shows at most 50 rows an answer: days are halved until all fit. Prints counts only. Saves src/al/list-<forms>.jl.gz and src/al/extracts-K-of-N.jl.gz; needs pdftotext.
Usage: al_register.py list companies|traders [FROM TO as 2016-03-01]   |   al_register.py extracts K N [most]     (add `out=FOLDER`: read and write there, nothing goes to storage)"""
import base64, collections, datetime as D, gzip, json, os, re, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; S = "https://format.qkb.gov.al/kerko-per-subjekt/"; X = "https://format.qkb.gov.al/wp-content/themes/twentytwentyfive-child/modules/search/national-registry/subject/search-for-subject-get-documents.php"
OUT = next((a[4:] for a in sys.argv if a.startswith("out=")), None); A = [a for a in sys.argv[1:] if not a.startswith("out=")]; st = collections.Counter(); T0 = time.time(); LOCK = threading.Lock()
if not OUT: sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
def save(n, L):
    b = gzip.compress("\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in L).encode(), 6)
    open(os.path.join(OUT, n), "wb").write(b) if OUT else store.put("src/al/" + n, b)
def load(n): return [json.loads(x) for x in gzip.decompress(open(os.path.join(OUT, n), "rb").read() if OUT else store.get("src/al/" + n)).decode().split("\n") if x]
def post(u, d):
    for t in range(6):
        r = subprocess.run(["curl", "-sS", "--fail", "-m", "120", "-A", UA, "-X", "POST", u, *[z for k, v in d.items() for z in ("--data-urlencode", f"{k}={v}")]], capture_output=True)
        if r.returncode == 0 and r.stdout: return r.stdout.decode("utf-8", "replace")
        time.sleep(4 * (t + 1))
    raise SystemExit("the register stopped answering")
FORMS = ["Shoqeri me pergjegjesi te kufizuar", "Shoqeri aksionare", "Dege e Shoqerise se huaj", "Shoqeri Kolektive", "Shoqeri e Thjeshte", "Shoqeri Komandite", "Shoqeri Kursim Krediti", "Shoqeri Bashkeveprim Reciprok", "Shoqeri e Bashkepunimit Bujqesor", "Shoqeri Aksionare me Oferte Publike", "Zyre Perfaqesimi"]
QARK = ["berat", "diber", "durres", "elbasan", "fier", "gjirokaster", "korce", "kukes", "lezhe", "shkoder", "tirane", "vlore"]; ROWS = {}
c = lambda x: " ".join(str(x or "").replace("\\n", " ").split())
def ask(d):
    t = post(S, d); m = re.search(r'response = JSON\.parse\("((?:[^"\\]|\\.)*)"\)', t); st["questions"] += 1
    if not m: return []
    R = json.loads(json.loads('"' + m[1] + '"')); R = R if isinstance(R, list) else []
    with LOCK:
        for r in R:
            i = c(r.get("nipti"))
            if i: ROWS[i] = {"i": i, "n": c(r.get("emriISubjektit")), "tn": c(r.get("emriTregtar")), "f": c(r.get("formaLigjore")), "s": c(r.get("statusiISubjektit")), "d": "-".join(reversed(c(r.get("dataERegjistrimit")).split("/"))), "t": c(r.get("qyteti")), "o": c(r.get("shtetesia")), "p": [q for q in (c(z) for z in (r.get("adminOrtakAksionar") or "").split(";")) if len(q) > 3]}
    return R
def days(f, a, b):
    q = {"formeLigjore": f, "dataNga": a.strftime("%d/%m/%Y"), "dataNe": b.strftime("%d/%m/%Y")}
    if len(ask(q)) < 50: return
    if a < b: m = a + (b - a) // 2; days(f, a, m); days(f, m + D.timedelta(1), b); return
    for k in QARK:
        if len(ask({**q, "qarku": k})) >= 50 and len(ask({**q, "qarku": k, "orderDir": "desc", "orderColumn": "0"})) >= 50: st["one day, one district, more than fits"] += 1
VAL = re.compile(r"^\s*(\d{1,3})\.\s+(Administrator\S*|Ortak\S*|Aksionar\S*|Përfaqësues\S*|Likuidator\S*)\s{2,}(\S.*)$"); num = lambda x: float(x.replace(".", "").replace(",", ".")) if re.fullmatch(r"[\d.]+(?:,\d+)?", x or "") else None
dmy = lambda x: "-".join(reversed(x.split("/"))) if x else None
def parse(t):
    o = {"a": [], "p": []}; cur = None
    m = re.search(r"\n\s*\d+\.\s+Kapitali\s+([\d.]+,\d\d)", t); o["cap"] = num(m[1]) if m else None
    m = re.search(r"Statusi:\s+(\S.*)", t); o["s"] = c(m[1]) if m else None
    for l in t.split("\n"):
        m = VAL.match(l)
        if m: k = "a" if m[2][:2] in ("Ad", "Pë", "Li") else "p"; cur = {"n": c(m[3])}; o[k].append(cur); cur["k"] = m[2][:3]; continue
        if not cur: continue
        if "Nga:" in l and k == "a" and "from" not in cur: q = re.search(r"Nga:\s*(\d\d/\d\d/\d{4})", l); w = re.search(r"Deri:\s*(\d\d/\d\d/\d{4})", l); cur["from"] = dmy(q[1]) if q else None; cur["to"] = dmy(w[1]) if w else None
        q = re.search(r"përqindje \(%\)\s+([\d.]+(?:,\d+)?)", l)
        if q and k == "p": cur["pc"] = num(q[1])
    return o
def extract(i):
    j = json.loads(post(X, {"nipt": i, "docType": "simple"}))
    if j.get("status", 0) < 1 or not j.get("data"): st["no extract"] += 1; return None
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "x.pdf"); open(f, "wb").write(base64.b64decode(j["data"])); t = subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True).stdout.decode("utf-8", "replace")
    o = parse(t); o["i"] = i; st["extracts"] += 1; st["with an administrator"] += bool(o["a"]); st["with an owner"] += bool(o["p"]); return o
if __name__ == "__main__":
    if A[0] == "list":
        a, b = (D.date.fromisoformat(x) for x in A[2:4]) if len(A) > 3 else (D.date(1990, 1, 1), D.date.today()); J = []
        for f in (["Person Fizik"] if A[1] == "traders" else FORMS):
            step = 60 if f in ("Person Fizik", FORMS[0]) else 800; x = a
            while x <= b: y = min(b, x + D.timedelta(step - 1)); J.append((f, x, y)); x = y + D.timedelta(1)
        with ThreadPoolExecutor(int(os.environ.get("READERS", "4"))) as ex: list(ex.map(lambda z: days(*z), J))
        L = sorted(ROWS.values(), key=lambda r: r["i"]); st["subjects"] = len(L); st["with a named person"] = sum(bool(r["p"]) for r in L); print("albania list", A[1], dict(st), collections.Counter(r["f"] for r in L).most_common(8), round(time.time() - T0), "s", flush=True)
        if not OUT and len(A) < 4 and len(L) < 60000: raise SystemExit("too few: nothing saved")
        save(f"list-{A[1]}.jl.gz", L)
    else:
        k, n = int(A[1]), int(A[2]); I = [r["i"] for r in load("list-companies.jl.gz")][k::n][: int(A[3]) if len(A) > 3 else None]; end = T0 + 330 * 60
        with ThreadPoolExecutor(int(os.environ.get("READERS", "4"))) as ex: L = [x for x in ex.map(lambda i: extract(i) if time.time() < end else None, I) if x]
        print("albania extracts", k, "of", n, len(I), dict(st), round(time.time() - T0), "s", flush=True); save(f"extracts-{k}-of-{n}.jl.gz", L)
