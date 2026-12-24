"""Reads the open file of the Russian register of legal entities (state of February 2022, ofdata.ru) while it is still arriving, and keeps what the graph needs:
the company, its dates, owners with exact share and first day, directors, managing companies, funds, successors, and the tax office's own marks (entry not reliable, access restricted, director disqualified).
The personal tax number is kept in this folder only, to tell that two entries are one person; build_ru.py never writes it."""
import struct, zlib, orjson, gzip, os, sys, time, multiprocessing as mp
Z = "dl/egrul.json.zip"; OUT = "x"; os.makedirs(OUT, exist_ok=True)
L = lambda x: x if isinstance(x, list) else [x] if x else []
def dt(x): x = x or {}; return (x.get("ГРНДатаПерв") or x.get("ГРНДата") or {}).get("ДатаЗаписи")
def pct(d):
    d = d or {}; r = d.get("РазмерДоли") or {}
    try:
        if "Процент" in r: return round(float(r["Процент"]), 4)
        if "ДробДесят" in r: return round(100 * float(r["ДробДесят"]), 4)
        if "ДробПрост" in r: return round(100 * float(r["ДробПрост"]["Числит"]) / float(r["ДробПрост"]["Знаменат"]), 4)
    except (ValueError, ZeroDivisionError, TypeError, KeyError): pass
    return None
def nom(d):
    try: return float((d or {}).get("НоминСтоим"))
    except (TypeError, ValueError): return None
nm = lambda f: " ".join(x for x in (f.get("Фамилия"), f.get("Имя"), f.get("Отчество")) if x) if isinstance(f, dict) else ""
def bad(x, k): b = x.get(k); return (L(b)[0].get("ГРНДата") or {}).get("ДатаЗаписи") or 1 if b else None
def cit(x):
    g = L(x.get("СвГраждФЛ")); g = g[0] if g else {}; return g.get("ОКСМ") or {"1": "643", "3": "0"}.get(g.get("КодГражд"))
def org(x): x = L(x); x = x[0] if x else {}; return [x.get("НаимЮЛПолн"), x.get("ИНН"), x.get("ОГРН")]
def adr(a):
    p = []; F = a.get("СвАдрЮЛФИАС"); R = a.get("АдресРФ")
    if F:
        F = L(F)[0]; p = [F.get("Индекс"), F.get("НаимРегион")] + [" ".join(str(z) for z in (y.get("Тип") or y.get("Вид"), y.get("Наим") or y.get("Номер")) if z) for k in ("НаселенПункт", "ЭлПланСтруктур", "ЭлУлДорСети", "Здание", "ПомещЗдания") for y in L(F.get(k))]
    elif R:
        R = L(R)[0]; g = lambda k, t, n: " ".join(z for z in ((R.get(k) or {}).get(t), (R.get(k) or {}).get(n)) if z) if isinstance(R.get(k), dict) else None
        p = [R.get("Индекс"), g("Регион", "НаимРегион", "ТипРегион"), g("Район", "НаимРайон", "ТипРайон"), g("Город", "ТипГород", "НаимГород"), g("НаселПункт", "ТипНаселПункт", "НаимНаселПункт"), g("Улица", "ТипУлица", "НаимУлица"), R.get("Дом"), R.get("Корпус"), R.get("Кварт")]
    return ", ".join(str(x) for x in p if x)
def person(x):
    f = L(x.get("СвФЛ")); f = f[0] if f else {}; n = nm(f); z = L(x.get("СвФИОЗАГС")); z = nm(z[0]) if z else None; return n, (z if z and z != n else None), f.get("ИННФЛ")
