"""What every British company imports and exports: HM Revenue and Customs publishes, month by month since 2016, each importer and
exporter of goods with the commodity codes declared (UK Trade Info, Open Government Licence). The rows of one trader are added up into
one record per direction: product lines, months traded, first and latest month. The trader is joined to the company by legal name and
postcode, or by a legal name only one company carries. Private individuals are left out. Prints counts only."""
import collections, gzip, io, json, os, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import get_context
import numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from resolve_keys import key
API = "https://api.uktradeinfo.com/"; DAY = time.strftime("%Y-%m-%d"); st = collections.Counter(); gate = threading.Lock(); last = [0.0]
def page(u):   # the publisher allows 60 calls a minute
    for a in range(9):
        with gate:
            w = last[0] + 1.05 - time.time()
            if w > 0: time.sleep(w)
            last[0] = time.time()
        r = subprocess.run(["curl", "-sSf", "--compressed", "--max-time", "300", "-A", "Buckingham-Intelligence/1.0", u], capture_output=True); st["calls"] += 1
        if r.returncode == 0:
            try: return json.loads(r.stdout)
            except ValueError: pass
        st["repeated"] += 1; time.sleep(15 * (a + 1))
    raise SystemExit(f"HMRC trade API: {u[-120:]} {r.stderr[-150:]}")
def table(q, f):   # every page of one query
    u = API + q; n = 0
    while u:
        j = page(u); f(j["value"]); n += len(j["value"]); u = j.get("@odata.nextLink")
    return n
T, C = {}, {}
table("Trader?$select=TraderId,CompanyName,PostCode", lambda v: T.update((x["TraderId"], (" ".join((x["CompanyName"] or "").split()), re.sub(r"\s", "", x["PostCode"] or "").upper())) for x in v)); print("traders", len(T), flush=True)
def com(v):
    for x in v: C[x["CommodityId"]] = (x["Cn8Code"] or "", x["Hs4Code"] or (x["Cn8Code"] or "")[:4], x["Hs2Code"] or (x["Cn8Code"] or "")[:2], " ".join((x["Hs4Description"] or x["Hs2Description"] or "").split()))
table("Commodity", com); print("commodities", len(C), flush=True)
HS4 = sorted({c[1] for c in C.values() if re.match(r"\d{4}$", c[1])}); H = {h: i for i, h in enumerate(HS4)}; DESC = {}
for c in C.values():
    if c[1] in H and c[3] and len(c[3]) > len(DESC.get(c[1], "")): DESC[c[1]] = c[3]
H4 = np.array([int(h) for h in HS4], np.int64); CI = np.full(max(C) + 1, -1, np.int32)
for i, c in C.items():
    if c[1] in H: CI[i] = H[c[1]]
now = time.gmtime(); MONTHS = [y * 100 + m for y in range(2016, now.tm_year + 1) for m in range(1, 13) if y * 100 + m < now.tm_year * 100 + now.tm_mon]
def month(t):
    flow, m = t; out = []; keep = f"src/trade/uktrade/{flow.lower()}-{m}.npz"; old = store.get(keep) if m < MONTHS[-4] else None   # months older than four are settled: read once
    if old: a = np.load(io.BytesIO(old))["a"]; return flow, m, int(a[0]), a[1:]
    def f(v):
        a = np.array([(x["TraderId"], x["CommodityId"]) for x in v], dtype=np.int64).reshape(-1, 2); out.append(a)
    n = table(f"{flow}?$select=TraderId,CommodityId&$filter=MonthId%20eq%20{m}", f)
    if not n: return flow, m, 0, None
    a = np.concatenate(out); c = CI[np.clip(a[:, 1], 0, len(CI) - 1)]; a = np.unique(a[c >= 0][:, 0] * 10000 + H4[c[c >= 0]]); z = io.BytesIO(); np.savez_compressed(z, a=np.concatenate([[n], a])); store.put(keep, z.getvalue()); return flow, m, n, a   # one line per trader and four-digit product
R = {"Import": [], "Export": []}
with ThreadPoolExecutor(3) as ex:
    for k, (flow, m, n, a) in enumerate(ex.map(month, [(f, m) for f in R for m in MONTHS])):
        st[flow + "_rows"] += n
        if a is not None: R[flow].append(np.stack([a, np.full(len(a), MONTHS.index(m), np.int64)], 1)); st["latest_month"] = max(st["latest_month"], m)
        if k % 20 == 0: print(flow, m, n, dict(st), flush=True)
