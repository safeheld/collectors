"""Uruguay: every import and export declaration since 2016, with the Uruguayan importer or exporter. National Customs Directorate (DNA), public file server ftp.aduanas.gub.uy, folder "DUA Diarios XML", no password.
Law 19.438, article 43, lets the office publish date, tax number, name, product, value, countries and weight; the office's letter of 10 December 2024 (file 2024-5-1-0006876) gives the server and the fields.
The foreign seller or buyer is not published. Firms only: a trader whose name carries no sign of a firm may be a private person and is left out.
Prints counts only. Usage: uruguay_declarations.py look | test [YYYYMM] | YEAR ...
One connection, a pause between files, and a stop at the first refusal or dropped line: nothing is asked for twice."""
import collections, ftplib, re, sys, time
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
if __name__ == "__main__":
    if sys.argv[1:2] == ["look"]: look()
    else: raise SystemExit("not yet")
