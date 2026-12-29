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
def test(ym):   # counts only: how the later files change the first one, whether the value is in dollars, and which sign of a firm the names carry
    sys.path.insert(1, __file__.rsplit("/", 2)[0] + "/graph"); import firmname; from core import norm
    f = connect(); z = fetch(f, f"{CODES}/rgpais.zip"); T = list(rows(z, "rgpais.xml")); print("country codes", len(T), "without a two letter code", [(r.get("RGPAIS"), r.get("RGPAISDSC")) for r in T if not r.get("RGPAISISO") and r.get("RGPAISFCFI", "") > "2026"], flush=True)
    n = [x for x, _, _ in listing(f, f"{ROOT}/{ym[:4]}") if x.lower() == f"dm{ym}.zip"][0]; z = fetch(f, f"{ROOT}/{ym[:4]}/{n}"); f.quit(); N = {re.sub(r"[^a-z]", "", i.filename.lower().rsplit("/", 1)[-1])[2:5]: i.filename for i in z.infolist()}; print("files", N, flush=True)
    for part in ("anu", "ing", "mod"):   # how the file is built, by its field names alone
        c = collections.Counter(); one = {}
        for ev, e in ET.iterparse(z.open(N[part])):
            c[e.tag] += 1; one.setdefault(e.tag, len(e)); e.clear()
        print(part, z.getinfo(N[part]).file_size, "bytes, fields", len(c), [(a, b, one[a]) for a, b in c.items()][:220], flush=True)
    G = {}; signs, no, tax = collections.Counter(), collections.Counter(), collections.Counter(); seen = set(); fl = lambda r, k: float(r.get(k) or 0)
    for part in ("ing", "mod"):
        D = G[part] = {}; k = 0; runs = collections.Counter(); last = None; same = collections.Counter(); fields = set()
        for r in rows(z, N[part]):
            k += 1; q = (r["DDANO_PRESE"], r["DDNUME_CORRE_PUBLICO"]); fields |= set(r); d = D.setdefault(q, [0, 0.0, r["DDTIPO_REGI"], hash(r.get("DDDNOMBRE"))]); d[0] += 1; d[1] += fl(r, "DDVAD_INCR")
            if q != last: runs[q] += 1; last = q
            same[hash((q, tuple(r.values())))] += 1
            if r["DDTIPO_REGI"] == "I" and fl(r, "DDPOR_IVA") > 0 and fl(r, "DDVAD_INCR") > 100:
                duty = sum(fl(r, x) for x in ("DDIMA_DOLAR", "DDLIMA_DOLAR", "DDRMI_DOLAR", "DDLRMI_DOLAR", "DDRAD_DOLAR", "DDLRAD_DOLAR")); base = (fl(r, "DDIVA_DOLAR") + fl(r, "DDLIVA_DOLAR")) / fl(r, "DDPOR_IVA") * 100
                tax[round(base / (fl(r, "DDVAD_INCR") + duty), 1)] += 1
            nm = r.get("DDDNOMBRE") or ""
            if nm in seen: continue
            seen.add(nm); w = norm(" ".join(re.sub(r"(?<=\b[A-Za-z])[.\s]+(?=[A-Za-z]\b)", "", nm).split()))
            if firmname.firm(nm): signs[" ".join(sorted({x for x in w[1:] if x in firmname.ENDS} | ({"last:" + w[-1]} if w[-1] in firmname.LAST else set()))) or "word:" + (firmname.WORDS.search(" ".join(w)) or [""])[0]] += 1; signs["ends DE SA"] += w[-2:] in (["DE", "SA"], ["DA", "SA"]); signs["DE HECHO or CONYUGAL"] += bool(re.search(r"\b(HECHO|CONYUGAL|SDH|CONDOMINIO)\b", " ".join(w)))
            else: no[(r["DDTIPO_DOCUM"], "comma" if "," in nm else "", min(len(w), 6), "organisation word" if re.search(r"\b(MINISTERIO|INTENDENCIA|ADMINISTRACION|EMBAJADA|LABORATORIOS?|SOC|CLUB|COLEGIO|DIRECCION|EJERCITO|ARMADA|SUCURSAL|CIA|S A S|COMISION|FEDERACION|IGLESIA|CENTRO|CORPORACION|AGENCIA|SECRETARIA|PODER|USUARIO|FARMACIA|ORGANIZACION|EMPRESA)\b", " ".join(w)) else "")] += 1
        print(part, "lines", k, "declarations", len(D), "fields", len(fields), "in more than one block", sum(v > 1 for v in runs.values()), "lines repeated word for word", sum(v - 1 for v in same.values()), flush=True)
    b = [(G["mod"][q], G["ing"][q]) for q in G["mod"] if q in G["ing"]]; print("changed declarations also in the first file", len(b), "lines, new over old", collections.Counter(round(x[0] / y[0], 1) for x, y in b).most_common(8), "value, new over old", collections.Counter(round(x[1] / y[1], 1) if y[1] else None for x, y in b).most_common(8), "same trader", sum(x[3] == y[3] for x, y in b))
    print("changed declarations not in the first file", collections.Counter((q[0], v[2]) for q, v in G["mod"].items() if q not in G["ing"]).most_common(12))
    print("tax base stated in dollars over (customs value and duties)", tax.most_common(12)); print("sign of a firm", signs.most_common(60)); print("no sign", no.most_common(40), flush=True)
