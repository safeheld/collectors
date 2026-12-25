"""Danish company accounts, read from the Danish Business Authority's public record of published reports.
  dk_accounts.py CVR [CVR ...]      prints, for each company, one line a financial year with the main figures, and says what could not be read
  dk_accounts.py --json CVR ...     one JSON line a year instead
  dk_accounts.py --company CVR ...  one JSON line a company, {"cvr", "years": [...]}, the form graph/build_dk.py takes as the company's earlier years
Reads only, one request a second at most. Saves nothing. Only annual reports (whole financial years), the newest version of each year.
The figures are the report's own tagged facts (XBRL): the fact for the report's own period, without any breakdown. A report filed for a group
gives group figures under a "consolidated" tag in the Danish small-company format; then the company's own figure is taken first and the group figure is kept beside it."""
import gzip, json, re, sys, time, urllib.request, xml.etree.ElementTree as ET
S = "http://distribution.virk.dk/offentliggoerelser/_search"; UA = "Buckingham-Register/1.0 (+https://www.buckinghamcapitalconsulting.com)"; _last = [0.0]
def fetch(url, body=None):
    for t in range(4):
        w = 1.0 - (time.time() - _last[0])
        if w > 0: time.sleep(w)
        _last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(), headers={"User-Agent": UA, "content-type": "application/json"}), timeout=120) as r:
                b = r.read(); return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except Exception as e: err = e; time.sleep(3 * (t + 1))
    raise RuntimeError(f"not read: {url}: {err}")
def reports(cvr):   # every published annual report of one company, oldest first, the newest version of each year
    d = json.loads(fetch(S, {"query": {"term": {"cvrNummer": int(cvr)}}, "size": 500, "sort": [{"offentliggoerelsesTidspunkt": {"order": "asc"}}]}))
    by = {}
    for h in d.get("hits", {}).get("hits", []):
        s = h["_source"]; p = (s.get("regnskab") or {}).get("regnskabsperiode") or {}; docs = s.get("dokumenter") or []
        if not p.get("slutDato") or not any(x.get("dokumentType") == "AARSRAPPORT" for x in docs): continue
        by[p["slutDato"]] = {"start": p.get("startDato"), "end": p["slutDato"], "published": (s.get("offentliggoerelsesTidspunkt") or "")[:10], "correction": bool(s.get("omgoerelse")),
                             "xml": next((x["dokumentUrl"] for x in docs if x.get("dokumentType") == "AARSRAPPORT" and x.get("dokumentMimeType") == "application/xml"), None),
                             "esef": next((x["dokumentUrl"] for x in docs if x.get("dokumentType") == "AARSRAPPORT_ESEF" and x.get("dokumentMimeType") == "application/xml"), None),   # listed companies from 2020: the figures sit in this second copy
                             "pdf": next((x["dokumentUrl"] for x in docs if x.get("dokumentType") == "AARSRAPPORT" and x.get("dokumentMimeType") == "application/pdf"), None)}
    return [by[k] for k in sorted(by)]
# the report's tag names for each figure, the Danish small-company format first, then the international one (IFRS) that listed companies use
WANT = {"turnover": ("Revenue", "NetSales", "RevenueFromContractsWithCustomers"), "gross_profit": ("GrossProfitLoss", "GrossProfit", "GrossResult"), "profit_before_tax": ("ProfitLossFromOrdinaryActivitiesBeforeTax", "ProfitLossBeforeTax"),
        "profit_after_tax": ("ProfitLoss",), "total_assets": ("Assets",), "net_assets": ("Equity",), "employees": ("AverageNumberOfEmployees",)}   # the names the company record already uses for accounts (graph/fin.py, registers/denmark.py)
