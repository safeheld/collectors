"""cl-orders-v1: who sells to the Chilean state. Every purchase order on Mercado Publico since January 2007, from the monthly files of ChileCompra (Direccion de Compras y Contratacion Publica; its open-contracting data is under
Creative Commons CC0 1.0). One link per supplier and public body: accepted orders, their total in pesos, first and last date. Orders still in process, not yet accepted, or asked to be cancelled are not counted.
Suppliers by tax number (RUT) with a correct check digit. A RUT below 50 million belongs to a private person: those suppliers are left out and nothing of theirs is kept. Prints counts only.
Usage: build_clorders.py [test] [YYYY-M.zip files already here ...]"""
import collections, csv, datetime, io, os, re, subprocess, sys, time, zipfile
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
BASE = "https://transparenciachc.blob.core.windows.net/oc-da/"; PAGE = "https://datos-abiertos.chilecompra.cl/descargas"
NEED = ["Codigo", "Estado", "FechaEnvio", "FechaCreacion", "MontoTotalOC_PesosChilenos", "CodigoOrganismoPublico", "OrganismoPublico", "RutSucursal", "Sucursal", "NombreProveedor", "ActividadProveedor", "RegionProveedor"]
GOOD = {"Aceptada", "Recepcion Conforme"}; TOP = 5e11   # one order above 500 billion pesos (about 500 million US dollars) is a typing error: counted as an order, its amount is not added
def rut(s):   # "76.123.456-K" -> (76123456, "K") when the check digit is right
    m = re.fullmatch(r"(\d{1,3}(?:\.?\d{3}){1,2})-?([\dkK])", (s or "").strip())
    if not m: return None
    n = int(m[1].replace(".", "")); t = sum(int(d) * (2 + i % 6) for i, d in enumerate(reversed(str(n)))); c = {11: "0", 10: "K"}.get(11 - t % 11, str(11 - t % 11))
    return (n, c) if c == m[2].upper() else None
def money(s):
    try: return float((s or "0").replace(",", "."))
    except ValueError: return 0.0
def fetch(m, to):   # True, or None when the month is not published
    for t in range(6):
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "1500", "-A", UA, "-o", to, "-w", "%{http_code}", BASE + m + ".zip"], capture_output=True, text=True)
        if r.returncode == 0: return True
        if r.stdout.strip() == "404": return None
        time.sleep(10 * (t + 1))
    raise RuntimeError(f"month {m} not reachable")
def month(job):
    m, path = job; st = collections.Counter(); P, S, B = {}, {}, {}; mine = not path
    if mine:
        path = f"/tmp/cl-{m}.zip"
        if fetch(m, path) is None: return m, None, None, None, None
    z = zipfile.ZipFile(path); R = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), "latin-1", newline=""), delimiter=";"); H = {n.strip().lstrip("\ufeffï»¿"): i for i, n in enumerate(next(R))}
    if [n for n in NEED if n not in H]: raise RuntimeError(f"{m}: columns missing {[n for n in NEED if n not in H]}")
    code, est, env, cre, amt, oc, on, rs, sn, pn, act, reg = (H[n] for n in NEED); w = len(H); last = None; seen = set()
    for r in R:
        st["lines"] += 1
        if len(r) != w: st["broken lines"] += 1; continue
        c = r[code]
        if c == last or c in seen: continue   # one row an item: the order is counted once
        last = c; seen.add(c); st["orders"] += 1
        if r[est] not in GOOD: st["not accepted or cancelled"] += 1; continue
        q = rut(r[rs])
        if not q: st["supplier without a valid RUT"] += 1; continue
        if q[0] < 50_000_000: st["supplier is a private person: left out"] += 1; continue
        if len(set(str(q[0]))) == 1: st["placeholder RUT"] += 1; continue
        o = r[oc].strip(); nm = clean(r[on])
        if not o.isdigit() or len(nm) < 3 or nm == "NA": st["no public body named"] += 1; continue
        v = money(r[amt])
        if v < 0 or v > TOP: st["amount not credible, order counted without it"] += 1; v = 0.0
        d = iso(r[env]) or iso(r[cre]); k = (q[0], int(o)); e = P.get(k); st["orders kept"] += 1
        if e is None: P[k] = [1, v, d, d]
        else: e[0] += 1; e[1] += v; e[2] = min(x for x in (e[2], d) if x) if e[2] or d else None; e[3] = max(x for x in (e[3], d) if x) if e[3] or d else None
        if d and (int(o) not in B or d >= B[int(o)][0]): B[int(o)] = (d, nm)
        x = clean(r[sn]) if clean(r[sn]) not in ("", "NA") else clean(r[pn])
        if d and len(x) > 1 and x != "NA" and (q[0] not in S or d >= S[q[0]][0]): S[q[0]] = (d, x, q[1], clean(r[reg]).replace("NA", "") or None)
    if mine: os.remove(path)
    print(m, "lines", st["lines"], "orders", st["orders"], "pairs", len(P), flush=True); return m, P, S, B, st
