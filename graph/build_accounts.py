"""Filed company accounts into the graph: UK (Companies House), France (INPI), Latvia, Estonia and EU/UK listed companies (ESEF annual
reports, joined on LEI). One link per company: latest figures, the year before, and a standing worked out by the fixed rules in fin.py.
Joined on official numbers only, and only for companies already in the graph. Prints counts only."""
import collections, csv, gzip, io, json, os, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
from fin import link, history
DAY = time.strftime("%Y-%m-%d"); A = {}; LEIS = {}; st = collections.Counter()
def rows(o): 
    d = store.get(o)
    return (json.loads(x) for x in gzip.decompress(d).decode().split("\n") if x) if d else ()
def uk():
    best = {}
    for k, _ in sorted(store.ls("src/fin/uk/")):
        for r in rows(k):
            o = best.get(r["n"]); st["uk_filings"] += 1
            if o is None or (r["d"], len(r["cur"])) >= (o["d"], len(o["cur"])): best[r["n"]] = r
    for n, r in best.items():
        if n.startswith(("SC", "NI", "OC", "SO", "NC")) or n[:1].isdigit() or n[:1].isalpha():
            c = r["cur"]
            for k in ("creditors_within_one_year", "creditors_after_one_year"):
                if k in c: c[k] = abs(c[k])
            A[company_bid("GB-CH", n)] = ({**r, "ccy": r.get("ccy") or "GBP"}, "gb-companies-house-accounts", f"https://find-and-update.company-information.service.gov.uk/company/{n}/filing-history")
def other(cc, src, url):
    for r in rows(f"src/fin/{cc}/latest.jl.gz"):
        s, _, n = r["id"].partition(":"); A[company_bid(s, n)] = (r, src, url + n); st[cc + "_companies"] += 1
def russia():   # the file knows a company by its tax number: the register's own record gives the company
    want = {}
    for k in range(8):
        d = store.get(f"src/fin/ru/part{k}.jl.gz")   # kept as the written line: four million of them opened at once do not fit in the machine
        for x in gzip.decompress(d).decode().split("\n") if d else ():
            if x: want[json.loads(x)["id"]] = x
    for i in range(NS):
        for x in rows(f"src/graph/ru-v1/ids/{i:03d}.jl.gz"):
            r = want.get(x["id"])
            if r: A[x["bid"]] = (r, "ru-fns-accounts", "https://ofdata.ru/open-data"); st["ru_companies"] += 1
def norway():
    for r in rows("src/fin/no/latest.jl.gz"):
        if r.get("cur"): A[company_bid("NO-ORG", r["n"])] = ({**r, "prev": {}}, "no-regnskapsregisteret", f"https://virksomhet.brreg.no/nb/oppslag/enheter/{r['n']}"); st["no_companies"] += 1
def esef():   # listed companies' group accounts: used only where the company has no accounts of its own above
    best = {}
    for f in ("annual", "annual3"):
        d = store.get(f"src/fin/esef/{f}.tsv.gz")
        for r in csv.DictReader(io.StringIO(gzip.decompress(d).decode()), delimiter="\t") if d else ():
            if r["lei"] and r["period_end"]: best.setdefault(r["lei"], {})[r["period_end"]] = r
    def fig(r):
        o = {}
        for k, t in (("equity", "net_assets"), ("ca", "current_assets"), ("cl", "creditors_within_one_year"), ("cash", "cash"), ("rev", "turnover"), ("profit", "profit_after_tax"), ("pbt", "profit_before_tax")):
            try: o[t] = float(r[k])
            except (ValueError, KeyError, TypeError): pass
        return o
    for lei, y in best.items():
        ds = sorted(y, reverse=True); prev = next((d for d in ds[1:] if d[:4] == str(int(ds[0][:4]) - 1)), None)
        LEIS[lei] = {"d": ds[0], "ccy": y[ds[0]]["currency"], "cur": fig(y[ds[0]]), "prev": fig(y[prev]) if prev else {}, "group_accounts": True}
def leis(t):
    b, i = t; out = []
    for r in rows(f"src/graph/{b}/ids/{i:03d}.jl.gz"):
        if r["id"].startswith("LEI:") and r["id"][4:] in LEIS: out.append((r["id"][4:], r["bid"]))
    return out
def known(t):
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = []
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        p = line.find('"bid":"co_'); x = line[p + 7:p + 26]
        if p >= 0 and x in A and '"kind":"company"' in line: out.append(x)
    return out
def stage(builds):   # one country at a time: read, kept only where the company is in the graph, written, and let go before the next is read
    with get_context("fork").Pool(4) as pool: have = {x for res in pool.imap_unordered(known, [(b, i) for b in builds for i in range(NS)]) for x in res}
    for b, (r, src, url) in A.items():
        if b not in have: st["not_in_graph_" + src] += 1; continue
        if isinstance(r, str): r = json.loads(r)
        l = link(b, r, src, url, DAY)
        if not l: st["no_figures"] += 1; continue
        if l["to_date"] < f"{int(DAY[:4]) - 4}": l["standing"], l["flags"] = "not_graded", []; st["too_old_to_grade"] += 1   # figures of years ago are shown with their date and never graded
        if r.get("hist"): l = history(l, r["hist"])
        W.put("links", b, l); st["companies"] += 1; st["companies_" + src] += 1; st["standing_" + l["standing"]] += 1
    if builds[0] in ("uk-v1", "fr-v1"): DONE.update(A)
    print(builds[0], "companies so far", st["companies"], flush=True); A.clear()
if __name__ == "__main__":
    W = Writer("accounts-v1", ["links"]); DONE = set()
    uk(); stage(["uk-v1"])
    for cc, src, url, builds in (("fr", "fr-inpi-accounts", "https://data.inpi.fr/entreprises/", ["fr-v1"]), ("lv", "lv-ur-accounts", "https://info.ur.gov.lv/#/data-search?q=", ["lv-v1"]),
        ("ee", "ee-ariregister-accounts", "https://ariregister.rik.ee/eng/company/", ["ee-v1"]), ("br", "br-cvm-accounts", "https://dados.cvm.gov.br/dataset/cia_aberta-doc-dfp#", [f"br-v1-{k}" for k in range(4)]),
        ("ec", "ec-supercias-accounts", "https://appscvsmovil.supercias.gob.ec/ranking/reporte.html#", ["ecmd-v1"]), ("co", "co-supersociedades-accounts", "https://www.datos.gov.co/d/pfdp-zks5#", ["co-v1"]),
        ("ua", "ua-dsss-accounts", "https://data.gov.ua/dataset/6456ef0c-985c-4bb7-bf9d-16831161b416#", ["ua-v1"]), ("ro", "ro-mfinante-accounts", "https://mfinante.gov.ro/domenii/informatii-contribuabili/persoane-juridice/info-pj-selectie-dupa-cui#", ["ro-v1"])):
        other(cc, src, url); stage(builds)
    norway(); stage(["no-v1"]); russia(); stage(["ru-v1"]); esef()
    with get_context("fork").Pool(4) as pool:
        for res in pool.imap_unordered(leis, [(b, i) for b in ("uk-v1", "fr-v1") for i in range(NS)]):
            for lei, b in res:
                if b not in DONE: A[b] = (LEIS[lei], "esef-annual-report", f"https://filings.xbrl.org/entity/{lei}"); st["listed_joined"] += 1
    stage(["uk-v1", "fr-v1"])
    print("accounts", dict(st), flush=True); W.close(dict(st))
