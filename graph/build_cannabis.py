"""cannabis-v1: companies licensed to grow, process or sell cannabis in Canada, and the companies above them.
Source: Health Canada, "Licensed cultivators, processors and sellers of cannabis under the Cannabis Act", published on the Open Government Portal under the Open Government Licence - Canada (https://open.canada.ca/data/en/dataset/63c29ff0-ad58-4903-8122-0e90debedef6 : reuse for any lawful purpose, commercial too, with the source named).
"Contains information licensed under the Open Government Licence - Canada." The page's robots file allows it. Kept: the company, its provinces, the kinds of licence and the day of the first. Never kept: client telephone numbers, and any holder whose name reads as a person's.
A holder joins our record of the company by its whole name with its legal form in the same province, or by its number where the name is one ("1234567 Canada Inc."). A parent carries the same fact, saying through which company: from its own yearly report to the US stock exchange supervisor, or from the parent the company states to the global identifier register.
Prints counts only.   Usage: build_cannabis.py [test]"""
import collections, html, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from linekit import *; import gzip, time, foreign, groups
U = "https://www.canada.ca/en/health-canada/services/drugs-medication/cannabis/industry-licensees-applicants/licensed-cultivators-processors-sellers.html"
st = collections.Counter(); T = lambda s: clean(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<sup>.*?</sup>", "", s, flags=re.S))))
KEEP = "src/lines/ca-cannabis-licences.html.gz"; old = store.stored(KEEP) if store.get(KEEP) else None; t = ""   # the page is asked for once a week at most; what was read is kept in our own closed storage
if old and (time.time() - time.mktime(time.strptime(old[:10], "%Y-%m-%d"))) < 6 * 86400: t = gzip.decompress(store.get(KEEP)).decode("utf-8", "replace"); SEEN = old[:10]
else:
    for n in range(4):   # its connections often break off; an answer that refuses (401, 403, 429) ends it at once
        r = subprocess.run(["curl", "-sSL", "-m", "180", "-A", "Buckingham-Intelligence/1.0", "-w", "\n%{http_code}", U], capture_output=True); code = r.stdout[-3:].decode("ascii", "replace"); print("asked", n + 1, "answer", code, "curl", r.returncode, "bytes", len(r.stdout), flush=True)
        if code in ("401", "403", "429"): raise SystemExit("the site refuses: stopped for good, nothing written")
        if r.returncode == 0 and code == "200" and len(r.stdout) > 200_000: t = r.stdout[:-4].decode("utf-8", "replace"); SEEN = DAY; store.put(KEEP, gzip.compress(t.encode())); break
        time.sleep(45 * (n + 1))
if not t: raise SystemExit("not reachable: nothing written")
tab = max(re.findall(r"<table.*?</table>", t, re.S), key=len); H = {}
if [T(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", tab, re.S)][:3] != ["Licence holder", "Province / territory", "Licence(s)"]: raise SystemExit("the table has changed: nothing written")
ALT, ENDED = {}, collections.defaultdict(list)
for row in re.findall(r"<tr[^>]*>(.*?)</tr>", tab, re.S)[1:]:
    c = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
    if len(c) < 3: st["lines without cells"] += 1; continue
    st["licence lines"] += 1; nm = T(c[0]); nm = clean(re.sub(r"\(\s*(?:\d+\s*(?:st|nd|rd|th)?|first|second|third|fourth|fifth)?\s*(?:site|location)s?[^)]*\)", " ", nm, flags=re.I)); full = nm; nm = clean(re.split(r"(?i)\s+(?:o/a|d/b/a|d\.\s?b\.\s?a\.?|dba|doing business as|operating as|carrying on business as)\s+|\s*\(\s*(?:o/a|d\.?b\.?a\.?|operating as|formerly|previously)", nm)[0]).strip(" ,;*")
    p = PROVINCES.get(" ".join(norm(T(c[1])))) or T(c[1]).upper()[:2]; K = [T(x).lower() for x in re.findall(r"<li[^>]*>(.*?)</li>", c[2], re.S)] or [T(c[2]).lower()]; d = next((m[1] for m in [re.search(r"(20\d\d-\d\d-\d\d)", T(x)) for x in c[3:]] if m), None)
    if not key(nm): continue
    two = [x for x in re.split(r"\s+/\s+|(?<=\.)/(?=[A-Z])", nm) if len(key(x).split()) > 1]   # one company under its French and its English name
    if len(two) > 1: nm = two[0]; ALT[key(nm)] = {key(x) for x in two[1:]}; st["a French and an English name"] += 1
    gone = next((w for w in ("revoked", "expired", "suspended", "cancelled", "surrendered") if any(w in x for x in K)), None)   # the page keeps lines of licences that have ended: they are not licences
    if gone: st["lines marked " + gone] += 1; ENDED[key(nm)].append((gone, p, nm)); continue
    K = [{"topicals": "topical"}.get(x, x) for x in (re.sub(r"\s*-\s*", "-", x) for x in K)]
    o = H.setdefault(key(nm), {"n": nm, "p": collections.Counter(), "k": collections.Counter(), "d": [], "sites": 0}); o["p"][p] += 1; o["k"].update(x for x in K if x); o["sites"] += 1; d and o["d"].append(d)
st["licence holders"] = len(H); st["companies whose only licence has ended or is suspended: not given the fact"] = len(set(ENDED) - set(H)); print(dict(st), "kinds", len({k for o in H.values() for k in o["k"]}), "provinces", sorted({p for o in H.values() for p in o["p"]}), flush=True)
if st["licence lines"] < 500 or len(H) < 400: raise SystemExit("too few licences read: nothing written")
C = candidates({k: {"CA"} for k in {*H, *(a for k in H for a in ALT.get(k, ()))}}, ("uk-v1", "sec-v1", "ca-v1", "ghgreg-v1", "cagrants-v1", "contracts-v1")); canon = groups.load(); lead = lambda b: canon.get(b, b); JOIN, IDS = {}, {}
for k in H: C[k] = [x for a in (k, *ALT.get(k, ())) for x in C.get(a, [])]
for k, o in H.items():
    m = re.match(r"(\d{6,8}) CANADA (?:INC|LTD|CORP|LTEE)$", k); n = [x for x in C.get(k, []) if m and f"CA-CORP:{m[1]}" in x[5] and not x[4]]
    if n: JOIN[k] = [(n[0][1], "official_id")]; st["join: the name is the company's number"] += 1
    else: JOIN[k] = choose(C.get(k, []), "CA", o["p"], lead, st)
    if JOIN[k]: st["HOLDERS JOINED"] += 1; IDS[k] = {i for x in C[k] if any(lead(x[1]) == lead(b) for b, _ in JOIN[k]) for i in x[5]}
checked(IDS, st, C)
W = writer("cannabis-v1"); ev = {"src": "ca-health-cannabis-licences", "seen": SEEN, "url": U}; done = set(); say = lambda o: [x for x, _ in o["k"].most_common()]
def fact(b, conf, method, **k):
    for z in {b, lead(b)}: link(W, {"from": z, "to": z, "type": "event", "event": "licensed_activity", "activity": "cannabis", "authority": "Health Canada", "status": "licensed", "basis": "source_states", "conf": conf, "method": method, "ev": ev, **k})
for k, o in H.items():
    own = {"licences": sum(o["k"].values()), "kinds": say(o), "sites_licensed": o["sites"], "provinces": sorted(o["p"]), "from_date": min(o["d"]) if o["d"] else None, "as_of": SEEN}
    if JOIN[k]:
        for b, how in JOIN[k]: fact(b, 1.0 if how == "official_id" else .93, how, **own); done.add(lead(b))
        continue
    if not is_org(o["n"]) and 2 <= len(k.split()) <= 3: st["holder's name reads as a person's: left out"] += 1; continue
    b = foreign.bid("CA", None, o["n"])[0]; W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "country": "CA", "region": sorted(o["p"])[0] if len(o["p"]) == 1 else None, "identity": "unresolved", "ev": ev})); fact(b, .9, "named_by_the_source", **own); st["holders kept on a record of their own"] += 1
