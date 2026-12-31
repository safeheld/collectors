"""What UK law and accountancy firms do. A limited liability partnership files no trade with Companies House, so KPMG LLP or Linklaters LLP has none on its company record.
Read: the statutory Register of Auditors (Companies Act 2006, section 1239; firm names only), the Legal Aid Agency's directory of providers (Open Government Licence), and Wikidata's law and accounting firms (CC0).
A firm is joined by its Companies House number, or by its whole registered name with the legal form, which only one live company can carry. Saves src/serve/uk_professions.json.gz: company number -> trade, source. No person is read or kept. Prints counts only."""
import collections, gzip, html, io, json, os, re, sys, time, urllib.parse, urllib.request
from multiprocessing import get_context
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import *
UA = {"User-Agent": "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; data@buckinghamcapitalconsulting.co.uk)"}; st = collections.Counter(); W = {}   # whole name -> (trade, source, address)
def get(u, data=None, h={}):
    for t in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(u, data=data, headers={**UA, **h}), timeout=300).read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429) and "qlever" not in u: raise SystemExit(f"refused {e.code}")
            time.sleep(20 * (t + 1))
        except Exception: time.sleep(20 * (t + 1))
    return None
def full(n):
    n = re.sub(r"[^A-Z0-9 ]+", " ", html.unescape(str(n)).upper().replace("&", " AND ").replace("'", "").replace("’", "").replace(".", "")); n = re.sub(r"\bLTD\b", "LIMITED", n); n = re.sub(r"\bLIMITED LIABILITY PARTNERSHIP\b", "LLP", n); return " ".join(n.split())
FORM = re.compile(r"\b(LLP|LIMITED|PLC)$"); AUD, LAW, ACC = "Statutory audit and accountancy firm", "Law firm", "Accountancy firm"
def add(n, trade, src, url):
    k = full(n)
    if FORM.search(k): W.setdefault(k, (trade, src, url)); st[src + ", with a company form"] += 1
    else: st[src + ", no company form"] += 1
for rsb in (2, 3, 6, 1):
    p, seen = 1, 0
    while p < 60:
        b = get(f"https://www.auditregister.org.uk/rsb/rsbdetails?pageNumber={p}&pageSize=100&orderBy=ASC&rsbId={rsb}")
        if not b: break
        t = b.decode("utf-8", "replace"); L = re.findall(r'href="/firm/firmdetails/(\d+)"[^>]*>\s*([^<]+?)\s*</a>', t); n = re.search(r"Displaying\s+[\d,]+\s*-\s*[\d,]+\s+of\s+([\d,]+)", re.sub(r"<[^>]+>", " ", t)); tot = int(n.group(1).replace(",", "")) if n else 0
        for i, nm in L: add(nm, AUD, "uk-audit-register", f"https://www.auditregister.org.uk/firm/firmdetails/{i}")
        time.sleep(4)
        if not L or p * 100 >= tot: break
        p += 1
print("audit register", dict(st), flush=True)
page = "https://www.gov.uk/government/publications/directory-of-legal-aid-providers"; f = re.findall(r'https://assets\.publishing\.service\.gov\.uk/media/[^"\s]+\.xlsx', get(page).decode()); time.sleep(3)
import openpyxl
wb = openpyxl.load_workbook(io.BytesIO(get(f[0])), read_only=True); NFP = set(); N = set()
for s in wb:
    head = None
    for r in s.iter_rows(values_only=True):
        c = [str(x).strip() if x is not None else "" for x in r]
        if head is None:
            if "Provider Name" in c: head = {x: i for i, x in enumerate(c)}
            continue
        n = c[head["Provider Name"]]
        if not n or "mediation" in s.title.lower(): continue
        if "Not For Profit Code" in head and c[head["Not For Profit Code"]].upper().startswith("Y"): NFP.add(full(n)); continue
        N.add(n)
for n in N:
    if full(n) not in NFP: add(n, LAW, "uk-legal-aid", page)
print("legal aid", len(N), "not for profit left out", len(NFP), flush=True)
def q(s):
    b = get("https://qlever.dev/api/wikidata", urllib.parse.urlencode({"query": "PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> " + s, "send": "1000000"}).encode(), {"Accept": "application/sparql-results+json"}); time.sleep(4)
    return json.loads(b)["results"]["bindings"] if b else []
NUM = {}
for lab, trade in (("law firm", LAW), ("accounting firm", ACC), ("accounting network", ACC), ("audit firm", ACC)):
    C = [x["c"]["value"].rsplit("/", 1)[-1] for x in q(f'SELECT DISTINCT ?c WHERE {{ ?c rdfs:label "{lab}"@en . ?i wdt:P31 ?c }}')]
    for c in C[:3]:
        for x in q(f"SELECT DISTINCT ?i ?n ?v WHERE {{ ?i wdt:P31/wdt:P279* wd:{c} . {{ ?i wdt:P17 wd:Q145 }} UNION {{ ?i wdt:P159/wdt:P17 wd:Q145 }} ?i rdfs:label|skos:altLabel ?n . FILTER(lang(?n) = \"en\") OPTIONAL {{ ?i wdt:P2622 ?v }} }}"):
            u = "https://www.wikidata.org/wiki/" + x["i"]["value"].rsplit("/", 1)[-1]; n = x["n"]["value"]; st["wikidata names"] += 1
            if "v" in x: NUM[x["v"]["value"].strip().upper().zfill(8)] = (trade, "wikidata", u)
            k = full(n)
            if len(k) > 5: W.setdefault(k if FORM.search(k) else k + " LLP", (trade, "wikidata", u))
print("wikidata", st["wikidata names"], "with a company number", len(NUM), "names to look for", len(W), flush=True)
def scan(i):
    out = []; d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz")
    for l in gzip.decompress(d).decode().split("\n") if d else []:
        if not l or '"kind":"person"' in l: continue
        e = json.loads(l); k = full(e.get("name") or ""); m = next((x[6:] for x in [e.get("id") or "", *(e.get("ids") or [])] if str(x).startswith("GB-CH:")), None)
        if m and k in W: out.append((k, m, e.get("status")))
    return out
H = collections.defaultdict(list)
with get_context("fork").Pool(4) as p:
    for o in p.imap_unordered(scan, range(NS), chunksize=2):
        for k, m, s in o: H[k].append((m, s))
M = dict(NUM); src = collections.Counter()
for k, L in H.items():
    live = [m for m, s in L if not re.search(r"dissol|liquid|closed|removed", str(s or ""), re.I)]
    if len(live) != 1: st["no single live company of the name"] += 1; continue
    M.setdefault(live[0], W[k])
for v in M.values(): src[v[1]] += 1
print("companies given a trade", len(M), dict(src), "partnerships", sum(m[:2] in ("OC", "SO", "NC") for m in M), dict(st), flush=True)
if len(M) < 1500: raise SystemExit("too few: the last copy stays")
store.put("src/serve/uk_professions.json.gz", gzip.compress(json.dumps({"as_of": time.strftime("%Y-%m-%d"), "m": M}).encode())); print("saved")
