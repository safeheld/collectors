"""Peru's customs declarations: how the weekly files are laid out and how far back they go. Prints addresses, field names and counts only."""
import re, subprocess, zipfile, struct, datetime, collections
from concurrent.futures import ThreadPoolExecutor
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"; B = "http://www.aduanet.gob.pe/aduanas/informae/"
def get(u, *a, t=600): return subprocess.run(["curl", "-sSLf", "--max-time", str(t), "-A", UA, *a, u], capture_output=True)
def size(u):
    t = subprocess.run(["curl", "-sSLI", "--max-time", "60", "-A", UA, u], capture_output=True).stdout.decode("latin-1"); m = re.findall(r"(?im)^content-length:\s*(\d+)", t); return int(m[-1]) if re.search(r"HTTP/\S+ 200", t) and m and not re.search(r"(?i)text/html", t) else 0
def name(pre, mon): e = mon + datetime.timedelta(days=6); return f"{pre}{mon:%d}{e:%d%m%y}.zip"
M = datetime.date(2026, 12, 14); W = [M - datetime.timedelta(days=7 * k) for k in range(0, 700, 1)]
with ThreadPoolExecutor(4) as ex: S = dict(zip(W[::13], ex.map(lambda d: size(B + name("idv", d)), W[::13]))); X = dict(zip(W[::13], ex.map(lambda d: size(B + name("x", d)), W[::13])))
print("P idv back", {str(k): v for k, v in S.items() if v}); print("P x back", {str(k): v for k, v in X.items() if v})
for pre in ("idv", "ma", "mb", "x"):
    u = B + name(pre, datetime.date(2026, 12, 7)); get(u, "-o", f"/tmp/{pre}.zip"); z = zipfile.ZipFile(f"/tmp/{pre}.zip")
    for n in z.namelist():
        f = z.open(n); h = f.read(32); nrec, hl, rl = struct.unpack("<IHH", h[4:12]) if len(h) == 32 else (0, 0, 0); fl = f.read(hl - 32) if 32 < hl < 20000 else b""
        F = [(fl[i:i + 11].split(b"\0")[0].decode("latin-1"), chr(fl[i + 11]), fl[i + 16]) for i in range(0, len(fl) - 32, 32)]
        print("P dbf", pre, n, z.getinfo(n).file_size, "records", nrec, "fields", [f"{a}:{b}{c}" for a, b, c in F])
        filled = collections.Counter(); k = 0
        for _ in range(20000):
            r = f.read(rl)
            if len(r) < rl: break
            p = 1; k += 1
            for a, b, c in F:
                if r[p:p + c].strip(): filled[a] += 1
                p += c
        print("P filled", pre, k, {a: round(filled[a] / max(k, 1), 2) for a, _, _ in F})
import xlrd
get(B + "estructura_bases.xls", "-o", "/tmp/e.xls"); w = xlrd.open_workbook("/tmp/e.xls")
for s in w.sheets():
    for i in range(s.nrows):
        r = [str(c.value).strip()[:70] for c in s.row(i) if str(c.value).strip()]
        if r: print("P est", s.name, r)
