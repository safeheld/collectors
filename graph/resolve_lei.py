"""LEI records whose national registration number is missing or is a regulator's number (Monzo's carries its FCA number, not its
Companies House number) are joined to the national register when country, legal name and postcode all agree and exactly one
company on each side fits, or when the full legal name, legal form included, belongs to exactly one live company in the whole register. Buckingham inference, labelled as such."""
import gzip, json, os, re, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import unicodedata
from resolve_keys import key, other_script
from legalname import legal
import groups
canon = groups.load(skip=("resolve-lei-v1", "resolve-v1"))   # never treat our own last output as already joined
BUILDS = {"CN": "cnlisted-v1", "GB": "uk-v1", "FR": "fr-v1", "EE": "ee-v1", "NO": "no-v1", "FI": "fi-v1", "LV": "lv-v1", "CZ": "cz-v1", "SE": "se-v1", "CH": "ch-v1", "SK": "sk-v1", "AU": "au-v1", "IN": "in2-v1", "LT": "lt-v1", "GE": "ge-v1", "KR": "krins-v1", "EC": "ecmd-v1", "DO": "do-v1", "MN": "mn-v1", "MX": "mx-v1", "JP": "jp-v1", "PL": "pl-v1", "RO": "ro-v1", "DK": "dk-v1", "UA": "ua-v1", "CO": "co-v1", "HK": "hk-v1", "DE": "de-v1", "ES": "es-v1", "RU": "ru-v1", "TW": "reg4-v1", "AR": "reg5-v1", "CL": "reg8-v1"}
NUMBERED = {"GB", "FR", "MX", "CO", "DE", "ES", "HK", "TW", "AR", "CL", "IN", "LT", "GE", "KR", "EC", "CN"}   # here the number on the LEI record is a regulator's, a court's or written another way: a record that has one can still be waiting for its register
def full(c, n):   # the whole name, legal form included; names in another script are compared as written
    if c == "KR" and other_script(n): x = re.sub(r"[\s・.,()]", "", re.sub(r"\(주\)|㈜|주식회사|\(유\)|유한회사|유한책임회사", "", unicodedata.normalize("NFKC", str(n)))).upper(); return f"KR={x}" if len(x) >= 4 else None
    if other_script(n): x = re.sub(r"[\s・.,()]", "", unicodedata.normalize("NFKC", str(n))).upper().replace("證", "証").replace("髙", "高"); return f"{c}={x}" if len(x) >= 6 else None
    k, f = legal(c, n); return f"{c}={k}#{f or ''}" if k and (f or " " in k) and len(k.replace(" ", "")) + len(f or "") >= 8 else None   # "Balear de Reparto, S.L." and "BALEAR DE REPARTO SL" are one name
pc = lambda x: re.sub(r"[^A-Z0-9]", "", str(x or "").upper())
def scan(b):
    for i in range(NS):
        d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
        for line in gzip.decompress(d).decode().split("\n") if d else []:
            if line: yield line
lei = {}; whole = {}; st = collections.Counter()
for line in scan("uk-v1"):
    if '"src":"gleif"' not in line: continue
    e = json.loads(line); c = (e.get("country") or "")[:2].upper(); z = pc(e.get("postcode"))
    if c not in BUILDS or not e["bid"].startswith("co_") or e["bid"] in canon or e.get("kind") != "company" or len(e.get("ids") or []) > 1 and c not in NUMBERED: continue
    k, w = key(c, e.get("name")), full(c, e.get("name"))
    if w: whole[w] = None if w in whole else e["bid"]
    if k and z: lei[(k, z)] = None if (k, z) in lei else e["bid"]; st["lei_unjoined_" + c] += 1
print("unjoined LEI records", dict(st), flush=True)
nat = {}; only = {}; gone_ = re.compile(r"dissol|closed|ceased|struck|removed|no longer|inactive|liquidat", re.I)
for c, b in BUILDS.items():
    for line in scan(b):
        if '"src":"gleif"' in line or '"unresolved"' in line: continue
        e = json.loads(line)
        if e.get("kind") != "company" or not e.get("ids") or e.get("one_person") or str(e.get("legal_form") or "").startswith("Branch") or (e.get("country") or c)[:2].upper() != c: continue
        for w in {full(c, e.get(q)) for q in ("name", "name_local") if e.get(q)}:
          if whole.get(w) and not gone_.search(str(e.get("status") or "")) and not e.get("dissolved"): only[w] = None if (w in only and only[w] != e["bid"]) else e["bid"]
        q = (key(c, e.get("name")), pc(e.get("postcode")))
        if lei.get(q): nat[q] = None if (q in nat and nat[q] != e["bid"]) else e["bid"]
    print("register", b, len(nat), flush=True)
W = Writer("resolve-lei-v1", ["links"]); st = collections.Counter()
for q, t in nat.items():
    f = lei[q]
    if not t or t == f: st["ambiguous"] += 1; continue
    st["joined_" + q[0][:2]] += 1
    l = {"from": f, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.93, "method": "country+legal_name+postcode",
         "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "key": q[0]}}
    W.put("links", f, l); W.put("links", t, l)
done = {lei[q] for q, t in nat.items() if t and t != lei[q]}
for w, t in only.items():
    f = whole[w]
    if not t or t == f or f in done or canon.get(t, t) == canon.get(f, f): st["whole_name_not_settled"] += 1; continue
    st["joined_whole_name_" + w[:2]] += 1
    l = {"from": f, "to": t, "type": "same_as", "basis": "buckingham_infers", "state": "probable", "conf": 0.9, "method": "country+full_legal_name_unique_in_register", "ev": {"src": "buckingham-resolver", "seen": time.strftime("%Y-%m-%d"), "key": w}}
    W.put("links", f, l); W.put("links", t, l)
print("lei", dict(st), flush=True); W.close(dict(st))