AT_END = {"total_assets", "net_assets"}; loc = lambda t: t.rsplit("}", 1)[-1]
def figures(xml, start, end):
    root = ET.fromstring(xml); ctx, unit = {}, {}
    for c in root.iter():
        n = loc(c.tag)
        if n == "context":
            per = next((x for x in c if loc(x.tag) == "period"), None); P = {loc(x.tag): (x.text or "").strip()[:10] for x in (per if per is not None else [])}
            dims = [(m.get("dimension") or "", (m.text or "").strip()) for m in c.iter() if loc(m.tag) in ("explicitMember", "typedMember")]
            ctx[c.get("id")] = (P.get("startDate"), P.get("endDate"), P.get("instant"), dims)
        elif n == "unit": unit[c.get("id")] = next(((m.text or "").split(":")[-1] for m in c.iter() if loc(m.tag) == "measure"), None)
    out, group, cur = {}, {}, set()
    for f in root:
        n = loc(f.tag); k = next((k for k, names in WANT.items() if n in names), None)
        if not k or f.get("contextRef") not in ctx or not (f.text or "").strip(): continue
        s, e, i, dims = ctx[f.get("contextRef")]
        if not ((k in AT_END and (i == end or (e == end and not s))) or (k not in AT_END and e == end and (s == start or not start))): continue
        try: v = float(f.text.strip().replace(",", ""))
        except ValueError: continue
        if f.get("sign") == "-": v = -v
        solo = not dims; cons = len(dims) == 1 and "Consolidated" in dims[0][0] and "Consolidated" in dims[0][1]
        if not solo and not cons: continue
        tgt = out if solo else group; rank = WANT[k].index(n)
        if k not in tgt or rank < tgt[k][1]: tgt[k] = (v, rank)
        u = unit.get(f.get("unitRef"));
        if u and k != "employees" and re.fullmatch(r"[A-Z]{3}", u): cur.add(u)
    flat = lambda d: {k: (int(v) if float(v).is_integer() else v) for k, (v, _) in d.items()}
    return flat(out), flat(group), sorted(cur)
def company(cvr):
    rows = []
    for r in reports(cvr):
        row = {"cvr": str(cvr), "period_start": r["start"], "period_end": r["end"], "published": r["published"], "source": r["xml"] or r["pdf"], "machine_readable": bool(r["xml"])}
        if r["xml"]:
            try:
                own, grp, cur = figures(fetch(r["xml"]), r["start"], r["end"])
                if r.get("esef") and not (own.get("total_assets") or grp.get("total_assets")):
                    o2, g2, c2 = figures(fetch(r["esef"]), r["start"], r["end"]); own = {**own, **o2}; grp = {**grp, **g2}; cur = sorted(set(cur) | set(c2)); row["source"] = r["esef"]; row["esef"] = True
                row.update(figures=own, **({"group_figures": grp} if grp else {}), currency=cur[0] if len(cur) == 1 else (cur or None))
            except Exception as e: row["not_read"] = str(e)[:120]
        rows.append(row)
    return rows
def years(rows):   # the years with figures, newest first: the company's own, or its group's where the report gives only those
    out = []
    for r in rows:
        f, g = r.get("figures") or {}, r.get("group_figures") or {}; own = bool(set(f) - {"employees"}); use = f if own else g
        if not set(use) - {"employees"}: continue
        if own and "employees" not in f and "employees" in g and r.get("esef"): use = {**f, "employees": g["employees"]}   # a listed company's figures are its group's already
        out.append({"to_date": r["period_end"], "currency": r.get("currency") if isinstance(r.get("currency"), str) else None, "figures": use, "source": r["source"], **({"group_accounts": True} if not own or r.get("esef") else {})})
    return sorted(out, key=lambda x: x["to_date"], reverse=True)
if __name__ == "__main__":
    A = [a for a in sys.argv[1:] if not a.startswith("--")]; js = "--json" in sys.argv
    for cvr in A:
        R = company(cvr)
        if "--company" in sys.argv: print(json.dumps({"cvr": str(cvr), "years": years(R)}, ensure_ascii=False, separators=(",", ":"))); continue
        if js:
            for r in R: print(json.dumps(r, ensure_ascii=False))
            continue
        mr = [r for r in R if r["machine_readable"]]; print(f"\nCVR {cvr}: {len(R)} financial years published, {len(mr)} with a machine-readable copy ({mr[0]['period_end'][:4] if mr else '-'} to {mr[-1]['period_end'][:4] if mr else '-'})")
        print(f"{'year end':<11}{'revenue':>16}{'gross profit':>16}{'before tax':>16}{'profit':>16}{'assets':>18}{'equity':>18}{'staff':>7}  cur  basis")
        for r in mr:
            f = r.get("figures") or {}; g = r.get("group_figures") or {}; use = {**g, **f} if not f.get("total_assets") and g else f; n = lambda k: f"{use[k]:,.0f}" if k in use else "-"
            print(f"{r['period_end']:<11}{n('turnover'):>16}{n('gross_profit'):>16}{n('profit_before_tax'):>16}{n('profit_after_tax'):>16}{n('total_assets'):>18}{n('net_assets'):>18}{n('employees'):>7}  {r.get('currency') or '-'}  {'group' if use is not f else 'own' + ('+group' if g else '')}{'  NOT READ: ' + r['not_read'] if r.get('not_read') else ''}")
        miss = [r["period_end"][:4] for r in mr if not (r.get("figures") or r.get("group_figures"))]
        if miss: print("  no figures could be read for:", ", ".join(miss))
