"""brtax-v1: Brazil, companies that owe federal tax and the people held answerable with them. Attorney General of the National Treasury (PGFN), open data of the federal debt register, whole files, new every quarter:
https://dadosabertos.pgfn.gov.br/ (Dados_abertos_Sistema_SIDA.zip: taxes; Dados_abertos_Previdenciario.zip: social security). Free use under Decree 8.777 of 2016, article 4, the same licence as the severance fund list we hold (br-labour-v1).
One line per registered debt and per person. The lines of one debt stand together: the company that owes it (PRINCIPAL), then those answerable with it (CORRESPONSAVEL, SOLIDARIO).
Kept: per company the debts in collection (number, total, oldest day, in court or not), and the people and companies named beside it. People get the key br-v1 gives a partner (name + the six open digits of the tax number), so they land on the partner or manager we already hold.
Not kept: debts of private persons; debts suspended, guaranteed or under a payment plan; the owner of a one-person business (already held); any full personal number (the file masks it).
Needs about 3 GB of disk for sorting. Prints counts only.   Usage: build_brtax.py [test] [prev|sida] [megabytes of each part to read, for a trial]"""
import collections, os, re, struct, subprocess, sys, urllib.request, zlib
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
B = "https://dadosabertos.pgfn.gov.br/"; SITE = "https://www.listadevedores.pgfn.gov.br/"; st = collections.Counter(); H = {"User-Agent": UA}
ONLY = [a for a in ARGS if a in ("prev", "sida")]; MB = next((int(a) for a in ARGS if a.isdigit()), None); FILES = {"prev": "Dados_abertos_Previdenciario.zip", "sida": "Dados_abertos_Sistema_SIDA.zip"}; TAX = {"prev": "social security", "sida": "federal taxes"}
q = sorted(re.findall(r'href="(\d{4}_trimestre_\d{2})/"', curl(B).decode("latin-1")))[-1]; ev = {"src": "br-pgfn-divida", "seen": DAY, "url": SITE, "period": q.replace("_trimestre_0", " quarter ")}
def rng(u, a, b): return urllib.request.urlopen(urllib.request.Request(u, headers={**H, "Range": f"bytes={a}-{b}"}), timeout=900)
def parts(u):   # the files inside the zip, read where it stands: nothing is saved
    n = int(rng(u, 0, 0).headers["Content-Range"].split("/")[1]); t = rng(u, max(0, n - 300000), n - 1).read(); i = t.rfind(b"PK\x05\x06"); cnt, size, off = struct.unpack("<HII", t[i + 10:i + 20]); c = t[off - (n - len(t)):]; p = 0
    for _ in range(cnt):
        cs, _us, nl, xl, cl = struct.unpack("<IIHHH", c[p + 20:p + 34]); lo = struct.unpack("<I", c[p + 42:p + 46])[0]; p += 46 + nl + xl + cl; h = rng(u, lo, lo + 29).read(); a, b = struct.unpack("<HH", h[26:30]); yield lo + 30 + a + b, cs
def lines(u, s, cs):
    end = min(cs, MB * 1048576) if MB else cs; r = rng(u, s, s + end - 1); d = zlib.decompressobj(-15); rest = b""; got = 0
    while True:
        x = r.read(1 << 20)
        if not x: break
        got += len(x); rest += d.decompress(x); L = rest.split(b"\n"); rest = L.pop(); yield from L
    if got != end: raise SystemExit("the file broke off: nothing written")
day = lambda s: f"{s[6:10]}-{s[3:5]}-{s[:2]}" if re.fullmatch(r"\d\d/\d\d/(19[3-9]|20)\d+", s) else ""   # 01/01/1000 stands for "no date"
bare = lambda s: clean(re.sub(r"(?<!\d)\d{3}[ .]?\d{3}[ .]?\d{3}[ .\-]{0,3}\d{2}(?!\d)", "", s.replace("|", " ")))   # a one-person business is often registered as its owner's name and number: the number goes
TMP = f"/tmp/brtax{os.getpid()}"; D, P = open(TMP + ".d", "w"), open(TMP + ".p", "w")
def flush(main, co, kind):   # one registered debt with everybody named on it
    if not main or not main[0]: return
    root, nm, uf, sit, d, court, val = main; st["debts of companies"] += 1; live = sit == "Em cobrança" and float(val) > 0; st["debts in collection"] += live; st["no amount stated: left out"] += sit == "Em cobrança" and not live
    if live: D.write(f"{root}|{nm}|{uf}|{kind}|{val}|{d}|{court}\n")
    me = set(norm(nm))
    for j, doc, n in co:
        if j:
            if doc[:8] != root: P.write(f"{root}|J|{doc[:8]}|{n}|{nm}|{uf}|{int(live)}|{d}\n"); st["companies named beside a company (lines)"] += 1
        elif set(norm(n)) <= me: st["owner of a one-person business: left out"] += 1
        else: P.write(f"{root}|F|{doc}|{n}|{nm}|{uf}|{int(live)}|{d}\n"); st["people named beside a company (lines)"] += 1