def main():
    today = datetime.date.today(); files = [a for a in ARGS if a.endswith(".zip")]
    jobs = [(os.path.basename(f)[:-4], f) for f in files] or [(f"{y}-{m}", None) for y in range(2007, today.year + 1) for m in range(1, 13) if (y, m) <= (today.year, today.month)]
    late = {f"{(today.replace(day=1) - datetime.timedelta(days=28 * i)).year}-{(today.replace(day=1) - datetime.timedelta(days=28 * i)).month}" for i in range(0, 3)}
    P, S, B, st, gone = {}, {}, {}, collections.Counter(), []
    with get_context("fork").Pool(min(6, 2 * (os.cpu_count() or 2)) if not files else 2, maxtasksperchild=8) as pool:
        for m, p, s, b, c in pool.imap_unordered(month, sorted(jobs, reverse=True)):
            if p is None: gone.append(m); continue
            st.update(c); st["months"] += 1
            for k, v in p.items():
                e = P.get(k)
                if e is None: P[k] = v
                else: e[0] += v[0]; e[1] += v[1]; e[2] = min(x for x in (e[2], v[2]) if x) if e[2] or v[2] else None; e[3] = max(x for x in (e[3], v[3]) if x) if e[3] or v[3] else None
            for D, n in ((S, s), (B, b)):
                for k, v in n.items():
                    if k not in D or v[0] >= D[k][0]: D[k] = v
    print("months not published", sorted(gone), dict(st), flush=True)
    if set(gone) - late: raise SystemExit(f"months missing in the middle, nothing written: {sorted(set(gone) - late)}")
    if not TEST and len(P) < 1_800_000: raise SystemExit(f"only {len(P)} pairs: nothing written")
    G = {}   # one body may have had two codes under one name: one link
    for (r, o), v in P.items():
        k = (r, " ".join(norm(B[o][1])) if o in B else None); e = G.get(k)
        if not k[1] or r not in S: st["no name"] += 1; continue
        if e is None: G[k] = [*v, B[o][1]]
        else: e[0] += v[0]; e[1] += v[1]; e[2] = min(x for x in (e[2], v[2]) if x) if e[2] or v[2] else None; e[3] = max(x for x in (e[3], v[3]) if x) if e[3] or v[3] else None
    P.clear(); W = writer("cl-orders-v1"); ev = {"src": "cl-chilecompra", "url": PAGE, "seen": DAY}; done = set()
    for (r, bn), v in G.items():
        i = f"{r}-{S[r][2]}"; b = company_bid("CL-RUT", i); g = company_bid("GOV-BODY", f"CL|{bn}")
        if b not in done:
            done.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": S[r][1], "ids": [f"CL-RUT:{i}"], "country": "CL", "region": S[r][3], "ev": ev})); W.put("ids", b, {"id": f"CL-RUT:{i}", "bid": b, "method": "official_id"}); st["suppliers"] += 1
        if g not in done: done.add(g); W.put("entities", g, {"bid": g, "kind": "government_body", "name": v[4], "country": "CL", "ev": {"src": "public-contract-awards", "seen": DAY}}); st["public bodies"] += 1
        # kept with the supplier only, as in build_contracts.py: a large public body has tens of thousands of suppliers
        W.put("links", b, no({"from": b, "to": g, "type": "government_contract", "class": "purchase_orders", "status": "awarded", "value": round(v[1]) or None, "currency": "CLP", "awards": v[0], "from_date": v[2], "to_date": v[3], "basis": "source_states", "conf": 1.0, "method": "registration_number", "ev": ev})); st["supplier and buyer links"] += 1
    print(dict(st), flush=True); W.close(dict(st))
if __name__ == "__main__": main()
