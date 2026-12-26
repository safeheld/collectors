"""ustm-v1: every company that owns or filed a trademark in the United States, from the Patent and Trademark Office's own files (US government work, public domain; read from the open copy rebuilt from the official bulk files,
huggingface.co/datasets/illeatmyhat/uspto-trademarks, which names its newest day). Applicants come from every country: some 2.9m American names with the state they are formed in (Delaware among them, whose register is closed), half a
million Chinese ones, and the rest of the world. Kept: name, trading name, former name, state or country, town and ZIP code (American companies), kind of company, first and last filing, how many marks are live today and the newest five.
Left out: people, sole traders, trusts and estates, and names that do not read as a firm's. A company whose marks are all dead is dated history. Outside the United States the name is as the filing writes it: `unresolved` until a register
confirms it (resolve.py). Prints counts only.   Usage: build_ustm.py [test]"""
import collections, csv, io, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import supply_shape; org = supply_shape.is_org
from readkit import *
from firmname import firm; from foreign import bid as foreign_bid
from resolve_us import ST, CODES
import duckdb, itertools, pycountry
R = "https://huggingface.co/datasets/illeatmyhat/uspto-trademarks/resolve/main/"; st = collections.Counter(); ISO = {c.alpha_2 for c in pycountry.countries}; FULL = {v: k.title().replace(" Of ", " of ") for k, v in ST.items() if k != "WASHINGTON D C"}
KIND = {"02": "Partnership", "03": "Corporation", "05": "Joint venture", "09": "Joint stock company", "10": "Limited liability joint stock company", "12": "Foundation", "13": "Limited partnership", "16": "Limited liability company"}
FORMAL = {"03", "09", "10", "11", "12", "13", "16"}; PINYIN = re.compile(r"YOU\s*XIAN\s*(ZE\s*REN\s*)?GONG\s*SI", re.I); GONE = {"AN": "CW", "UK": "GB", "EL": "GR", "SU": "RU", "DD": "DE", "CS": "CZ", "YU": "RS"}
ABOUT = curl(R + "README.md").decode(); as_of = re.search(r"current through:\*\*\s*`(\d{4}-\d\d-\d\d)", ABOUT).group(1); print("the files run to", as_of, flush=True)
if as_of < time.strftime("%Y-%m-%d", time.gmtime(time.time() - 200 * 86400)): raise SystemExit("the copy is more than 200 days old: nothing written")
live = [r["code"] for r in csv.DictReader(io.StringIO(curl(R + "lookups/status_codes.csv").decode())) if r["live_dead_indicator"].startswith("Live")]
if len(live) < 60: raise SystemExit("the list of statuses has changed: nothing written")
def files(t):   # an older copy can leave a part behind: the parts whose rows add up to the number the page states are the ones to read
    out, want = [], int(re.search(rf"\| {t} \| ([\d,]+) \|", ABOUT).group(1).replace(",", ""))
    for i in range(12):
        f = f"/tmp/tm_{t}_{i}.parquet"
        if not (TEST and os.path.exists(f)) and subprocess.run(["curl", "-sSL", "--fail", "--retry", "5", "--retry-delay", "20", "-A", UA, "-o", f, f"{R}data/{t}/data_{i}.parquet"], capture_output=True).returncode: break
        out.append((f, duckdb.connect().execute(f"select count(*) from read_parquet('{f}')").fetchone()[0]))
    for k in range(len(out), 0, -1):
        for pick in itertools.combinations(out, k):
            if sum(n for _, n in pick) == want: print(t, "files", len(pick), "of", len(out), "rows", want, flush=True); return [f for f, _ in pick]
    raise SystemExit(f"{t}: the parts {[n for _, n in out]} do not add up to the {want} rows stated: nothing written")
O, C = files("owner"), files("case_file"); SOME = "and serial_no like '%37'" if TEST else ""
c = duckdb.connect(); c.execute(f"SET memory_limit='{2 if TEST else 10}GB'; SET temp_directory='/tmp/duck'; SET preserve_insertion_order=false")
c.execute(f"create table cf as select serial_no s, filing_dt d, mark_id_char m, status_cd in ({','.join(repr(x) for x in live)}) l from read_parquet({C}) where true {SOME}")
c.execute(f"create table mx as select serial_no s, max(try_cast(own_type_cd as int)) t from read_parquet({O}) where true {SOME} group by 1")
c.execute(f"""create table ow as select o.own_name n, o.own_altn_name a, o.own_entity_cd e, upper(coalesce(o.own_nalty_country_cd,'')) nc, upper(coalesce(o.own_nalty_state_cd,'')) ns, upper(coalesce(o.own_addr_country_cd,'')) ac, upper(coalesce(o.own_addr_state_cd,'')) sa,
  o.own_addr_city t, o.own_addr_postal z, o.serial_no s, coalesce(try_cast(o.own_type_cd as int) = mx.t, false) now from read_parquet({O}) o join mx on mx.s = o.serial_no where o.own_name is not null and o.own_entity_cd not in ('01','04','08','17','18','19') {SOME}"""); c.execute("drop table mx")
st["marks"], st["owner rows"] = c.execute("select count(*) from cf").fetchone()[0], c.execute("select count(*) from ow").fetchone()[0]; print(dict(st), flush=True)
c.execute("""create table g as select trim(regexp_replace(upper(strip_accents(ow.n)), '[^A-Z0-9]+', ' ', 'g')) k, nc, ns, arg_max(ow.n, cf.d) n, arg_max(ow.a, cf.d) a, arg_max(ow.e, cf.d) e,
  arg_max(ac, cf.d) ac, arg_max(sa, cf.d) sa, arg_max(t, cf.d) t, arg_max(z, cf.d) z, arg_max(ow.s, cf.d) s, count(distinct ow.s) marks, count(distinct ow.s) filter (now and cf.l) live, min(cf.d) d0, max(cf.d) d1,
  list(distinct cf.m order by cf.m) filter (now and cf.l and cf.m is not null and length(cf.m) < 60 and cf.d > current_date - interval 12 year) b
  from ow join cf on cf.s = ow.s group by 1,2,3""")
