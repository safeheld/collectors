"""Peru's customs declarations (SUNAT weekly files, 2020 on): which Peruvian company bought what from which foreign supplier, and which
foreign buyer each exporter sold to. Each week is read once, added up by company, partner and product, and kept. Only declarations made
by companies (tax numbers of legal entities) are read; natural persons are left out. Prints counts and totals only.
Usage: peru.py PART PARTS"""
import collections, datetime, gzip, io, json, os, re, struct, subprocess, sys, time, zipfile
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; B = "http://www.aduanet.gob.pe/aduanas/informae/"
PART, PARTS, ONLY = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 0
mon = datetime.date(2019, 12, 30); weeks = []
while mon + datetime.timedelta(days=7) <= datetime.date.today(): weeks.append(mon); mon += datetime.timedelta(days=7)
have = {k.split("/")[-1][:10] for k, _ in store.ls("src/trade/pe/")}
size = -(-len(weeks) // PARTS); mine = [w for w in weeks[PART * size:(PART + 1) * size] if str(w) not in have]
if ONLY: mine = mine[-ONLY:]
print("weeks", len(weeks), "held", len(have), "to read here", len(mine), flush=True)
def table(pre, w):
    e = w + datetime.timedelta(days=6); u = f"{B}{pre}{w:%d}{e:%d%m%y}.zip"; f = f"/tmp/{pre}.zip"
    for t in range(4):
        r = subprocess.run(["curl", "-sSLf", "--max-time", "900", "-A", UA, "-o", f, u], capture_output=True)
        if not r.returncode and zipfile.is_zipfile(f): break
        if b"404" in r.stderr or not r.returncode: return None   # no file for that week (the site answers with a page)
        time.sleep(20 * (t + 1))
    else: return None
    z = zipfile.ZipFile(f); n = next((x for x in z.namelist() if x.upper().endswith(".DBF")), None)
    if not n: return None
    d = z.read(n); os.remove(f); nrec, hl, rl = struct.unpack("<IHH", d[4:12]); cols, i = [("_del", "S1")], 32
    while d[i] != 13: cols.append((d[i:i + 11].split(b"\0")[0].decode("latin-1"), f"S{d[i + 16]}")); i += 32
    nrec = min(nrec, (len(d) - hl) // rl); a = np.frombuffer(d, dtype=np.dtype(cols), count=nrec, offset=hl); return a[a["_del"] != b"*"]
def enc(a, col): j = b"".join(a[col][:60000].tolist()); return "cp850" if j.count(b"\xa5") > j.count(b"\xd1") else "latin-1"
def num(x):
    try: return float(x)
    except ValueError: return 0.0
hs = lambda x: x.strip().decode("ascii", "ignore").split(".")[0].zfill(10)[:6]
seen = set(); tot = collections.Counter()
for w in mine:
    ma, mb, x = table("ma", w), table("mb", w), table("x", w); st = collections.Counter(); out = {}
    if ma is None and x is None: print(w, "no file", flush=True); continue
    if ma is not None and mb is not None:
        doc = {}; C = enc(ma, "DNOMBRE")
        for k, t, ruc, nm, c, d in zip(zip(ma["CODI_ADUAN"].tolist(), ma["ANO_PRESE"].tolist(), ma["NUME_CORRE"].tolist()), ma["TIPO_DOCUM"].tolist(), ma["LIBR_TRIBU"].tolist(), ma["DNOMBRE"].tolist(), ma["PAIS_ADQUI"].tolist(), ma["FECH_INGSI"].tolist()):
            if t != b"4" or not ruc.startswith(b"20"): st["not_a_company"] += 1; continue
            if k not in doc:
                h = hash(k + (d,)); again = h in seen; seen.add(h); st["declarations"] += 1; st["read_in_an_earlier_week"] += again; doc[k] = None if again else [ruc.strip().decode(), nm.decode(C).strip(), {c.strip().decode("ascii", "ignore")}, d.strip().decode()]
            elif doc[k]: doc[k][2].add(c.strip().decode("ascii", "ignore"))
        if "FOB_DOLPOL" in ma.dtype.names: st["import_fob_musd"] = int(sum(map(num, ma["FOB_DOLPOL"].tolist())) / 1e6)
        C = enc(mb, "NOMB_PROVE"); val = 0.0
        for k, s, p, v, o in zip(zip(mb["CODI_ADUAN"].tolist(), mb["ANO_PRESE"].tolist(), mb["NUME_CORRE"].tolist()), mb["NOMB_PROVE"].tolist(), mb["PART_NANDI"].tolist(), mb["VFOB_ITEM"].tolist(), mb["PAIS_ORIGE"].tolist()):
            q = doc.get(k)
            if not q: st["item_without_company"] += 1; continue
            s = " ".join(s.decode(C).split())
            if not s: st["supplier_not_named"] += 1; continue
            c = next(iter(q[2])) if len(q[2]) == 1 else ""; y = out.setdefault(("I", q[0], s, c, hs(p)), [q[1], 0, 0.0, o.strip().decode("ascii", "ignore"), set()]); v = num(v); y[1] += 1; y[2] += v; y[4].add(k[2]); val += v; st["import_items"] += 1
        st["items_fob_musd"] = int(val / 1e6)
    if x is not None:
        C, C2 = enc(x, "DNOMBRE"), enc(x, "DNOMPRO"); val = 0.0
        for k, t, ruc, nm, b, c, p, v, kg, sr in zip(zip(x["CADU"].tolist(), x["FANO"].tolist(), x["NDCL"].tolist()), x["TDOC"].tolist(), x["NDOC"].tolist(), x["DNOMBRE"].tolist(), x["DNOMPRO"].tolist(), x["CPAIDES"].tolist(), x["PART_NANDI"].tolist(), x["VFOBSERDOL"].tolist(), x["VPESNET"].tolist(), x["NSER"].tolist()):
            if t != b"4" or not ruc.startswith(b"20"): st["export_not_a_company"] += 1; continue
            h = hash(k + (sr, b"x"))
            if h in seen: st["export_read_in_an_earlier_week"] += 1; continue
            seen.add(h); b = " ".join(b.decode(C2).split()); v = num(v); val += v; st["export_lines"] += 1
            if not b: st["buyer_not_named"] += 1; continue
            y = out.setdefault(("E", ruc.strip().decode(), b, c.strip().decode("ascii", "ignore"), hs(p)), [nm.decode(C).strip(), 0, 0.0, "", set()]); y[1] += 1; y[2] += v; y[4].add(k[2])
        st["export_fob_musd"] = int(val / 1e6)
    day = str(w + datetime.timedelta(days=6))
    store.put(f"src/trade/pe/{w}.jl.gz", gzip.compress("\n".join(json.dumps([*k, y[0], y[1], len(y[4]), round(y[2]), y[3], day], ensure_ascii=False, separators=(",", ":")) for k, y in out.items()).encode(), 6))
    st["rows_kept"] = len(out); tot.update(st); print(w, dict(st), flush=True)
print("peru", dict(tot), flush=True)
