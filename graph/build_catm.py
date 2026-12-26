"""catm-v1: every company that applied for or owns a trademark in Canada, from the Canadian Intellectual Property Office's researcher files (Open Government Licence - Canada: business use and passing on allowed, source named;
https://open.canada.ca/data/en/dataset/4bf74760-7ae7-4c83-ace8-b84a3b9aea8d). Newest files: 28 January 2025. Applicants come from every country: Canada, the United States and China first; it adds Chinese firms that never filed in the United States.
Kept: name, country, province, first and last filing, number of marks and of live ones, the newest five marks. Left out: people, and names that do not read as a firm's; the agent; all addresses. Outside Canada the name is as the filing writes it: `unresolved`.
The office's server leaves out one certificate of its chain (RapidSSL TLS RSA CA G1): the reader adds that public certificate and keeps checking the chain. Prints counts only.
Usage: build_catm.py [test] [interested_party.zip application_main.zip]"""
import os, sys, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
from firmname import firm; from foreign import bid as foreign_bid; import supply_shape, duckdb, pycountry, threading, itertools; org = supply_shape.is_org
PAGE = "https://ised-isde.canada.ca/site/canadian-intellectual-property-office/en/canadian-intellectual-property-statistics/trademarks-researcher-datasets-applications-and-registrations-csv-and-txt"; st = collections.Counter(); by = collections.Counter()
T = "/tmp/catm"; os.makedirs(T, exist_ok=True); Z = [a for a in ARGS if a.endswith(".zip")]
if len(Z) == 2: as_of = re.search(r"(\d{4}-\d\d-\d\d)", subprocess.run(["unzip", "-Z1", Z[0]], capture_output=True, text=True).stdout).group(1)
else:
    U = max(re.findall(r'https://[^"]+/TM_CSV_20[\d_]+/TM_interested_party_20[\d-]+\.zip', curl(PAGE).decode())); as_of = re.search(r"(\d{4}-\d\d-\d\d)\.zip", U).group(1); ca = f"{T}/chain.pem"
    subprocess.run(["curl", "-sS", "-o", f"{T}/i.crt", "http://cacerts.rapidssl.com/RapidSSLTLSRSACAG1.crt"], check=True); pem = subprocess.run(["openssl", "x509", "-inform", "DER", "-in", f"{T}/i.crt"], capture_output=True, check=True).stdout
    base = next(p for p in (os.environ.get("CURL_CA_BUNDLE"), "/etc/ssl/certs/ca-certificates.crt") if p and os.path.exists(p)); open(ca, "wb").write(open(base, "rb").read() + b"\n" + pem); Z = []
    for u in (U, U.replace("interested_party", "application_main")):
        f = f"{T}/{'ip' if 'party' in u else 'main'}.zip"; subprocess.run(["curl", "-sSL", "--fail", "--retry", "4", "--cacert", ca, "-A", UA, "-o", f, u], check=True); Z.append(f)
c = duckdb.connect(f"{T}/ca.db"); c.execute(f"SET memory_limit='{900 if TEST else 9000}MB'; SET temp_directory='{T}/duck'; SET preserve_insertion_order=false; SET threads=2")
def load(z, sql):   # the csv is read from inside the zip as it unpacks
    p = f"{T}/pipe"; os.path.exists(p) and os.remove(p); os.mkfifo(p); t = threading.Thread(target=lambda: subprocess.run(f"unzip -p '{z}' > {p}", shell=True)); t.start(); c.execute(sql.replace("FILE", f"read_csv('{p}',all_varchar=true,delim='|',quote='',header=true,ignore_errors=true,strict_mode=false)")); t.join(); os.remove(p)
load(Z[0], "create or replace table p as select #1 a, trim(#4) n, upper(trim(#11)) c, trim(#10) s, #2 t from FILE where #2 in ('1','2','10') and #4 is not null")
load(Z[1], "create or replace table m as select #1 a, any_value(try_cast(#2 as date)) d, any_value(trim(#27)) w, bool_or(#15 is null or trim(#15) = '') l from FILE group by 1")
print("party rows", c.execute("select count(*) from p").fetchone()[0], "marks", c.execute("select count(*) from m").fetchone()[0], "files of", as_of, flush=True)
c.execute("""create or replace table g as select trim(regexp_replace(upper(strip_accents(p.n)), '[^A-Z0-9]+', ' ', 'g')) k, p.c c, arg_max(p.n, m.d) n, arg_max(p.s, m.d) s, count(distinct p.a) marks, count(distinct p.a) filter (m.l and p.t in ('1','10')) live, min(m.d) d0, max(m.d) d1,
  list(distinct m.w) filter (m.l and p.t = '10' and m.w is not null and length(m.w) between 2 and 60 and m.d > current_date - interval 12 year) b from p join m using (a) group by 1, 2""")
PIN = re.compile(r"YOU\s*XIAN\s*(ZE\s*REN\s*)?GONG\s*SI", re.I); FORM = re.compile(r",?\s*\((an?|une?)\s[^)]*(corporation|company|partnership|society|soci[eé]t[eé])[^)]*\)\s*$|,\s*(an?|une?)\s[^,]*(corporation|company|partnership|legal entity|limited liability)[^,]*$", re.I); ISO = {x.alpha_2 for x in pycountry.countries}
W = writer("catm-v1"); cur = c.execute("select k, c, n, s, marks, live, d0, d1, b from g where k <> ''"); seen = set()
while True:
    R = cur.fetchmany(20000)
    if not R: break
    for k, cc, n, s, marks, live, d0, d1, b in R:
        nm = clean(FORM.sub("", clean(n))).strip(' ,"') or clean(n); cc = {"UK": "GB"}.get(cc, cc)
        if cc not in ISO: st["no country"] += 1; continue
        if len(nm) < 3 or not (firm(nm) or org(nm) or PIN.search(nm)): st["people, or not plainly a firm's name"] += 1; continue
        s = clean(s).title() if s and s.lower() != "unknown" else None; x = company_bid("CA-TM-OWNER", f"{' '.join(norm(nm))}|{s or ''}") if cc == "CA" else foreign_bid(cc, None, nm)[0]
        if x in seen: st["the same firm under two spellings"] += 1; continue
        seen.add(x); W.put("entities", x, no({"bid": x, "kind": "company", "name": nm, "country": cc, "region": s if cc in ("CA", "US") else None, "identity": "unresolved", "historic": None if live else True, "ca_trademarks": marks, "ca_trademarks_live": live or None, "brands": sorted(b or [])[:5] or None,
            "first_seen": str(d0) if d0 else None, "last_filed": str(d1) if d1 else None, "ev": {"src": "ca-cipo-trademarks", "as_of": as_of, "seen": DAY, "url": "https://open.canada.ca/data/en/dataset/4bf74760-7ae7-4c83-ace8-b84a3b9aea8d"}}))
        by[cc] += 1; st["companies"] += 1; st["with a live mark"] += bool(live)
print("by country", by.most_common(25), flush=True); st.update({f"in {q}": v for q, v in by.most_common(8)})
if not TEST and (st["companies"] < 350_000 or by["CN"] < 20_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close({**dict(st), "as_of": as_of})
