"""Uruguay: every import and export declaration since 2016, with the Uruguayan importer or exporter. National Customs Directorate (DNA), public file server ftp.aduanas.gub.uy, folder "DUA Diarios XML", no password.
Law 19.438, article 43, lets the office publish date, tax number, name, product, value, countries and weight; the office's letter of 10 December 2024 (file 2024-5-1-0006876) gives the server and the fields.
The foreign seller or buyer is not published. Firms only: a trader whose name carries no sign of a firm may be a private person and is left out.
Prints counts only. Usage: uruguay_declarations.py look | test [YYYYMM] | YEAR ...
One connection, a pause between files, and a stop at the first refusal or dropped line: nothing is asked for twice."""
import collections, ftplib, io, re, sys, time, zipfile
import xml.etree.ElementTree as ET
HOST, ROOT, CODES = "ftp.aduanas.gub.uy", "/DUA Diarios XML", "/Datos Basicos"; PAUSE = 2
def connect():
    f = ftplib.FTP(HOST, timeout=120, encoding="latin-1"); f.login(); f.set_pasv(True); return f
def listing(f, d):   # (name, is a folder, bytes), for the two ways a server writes its list
    L, out = [], []; f.cwd(d); f.retrlines("LIST", L.append); time.sleep(PAUSE)
    for x in L:
        m = re.match(r"\d\d-\d\d-\d{2,4}\s+\S+\s+(<DIR>|\d+)\s+(.+)$", x)
        if m: out.append((m[2], m[1] == "<DIR>", 0 if m[1] == "<DIR>" else int(m[1]))); continue
        m = re.match(r"([-dl])\S+\s+\d+\s+\S+\s+\S+\s+(\d+)\s+\S+\s+\S+\s+\S+\s+(.+)$", x)
        if m: out.append((m[3], m[1] == "d", int(m[2])))
        elif not x.startswith("total"): print("  a line of the list was not understood, length", len(x), flush=True)
    return out
def look():
    f = connect(); top = listing(f, "/"); print("top:", [(n, "folder" if d else s) for n, d, s in top][:60], flush=True)
    print("codes:", [(n, "folder" if d else s) for n, d, s in listing(f, CODES)][:120], flush=True)
    n = size = 0; root = listing(f, ROOT); print("declarations folder:", [(x, "folder" if d else s) for x, d, s in root][:60], "entries", len(root), flush=True)
    for x, d, s in root:
        if not d: n += 1; size += s; continue
        L = listing(f, f"{ROOT}/{x}"); kinds = collections.Counter(re.sub(r"\d", "#", a) for a, _, _ in L); mb = collections.Counter()
        for a, _, s2 in L: mb[re.sub(r"\d", "#", a)] += s2 / 1e6
        n += len(L); size += sum(s2 for _, _, s2 in L); print(" ", x, "files", len(L), {k: (v, f"{mb[k]:.0f} MB") for k, v in kinds.most_common(14)}, flush=True)
        print("    monthly:", [(a, round(s2 / 1e6, 1)) for a, dd, s2 in sorted(L) if re.match(r"(?i)DM", a) or dd][:50], flush=True)
    print("all files", n, f"{size / 1e9:.2f} GB", flush=True); f.quit()
def fetch(f, path):
    b = io.BytesIO(); f.retrbinary("RETR " + path, b.write, 1 << 16); time.sleep(PAUSE); return zipfile.ZipFile(b)
def rows(z, name):   # one dictionary for each line of the file, one in memory at a time
    root = None
    for ev, e in ET.iterparse(z.open(name), events=("start", "end")):
        if ev == "start":
            if root is None: root = e
        elif e.tag.startswith("ROW") and not e.tag.startswith("ROWSET"): yield {c.tag: (c.text or "").strip() for c in e}; e.clear(); root.clear()
def shape(v):   # how a value is written, never the value: digits as 9, letters as A
    return re.sub(r"[A-Z]+", "A", re.sub(r"\d", "9", v.upper()))[:24]
def test(ym):
    sys.path.insert(1, __file__.rsplit("/", 2)[0] + "/graph"); from firmname import firm
    f = connect(); z = fetch(f, f"{CODES}/rgpais.zip")
    for i in z.infolist(): print("countries table", i.filename, i.file_size, z.read(i)[:900], flush=True)
    n = [x for x, _, _ in listing(f, f"{ROOT}/{ym[:4]}") if x.lower() == f"dm{ym}.zip"][0]; z = fetch(f, f"{ROOT}/{ym[:4]}/{n}"); f.quit()
    for i in z.infolist():
        T = collections.Counter(); S = collections.defaultdict(collections.Counter); C = collections.defaultdict(collections.Counter); D, who = set(), {}; val = collections.Counter(); k = 0
        for r in rows(z, i.filename):
            k += 1; T.update(a for a, b in r.items() if b)
            for a, b in r.items():
                if b and a not in ("DDDNOMBRE", "DDLIBR_TRIBU"): S[a][shape(b)] += 1
            for a in ("DDTIPO_REGI", "DDTIPO_DOCUM", "DDCODI_REGI", "DDTIPO_OPERA", "DDPAIS_ORIGE", "DDPUER_EMBAR", "DDANO_PRESE"): C[a][r.get(a)] += 1
            D.add((r.get("DDANO_PRESE"), r.get("DDNUME_CORRE_PUBLICO"))); nm, doc, ty = r.get("DDDNOMBRE") or "", r.get("DDLIBR_TRIBU") or "", r.get("DDTIPO_DOCUM")
            if nm: who[(nm, doc)] = (ty, len(doc), doc.isdigit(), firm(nm))
            for a in ("DDVAD_INCR", "DDPESO_NETO", "DDPESO_BRUTO"):
                try: val[(r.get("DDTIPO_REGI"), a)] += float((r.get(a) or "0").replace(",", "."))
                except ValueError: val["not a number"] += 1
        print("\n", i.filename, i.file_size, "lines", k, "declarations", len(D), "traders", len(who), flush=True); print("fields", dict(T)); print("how each is written", {a: q.most_common(4) for a, q in S.items()})
        for a, q in C.items(): print(a, len(q), q.most_common(25))
        print("traders by document type, length, digits only, firm", collections.Counter(who.values()).most_common(40)); print("sums", {str(a): round(b) for a, b in val.items()}, flush=True)
if __name__ == "__main__":
    A = sys.argv[1:]
    if A[:1] == ["look"]: look()
    elif A[:1] == ["test"]: test(A[1] if len(A) > 1 else time.strftime("%Y%m", time.gmtime(time.time() - 40 * 86400)))
    else: raise SystemExit("not yet")