# the companies above them
S, by = exhibits(); P = parents(H, S, by, None); UP = collections.defaultdict(dict)
for k, F in P.items():
    fed = any("CA-CORP" in x[2] for x in C.get(k, []) if any(lead(x[1]) == lead(b) for b, _ in JOIN[k]))
    for c, (r, pc, cc, z) in F.items():
        if cc != "CA": continue
        if not (z in H[k]["p"] or z == "Canada" and fed): st["named in a yearly report, province not agreeing: left apart"] += 1; continue
        UP[company_bid("SEC-CIK", c)][k] = (r["url"], r["date"], pc, .93, "annual_report_subsidiary_list"); st["holders under a company that files in the United States"] += 1
G = above({x[1] for k in JOIN for x in C.get(k, []) if any(lead(x[1]) == lead(b) for b, _ in JOIN[k])})
for k in JOIN:
    for x in C.get(k, []):
        if any(lead(x[1]) == lead(b) for b, _ in JOIN[k]):
            for p, how in G.get(x[1], {}).items():
                if lead(p) not in {lead(b) for b, _ in JOIN[k]}: UP[p].setdefault(k, (None, None, None, .75 if how == "wikidata_parent" else .93, how)); st["parent held in our graph: " + how] += 1
N = names_of(set(UP) | {lead(p) for p in UP}); MK = traded() | {y for X_ in C.values() for x in X_ if x[6] for y in (x[1], lead(x[1]))}; GR = collections.defaultdict(list); lst = set()
for p, K in UP.items():
    KK = sorted(K, key=lambda k: -sum(H[k]["k"].values())); names = [H[k]["n"] for k in KK]; q = next((v for v in K.values() if v[0]), None)
    if lead(p) in {lead(b) for k in K for b, _ in JOIN[k]}: continue
    fact(p, min(v[3] for v in K.values()), q[4] if q else next(iter(K.values()))[4], licences=sum(sum(H[k]["k"].values()) for k in K), kinds=[f"through {n}" for n in names], through=names, through_ids=[JOIN[k][0][0] for k in KK if JOIN[k]] or None, held_by="companies it owns", parent_source=no({"url": q[0], "as_of": q[1]}) if q else None, as_of=SEEN); st["PARENTS given the fact"] += 1
    if (N.get(p) or [0, 0])[1] or (N.get(lead(p)) or [0, 0])[1] or p in MK or lead(p) in MK: st["LISTED PARENTS given the fact"] += 1; lst.add(lead(p))
st["listed companies that hold a licence themselves"] = len({lead(x[1]) for k in JOIN for x in C.get(k, []) if any(lead(x[1]) == lead(b) for b, _ in JOIN[k]) and (x[6] or x[1] in MK or lead(x[1]) in MK)})
asked_filers(S, by, H)
asked({k: ("holds it itself" if JOIN.get(k) else "on the list, on a record of its own") for k in H}, {key((N.get(p) or [""])[0]): len(K) for p, K in UP.items()})
print(dict(st), flush=True); W.close(dict(st))
