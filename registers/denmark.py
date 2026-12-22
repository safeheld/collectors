"""Danish annual reports, from the Danish Business Authority's open distribution of filed accounts (no login needed): for every company the
latest report's name, number, address, figures for two years, directors, auditor and the companies it holds shares in.
Usage: denmark.py index | denmark.py read PART PARTS. Prints counts only."""
import collections, datetime, gzip, json, os, re, subprocess, sys, time, urllib.request, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk"; B = "http://distribution.virk.dk/offentliggoerelser/_search"; st = collections.Counter()
def ask(body, tries=6):
    for t in range(tries):
        r = subprocess.run(["curl", "-sS", "--compressed", "--max-time", "180", "-A", UA, "-X", "POST", "-H", "content-type: application/json", "-d", json.dumps(body), B], capture_output=True)
        try:
            h = json.loads(r.stdout)["hits"]; n = h["total"]; return (n if isinstance(n, int) else n["value"]), h["hits"]
        except Exception: err = (r.stdout or r.stderr)[:200]; time.sleep(5 * (t + 1))
    raise SystemExit(f"index not available: {err}")
def index():
    best = {}; PAGE = 2500
    def window(a, b):
        n, H = ask({"size": PAGE, "_source": ["cvrNummer", "offentliggoerelsesTidspunkt", "regnskab.regnskabsperiode", "dokumenter"], "query": {"range": {"offentliggoerelsesTidspunkt": {"gte": a.isoformat(timespec="milliseconds") + "Z", "lt": b.isoformat(timespec="milliseconds") + "Z"}}}})
        if n > PAGE and (b - a).total_seconds() > 60: m = a + (b - a) / 2; return window(a, m) + window(m, b)
        if n > PAGE: st["left_out_of_a_full_minute"] += n - PAGE
        out = []
        for x in H:
            s = x["_source"]; u = next((d.get("dokumentUrl") for d in s.get("dokumenter") or [] if d.get("dokumentMimeType") == "application/xml" and d.get("dokumentType") == "AARSRAPPORT"), None); p = ((s.get("regnskab") or {}).get("regnskabsperiode") or {}).get("slutDato") or ""
            if s.get("cvrNummer"): out.append((f"{int(s['cvrNummer']):08d}", p, s.get("offentliggoerelsesTidspunkt") or "", u))
        return out
    d0 = datetime.datetime(2025, 1, 1); days = [d0 + datetime.timedelta(days=i) for i in range((datetime.datetime.utcnow() - d0).days + 1)]
    with ThreadPoolExecutor(3) as ex:
        for i, L in enumerate(ex.map(lambda d: window(d, d + datetime.timedelta(days=1)), days)):
            for c, p, t, u in L:
                st["filings"] += 1; st["without_machine_readable_report"] += not u
                if u and (c not in best or (p, t) > best[c][:2]): best[c] = (p, t, u)
            if i % 60 == 59: print(days[i].date(), dict(st), "companies", len(best), flush=True)
    store.put("src/reg/dk/index.jl.gz", gzip.compress("\n".join(json.dumps([c, *v]) for c, v in sorted(best.items())).encode())); print("index", dict(st), "companies", len(best), flush=True)
FIG = {"Equity": "net_assets", "Assets": "total_assets", "CurrentAssets": "current_assets", "CashAndCashEquivalents": "cash", "ShorttermReceivables": "debtors", "Inventories": "stock", "NoncurrentAssets": "fixed_assets", "ShorttermLiabilitiesOtherThanProvisions": "creditors_within_one_year",
       "LongtermLiabilitiesOtherThanProvisions": "creditors_after_one_year", "Revenue": "turnover", "ProfitLossFromOrdinaryActivitiesBeforeTax": "profit_before_tax", "ProfitLoss": "profit_after_tax", "AverageNumberOfEmployees": "employees"}
ONE = {"NameOfReportingEntity": "name", "IdentificationNumberCvrOfReportingEntity": "cvr", "AddressOfReportingEntityStreetName": "street", "AddressOfReportingEntityStreetBuildingIdentifier": "house", "AddressOfReportingEntityPostCodeIdentifier": "postcode", "AddressOfReportingEntityDistrictName": "city", "RegisteredOfficeOfReportingEntity": "office",
       "DateOfFoundationOfReportingEntity": "founded", "ReportingPeriodStartDate": "start", "ReportingPeriodEndDate": "end", "PredingReportingPeriodEndDate": "pend", "PrecedingReportingPeriodEndDate": "pend", "NameOfAuditFirm": "auditor", "IdentificationNumberCvrOfAuditFirm": "auditor_cvr", "DescriptionOfPrimaryActivitiesOfEntity": "activity", "ClassOfReportingEntity": "size_class"}