def cross(a, b):   # do the changed declarations of month b carry the numbers they had when they came in, in month a or b? counts only
    I, M = {}, {}; day = collections.defaultdict(set)
    for ym in (a, b):
        f = connect(); n = [x for x, _, _ in listing(f, f"{ROOT}/{ym[:4]}") if x.lower() == f"dm{ym}.zip"][0]; z = fetch(f, f"{ROOT}/{ym[:4]}/{n}"); f.quit()
        for i in z.infolist():
            part = re.sub(r"[^a-z]", "", i.filename.lower().rsplit("/", 1)[-1])[2:5]
            if part == "anu": print(ym, "cancelled", len(X := {(r["DFANOPRE"], r["DDNUME_CORRE_PUBLICO"]) for r in rows(z, i.filename) if r.get("DDNUME_CORRE_PUBLICO")}), "of them known", len(X & set(I)), flush=True); continue
            D = I if part == "ing" else M.setdefault(ym, {})
            for r in rows(z, i.filename):
                d = D.setdefault((r["DDANO_PRESE"], r["DDNUME_CORRE_PUBLICO"]), [r["DDFECH_INGSI"], r["DDTIPO_REGI"], hash(r.get("DDDNOMBRE")), 0.0, 0, ym]); d[3] += float(r.get("DDVAD_INCR") or 0); d[4] += 1
        print(ym, "came in, so far", len(I), "changed", len(M.get(ym, {})), flush=True)
    for d in I.values(): day[(d[0], d[1], d[2])].add(round(d[3]))
    for ym, D in M.items():
        c = collections.Counter()
        for q, d in D.items():
            o = I.get(q); w = d[0][:7] if d[0][:7] >= f"{a[:4]}-{a[4:]}" else "older"
            c[(w, d[1], "number known" if o else "number not known", ("same trader, day" if (o[2], o[0]) == (d[2], d[0]) else "other trader or day") if o else ("same trader, day and value under another number" if round(d[3]) in day.get((d[0], d[1], d[2]), ()) else "same trader and day" if (d[0], d[1], d[2]) in day else "no trace"))] += 1
        print("changed in", ym, c.most_common(40), flush=True)
if __name__ == "__main__":
    A = sys.argv[1:]
    if A[:1] == ["look"]: look()
    elif A[:1] == ["test"]: test(A[1] if len(A) > 1 else time.strftime("%Y%m", time.gmtime(time.time() - 40 * 86400)))
    elif A[:1] == ["cross"]: cross(A[1], A[2])
    else: raise SystemExit("not yet")
