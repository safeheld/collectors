"""Public contract awards not held before: EU tenders 2024 on (TED search service), Colombia (SECOP II, companies only) and
the UK's Find a Tender. Written as tab-separated totals per supplier and buyer to src/notices/contracts/. Prints counts only."""
import csv, gzip, io, json, os, re, sys, time, urllib.request, urllib.parse, urllib.error, collections, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def req(u, body=None, tries=8, t=180):
    for k in range(tries):
        try:
            r = urllib.request.Request(u, data=json.dumps(body).encode() if body is not None else None, headers={**UA, "Accept": "application/json", **({"Content-Type": "application/json"} if body is not None else {})})
            with urllib.request.urlopen(r, timeout=t) as x: return x.read()
        except urllib.error.HTTPError as e:
            m = e.read()[:600].decode("utf-8", "ignore")
            if e.code in (400, 404, 422): print("HTTP", e.code, m, flush=True); return None
            time.sleep(min(90, float(e.headers.get("Retry-After") or 0) or 6 * (k + 1)))
        except Exception as e: time.sleep(6 * (k + 1))
    print("gave up", u.split("?")[0], flush=True); return None
clean = lambda x: " ".join(str(x or "").split()).replace("\t", " ")
def write(o, rows):
    b = io.StringIO()
    for r in rows: b.write("\t".join(clean(x) for x in r) + "\n")
    store.put(o, gzip.compress(b.getvalue().encode())); print("stored", o, len(rows), flush=True)
def tot(d, k, v, day):
    o = d.get(k)
    if o is None: d[k] = [v, 1, day, day]
    else: o[0] += v; o[1] += 1; o[2] = min(o[2] or day, day or o[2]); o[3] = max(o[3] or day, day or o[3])
def num(x):
    try: v = float(x); return v if 0 <= v < 1e13 else 0.0
    except (TypeError, ValueError): return 0.0
TED = "https://api.ted.europa.eu/v3/notices/search"
FIELDS = ["publication-date", "buyer-name", "buyer-country", "winner-name", "winner-identifier", "winner-country", "tender-value", "tender-value-cur", "result-value-lot", "result-value-cur-lot", "notice-type"]
def ted_probe():
    j = req(TED, {"query": "publication-date>=20261101 AND publication-date<=20261103 AND notice-type IN (can-standard can-social can-desg can-tran)", "fields": FIELDS, "limit": 50, "scope": "ALL", "paginationMode": "ITERATION"})
    if not j: return
    d = json.loads(j); print({k: (type(v).__name__, len(v) if hasattr(v, "__len__") else v) for k, v in d.items()}, flush=True); c = collections.Counter()
    for n in d.get("notices") or []:
        for k, v in n.items(): c[(k, type(v).__name__, type(next(iter(v.values()))).__name__ if isinstance(v, dict) and v else type(v[0]).__name__ if isinstance(v, list) and v else "")] += 1
        w, i, cc, val = n.get("winner-name"), n.get("winner-identifier"), n.get("winner-country"), n.get("tender-value"); c[("sizes agree", len(next(iter(w.values()))) if isinstance(w, dict) and w else len(w or []), len(i or []), len(cc or []), len(val or []))] += 1
    for k, v in c.most_common(60): print(v, k, flush=True)
def secop_probe():
    j = req("https://www.datos.gov.co/resource/jbjy-vk9h.json?" + urllib.parse.urlencode({"$select": "tipodocproveedor,count(*) as n", "$group": "tipodocproveedor", "$order": "n desc", "$limit": "20"})); print((j or b"")[:900].decode(), flush=True)
    j = req("https://www.datos.gov.co/resource/jbjy-vk9h.json?$limit=1"); print(sorted(json.loads(j)[0]) if j else None, flush=True)
def fts_probe():
    j = req("https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?stages=award&limit=5"); d = json.loads(j) if j else {}; print(list(d), len(d.get("releases") or []), list((d.get("releases") or [{}])[0]), (d.get("links") or {}).keys(), flush=True)
    for r in d.get("releases") or []: print([(sorted(p.get("roles") or []), (p.get("identifier") or {}).get("scheme"), sorted(p)) for p in r.get("parties") or []][:3], [sorted(a) for a in r.get("awards") or []][:1], flush=True)
HEAD = "buyer, buyer country, supplier, supplier number, supplier country, value, currency, awards, first, last"
def out(name, D): write(f"src/notices/contracts/more/{name}.tsv.gz", [(*k[:5], round(v[0], 2), k[5], v[1], v[2], v[3]) for k, v in D.items()])
def first(x):   # a multilingual field: English when given, otherwise the first language
    if isinstance(x, dict): x = x.get("eng") or next(iter(x.values()), None)
    return x if isinstance(x, list) else [x] if x else []
