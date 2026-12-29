"""Shared by the readers of shipment files (canada_importers.py, us_gas_trades.py): polite download (robots.txt first, stop at any refusal), workbook rows one at a time, and saving. With the word test nothing is saved: counts only."""
import collections, csv, gzip, io, json, os, re, struct, subprocess, sys, tempfile, time, unicodedata, urllib.parse, urllib.robotparser, zipfile
UA = "Buckingham-Intelligence/1.0"; TEST = "test" in sys.argv; ARGS = [a for a in sys.argv[1:] if a != "test"]; csv.field_size_limit(2**31 - 1); _R = {}
sys.path.insert(1, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph"))
from firmname import firm   # does the name carry a sign of a firm? private persons are left out
def _curl(u, out=None, t=600):
    r = subprocess.run(["curl", "-sSL", "-m", str(t), "-A", UA, "-w", "\n%{http_code}"] + (["-o", out] if out else []) + [u], capture_output=True); b, _, c = r.stdout.rpartition(b"\n"); return b, c.decode()
def get(u, out=None):
    u = urllib.parse.quote(u, safe=":/?&=%+,;@#~()!'*"); h = "/".join(u.split("/")[:3])
    if h not in _R:
        b, c = _curl(h + "/robots.txt", t=30)
        if c in ("401", "403", "429", "000"): raise SystemExit(f"{h} refuses its robots file ({c}): stopped")
        p = urllib.robotparser.RobotFileParser(); p.parse([] if c != "200" or b"<html" in b[:900].lower() else b.decode("utf-8", "ignore").splitlines()); _R[h] = p
    if not _R[h].can_fetch(UA, u): raise SystemExit(f"robots file closes {u}: stopped")
    b, c = _curl(u, out)
    if c != "200": raise SystemExit(f"answer {c} for {u}: stopped")
    return b
clean = lambda x: " ".join(str(x if x is not None else "").replace("\u00a0", " ").split())
def xlsb(path):   # binary workbook (.xlsb), one row in memory at a time; the Canadian 2024 file is one, though it is named .xls
    z = zipfile.ZipFile(path); S = []
    def recs(f):
        buf = f.read(1 << 20); i = 0
        while True:
            if len(buf) - i < 70000:
                buf = buf[i:] + f.read(1 << 20); i = 0
                if not buf: return
            n = buf[i]; i += 1
            if n & 128: n |= buf[i] << 8; i += 1
            ln = sh = 0
            while True:
                b = buf[i]; i += 1; ln |= (b & 127) << sh; sh += 7
                if not b & 128 or sh > 21: break
            while len(buf) - i < ln:
                more = f.read(1 << 20)
                if not more: return
                buf = buf[i:] + more; i = 0
            yield n, buf[i:i + ln]; i += ln
    def text(d, o): n = struct.unpack_from("<I", d, o)[0]; return d[o + 4:o + 4 + 2 * n].decode("utf-16-le", "replace")
    if "xl/sharedStrings.bin" in z.namelist(): S = [text(d, 1) for n, d in recs(z.open("xl/sharedStrings.bin")) if n == 19]
    for name in sorted(x for x in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.bin", x)):
        row = None
        for n, d in recs(z.open(name)):
            if n == 0:
                if row is not None: yield row
                row = []
            elif row is not None and (1 <= n <= 11 or n == 62) and len(d) >= 8:
                c = struct.unpack_from("<I", d)[0]; v = None
                if n in (6, 8, 62): v = text(d, 9 if n == 62 else 8)   # 62: text written in the cell, with one byte in front
                elif n == 7: v = S[struct.unpack_from("<I", d, 8)[0]]
                elif n in (5, 9): v = struct.unpack_from("<d", d, 8)[0]
                elif n == 2:
                    k = struct.unpack_from("<I", d, 8)[0]; v = (struct.unpack("<i", struct.pack("<I", k & 0xFFFFFFFC))[0] >> 2) if k & 2 else struct.unpack("<d", b"\0\0\0\0" + struct.pack("<I", k & 0xFFFFFFFC))[0]; v = v / 100 if k & 1 else v
                while len(row) <= c: row.append(None)
                row[c] = v
        if row: yield row
def sheets(path):   # (sheet name, rows) for .xlsx; one row in memory at a time
    import openpyxl
    w = openpyxl.load_workbook(open(path, "rb"), read_only=True, data_only=True)
    for s in w: yield s.title, s.iter_rows(values_only=True)
def save(o, lines):
    if TEST: print("  test: nothing saved,", len(lines), "lines would go to", o, flush=True); return
    from core import store
    store.put(o, gzip.compress(("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n").encode()))
