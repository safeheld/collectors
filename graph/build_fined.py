"""fined-v1: companies that a regulator, a prosecutor or a development bank has fined, sued, barred or ordered (src/watchlists/justice.jl.gz, thirty authorities, each entry with its link) and that no register or list we hold knows by name. Until now such an action could be found only where the company was already held; here the authority's own record becomes the company's first record.
Needs src/names/fined/match (smallnews.py match <job> <jobs> fined). Only names of organisations are kept. The action itself is not repeated here: the service attaches it from the list. Prints counts only.   Usage: build_fined.py [test <list.json> <match.jl.gz>...]"""
import collections, gzip, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm
from smallnews import norm_
HOME = {"Reserve Bank of India": "IN", "Japan Financial Services Agency": "JP", "Cyprus Securities and Exchange Commission": "CY", "UK HM Revenue and Customs": "GB", "Hong Kong Securities and Futures Commission": "HK", "Hong Kong Monetary Authority": "HK", "Malta Gaming Authority": "MT", "UK FCA": "GB", "UK Environment Agency": "GB", "FINTRAC, Canada": "CA", "UK Gambling Commission": "GB", "UK Financial Reporting Council": "GB",
        "Spain, National Securities Market Commission": "ES", "Finansinspektionen, Sweden": "SE", "UK Insolvency Service": "GB", "UK Competition and Markets Authority": "GB", "Data Protection Commission, Ireland": "IE", "New York Department of Financial Services": "US", "US Consumer Financial Protection Bureau": "US"}   # the authority acts on firms at work in its own country; for the others (prosecutors, stock market watchdogs, development banks) the country is not stated and stays empty
st = collections.Counter(); by = collections.Counter()
if TEST: L = json.load(open(ARGS[0])); M = [json.loads(x) for f in ARGS[1:] for x in gzip.open(f, "rt") if x.strip()]
else:
    L = [json.loads(x) for x in gzip.decompress(store.get("src/watchlists/justice.jl.gz")).decode().split("\n") if x]; K = [k for k, _ in store.ls("src/names/fined/match/")]
    if len(K) != 10: raise SystemExit(f"the match is not complete: {len(K)} of 10 parts, nothing written")
    M = [json.loads(x) for k in K for x in gzip.decompress(store.get(k)).decode().split("\n") if x]
held = collections.defaultdict(set)
for q, cc, b, nm, bld, reg, shut in M: bld != "fined-v1" and held[q].add(cc)
W = writer("fined-v1"); done = set()
for d, auth, nm, how, what, amt, url, *_ in L:
    st["actions"] += 1; nm = clean(nm); q = norm_(nm); cc = HOME.get(auth)
    if not q or len(nm) < 4 or len(nm) > 160 or not (firm(nm) or is_org(nm)): st["not plainly an organisation's name"] += 1; continue
    if q in held and (not cc or cc in held[q] or "" in held[q]): st["held already"] += 1; continue
    b = company_bid("NAMED-BY-AUTHORITY", f"{cc or ''}|{' '.join(norm(nm))}")
    if b in done: st["named again"] += 1; continue
    done.add(b); by[auth] += 1; W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "country": cc, "identity": "unresolved", "named_by": auth, "first_named": d, "ev": {"src": "authority-actions", "url": url, "publisher": auth, "seen": DAY}}))
st["COMPANIES ADDED"] = len(done)
if not TEST and not 500 < len(done) < 20_000: raise SystemExit(f"not expected: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st)); print(by.most_common())