print("names with a place", c.execute("select count(*) from g").fetchone()[0], flush=True)
def place(r):   # country, state of formation
    nc, ns, ac, sa = (GONE.get(r[x], r[x]) if x in ("nc", "ac") else r[x] for x in ("nc", "ns", "ac", "sa"))
    if ns in CODES and nc in ("US", ""): return "US", ns
    if nc in ISO: return nc, None
    if ac in ISO: return ac, None
    return ("US", None) if sa in CODES else (None, None)
def isfirm(nm, e):
    if "," in nm and re.fullmatch(r"[^,\d]+,\s*[^,\d]+(,\s*[^,\d]+)?", nm) and not firm(nm): return False   # "Ramsey, James R"
    w = norm(nm)
    if len(nm) < 4 or not re.search(r"[A-Za-z]{2}", nm) or nm.isdigit() or len(w) == 1 and w[0] in ("CORPORATION", "COMPANY", "LLC", "INC"): return False
    return firm(nm) or org(nm) or bool(PINYIN.search(nm)) or e in FORMAL and len(w) >= 4
W = writer("ustm-v1"); cur = c.execute("select k,nc,ns,n,a,e,ac,sa,t,z,s,marks,live,d0,d1,b from g where k <> '' order by k"); H = [x[0] for x in cur.description]; by = collections.Counter()
def out(L):   # all the rows of one name
    P = collections.OrderedDict()
    for r in L:
        q = place(r)
        if not q[0]: st["no country"] += r["marks"]; continue
        if not isfirm(clean(r["n"]), r["e"]): st["names of people, or not plainly a firm's"] += 1; continue
        P.setdefault(q, []).append(r)
    us = [q for q in P if q[0] == "US" and q[1]]
    if ("US", None) in P and len(us) == 1: P[us[0]] += P.pop(("US", None))   # the state of formation left out in one filing and given in another
    for (cc, f), R_ in P.items():
        r = max(R_, key=lambda x: (x["d1"] is not None, x["d1"] or 0, x["marks"])); nm = clean(r["n"]).strip(' ,"'); n, lv = sum(x["marks"] for x in R_), sum(x["live"] for x in R_); a, b = min((x["d0"] for x in R_ if x["d0"]), default=None), max((x["d1"] for x in R_ if x["d1"]), default=None)
        if nm.isupper() and len(nm) > 60 and nm.count(" ") < 1: st["not a name"] += 1; continue
        alt = clean(next((x["a"] for x in R_ if x["a"]), "")); trade = re.sub(r"^(DBA|D/B/A|TA|T/A|AKA|A/K/A)\s+", "", alt, flags=re.I) if re.match(r"(DBA|D/B/A|TA|T/A|AKA|A/K/A)\s", alt, re.I) else None; was = re.sub(r"^(FKA|F/K/A)\s+", "", alt, flags=re.I) if re.match(r"(FKA|F/K/A)\s", alt, re.I) else None
        home = r["ac"] in ("US", "") and r["sa"] in CODES
        x = company_bid("US-TM-OWNER", f"{' '.join(norm(nm))}|{f or (r['sa'] if home else '')}") if cc == "US" else foreign_bid(cc, None, nm)[0]
        z = re.sub(r"\D", "", r["z"] or "")[:5]; brands = list(dict.fromkeys(clean(m) for y in R_ for m in y["b"] or ()))
        W.put("entities", x, no({"bid": x, "kind": "company", "name": nm, "trading_name": trade if trade and norm(trade) != norm(nm) else None, "former_names": [was] if was and norm(was) != norm(nm) else None, "country": cc,
            "formed_in": FULL.get(f) if f else None, "region": r["sa"] if cc == "US" and home else None, "city": clean(r["t"]).title() or None if home or r["ac"] == cc else None, "postcode": z if cc == "US" and home and len(z) == 5 and z != "00000" else None,
            "legal_form": KIND.get(r["e"]), "identity": None if cc == "US" else "unresolved", "historic": None if lv else True, "status": None if lv or cc != "US" else f"Known on {b}, not confirmed since" if b else None, "us_trademarks": n, "us_trademarks_live": lv or None, "brands": brands[:5] or None,
            "first_seen": str(a) if a else None, "ev": {"src": "us-uspto-trademarks", "as_of": as_of, "url": f"https://tsdr.uspto.gov/#caseNumber={r['s']}&caseSearchType=US_APPLICATION&caseType=DEFAULT&searchType=statusSearch"}}))
        by[cc] += 1; st["companies"] += 1; st["with a live mark today"] += bool(lv); st["American, state of formation known"] += bool(f)
k0, buf = None, []
while True:
    X = cur.fetchmany(50000)
    if not X: break
    for t in X:
        r = dict(zip(H, t))
        if r["k"] != k0 and buf: out(buf); buf = []
        k0 = r["k"]; buf.append(r)
if buf: out(buf)
print("by country", by.most_common(40), flush=True); st.update({f"in {q}": v for q, v in by.most_common(12)})
if not TEST and (st["companies"] < 2_500_000 or by["CN"] < 300_000): raise SystemExit(f"too few companies ({st['companies']}): nothing written")
W.close(dict(st))