def rec(r):
    D = r["data"]; N = D.get("СвНаимЮЛ") or {}; s = L(N.get("СвНаимЮЛСокр")); e = L(N.get("СвНаимЮЛПолнИн")); U = D.get("СвУчредит") or {}; W, Zl = [], []; X = L(D.get("СвПрекрЮЛ")); X = X[0] if X else {}
    for x in L(U.get("УчрФЛ")):
        n, al, inn = person(x); d = x.get("ДоляУстКап"); d = L(d)[0] if d else {}
        if x.get("ОгрДосСв") and not n: W.append(["X", "F", dt(x), pct(d)]); continue
        W.append(["F", n, al, inn, dt(x), pct(d), nom(d), bad(x, "СвНедДанУчр"), cit(x)])
    for x in L(U.get("УчрЮЛРос")):
        o = org(x.get("НаимИННЮЛ")); d = L(x.get("ДоляУстКап")); d = d[0] if d else {}
        if x.get("ОгрДосСв") and not o[0]: W.append(["X", "R", dt(x), pct(d)]); continue
        W.append(["R", *o, dt(x), pct(d), nom(d), bad(x, "СвНедДанУчр")])
    for x in L(U.get("УчрЮЛИн")):
        o = org(x.get("НаимИННЮЛ")); d = L(x.get("ДоляУстКап")); d = d[0] if d else {}; g = L(x.get("СвРегИн")); g = g[0] if g else {}; q = L(x.get("СвНаимЮЛПолнИн")); q = q[0].get("НаимПолн") if q else None
        if x.get("ОгрДосСв") and not o[0]: W.append(["X", "I", dt(x), pct(d)]); continue
        W.append(["I", o[0], q, g.get("ОКСМ"), g.get("НаимСтран"), g.get("РегНомер"), g.get("АдрСтр"), dt(x), pct(d), nom(d), bad(x, "СвНедДанУчр"), o[1]])
    for x in L(U.get("УчрРФСубМО")):
        v = L(x.get("ВидНаимУчр")); v = v[0] if v else {}; d = L(x.get("ДоляУстКап")); d = d[0] if d else {}; b = L(x.get("СвОргОсущПр")); W.append(["G", v.get("КодУчрРФСубМО"), v.get("НаимМО"), v.get("НаимРегион"), org(b[0].get("НаимИННЮЛ")) if b else None, dt(x), pct(d), nom(d)])
    for x in L(U.get("УчрПИФ")):
        v = L(x.get("СвНаимПИФ")); d = L(x.get("ДоляУстКап")); d = d[0] if d else {}; b = L(x.get("СвУпрКомпПИФ")); W.append(["P", v[0].get("НаимПИФ") if v else None, org(b[0].get("УпрКомпПиф")) if b else None, dt(x), pct(d), nom(d)])
    if U.get("ОгрДосСв"): W.append(["X", "", dt(U), None])
    for k in ("УчрФЛ", "УчрЮЛРос", "УчрЮЛИн"):
        for x in L(U.get(k)):
            for z in L(x.get("СвОбрем")):
                for y in L(z.get("СвЗалогДержФЛ")): f = person(y); Zl.append(["F", f[0], f[2], dt(y)])
                for q in ("СвЗалогДержЮЛРос", "СвЗалогДержЮЛРФ", "СвЗалогДержЮЛ"):
                    for y in L(z.get(q)): Zl.append(["R", *org(y.get("НаимИННЮЛ")), dt(y)])
    M = []
    for x in L(D.get("СведДолжнФЛ")):
        n, al, inn = person(x); j = L(x.get("СвДолжн")); j = j[0] if j else {}; q = L(x.get("СвДискв"))
        if not n: M.append(["X", dt(x)]); continue
        M.append([n, al, inn, j.get("НаимДолжн") or j.get("НаимВидДолжн"), dt(x), bad(x, "СвНедДанДолжнФЛ"), cit(x), q[0].get("ДатаОкончДискв") if q else None])
    G = [[*org(x.get("НаимИННЮЛ")), dt(x)] for x in L(D.get("СвУпрОрг"))]; A = L(D.get("СвАдресЮЛ")); A = A[0] if A else {}; K = L((D.get("СвОКВЭД") or {}).get("СвОКВЭДОсн")); st = [y.get("НаимСтатусЮЛ") for x in L(D.get("СвСтатус")) + L(D.get("СвРеорг")) for y in L(x.get("СвСтатус"))]
    o = {"o": r.get("ogrn") or D.get("ОГРН"), "i": r.get("inn") or D.get("ИНН"), "n": s[0].get("НаимСокр") if s else r.get("name"), "f": N.get("НаимЮЛПолн") or r.get("full_name"), "e": e[0].get("НаимПолн") if e else None, "l": D.get("КодОПФ"), "d": (D.get("СвОбрЮЛ") or {}).get("ДатаРег") or D.get("ДатаОГРН"), "v": D.get("ДатаВып"),
         "x": X.get("ДатаПрекрЮЛ"), "xr": (X.get("СпПрекрЮЛ") or {}).get("КодСпПрекрЮЛ"), "s": st, "c": (lambda c: c[0].get("СумКап") if c else None)(L(D.get("СвУстКап"))), "a": adr(A), "u": bad(A, "СвНедАдресЮЛ"), "k": [K[0].get("КодОКВЭД"), K[0].get("НаимОКВЭД")] if K else None,
         "su": [[x.get("НаимЮЛПолн"), x.get("ИНН"), x.get("ОГРН"), dt(x)] for x in L(D.get("СвПреем"))], "pr": [[x.get("НаимЮЛПолн"), x.get("ИНН"), x.get("ОГРН")] for x in L(D.get("СвПредш"))][:6], "w": W, "m": M, "g": G, "z": Zl}
    return {k: v for k, v in o.items() if v not in (None, "", [])}
def work(a):
    n, name, b = a
    try: J = orjson.loads(zlib.decompress(b, -15))
    except Exception as e: return n, 0, 0, name + " " + type(e).__name__
    out, bad_ = [], 0
    for r in J:
        try: out.append(orjson.dumps(rec(r)))
        except Exception as e:
            bad_ += 1
            if bad_ == 1: print("record not read", name, type(e).__name__, str(e)[:100], flush=True)
    p = f"{OUT}/{n:05d}.jl.gz"; open(p + ".part", "wb").write(gzip.compress(b"\n".join(out) + b"\n", 1)); os.replace(p + ".part", p); return n, len(out), bad_, None
def chunks():
    f = open(Z, "rb"); n = 0; total = int(sys.argv[1])
    def take(k):
        at = f.tell()
        while os.path.getsize(Z) < at + k and os.path.getsize(Z) < total: time.sleep(2)
        return f.read(k)
    while True:
        h = take(30)
        if h[:4] != b"PK\x03\x04": return
        _, ver, fl, me, t, d, crc, cs, us, nl, xl = struct.unpack("<IHHHHHIIIHH", h); name = take(nl).decode(); x = take(xl)
        if fl & 8 or cs == 0xFFFFFFFF: raise SystemExit("sizes are not in the header")
        b = take(cs)
        if not os.path.exists(f"{OUT}/{n:05d}.jl.gz"): yield n, name, b
        n += 1
if __name__ == "__main__":
    T, N, B, t0 = 0, 0, 0, time.time()
    with mp.Pool(int(os.environ.get("W", 2))) as P:
        sem = mp.BoundedSemaphore(12)
        def fed():
            for c in chunks(): sem.acquire(); yield c
        for n, k, b, err in P.imap_unordered(work, fed()):
            sem.release(); T += k; N += 1; B += b
            if err: print("FILE NOT READ", n, err, flush=True)
            if N % 500 == 0: print(N, "files", T, "companies", B, "not read", round(time.time() - t0), "s", flush=True)
    print("DONE", N, T, B, round(time.time() - t0), flush=True)