# who each trader is
CORP = re.compile(r"\b(LTD|LIMITED|PLC|LLP|LP|INC|LLC|GMBH|BV|B V|SARL|SAS|SRL|SPA|AG|SA|NV|AB|AS|OY|CIC|CIO|UNIVERSITY|COUNCIL|TRUST|CORPORATION|CORP|COMPANY|ASSOCIATION|SOCIETY|FOUNDATION|INSTITUTE|HOSPITAL|COLLEGE)\b"); want = collections.defaultdict(list)
for i, (n, z) in T.items(): want[key("GB", n)].append(i)
want.pop(None, None); ks = set(want)
FORM = {"LTD": "LIMITED", "CO": "COMPANY", "AND": "", "THE": "", "PUBLIC": ""}
def whole(n): return "".join(FORM.get(w, w) for w in norm((n or "").replace("&", " AND ")))   # the full registered name: no two live British companies share one
def scan(i):
    out = []; d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"kind":"company"' not in line or '"unresolved"' in line: continue
        e = json.loads(line)
        if str(e.get("country") or "")[:2] not in ("GB", "UN", ""): continue
        k = key("GB", e.get("name"))
        if k in ks: out.append((k, re.sub(r"\s", "", str(e.get("postcode") or "")).upper(), e["bid"], 0 if "issol" in str(e.get("status")) else 1, whole(e.get("name"))))
    return out
K = collections.defaultdict(list)
with get_context("fork").Pool(4) as pool:
    for o in pool.imap_unordered(scan, range(NS)):
        for k, z, b, live, w in o: K[k].append((z, b, live, w))
who = {}; W = Writer("uk-trade-v1", ["entities", "links"])
for k, L in want.items():
    P = K.get(k) or []; lv = [p for p in P if p[2]] or P
    for i in L:
        n, z = T[i]; same = {p[1] for p in P if p[0] and p[0] == z}; w = whole(n); full = {p[1] for p in lv if p[3] == w}
        if len(same) == 1: who[i] = (same.pop(), "legal_name+postcode", 0.95); st["joined_name_and_postcode"] += 1
        elif len(full) == 1 and CORP.search(" ".join(norm(n))): who[i] = (full.pop(), "exact_legal_name", 0.92); st["joined_exact_name"] += 1
        elif len({p[1] for p in lv}) == 1 and CORP.search(" ".join(norm(n))): who[i] = (lv[0][1], "unique_legal_name", 0.85); st["joined_unique_name"] += 1
        elif CORP.search(" ".join(norm(n))): who[i] = (company_bid("GB-HMRC-TRADER", str(i)), "own_record", 1.0); st["own_record"] += 1
        else: st["individuals_left_out"] += 1
own = set()
for flow, parts in R.items():
    if not parts: continue
    a = np.concatenate(parts); tr = a[:, 0] // 10000; hs = a[:, 0] % 10000; ids = np.array(sorted(who), dtype=np.int64); bids = sorted({w[0] for w in who.values()}); bi = {b: n for n, b in enumerate(bids)}; m2b = np.array([bi[who[i][0]] for i in ids], dtype=np.int64)
    p = np.searchsorted(ids, tr); p[p == len(ids)] = 0; ok = ids[p] == tr; co, hs, mo = m2b[p[ok]], hs[ok], a[ok, 1]; del a, tr   # several trader entries of one company are added together
    u = np.unique(co * 10_000_000 + hs * 1000 + mo); co, hs, mo = u // 10_000_000, (u // 1000) % 10000, u % 1000; cut = np.flatnonzero(np.diff(co)) + 1
    how = {}
    for i, w in who.items(): how[w[0]] = (w[1], w[2], T[i][0], T[i][1])
    ends = [0, *cut.tolist(), len(co)]
    for s, e in zip(ends[:-1], ends[1:]):
        b = bids[co[s]]; h, x = hs[s:e], mo[s:e]; um = np.unique(x); g = np.flatnonzero(np.diff(h)) + 1; lines = []
        for q, r in zip([0, *g.tolist()], [*g.tolist(), len(h)]): lines.append((int(r - q), int(x[r - 1]), f"{h[q]:04d}"))
        rec = len(um) and int(um[-1]); top = sorted(lines, key=lambda z: (-(z[1] >= rec - 12), -z[0], z[2]))[:15]; ym = lambda n: f"{MONTHS[n] // 100}-{MONTHS[n] % 100:02d}"; mth, cf, nm, pc = how[b]
        if mth == "own_record" and b not in own: own.add(b); W.put("entities", b, {"bid": b, "kind": "company", "name": nm, "country": "GB", "postcode": pc or None, "identity": "unresolved", "ev": {"src": "gb-hmrc-traders", "seen": DAY}})
        W.put("links", b, {"from": b, "to": b, "type": "goods_trade", "flow": flow.lower(), "from_date": ym(int(um[0])), "to_date": ym(rec), "months": int(len(um)), "status": "active" if rec >= len(MONTHS) - 8 else "ended", "product_lines": len(lines),
                           "products": [{"hs4": c, "name": DESC.get(c, "")[:110], "months": n, "last": ym(l)} for n, l, c in top], "basis": "source_states" if mth == "own_record" else "buckingham_infers", "conf": cf, "method": mth, "ev": {"src": "gb-hmrc-traders", "seen": DAY}}); st["companies_" + flow.lower()] += 1
print("uk trade", dict(st), flush=True); W.close({k: int(v) for k, v in st.items()})