def ted(y):
    import calendar
    D, st = {}, collections.Counter(); C3 = {}
    for m in range(1, 13):
        if (y, m) > (datetime.date.today().year, datetime.date.today().month): break
        last = calendar.monthrange(y, m)[1]; tok = None
        while True:
            b = {"query": f"publication-date>={y}{m:02d}01 AND publication-date<={y}{m:02d}{last} AND notice-type IN (can-standard can-social can-desg can-tran)", "fields": FIELDS, "limit": 250, "scope": "ALL", "paginationMode": "ITERATION"}
            if tok: b["iterationNextToken"] = tok
            j = req(TED, b)
            if not j: st["page lost"] += 1; break
            d = json.loads(j); N = d.get("notices") or []; tok = d.get("iterationNextToken")
            for n in N:
                st["notices"] += 1; day = (n.get("publication-date") or "")[:10]; by = first(n.get("buyer-name")); bc = (n.get("buyer-country") or [""])[0]
                w = first(n.get("winner-name")); ids = n.get("winner-identifier") or []; cc = n.get("winner-country") or []; v = n.get("tender-value") or []; cur = n.get("tender-value-cur") or []
                if not by or not w: st["no winner or buyer"] += 1; continue
                if len(w) == len(ids) == len(cc): rows = [(a, b2, c, v[i] if len(v) == len(w) else v[0] if len(w) == 1 and len(v) == 1 else 0, cur[i] if len(cur) == len(w) else (cur or ["EUR"])[0]) for i, (a, b2, c) in enumerate(zip(w, ids, cc))]
                else:
                    u = list(dict.fromkeys(w)); st["uneven"] += 1
                    if len(u) == len(ids) == len(cc): rows = [(a, b2, c, 0, "EUR") for a, b2, c in zip(u, ids, cc)]
                    elif len(set(cc)) == 1: rows = [(a, "", cc[0], 0, "EUR") for a in u]
                    else: st["not paired"] += 1; continue
                for a, b2, c, val, cu in dict.fromkeys(rows):
                    x = num(val); tot(D, (clean(by[0])[:140], bc, clean(a)[:160], clean(b2)[:40], c, cu or "EUR"), x if x < 5e9 else 0, day); st["awards"] += 1
            if not N or not tok: break
        print(y, m, dict(st), len(D), flush=True)
    out(f"eu-ted-{y}", D)
def nit(x):   # company numbers have nine digits; some offices add the check digit
    d = re.sub(r"\D", "", str(x or "")); return d[:9] if len(d) == 10 and d[0] in "89" else d
def secop():
    D, st, off = {}, collections.Counter(), 0
    while True:
        j = req("https://www.datos.gov.co/resource/jbjy-vk9h.json?" + urllib.parse.urlencode({"$select": "nombre_entidad,nit_entidad,proveedor_adjudicado,documento_proveedor,valor_del_contrato,fecha_de_firma,estado_contrato", "$where": "tipodocproveedor='NIT'", "$order": ":id", "$limit": "50000", "$offset": str(off)}), t=600)
        L = json.loads(j) if j else []
        for r in L:
            if re.search(r"borrador|cancelado", r.get("estado_contrato") or "", re.I) or not r.get("fecha_de_firma"): st["draft, cancelled or unsigned"] += 1; continue
            x = num(r.get("valor_del_contrato")); tot(D, (clean(r.get("nombre_entidad")).rstrip("- *")[:140], "CO", clean(r.get("proveedor_adjudicado"))[:160], nit(r.get("documento_proveedor")), "CO", "COP"), x if x < 2e13 else 0, r["fecha_de_firma"][:10]); st["contracts"] += 1
        off += len(L); print("secop", off, dict(st), len(D), flush=True)
        if len(L) < 50000: break
    if st["contracts"] < 400000: raise SystemExit("too few read: nothing stored")
    out("co-secop", D)
def fts():
    seen, D, st = {}, {}, collections.Counter()
    for y in range(2021, datetime.date.today().year + 1):
        u = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?" + urllib.parse.urlencode({"stages": "award", "limit": 100, "updatedFrom": f"{y}-01-01T00:00:00", "updatedTo": f"{y + 1}-01-01T00:00:00"})
        while u:
            j = req(u); d = json.loads(j) if j else {}
            for r in d.get("releases") or []:
                st["releases"] += 1; P = {p.get("id"): p for p in r.get("parties") or []}; by = P.get((r.get("buyer") or {}).get("id")) or r.get("buyer") or next((p for p in P.values() if "buyer" in (p.get("roles") or [])), {})
                cv = {c.get("awardID"): (c.get("value") or {}, c.get("dateSigned")) for c in r.get("contracts") or []}
                for a in r.get("awards") or []:
                    S = a.get("suppliers") or []; val = a.get("value") or (cv.get(a.get("id")) or ({},))[0]
                    if S and by.get("name"): seen[(r.get("ocid"), a.get("id"))] = (by["name"], [(s.get("name"), P.get(s.get("id")) or {}) for s in S], val, ((cv.get(a.get("id")) or (0, None))[1] or a.get("date") or r.get("date") or "")[:10])
            u = (d.get("links") or {}).get("next")
        print("fts", y, dict(st), len(seen), flush=True)
    for by, S, val, day in seen.values():
        for nm, p in S:
            i = p.get("identifier") or {}; no = i.get("id") if i.get("scheme") == "GB-COH" else ""; c = ((p.get("address") or {}).get("countryName") or "").strip(); x = num(val.get("amount")) / len(S)
            c = "GB" if no or c in ("United Kingdom", "UK", "GB", "England", "Scotland", "Wales", "") else (c if len(c) in (2, 3) else "GB" if c == "Northern Ireland" else c)
            tot(D, (clean(by)[:140], "GB", clean(nm or p.get("name"))[:160], clean(no), c, val.get("currency") or "GBP"), x if x < 2e10 else 0, day); st["awards"] += 1; st["with company number"] += bool(no)
    print("fts", dict(st), "pairs", len(D), "countries", collections.Counter(k[4] for k in D).most_common(8), flush=True); out("gb-find-a-tender", D)
if __name__ == "__main__":
    m = sys.argv[1]
    if m == "probe": ted_probe(); secop_probe(); fts_probe()
    elif m.startswith("ted"): ted(int(m[3:]))
    elif m == "secop": secop()
    elif m == "fts": fts()
