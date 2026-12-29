"""Uruguay: every import and export declaration since 2016, with the Uruguayan importer or exporter. National Customs Directorate (DNA), public file server ftp.aduanas.gub.uy, folder "DUA Diarios XML", no password.
Law 19.438, article 43, lets the office publish date, tax number, name, product, value, countries and weight; the office's letter of 10 December 2024 (file 2024-5-1-0006876) gives the server and the fields. Only those are kept, though older files hold more.
One zip a month with three files: declarations that came in (as they stood at the end of the month), declarations of earlier months that were changed (each replaces the earlier one under the same public number), and cancelled ones. Checked on October and November 2026: every declaration of October changed in November carried the number it came in with.
Kept: oe/uy-dua/YYYYMM.jl.gz, one line for each declaration: ["I" came in or "M" changed, number, date, "import" or "export", tax number, name, [[product to ten digits, country of origin, country it came from or goes to, customs value in dollars, net kilos], ...]], and ["X", number] for one that no longer counts. Countries carry the office's own numbers: oe/uy-dua/countries.json.
Value: the letter does not name the currency of the customs value, but the sales tax, which it states in dollars, divided by its rate gives back the customs value and duties in 99 of 100 lines, so the value is in dollars.
The foreign seller or buyer is not published. Goods in transit are left out. Firms only: a trader whose name carries no sign of a firm may be a private person and is left out, and only a tax number with a right check digit is kept.
Prints counts only. Usage: uruguay_declarations.py look | test [YYYYMM] | newest | YEAR ...   (newest: the two latest months; a month is read again only if it was saved before it had ended)
One connection for each month, a pause between files, and a stop at the first refusal or dropped line: nothing is asked for twice."""
import datetime, ftplib, zipfile
import xml.etree.ElementTree as ET
from kit import *
from core import norm, store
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
def look():   # what lies in the folder, without reading a file
    f = connect(); n = size = 0
    for x, d, s in listing(f, ROOT):
        L = listing(f, f"{ROOT}/{x}") if d else [(x, d, s)]; kinds = collections.Counter(re.sub(r"\d", "#", a).lower() for a, _, _ in L); mb = sum(s2 for _, _, s2 in L); n += len(L); size += mb; print(" ", x, "files", len(L), f"{mb / 1e6:.0f} MB", dict(kinds.most_common(8)), flush=True)
    print("all files", n, f"{size / 1e9:.2f} GB", flush=True); f.quit()
def fetch(f, path):
    b = io.BytesIO(); f.retrbinary("RETR " + path, b.write, 1 << 16); time.sleep(PAUSE); return zipfile.ZipFile(b)
def rows(z, name):   # one dictionary for each line of the file, one in memory at a time
    root = None
    for ev, e in ET.iterparse(z.open(name), events=("start", "end")):
        if ev == "start":
            if root is None: root = e
        elif e.tag.startswith("ROW") and not e.tag.startswith("ROWSET"): yield {c.tag: (c.text or "").strip() for c in e}; e.clear(); root[-1].clear() if len(root) else None
def month_files(f, y): return {x[2:8]: f"{ROOT}/{y}/{x}" for x, d, _ in listing(f, f"{ROOT}/{y}") if not d and re.fullmatch(r"(?i)dm\d{6}\.zip", x)}
def rut(kind, x):   # the tax number of a business: document type 4, twelve digits, check digit right. An identity card (type 2) or a passport (6) is never kept
    if kind != "4" or not re.fullmatch(r"\d{12}", x) or not "01" <= x[:2] <= "22": return ""
    c = -sum(int(a) * b for a, b in zip(x, (4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))) % 11; return x if c == int(x[11]) else ""
PERSONS = re.compile(r"\b(DE HECHO|CONYUGAL|CONDOMINIO|SUCESION|SUCESORES)\b|\b(DE|DA) S ?A$"); KNOWN = {}
def is_firm(n):
    if n not in KNOWN: KNOWN[n] = firm(n) and not PERSONS.search(" ".join(norm(n)))
    return KNOWN[n]
ORG = re.compile(r"\b(MINISTERIO|INTENDENCIA|ADMINISTRACION|EMBAJADA|DIRECCION|EJERCITO|ARMADA|SECRETARIA|PODER|COMISION|CORPORACION|USINAS)\b")   # only counted: these are left out as well
def num(x):
    try: return float((x or "0").replace(",", "."))
    except ValueError: return 0.0
