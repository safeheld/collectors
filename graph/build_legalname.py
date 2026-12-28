"""legalname-v1: owners whom the law itself puts into the business's registered name, read from registers we hold and written as owners:
  Chile      a one-owner company (EIRL) must carry the first name and surname of the person who set it up and owns it (Law 19.857, article 4 b);
  Australia  the registered name of a partnership is the names of its partners, as the partners gave them (Australian Business Register; often first names as initials);
  Brazil     a sole trader's name is the owner's, in full or shortened, and may add the line of work (Civil Code, article 1156): here those with a line of work added; the plain names are read as the owner's by one.py.
Nothing is guessed about companies whose law asks for no such name. Each link says that the name comes from the business's own registered name. Prints counts only.   Usage: build_legalname.py [test]"""
import collections, gzip, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import one
st = collections.Counter(); W = writer("legalname-v1"); NEAR = 4 if TEST else NS; H = os.path.dirname(os.path.abspath(__file__))
def rows(b, i):
    d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); return [json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l] if d else []
def pieces(*builds):   # every record of these builds, eight files at a time; a build cut in four holds every fourth file
    J = [(b.replace("#", str(i % 4)), i) for b in builds for i in range(NEAR)]
    with ThreadPoolExecutor(8) as ex:
        for k in range(0, len(J), 8): 
            for R in ex.map(lambda j: rows(*j), J[k:k + 8]): yield from R
def owner(e, who, role, law, conf):
    nm = " ".join(x if x in one.PART and 0 else x.capitalize() for x in who); src = e.get("ev") or {}; x = person_bid(f"LEGALNAME:{e['bid']}|{' '.join(sorted(who))}")
    W.put("entities", x, {"bid": x, "kind": "person", "name": re.sub(r"\b(De|Da|Do|Dos|Das|E|Del|La|Las|Los|Van|Von|Der)\b", lambda m: m[0].lower(), nm), "country": e.get("country"), "method": "unresolved_local"})
    link(W, {"from": x, "to": e["bid"], "type": "controls", "role": role, "status": "active" if not re.search(r"(?i)cancel|clos|inactiv|dissol|baixad", str(e.get("status") or "")) else "recorded", "basis": "source_states", "conf": conf, "method": "unresolved_local", "stated_as": law, "ev": no({"src": src.get("src"), "seen": src.get("seen") or DAY, "url": src.get("url")})})
FIRST = {w.upper() for w in open(os.path.join(H, "..", "leaders", "firstnames.txt")).read().split()}
# ---- Chile
WP, G2 = collections.Counter(), collections.Counter(); n = 0; LINKW = {"DE", "DEL", "LA", "LAS", "LOS", "Y", "SAN", "DA", "DI", "VON", "VAN"}
for b in ("co-v1", "es-v1", "reg5-v1"):
    for i in range(0, 4 if TEST else 40):
        for e in rows(b, i):
            if e.get("kind") != "person": continue
            w = [x for x in norm(e.get("name")) if x not in LINKW]; WP.update(set(w)); n += 1
            if len(w) == 4:   # two first names and two surnames, in either order: the partner of a known first name is a first name too
                for a, b_ in (((0, 1), (2, 3)), ((2, 3), (0, 1))):
                    if sum(w[x] in FIRST for x in a) == 1 and not any(w[x] in FIRST for x in b_): G2[next(w[x] for x in a if w[x] not in FIRST)] += 1
WC = collections.Counter(); C = []; m = 0; END = re.compile(r"\s+(E ?I ?R ?L|EMPRESA INDIVIDUAL DE RESP\w* ?LIM\w*|EMPRESA INDIVIDUAL)\b.*$")
for e in pieces("ww-v1", "reg5-v1"):
    if e.get("country") != "CL" or e.get("kind") != "company": continue
    w = " ".join(norm(e.get("name")))
    if END.search(w): C.append((e, END.sub("", w).split()))
    else: WC.update(set(w.split())); m += 1
