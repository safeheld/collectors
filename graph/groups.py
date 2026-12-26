"""Which records are the same company: union of the same_as links made on official numbers, plus partial owner records whose
legal name belongs to exactly one registered company in that country. Returns {record id: leading record id}."""
import gzip, json, collections
from core import store, NS, shard
KIDS = collections.Counter()
STRONG = {"lei_registry_number", "country+registration_number", "country+registry_number", "official_id_crossref", "us_legal_name+formation_state", "us_legal_name+zip", "us_legal_name+town+state", "us_legal_name+state_register", "country+legal_name+postcode", "country+exact_legal_name+postcode", "country+unique_legal_name", "icij_same_company", "name+state+town", "only bank of the name in the state", "country+legal_name_unique"}
PLACE = {"place_name+postcode", "place_name+town", "place_full_legal_name"}   # a place of business and the company behind it: the place never leads
STUB = {"country+exact_legal_name_unique", "country+web_domain_name_unique"} | PLACE
BUILDS = ("uk-v1", "uk-hmrc-v1", "resolve-v1", "resolve-people-v1", "resolve-foreign-v1", "resolve-us-v1", "resolve-lei-v1", "resolve-abroad-v1", "es-v1", "sec-v1", "contracts-v1", "usown-v1", "de-v1", "icij-v1", "usx-v1", "charity-v1", "reg3-v1", "mx-psm-v1", "usbank-v1", "resolve-usnum-v1", "resolve-places-v1", "us5500-v1", "itrui-v1")   # the only builds that write same_as
def ahead(keys, n=12):   # the files in order, a dozen fetched at a time: nearly all the time went on waiting for one after another
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(n) as ex:
        for a in range(0, len(keys), n):
            for i, d in enumerate(ex.map(store.get, keys[a:a + n]), a): yield i, d
def load(skip=()):
    par, score, seen, stubs, n = {}, collections.Counter(), set(), [], 0
    def find(x):
        while par.get(x, x) != x: par[x] = par.get(par[x], par[x]); x = par[x]
        return x
    for b in BUILDS:
        if b in skip: continue
        for i, d in ahead([f"src/graph/{b}/links/{j:03d}.jl.gz" for j in range(NS)]):
            if not d: continue
            for line in gzip.decompress(d).decode().split("\n"):
                if b == "uk-v1" and '"type":"ultimate_parent_of"' in line:   # how many companies each group parent stands over: used to rank search results
                    l = json.loads(line)
                    if shard(l["from"]) == i: KIDS[l["from"]] += 1
                    continue
                if '"same_as"' not in line: continue
                try: l = json.loads(line)
                except ValueError: continue
                f, t, m = l.get("from"), l.get("to"), l.get("method")
                if not f or not t or m not in STRONG and m not in STUB: continue
                if m in STUB: stubs.append((f, t, 0 if m in PLACE else 3)); continue
                a, c = find(f), find(t)
                if a != c: par[a] = c
                seen.update((f, t)); n += 1; score[t] += 2 if m in ("lei_registry_number", "country+registration_number") else 1   # the "to" end is the register's own record
    for f, t, w in [x for x in stubs if x[0] not in seen]:   # a name only speaks for a record its number has not already placed: Zurich Insurance Group is not Zurich Insurance Company
        a, c = find(f), find(t)
        if a != c: par[a] = c
        seen.update((f, t)); n += 1; score[t] += w
    g = collections.defaultdict(list)
    for x in seen: g[find(x)].append(x)
    canon = {}
    for ms in g.values():
        lead = max(ms, key=lambda x: (score[x], x))
        for x in ms: canon[x] = lead
    print("groups", len(g), "records", len(canon), "links", n, "largest", [(len(x), canon[x[0]]) for x in sorted(g.values(), key=len, reverse=True)[:12]], flush=True)
    return canon
