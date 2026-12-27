"""bgstate-v1: who runs Bulgaria's State-owned enterprises (railways, energy, arms makers, ports, hospitals, forests) and which ministry or State holding owns them: the single register of public enterprises kept by the Agency for Public Enterprises
and Control, https://reports.appk.government.bg . One page per enterprise: company number, the State's share in percent and who holds it, the members of the bodies that manage and control it, line of business.
Terms (https://appk.government.bg/bg/terms): the content "може да се използва свободно, освен ако изрично не е посочено" ... "изисква единствено цитиране" (may be used freely unless expressly stated otherwise; only citation is required).
A person with three names carries the key build_live.py gives, so one who also sits in a company of the national register is one person. Not kept: telephone, e-mail, street, nationality. Prints counts only.
Usage: build_bgstate.py | build_bgstate.py test [how many enterprises]"""
import collections, html, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import foreign
SITE = "https://reports.appk.government.bg"; st = collections.Counter()
BG = dict(zip("абвгдежзийклмнопрстуфхцчшщъьюяыэ", "a b v g d e zh z i y k l m n o p r s t u f h ts ch sh sht a y yu ya y e".split()))   # the official Bulgarian way of writing names in Latin letters, as build_live.py
UP, LO = str.maketrans({k.upper(): v.upper() for k, v in BG.items()} | BG), str.maketrans({k.upper(): v.capitalize() for k, v in BG.items()} | BG)
lat = lambda s: s.translate(UP if s.isupper() else LO); per = lambda n: " ".join(w.capitalize().translate(LO) if "-" not in w else "-".join(p.capitalize().translate(LO) for p in w.split("-")) for w in n.split())
def lines(t):
    t = re.sub(r"(?is)<(script|style|header|footer|nav).*?</\1>", "", t); t = html.unescape(re.sub(r"<[^>]*>", "\n", t)); return [x for x in (clean(l) for l in t.split("\n")) if x]
ALL = {}; p = 0
while p < 200:   # the list, ten to a page
    t = curl(f"{SITE}/public/Public/Companies?searchType=company&page={p}", 90).decode("utf-8", "replace"); new = 0
    for c in re.split(r'(?=<div class="p-4 rounded)', t)[1:]:
        i = re.search(r"CompanyDetails/(\d+)", c)
        if not i or i[1] in ALL: continue
        L = lines(c); k = next((n for n, x in enumerate(L) if x == "Държавно участие"), None); ALL[i[1]] = (L[k + 1] if k is not None and k + 1 < len(L) else "", "Активно" in L); new += 1
    p += 1; time.sleep(1)
    if not new and p > 2 or TEST and ARGS and len(ALL) >= int(ARGS[0]): break
st["enterprises listed"] = len(ALL)
if not TEST and len(ALL) < 200: raise SystemExit(f"only {len(ALL)} enterprises listed: nothing written")
FORM = {"ЕАД": "Single-owner joint-stock company", "АД": "Joint-stock company", "ЕООД": "Single-owner limited company", "ООД": "Limited company", "ДП": "State enterprise"}
HEAD = {"ЕИК/Булстат", "Вид", "Правна форма", "Седалище и адрес на управление", "Орган, упражняващ правата на държавата", "Членове на органите на управление и контрол", "КИД 2008", "Категория на предприятието по смисъла на ЗС", "Предмет на дейност", "Счетоводните стандарти, които предприятието прилага", "Телефон:", "E-mail:", "Уеб сайт:", "Филтрирай по:"}
W = writer("bgstate-v1"); seen = set()
def owner(n, ev):
    n = clean(n.strip(' "„“”')); k = " ".join(norm(lat(n)))
    if re.search(r"\b(ЕАД|АД|ЕООД|ООД)\b", n, re.I): x, how = foreign.bid("BG", None, lat(n))[0], "country+name"; r = {"bid": x, "kind": "company", "name": lat(n), "name_local": n, "country": "BG", "identity": "unresolved", "ev": ev}
    else: x, how = company_bid("GOV-BODY", f"BG|{k}"), "register_record"; r = {"bid": x, "kind": "company", "name": lat(n), "name_local": n, "country": "BG", "legal_form": "State body", "ev": ev}
    if x not in seen: seen.add(x); W.put("entities", x, r); st["owning bodies"] += 1
    return x, how