def month(z):   # the three files of one month as short lines, and the counts
    st = collections.Counter(); out = []; big, org = {}, {}; firms, others = set(), set(); N = {re.sub(r"[^a-z]", "", i.filename.lower().rsplit("/", 1)[-1])[2:5]: i.filename for i in z.infolist()}
    if not {"ing", "mod", "anu"} <= set(N): st["a file is missing"] += 1
    for part, mark in (("ing", "I"), ("mod", "M")):
        D = {}; first = part == "ing"
        for r in rows(z, N[part]) if part in N else ():
            q = f"{r.get('DDANO_PRESE')}-{r.get('DDNUME_CORRE_PUBLICO')}"; flow = {"I": "import", "E": "export"}.get(r.get("DDTIPO_REGI")); st["lines"] += 1
            if q not in D:
                nm = clean(r.get("DDDNOMBRE")); st["longest name"] = max(st["longest name"], len(nm)); D[q] = None
                if not flow: st["in transit" if r.get("DDTIPO_REGI") == "T" else "of no known kind"] += first
                elif not is_firm(nm): st["of traders left out"] += first; others.add(nm); org[q] = bool(ORG.search(" ".join(norm(nm))))
                else: t = rut(r.get("DDTIPO_DOCUM"), r.get("DDLIBR_TRIBU") or ""); st["without a tax number"] += not t; D[q] = ((r.get("DDFECH_INGSI") or "")[:10], flow, t, nm, {}); firms.add(t or nm)
            if first and flow and not D[q]: big[q] = big.get(q, 0) + num(r.get("DDVAD_INCR"))
            if D[q]:
                a = D[q][4].setdefault((r.get("DDPART_NANDI") or "", r.get("DDPAIS_ORIGE") or "", r.get("DDPUER_EMBAR") or ""), [0.0, 0.0]); v = num(r.get("DDVAD_INCR")); a[0] += v; a[1] += num(r.get("DDPESO_NETO")); st["lines without a value"] += not v
                if first: st[flow + " million dollars"] += v / 1e6
        st["came in" if first else "changed"] += len(D)
        for q, d in D.items():
            if d: out.append([mark, q, *d[:4], [[*k, round(a[0], 2), round(a[1], 1)] for k, a in d[4].items()]]); st[d[1]] += first
            elif not first: out.append(["X", q])
    for r in rows(z, N["anu"]) if "anu" in N else ():
        if r.get("DDNUME_CORRE_PUBLICO"): out.append(["X", f"{r.get('DFANOPRE')}-{r['DDNUME_CORRE_PUBLICO']}"]); st["cancelled"] += 1
    st["left out million dollars"] = sum(big.values()) / 1e6; st["of it under the name of a public body"] = sum(v for q, v in big.items() if org.get(q)) / 1e6
    return out, st, firms, others
def show(ym, st, firms, others): print(ym, {k: round(v) for k, v in st.items()}, "| firms", len(firms), "| traders left out, possibly private persons", len(others), flush=True)
def test(ym):
    f = connect(); z = fetch(f, month_files(f, ym[:4])[ym]); f.quit(); out, *c = month(z); show(ym, *c)
    print("lines that would be saved", len(out), f"{len(gzip.compress(json.dumps(out).encode())) / 1e6:.1f} MB; product digits", collections.Counter(len(i[0]) for x in out if x[0] != "X" for i in x[6]).most_common(5))
def collect(months):
    H = json.loads(store.get("oe/uy-dua/held.json") or b"{}"); Y = {}; have = {}
    def ended(ym): y, m = int(ym[:4]), int(ym[4:]); return str(datetime.date(y + m // 12, m % 12 + 1, 2))
    if not store.get("oe/uy-dua/countries.json"):
        f = connect(); z = fetch(f, f"{CODES}/rgpais.zip"); f.quit(); C = {r["RGPAIS"]: [r.get("RGPAISISO") or "", clean(r.get("RGPAISDSC"))] for r in rows(z, z.namelist()[0]) if r.get("RGPAISFCFI", "") > "2026"}
        store.put("oe/uy-dua/countries.json", json.dumps(C, ensure_ascii=False).encode()); print("countries", len(C), flush=True)
    for ym in months:
        if H.get(ym, "") >= ended(ym): print(ym, "already held", flush=True); continue
        f = connect()
        if ym[:4] not in have: have[ym[:4]] = month_files(f, ym[:4])
        if ym not in have[ym[:4]]: print(ym, "not on the server", flush=True); f.quit(); continue
        z = fetch(f, have[ym[:4]][ym]); f.quit(); out, st, firms, others = month(z); show(ym, st, firms, others)
        if len(out) < 5000 and ended(ym) <= time.strftime("%Y-%m-%d"): raise SystemExit(f"{ym}: only {len(out)} lines, not saved")
        save(f"oe/uy-dua/{ym}.jl.gz", out); H[ym] = time.strftime("%Y-%m-%d", time.gmtime()); store.put("oe/uy-dua/held.json", json.dumps(H).encode())
        y = Y.setdefault(ym[:4], [collections.Counter(), set(), set()]); st.pop("longest name", 0); y[0] += st; y[1] |= firms; y[2] |= others
    for y, c in sorted(Y.items()): show("year " + y, *c)
if __name__ == "__main__":
    A = sys.argv[1:]; T = datetime.date.today(); P = T.replace(day=1) - datetime.timedelta(days=1)
    if A[:1] == ["look"]: look()
    elif A[:1] == ["test"]: test(A[1] if len(A) > 1 else f"{P:%Y%m}")
    elif A[:1] == ["newest"]: collect([f"{P:%Y%m}", f"{T:%Y%m}"])
    elif A and all(re.fullmatch(r"20[12]\d", a) for a in A): collect([f"{y}{m:02d}" for y in A for m in range(1, 13) if f"{y}{m:02d}" <= f"{T:%Y%m}"])
    else: raise SystemExit("look, test [YYYYMM], newest, or years")
