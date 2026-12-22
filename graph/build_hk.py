"""Hong Kong: every company formed or registered since January 2017 and every change of name since then, from the Companies Registry's
own weekly lists (data.gov.hk open data). Each list is read once and kept; later runs read only the new weeks. A company is keyed by its
registration number: the CR number before 27 December 2023, the business registration number since. Prints counts only."""
import collections, csv, gzip, io, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import xlrd
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; DAY = time.strftime("%Y-%m-%d"); st = collections.Counter()
def get(u, t=180):
    r = subprocess.run(["curl", "-sSgLf", "--compressed", "--retry", "4", "--retry-all-errors", "--retry-delay", "5", "--max-time", str(t), "-A", UA, u], capture_output=True)
    return r.stdout if not r.returncode else None
files = {}
for y in range(17, 41, 2):
    b = get(f"https://data.gov.hk/en-data/api/3/action/package_show?id=hk-cr-crdata-list-newly-registered-companies-{y}{y + 1}")
    for r in ((json.loads(b).get("result") or {}).get("resources", []) if b else []):
        u = r.get("url") or ""; m = re.search(r"/([^/]+)\.(csv|xls)$", u)
        n = re.sub(r"[^A-Za-z0-9_-]+", "-", m.group(1)) if m else None
        if n and (n not in files or m.group(2) == "csv"): files[n] = u
have = {k.split("/")[-1][:-3] for k, _ in store.ls("src/reg-files/hk/")}; print("lists published", len(files), "held", len(have), flush=True)
def table(u, b):
    if u.endswith(".csv"):
        for enc in ("utf-8-sig", "utf-16", "big5hkscs"):
            try: return [r for r in csv.reader(io.StringIO(b.decode(enc)))]
            except UnicodeError: pass
        return []
    s = xlrd.open_workbook(file_contents=b, logfile=open(os.devnull, "w")).sheet_by_index(0)
    return [[(str(int(c.value)) if c.ctype == 2 and c.value == int(c.value) else "%02d-%02d-%04d" % xlrd.xldate_as_tuple(c.value, 0)[2::-1] if c.ctype == 3 else str(c.value)).strip() for c in s.row(i)] for i in range(s.nrows)]
def fetch(n):
    b = get(files[n].replace("&", "%26") if "%26" not in files[n] else files[n]) or get(files[n]); time.sleep(0.3)
    if not b: return n, None
    try: T = table(files[n], b)
    except Exception as e: return n, type(e).__name__
    store.put(f"src/reg-files/hk/{n}.gz", gzip.compress(json.dumps(T, ensure_ascii=False).encode())); return n, len(T)
with ThreadPoolExecutor(4) as ex:
    for n, k in ex.map(fetch, sorted(set(files) - have)): st["lists_read" if isinstance(k, int) else "lists_failed"] += 1; (isinstance(k, int) or print("not read", n, k, flush=True))
def d(x):
    m = re.match(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", x or ""); return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else None
co, heads = {}, collections.Counter()
week = lambda n: re.search(r"(\d{8})$", n).group(1) if re.search(r"(\d{8})$", n) else "0"
for n in sorted({k.split("/")[-1][:-3] for k, _ in store.ls("src/reg-files/hk/")}, key=week):
    foreign = "063F" in n; w = week(n); got = 0
    for r in json.loads(gzip.decompress(store.get(f"src/reg-files/hk/{n}.gz"))):
        r = [x.strip() for x in r]
        if len(r) < 5 or not re.fullmatch(r"\d+(\.0)?", r[0]):
            if len(r) >= 5 and any(r): heads[" | ".join(r)[:160]] += 1
            continue
        num = r[3].replace(" ", "").upper(); num = re.sub(r"\.0$", "", num)
        if not re.fullmatch(r"[A-Z]{0,2}\d{4,8}", num): st["row_without_number"] += 1; continue
        f = foreign or num.startswith("F"); sch = "HK-BR" if len(re.sub(r"\D", "", num)) == 8 and not num.startswith("F") else "HK-CR"
        if sch == "HK-CR" and num.isdigit(): num = num.zfill(7)
        en, zh = " ".join(r[1].split()), "".join(r[2].split()) if not foreign else ""
        if not (en or zh): st["row_without_name"] += 1; continue
        x = co.setdefault((sch, num), {"names": [], "f": f}); got += 1
        if (en, zh) not in x["names"]: x["names"].append((en, zh))
        x["formed"] = x.get("formed") or d(r[4]); x["week"] = w
        if len(r) > 5 and d(r[5]): x["changed"] = d(r[5]); st["name_changes"] += 1
    st["lists"] += 1; st["rows"] += got
print("columns", heads.most_common(12), flush=True)
W = Writer("hk-v1", ["entities", "ids"])
for (sch, num), x in co.items():
    en, zh = x["names"][-1]; b = company_bid(sch, num); old = [a or c for a, c in x["names"][:-1] if (a or c) != (en or zh)]
    e = {"bid": b, "kind": "company", "name": en or zh, "name_local": zh if en else None, "ids": [f"{sch}:{num}"], "country": "HK", "legal_form": "Company formed abroad and registered in Hong Kong" if x["f"] else "Hong Kong company",
         "founded": None if x["f"] else x.get("formed"), "registered": x.get("formed") if x["f"] else None, "name_changed": x.get("changed"), "former_names": old or None, "ev": {"src": "hk-cr", "seen": f"{x['week'][:4]}-{x['week'][4:6]}-{x['week'][6:]}"}}
    W.put("entities", b, {k: v for k, v in e.items() if v}); W.put("ids", b, {"id": f"{sch}:{num}", "bid": b, "method": "official_id"}); st["companies"] += 1; st["foreign" if x["f"] else "local"] += 1; st[sch] += 1; st["with_former_name"] += bool(old)
print("hk", dict(st), flush=True); W.close(dict(st))