for i, (stake, active) in list(ALL.items())[:int(ARGS[0]) if TEST and ARGS else None]:
    L = lines(curl(f"{SITE}/Public/Public/CompanyDetails/{i}", 90).decode("utf-8", "replace")); time.sleep(1); F = collections.defaultdict(list); h = None
    for x in L:
        if x in HEAD: h = x
        elif h: F[h].append(x)
    n = re.sub(r"\D", "", (F["ЕИК/Булстат"] or [""])[0]); k = L.index("За предприятието") if "За предприятието" in L else 0; name = L[k - 1] if k else ""; url = f"{SITE}/Public/Public/CompanyDetails/{i}"; ev = {"src": "bg-appk", "seen": DAY, "as_of": DAY, "url": url}
    if len(n) != 9 or not name: st["pages without a company number, left out"] += 1; continue
    form = (F["Правна форма"] or [""])[0]; b = company_bid("BG-EIK", n); W.put("entities", b, no({"bid": b, "kind": "company", "name": clean(f"{lat(name)} {lat(form) if form in FORM and form not in name.split() else ''}"), "name_local": name, "ids": [f"BG-EIK:{n}"], "country": "BG", "legal_form": FORM.get(form) or lat(form) or None, "status": "Active" if active else "Not active in the register of public enterprises", "ownership_kind": "owned by the State", "ev": ev})); W.put("ids", b, {"id": f"BG-EIK:{n}", "bid": b, "method": "official_id"}); st["enterprises"] += 1
    m = re.match(r"\s*(\d+(?:[.,]\d+)?)\s*%\s*(.*)$", stake); pct = float(m[1].replace(",", ".")) if m else None; own = (F["Орган, упражняващ правата на държавата"] or [m[2] if m else ""])[0]
    if own and (pct is None or 0 < pct <= 100):
        x, how = owner(own, ev); st["enterprises with their owner named"] += 1; st["with the exact share"] += pct is not None
        if x != b: link(W, {"from": x, "to": b, "type": "controls" if pct is None or pct >= 25 else "holds_shares", "role": "Exercises the State's rights as owner", "share_pct": pct if pct and pct >= 25 else None, "pct": pct if pct and pct < 25 else None, "as_of": DAY, "status": "active", "basis": "source_states", "conf": .9, "method": how, "ev": ev})
    got = 0
    for x in F["Членове на органите на управление и контрол"]:
        q = clean(x.split(",")[0]); w = q.split()
        if not 2 <= len(w) <= 5 or not re.fullmatch(r"[А-Яа-я\- ]+", q): st["entries that are not a person's name, left out"] += 1; TEST and os.environ.get("SHOW") and print("LEFT", q); continue
        z, how, sure = (person_bid(f"BG-PERSON:{' '.join(sorted(norm(lat(q))))}"), "three_names", .75) if len(w) == 3 else (person_bid(f"BG-PERSON-LOCAL:{n}|{' '.join(sorted(norm(lat(q))))}"), "unresolved_local", .5)
        if z not in seen: seen.add(z); W.put("entities", z, {"bid": z, "kind": "person", "name": per(q), "name_local": q.title(), "method": how, "ev": ev}); st["people"] += 1
        got += 1; st["posts"] += 1; link(W, {"from": z, "to": b, "type": "officer_of", "role": "Member of the bodies that manage and control the enterprise", "as_of": DAY, "status": "active", "basis": "source_states", "conf": sure, "method": how, "ev": ev})
    st["enterprises with a named person"] += got > 0
if not TEST and st["enterprises with a named person"] < 150: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