NAMEW = {w for w, k in WP.items() if k >= max(3, n // 100_000) and len(w) > 1 and WC[w] / max(1, m) <= 4 * k / n}; GIVEN = {w for w in FIRST if w in NAMEW} | {w for w, k in G2.items() if k >= 2 and k >= .25 * WP[w] and w in NAMEW}
def person_in(w):   # the last run of words that begins with a first name and goes on with name words only
    best = None; i = 0
    while i < len(w):
        if w[i] in GIVEN:
            j = i + 1
            while j < len(w) and (w[j] in NAMEW or w[j] in LINKW or len(w[j]) == 1): j += 1
            if j == len(w) - 1 and len(w[j]) > 2 and WC[w[j]] <= m // 50_000: j += 1   # a rare surname at the very end
            r = w[i:j]
            while r and (r[-1] in LINKW or len(r[-1]) == 1): r.pop()
            full = [x for x in r if x not in LINKW and len(x) > 1]
            if len(full) >= 2 and not (len(full) == 2 and full[1] in GIVEN and full[1] not in NAMEW): best = r[:7]
            i = max(j, i + 1)
        else: i += 1
    return best
LEFT = []
for e, w in C:
    st["CL one-owner companies"] += 1; p = person_in(w)
    if p: owner(e, p, "Owner (sole owner of an E.I.R.L.)", "the company's registered name, which by Chilean law carries its owner's name (Law 19.857, article 4)", 0.95); st["CL NAMED"] += 1
    else: LEFT.append(" ".join(w))
print(dict(st), "name words", len(NAMEW), "first names", len(GIVEN), flush=True); del C, WC
# ---- Australia
NOTP = re.compile(r"(?i)\b(trust(ee)?s?|pty|ltd|limited|fund|super\w*|estate|partnership|company|co|inc|holdings?|investments?|group|enterprises?|farms?|services?|the|consult\w*|nominees|trading|properties|family|associates|society|club|p/l|t/a|t/as)\b")
def partners(name):
    if re.search(r"\d", name) or re.search(r"(?i)\bT/?AS?\b", name): return []
    P = [re.sub(r"\s+", " ", re.sub(r"[.,]", " ", x)).strip() for x in re.split(r"\s*&\s*|\s+[Aa][Nn][Dd]\s+", name)]
    if not 2 <= len(P) <= 20 or not any(P): return []
    O = []; last = None
    for x in reversed(P):
        t = [y for y in re.sub(r"[^A-Za-z' -]", " ", x).split() if y.upper() not in ("MR", "MRS", "MS", "MISS", "DR")]
        if not t or NOTP.search(x): last = None if t and NOTP.search(x) else last; continue
        full = [y for y in t if len(y) > 1]
        if len(t) == 2 and len(t[1]) <= 2 < len(t[0]): t = t + [last] if last else [t[1], t[0]]   # "CRAIG R AND CHRISTINE A CADMAN"; "JONES PL": surname first
        if len(t) >= 2 and len(t[-1]) > 1 and len(t) <= 5: O.append(t); last = t[-1]
        elif last and len(t) <= 3: O.append(t + [last])   # "LYNETTE & STEVEN CRAPPER": one surname for both
    return O[::-1]
AUX = []
for e in pieces("au-v1"):
    if "Partnership" not in str(e.get("legal_form")): continue
    st["AU partnerships"] += 1; O = partners(e.get("name") or "")
    if not O: st["AU of companies or trusts, or not plain"] += 1; continue
    for t in O[:12]: owner(e, [y.upper() for y in t], "Partner", "the partnership's registered name, which is the names of its partners", 0.9); st["AU partners"] += 1; st["AU partners with a full first name"] += len(t[0]) > 1
    st["AU NAMED"] += 1; st["AU NAMED, a full first name"] += any(len(t[0]) > 1 for t in O); len(AUX) < 4000 and AUX.append((e["name"], O))
print({k: v for k, v in st.items() if k[:2] == "AU"}, flush=True)
# ---- Brazil
BR = one.br_words(store.get, range(4) if TEST else range(32)); BRX = []
for e in pieces("br-one-v1-#"):
    st["BR sole traders"] += 1
    if one.own_name(e, BR): continue
    nm = one.flat(e.get("name")).upper(); w = one._w(re.split(r"\s+-\s*|\s*-\s+|[\"(=]", nm)[0]); cut = next((i for i, x in enumerate(w) if len(x) > 1 and x in BR["trade"] or x in one.TAIL), len(w))
    if re.search(r"\d", nm[:len(" ".join(w[:cut])) + 1]) or re.search(r"\b(LTDA|CIA|EIRELI|ESPOLIO|HERDEIROS|SUCESSORES)\b", nm): continue
    h = w[:cut]
    while h and (h[-1] in one.PART or len(h[-1]) == 1): h.pop()
    k = [x for x in h if x not in one.PART]
    if not (2 <= len(k) <= 7 and len(w[0]) > 2 and k[0] in BR["first"] and all(len(x) == 1 or x in BR["any"] or x == "SA" for x in k[1:]) and (len(k[-1]) > 2 or k[-1] == "SA")): continue
    owner(e, h, "Owner (sole trader)", "the trader's registered name, which by Brazilian law is the owner's own name with the line of work added (Civil Code, article 1156)", 0.95); st["BR NAMED"] += 1; len(BRX) < 4000 and BRX.append((e["name"], " ".join(h)))
st["NAMED"] = st["CL NAMED"] + st["AU NAMED"] + st["BR NAMED"]
if TEST and "show" in ARGS:   # on this machine only
    import random; random.seed(8); print("CL LEFT", random.sample(LEFT, min(40, len(LEFT)))); print("AU", random.sample(AUX, 25)); print("BR", random.sample(BRX, 40))
if not TEST and (st["CL NAMED"] < 150_000 or st["AU NAMED"] < 800_000): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
