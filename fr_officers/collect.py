"""French company officers from the public recherche-entreprises.api.gouv.fr service (no account needed).

Walks every active company by (size band or department) x activity code, 25 companies a request,
and uploads gzip batches to Buckingham storage. Resumes from saved state on each run.
Usage: collect.py SHARD NSHARDS
"""
import json, gzip, time, os, sys, urllib.request, urllib.parse, urllib.error

SHARD, NSH = int(sys.argv[1]), int(sys.argv[2])
P = json.load(open(os.path.join(os.path.dirname(__file__), "partitions.json")))
NAF, DEP = P["naf"], P["dep"]
TR = ["NN","00","01","02","03","11","12","21","22","31","32","41","42","51","52","53"]
CATS = ["GE", "ETI", "PME"]
P0 = len(CATS) * len(NAF); PT = P0 + len(DEP) * len(NAF)
MINE = [i for i in range(PT) if i % NSH == SHARD]
STORE = "https://r2load-frof.bcc-site-e3w.pages.dev"
DEADLINE = time.time() + float(os.environ.get("RUN_SECONDS", "19800"))
UA = "Buckingham-Intelligence/1.0 (+https://www.buckinghamcapitalconsulting.com)"

def part(i):
    if i < P0: return {"categorie_entreprise": CATS[i // len(NAF)], "activite_principale": NAF[i % len(NAF)]}
    j = i - P0; return {"departement": DEP[j // len(NAF)], "activite_principale": NAF[j % len(NAF)]}

_tok = [None, 0]
def token():
    if not _tok[0] or time.time() - _tok[1] > 240:
        u = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=buckingham-frof"
        r = urllib.request.Request(u, headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
        _tok[0] = json.load(urllib.request.urlopen(r, timeout=30))["value"]; _tok[1] = time.time()
    return _tok[0]

def store(method, o, data=None):
    for t in range(5):
        try:
            r = urllib.request.Request(f"{STORE}/gh/{'put' if method == 'PUT' else 'get'}?o={urllib.parse.quote(o)}", data=data, method=method,
                                       headers={"Authorization": "Bearer " + token(), "User-Agent": "curl/8.5.0"})
            with urllib.request.urlopen(r, timeout=120) as x: return x.read()
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(3 * (t + 1))
        except Exception: time.sleep(3 * (t + 1))
    raise SystemExit("storage unavailable")

SK = f"st/shard{SHARD}of{NSH}.json"
raw = store("GET", SK)
st = json.loads(raw) if raw else {"k": 0, "page": 1, "ex": [], "xi": 0, "xpage": 1, "capped": [], "req": 0, "cos": 0, "err": 0, "done": False}
if st.get("done"): print("shard already complete"); sys.exit(0)

def slim(r):
    s = r.get("siege") or {}
    d = [["pm", x.get("siren") or "", x.get("denomination") or "", x.get("qualite") or ""] if x.get("type_dirigeant") == "personne morale"
         else ["pp", x.get("nom") or "", x.get("prenoms") or "", x.get("date_de_naissance") or str(x.get("annee_de_naissance") or ""), x.get("qualite") or "", x.get("nationalite") or ""]
         for x in (r.get("dirigeants") or [])]
    return {"s": r.get("siren"), "n": r.get("nom_complet") or "", "sg": r.get("sigle") or "", "nj": r.get("nature_juridique") or "",
            "a": r.get("activite_principale") or "", "c": r.get("categorie_entreprise") or "", "dc": r.get("date_creation") or "",
            "ef": r.get("tranche_effectif_salarie") or "", "cp": s.get("code_postal") or "", "cm": s.get("libelle_commune") or "",
            "ad": s.get("adresse") or "", "d": d, "f": r.get("finances"), "mr": r.get("date_mise_a_jour_rne") or ""}

def get(f, page):
    q = dict(f, etat_administratif="A", per_page="25", page=str(page), minimal="true", include="dirigeants,siege,finances")
    u = "https://recherche-entreprises.api.gouv.fr/search?" + urllib.parse.urlencode(q)
    for t in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504): time.sleep(2 * (t + 1)); continue
            return None
        except Exception: time.sleep(2 * (t + 1))
    return None

buf, last = [], time.time()
def flush():
    global buf
    if buf:
        body = gzip.compress(("\n".join(json.dumps(x, separators=(",", ":"), ensure_ascii=False) for x in buf) + "\n").encode())
        store("PUT", f"raw/{time.strftime('%Y%m%d%H%M%S')}-s{SHARD}-{st['k']}.jl.gz", body); buf = []
    store("PUT", SK, json.dumps(st).encode())

while time.time() < DEADLINE:
    extra = st["xi"] < len(st["ex"])
    if extra: f, page = st["ex"][st["xi"]], st["xpage"]
    elif st["k"] < len(MINE): f, page = part(MINE[st["k"]]), st["page"]
    else: st["done"] = True; break
    t0 = time.time(); j = get(f, page); st["req"] += 1
    if j is None:
        st["err"] += 1
        if extra: st["xi"] += 1; st["xpage"] = 1
        else: st["k"] += 1; st["page"] = 1
        continue
    tot, tp, res = j.get("total_results", 0), j.get("total_pages", 0), j.get("results") or []
    split = page == 1 and tot >= 10000 and "tranche_effectif_salarie" not in f
    if split: st["ex"] += [dict(f, tranche_effectif_salarie=t) for t in TR]
    elif page == 1 and tot >= 10000: st["capped"].append(f)
    if not split:
        buf += [slim(r) for r in res]; st["cos"] += len(res)
    done = split or page >= min(tp, 400) or not res
    if extra:
        if done: st["xi"] += 1; st["xpage"] = 1
        else: st["xpage"] += 1
    else:
        if done: st["k"] += 1; st["page"] = 1
        else: st["page"] += 1
    if len(buf) >= 25000 or time.time() - last > 600: flush(); last = time.time()
    dt = time.time() - t0
    if dt < 0.3: time.sleep(0.3 - dt)
flush()
print(f"shard {SHARD}: partitions {st['k']}/{len(MINE)} companies {st['cos']} requests {st['req']} errors {st['err']} done {st['done']}")
