"""The record a company with an LEI stands under. British and French holders are filed under their national number (build_uk.py), all others under the LEI itself. A build that names a company by its LEI must ask here:
a link to the LEI's own record of a British or French company leads nowhere and is lost in the packing (found 27 December 2026: 46% of the listed groups' companies)."""
import gzip, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import store, NS, company_bid
def load():   # LEI -> record; use:  of = leibid.load(); of(lei)
    from concurrent.futures import ThreadPoolExecutor
    def one(i):
        d = store.get(f"src/graph/uk-v1/ids/{i:03d}.jl.gz"); out = {}
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if '"LEI:' in line:
                r = json.loads(line); v = r["id"][4:]
                if r["bid"] != company_bid("LEI", v): out[v] = r["bid"]
        return out
    B = {}
    with ThreadPoolExecutor(8) as ex:
        for o in ex.map(one, range(NS)): B.update(o)
    if len(B) < 100_000: raise SystemExit(f"only {len(B)} companies filed under a national number: the list is not whole")
    print("LEI holders filed under a national number", len(B), flush=True); return lambda v: B.get(v) or company_bid("LEI", v)