for kind in ONLY or ["prev", "sida"]:
    u = B + q + "/" + FILES[kind]
    for s, cs in parts(u):
        main, co, reg, head = None, [], None, None
        for l in lines(u, s, cs):
            f = l.decode("latin-1").rstrip("\r").split(";")
            if head is None:
                head = f
                if f[:4] != ["CPF_CNPJ", "TIPO_PESSOA", "TIPO_DEVEDOR", "NOME_DEVEDOR"] or f[-1] != "VALOR_CONSOLIDADO": raise SystemExit(f"the columns changed: {f}")
                I = {c: i for i, c in enumerate(f)}; continue
            if len(f) != len(head): st["line cut or odd"] += 1; continue
            st["lines"] += 1; k = f[I["NUMERO_INSCRICAO"]]
            if k != reg: flush(main, co, kind); main, co, reg = None, [], k
            jur = "jur" in f[1].lower(); doc = re.sub(r"\D", "", f[0]); n = bare(f[3])
            if f[2].upper() == "PRINCIPAL":
                if jur and len(doc) == 14 and n: main = (doc[:8], n, f[I["UF_DEVEDOR"]].strip(), f[I["TIPO_SITUACAO_INSCRICAO"]].strip(), day(f[I["DATA_INSCRICAO"]].strip()), f[I["INDICADOR_AJUIZADO"]].strip().upper() == "SIM", f[I["VALOR_CONSOLIDADO"]].strip() or "0")
            elif n and (not jur or len(doc) == 14): co.append((jur, doc if jur else (m := re.sub(r"[^\d]", "", f[0]))[-6:] if len(re.sub(r"[^\d]", "", f[0])) >= 6 else "", n))
        flush(main, co, kind); print(kind, dict(st), flush=True)
D.close(); P.close()
for x in ("d", "p"): subprocess.run(["sort", "-S", "1G", "-T", "/tmp", "-o", f"{TMP}.{x}", f"{TMP}.{x}"], check=True, env={**os.environ, "LC_ALL": "C"})
W = writer("brtax-v1"); made = set()
def company(root, nm, uf):
    b = company_bid("BR-CNPJ", root)
    if root not in made: made.add(root); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"BR-CNPJ:{root}"], "country": "BR", "region": uf, "ev": ev})); W.put("ids", b, {"id": f"BR-CNPJ:{root}", "bid": b, "method": "official_id"})
    return b
def groups(path):
    k, g = None, []
    for l in open(path):
        r = l.rstrip("\n").split("|")
        if r[0] != k:
            if g: yield k, g
            k, g = r[0], []
        g.append(r)
    if g: yield k, g
for root, g in groups(TMP + ".d"):
    b = company(root, g[0][1], g[0][2]); tot = sum(float(r[4]) for r in g); d = min((r[5] for r in g if r[5]), default=None); court = any(r[6] == "True" for r in g); kinds = sorted({TAX[r[3]] for r in g}); n = len(g); st["companies with a debt in collection"] += 1; st["of these in court"] += court
    W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "tax_debt", "kind_of_action": "tax_debt", "subject": "tax", "headline": f"Federal debt in collection ({' and '.join(kinds)}): {n} registration{'s' if n > 1 else ''} {f"since {d}" if d else "(day not stated)"}{', in court collection' if court else ''}",
        "authority": "Brazil, Attorney General of the National Treasury", "from_date": d, "status": "active", "penalty": round(tot, 2), "currency": "BRL", "register": "federal debt register", "in_court": court or None, "cases": n, "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev}))
seen = set()
for root, g in groups(TMP + ".p"):
    b = company(root, g[0][4], g[0][5]); who = {}
    for r in g:
        k = (r[1], r[2], " ".join(norm(r[3]))); x = who.setdefault(k, [r[3], 0, 0, None]); x[1] += 1; x[2] += r[6] == "1"; x[3] = min(filter(None, (x[3], r[7])), default=None)
    st["companies with somebody answerable beside them"] += 1; st["of these with a person"] += any(k[0] == "F" for k in who)
    for (t, doc, key), (n, all_, live, d) in who.items():
        if not key: continue
        if t == "J": x = company_bid("BR-CNPJ", doc); m = "official_id"; rec = {"bid": x, "kind": "company", "name": n, "ids": [f"BR-CNPJ:{doc}"], "country": "BR", "ev": ev}; st["company to company ties"] += 1
        else: x = person_bid(f"BR-PERSON:{key}|***{doc}**" if doc else f"BR-PGFN-LOCAL:{root}|{key}"); m = "name+masked_id" if doc else "unresolved_local"; rec = {"bid": x, "kind": "person", "name": n.title() if n.isupper() else n, "country": "BR", "method": m}; st["person to company ties"] += 1
        if x not in seen: seen.add(x); W.put("entities", x, rec); st["people"] += t == "F"
        link(W, {"from": x, "to": b, "type": "answers_for_debt", "role": "Held answerable with the company for its federal tax debt", "debts": all_, "debts_in_collection": live, "from_date": d, "status": "active" if live else "recorded", "basis": "source_states", "conf": 0.95, "method": m, "ev": ev})
for x in ("d", "p"): os.remove(f"{TMP}.{x}")
if not TEST and st["companies with a debt in collection"] < 4_000_000 and not ONLY: raise SystemExit("too few companies read: nothing written")
W.close(dict(st))
