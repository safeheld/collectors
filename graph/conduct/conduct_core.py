"""Shared by the conduct readers in this folder (Python standard library only). One record = one row in the house shape of registers/regulator_actions.py:
[date, authority, name as printed, what happened, subject, amount, link, title, currency, parties in the matter, country, end date] plus a 13th field the house rows do not have yet:
{"kind": company | person | unknown, "id": official number in the house scheme (BR-CNPJ:..., CZ-ICO:..., EE-REG:..., LEI:...), "ref": the source's own record number, "region", "city", "list": source code}.
The official number is what lets a record be attached to the right company with method official_id instead of by name.
Nothing is uploaded: rows go to ../out/<code>.jl.gz in this folder only. Never kept: home addresses, dates of birth, personal identity or tax numbers. Prints counts only (SHOW=3 prints three company rows for a test report)."""
import collections, gzip, json, os, re, sys, time, urllib.request
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "out"); RAW = os.path.join(HERE, "..", "raw")
LIMIT = int(os.environ.get("LIMIT") or 0)   # LIMIT=2000 reads a sample only; the floor is then not applied


def get(url, data=None, headers=None, timeout=300, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})}), timeout=timeout) as r: return r.read()
        except Exception as e:
            if k == tries - 1: raise
            print("again", type(e).__name__, flush=True); time.sleep(5 * (k + 1))


def fetch(url, name, **kw):
    """The file at url, kept in raw/ so a second run does not fetch it again; a path given on the command line is used instead."""
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]): return sys.argv[1]
    os.makedirs(RAW, exist_ok=True); p = os.path.join(RAW, name)
    if not os.path.exists(p) or os.path.getsize(p) == 0: open(p, "wb").write(get(url, **kw))
    return p


def clean(s): return re.sub(r"\s+", " ", str(s or "")).strip()
def digits(s): return re.sub(r"\D", "", str(s or ""))
def day(s):
    """2026-12-25, 25/12/2026, 25.12.2026, 20261225 -> 2026-12-25; anything else -> None."""
    s = clean(s)[:10]
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s) or re.match(r"(\d{4})(\d{2})(\d{2})$", s)
    if m: y, mo, d = m.groups()
    else:
        m = re.match(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", s)
        if not m: return None
        d, mo, y = m.groups()
    return f"{y}-{int(mo):02d}-{int(d):02d}" if 1900 < int(y) < 2100 and 1 <= int(mo) <= 12 and 1 <= int(d) <= 31 else None
def money(s, comma_decimal=False):
    s = clean(s)
    if comma_decimal: s = s.replace(".", "").replace(",", ".")
    s = re.sub(r"[^\d.]", "", s)
    try: v = float(s)
    except ValueError: return None
    return (int(v) if v == int(v) else round(v, 2)) if v > 0 else None
ORG = re.compile(r"\b(ltd|limited|llc|l\.l\.c|inc|incorporated|corp|corporation|company|co|plc|llp|lp|gmbh|ag|s\.?a\.?|s\.?r\.?l\.?|s\.?a\.?s\.?|ltda|eireli|s\.?a\.? de c\.?v\.?|s\.? de r\.?l\.?|a\.?s\.?|s\.?r\.?o\.?|o[üu]|as|ab|oy|bv|b\.v\.|nv|pty|pvt|sdn|bhd|kk|spa|s\.p\.a|sp\. z o\.o|associates|group|holdings|services|partners|bank|trust|fund|foundation|university|hospital|clinic|pharmacy|center|centre|enterprises|industries|council|authority|association|society|club|church|school|college|institute|trading|restaurant|takeaway|stores?|supermarket|hotel|care|homes?|solutions|systems|international|global|logistics|transport|construction|builders|motors|foods?)\b\.?", re.I)
def looks_org(n): return bool(ORG.search(n or ""))


class Out:
    def __init__(self, code, floor):
        os.makedirs(OUT, exist_ok=True); self.code, self.floor, self.st, self.n, self.sample = code, floor, collections.Counter(), 0, []
        self.path = os.path.join(OUT, code + ".jl.gz"); self.f = gzip.open(self.path + ".part", "wt", encoding="utf-8")
    def full(self): return bool(LIMIT) and self.n >= LIMIT
    def put(self, date, authority, name, how, subject, amount, url, title, currency, country, to=None, parties=1, **x):
        name = clean(name)
        if len(name) < 2: self.st["no name"] += 1; return
        x = {k: v for k, v in x.items() if v not in (None, "")}; x["list"] = self.code
        self.f.write(json.dumps([date, authority, name, how, subject, amount, url, clean(title)[:300], currency, parties, country, to, x], ensure_ascii=False, separators=(",", ":")) + "\n")
        self.n += 1; self.st[how] += 1; self.st["kind " + x.get("kind", "unknown")] += 1; self.st["with official number"] += "id" in x
        if len(self.sample) < int(os.environ.get("SHOW") or 0) and x.get("kind") == "company": self.sample.append([date, authority, name, how, subject, amount, url, clean(title)[:140], currency, parties, country, to, x])
    def close(self):
        self.f.close()
        if not LIMIT and self.n < self.floor: os.remove(self.path + ".part"); raise SystemExit(f"only {self.n} rows read, {self.floor} expected: nothing written")
        os.replace(self.path + ".part", self.path); print(self.code, "rows", self.n, dict(self.st), flush=True)
        for s in self.sample: print("  sample", json.dumps(s, ensure_ascii=False))