PEOPLE = {"NameAndSurnameOfMemberOfExecutiveBoard": "x", "NameAndSurnameOfMemberOfSupervisoryBoard": "s"}
REL = {"RelatedEntityName": "n", "RelatedEntityRegisteredOffice": "o", "ShareHeldByEntityOrConsolidatedEnterprisesInRelatedEntity": "p", "IdentificationNumberCvrOfRelatedEntity": "c"}
loc = lambda t: t.rsplit("}", 1)[-1]
def parse(b):
    root = ET.fromstring(b); ctx, unit, r, rel, F = {}, {}, {"x": [], "s": []}, collections.defaultdict(dict), []
    for e in root:
        n = loc(e.tag)
        if n == "context":
            q = {"d": {}}
            for v in e.iter():
                k = loc(v.tag)
                if k in ("startDate", "endDate", "instant"): q[k] = (v.text or "").strip()[:10]
                elif k == "explicitMember": q["d"][(v.get("dimension") or "").split(":")[-1]] = (v.text or "").split(":")[-1].strip()
                elif k == "typedMember": q["d"][(v.get("dimension") or "").split(":")[-1]] = " ".join("".join(v.itertext()).split())
            ctx[e.get("id")] = q
        elif n == "unit": unit[e.get("id")] = " ".join((v.text or "") for v in e.iter() if loc(v.tag) == "measure")
        elif e.get("contextRef"): F.append((n, e.get("contextRef"), e.get("unitRef"), " ".join("".join(e.itertext()).split()), e.get("decimals")))
    for n, c, u, t, _ in F:
        if n in ONE and t: r.setdefault(ONE[n], t[:300])
        elif n in PEOPLE and t: (t in r[PEOPLE[n]]) or r[PEOPLE[n]].append(t[:90])
        elif n in REL and t: D = (ctx.get(c) or {}).get("d") or {}; k = tuple(sorted(D.items())); k and rel[k].__setitem__(REL[n], t[:160])
        elif n == "DisclosureOfUncertaintiesRelatingToGoingConcern" and re.search(r"(?i)væsentlig(e)? usikkerhed|betydelig tvivl|material uncertainty|significant doubt", t) and not re.search(r"(?i)\b(ingen|ikke|no|not)\b[^.]{0,60}(usikkerhed|tvivl|uncertaint|doubt)", t): r["doubt"] = True
    end, pend, start = r.get("end"), r.get("pend"), r.get("start"); cur, prev, ccy = {}, {}, None
    for n, c, u, t, _ in F:
        if n not in FIG: continue
        q = ctx.get(c) or {"d": {}}
        if any(not (k == "ConsolidatedSoloDimension" and "Solo" in v) for k, v in q["d"].items()): continue   # the company's own total, not one line or its group
        at = q.get("instant") or q.get("endDate")
        try: v = float(t.replace(",", ""))
        except ValueError: continue
        if at == end and (q.get("instant") or q.get("startDate") == start): cur.setdefault(FIG[n], v)
        elif at == pend: prev.setdefault(FIG[n], v)
        if u and "iso4217" in (unit.get(u) or ""): ccy = ccy or unit[u].split(":")[-1]
    r.update({"cur": cur, "prev": prev, "ccy": ccy or "DKK", "rel": [{**v, "t": next((m for d, m in k if d == "TypeOfRelatedEntityDimension"), None)} for k, v in rel.items() if v.get("n")][:60]}); return {k: v for k, v in r.items() if v}
def read(part, parts):
    L = [json.loads(x) for x in gzip.decompress(store.get("src/reg/dk/index.jl.gz")).decode().split("\n") if x]; L = [x for x in L if int(x[0]) % parts == part]; o = f"src/reg/dk/part-{part}.jl.gz"
    b = store.get(o); old = {j["cvr"]: j for j in (json.loads(x) for x in gzip.decompress(b).decode().split("\n") if x)} if b else {}; T0 = time.time()
    todo = [x for x in L if (old.get(x[0]) or {}).get("url") != x[3]]; print("companies", len(L), "held", len(old), "to read", len(todo), flush=True)
    def one(x):
        for t in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(x[3], headers={"User-Agent": UA, "Accept-Encoding": "gzip"}), timeout=60) as r: b = r.read()
                if b[:2] == b"\x1f\x8b": b = gzip.decompress(b)
                j = parse(b); j["cvr"] = x[0]; j["url"] = x[3]; j["filed"] = x[2][:10]; j.setdefault("end", x[1]); return j
            except ET.ParseError: return "unreadable"
            except Exception as e: err = type(e).__name__; time.sleep(2 * (t + 1))
        return err
    def save(): store.put(o, gzip.compress("\n".join(json.dumps(j, ensure_ascii=False, separators=(",", ":")) for j in old.values()).encode()))
    with ThreadPoolExecutor(8) as ex:
        for i in range(0, len(todo), 4000):
            for j in ex.map(one, todo[i:i + 4000]):
                if isinstance(j, dict): old[j["cvr"]] = j; st["read"] += 1
                else: st[j] += 1
            print(i + 4000, dict(st), round(time.time() - T0), "s", flush=True)
            if i % 20000 == 16000: save()
            if time.time() - T0 > 5 * 3600: print("time is up: the next run goes on from here", flush=True); break
    save(); k = collections.Counter(q for j in old.values() for q in j if j[q]); print("denmark part", part, "companies", len(old), "with", dict(k), "figures", sum(1 for j in old.values() if j.get("cur")), "holdings", sum(len(j.get("rel") or []) for j in old.values()), flush=True)
if __name__ == "__main__": index() if sys.argv[1] == "index" else read(int(sys.argv[2]), int(sys.argv[3]))
