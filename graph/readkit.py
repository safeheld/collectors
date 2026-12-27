"""Shared by the readers of owners and directors: small helpers over core.py, and a trial writer. Add the word `test` to a reader's command and nothing is written: counts and three rows of each kind, people's names masked."""
import collections, csv, io, json, os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import core
from core import company_bid, person_bid, shard, norm, NS
store = core.store; csv.field_size_limit(10**8)
TEST = "test" in sys.argv[1:]; ARGS = [a for a in sys.argv[1:] if a != "test"]; UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; DAY = time.strftime("%Y-%m-%d", time.gmtime())
clean = lambda x: " ".join(str(x or "").split())
no = lambda d: {k: v for k, v in d.items() if v not in (None, "", [])}
ORG = re.compile(r"\b(LLC|L L C|LLP|LP|L P|INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|TRUST|TRUSTEES?|HOLDINGS?|GROUP|PARTNERS(HIP)?|ASSOCIAT(ES|ION)|FOUNDATION|BANK|CHURCH|FUND|ENTERPRISES?|SERVICES?|PROPERTIES|INVESTMENTS?|"
                 r"MANAGEMENT|CAPITAL|VENTURES?|PLLC|PC|P C|PA|P A|ESTATE OF|CITY OF|COUNTY OF|STATE OF|UNIVERSITY|HOSPITAL|CLUB|SOCIETY|AUTHORITY|DISTRICT|COOPERATIVE|UNION|SYSTEMS?|SOLUTIONS|RESTAURANTS?|STORES?|USA|AMERICA|INTERNATIONAL|GLOBAL|NATIONAL)\b")
def is_org(name): return bool(ORG.search(" ".join(norm(name)))) or not re.search(r"[A-Za-z]{2}", name or "")   # a name that is an organisation's, not a person's
def iso(s):
    s = clean(s); m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m: return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"   # month first, as North American files write it
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", s); return m.group(0) if m else None
class Trial:
    def __init__(self, root, kinds): self.root, self.counts, self.keep = root, collections.Counter(), collections.defaultdict(list)
    def put(self, kind, bid, rec):
        self.counts[kind] += 1; k = f"{kind}/{rec.get('kind') or rec.get('type') or 'id'}"
        if kind != "ids" and len(self.keep[k]) < 3 and rec not in self.keep[k]: self.keep[k].append(rec)
    def close(self, meta):
        print("TRIAL", self.root, "nothing written. counts:", dict(self.counts)); print(json.dumps(meta, ensure_ascii=False))
        for k in sorted(self.keep):
            for r in self.keep[k]: r = dict(r); r.update({k: " ".join(w[:1] + "***" for w in str(r[k]).split()) for k in ("name", "name_local", "name_en", "names") if r.get(k)} if r.get("kind") == "person" or r.get("one_person") else {}); print("  row", k, json.dumps(r, ensure_ascii=False)[:420])
def writer(root): return (Trial if TEST else core.Writer)(root, ["entities", "ids", "links"])
def link(W, l):   # kept under both ends
    l = no(l); W.put("links", l["to"], l)
    if shard(l["from"]) != shard(l["to"]): W.put("links", l["from"], l)
def curl_lines(url, encoding="utf-8", timeout=3600):   # a remote file's lines as they arrive
    p = subprocess.Popen(["curl", "-sSL", "--fail", "--max-time", str(timeout), "-A", UA, url], stdout=subprocess.PIPE, bufsize=1 << 20); yield from io.TextIOWrapper(p.stdout, encoding, errors="replace", newline=""); p.wait()
    if p.returncode: raise SystemExit(f"not reachable ({p.returncode}), nothing written: {url[:120]}")
def curl(url, timeout=900, to=None):
    for t in range(5):
        r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", str(timeout), "-A", UA, *(["-o", to] if to else []), url], capture_output=True)
        if r.returncode == 0: return r.stdout
        time.sleep(5 * (t + 1))
    raise SystemExit("not reachable, nothing written: " + url[:120])
def person_name(last_first):   # "DOE, JANE Q" -> "Jane Q Doe"
    a, _, b = clean(last_first).partition(","); n = clean(f"{b} {a}") if b.strip() else clean(a); return n.title() if n.isupper() or n.islower() else n
def socrata(domain, dataset, page=50000, limit=None, where=None):   # every row of an open-data table, page by page in a fixed order
    off = 0
    while True:
        rows = list(csv.DictReader(io.StringIO(curl(f"https://{domain}/resource/{dataset}.csv?$limit={page}&$offset={off}&$order=:id" + (f"&$where={where}" if where else "")).decode("utf-8-sig", "replace"))))
        yield from rows; off += len(rows)
        if len(rows) < page or (limit and off >= limit): return
