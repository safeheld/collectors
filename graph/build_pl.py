"""Poland into the graph from the National Court Register (KRS open API): companies with their register, tax and statistical numbers,
seat, capital, corporate shareholders with their stake, and liquidation, bankruptcy and restructuring entries. Private individuals
are not named by the open register, so an individual owner is counted but not identified. Prints counts only."""
import collections, gzip, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import foreign
DAY = time.strftime("%Y-%m-%d"); dmy = lambda x: "-".join(reversed(x.split("."))) if re.match(r"\d\d\.\d\d\.\d{4}$", x or "") else None
FORM = {"SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ": "Limited liability company (sp. z o.o.)", "SPÓŁKA AKCYJNA": "Joint-stock company (S.A.)", "SPÓŁKA JAWNA": "General partnership", "SPÓŁKA KOMANDYTOWA": "Limited partnership", "SPÓŁKA PARTNERSKA": "Professional partnership", "PROSTA SPÓŁKA AKCYJNA": "Simple joint-stock company (P.S.A.)", "SPÓŁKA KOMANDYTOWO-AKCYJNA": "Partnership limited by shares", "SPÓŁDZIELNIA": "Cooperative", "FUNDACJA": "Foundation", "STOWARZYSZENIE": "Association"}
def money(x):   # "1824 UDZIAŁY O ŁĄCZNEJ WYSOKOŚCI 912000,00 ZŁ" -> 912000.0
    m = re.findall(r"(\d[\d .]*(?:,\d{1,2})?)\s*(?:,-)?\s*(?:ZŁ|PLN)", (x or "").upper())
    try: return float(re.sub(r"[ .]", "", m[-1]).replace(",", ".")) if m else None
    except ValueError: return None
def cap(d):
    k = (d.get("kapital") or {}).get("wysokoscKapitaluZakladowego") or {}
    try: return float(re.sub(r"[ \u00a0]", "", str(k.get("wartosc") if isinstance(k, dict) else k)).replace(".", "" if "," in str(k) else ".").replace(",", ".")), (k.get("waluta") if isinstance(k, dict) else "PLN") or "PLN"
    except (TypeError, ValueError): return None, None
def first_date(x):
    m = re.search(r"\d\d\.\d\d\.\d{4}", json.dumps(x)); return dmy(m.group(0)) if m else None
NEW, AS_OF = {}, DAY   # companies with an entry since the register was read, from the daily lists; every other company is unchanged up to the last of those days
def lines(k):
    if isinstance(k, list): yield from (NEW[x] for x in k); return
    for line in gzip.decompress(store.get(k)).decode().split("\n"):
        if line:
            r = json.loads(line)
            if r["krs"] not in NEW: yield r
            elif NEW[r["krs"]].get("gone"): yield {**r, "struck": True}
def one(k):
    out, st, stub = collections.defaultdict(list), collections.Counter(), {}
    def put(kind, b, r): out[(kind, shard(b))].append(json.dumps(r, ensure_ascii=False, separators=(",", ":")))
    for r in lines(k):
        if r.get("gone"): continue
        d, p = r.get("d1") or {}, (r.get("d1") or {}).get("danePodmiotu") or {}; nm = " ".join(str(p.get("nazwa") or "").split())
        if not nm: st["no_name"] += 1; continue
        b = company_bid("PL-KRS", r["krs"]); i = p.get("identyfikatory") or {}; nip, reg = re.sub(r"\D", "", i.get("nip") or ""), re.sub(r"\D", "", i.get("regon") or ""); ids = ["PL-KRS:" + r["krs"]] + (["PL-NIP:" + nip] if len(nip) == 10 else []) + (["PL-REGON:" + reg[:9]] if len(reg) >= 9 else [])
        a = (d.get("siedzibaIAdres") or {}).get("adres") or {}; six = r.get("d6") or {}; c, cur = cap(d); form = p.get("formaPrawna") or ""
        bank = six.get("postepowanieUpadlosciowe"); rest = next((v for x, v in six.items() if v and ("estrukturyz" in x or "kladowe" in x.lower() or "aprawcze" in x)), None); liq = six.get("likwidacja") or six.get("likwidacjaPZ"); sus = six.get("zawieszenieWznowienie")
        s = "Struck off the register" if r.get("struck") else "Bankruptcy proceedings" if bank else "In liquidation" if liq else "Active"
        e = {"bid": b, "kind": "company", "name": nm, "ids": ids, "country": "PL", "legal_form": FORM.get(form, form.capitalize()) or None, "status": s, "founded": dmy(r.get("registered")), "address": " ".join(x for x in (a.get("ulica"), a.get("nrDomu")) if x) or None, "postcode": a.get("kodPocztowy"), "city": (a.get("miejscowosc") or "").title() or None,
             "capital": c, "capital_currency": cur, "last_entry": dmy(r.get("last_entry")), "business_suspended_entry": True if sus else None, "ev": {"src": "pl-krs", "seen": AS_OF, "url": "https://wyszukiwarka-krs.ms.gov.pl/"}}
        put("entities", b, {x: v for x, v in e.items() if v}); st["companies"] += 1; st["status_" + s] += 1
        for x in ids: put("ids", b, {"id": x, "bid": b, "method": "official_id"})
        for kind, L in (("sh", d.get("wspolnicySpzoo")), ("sole", d.get("jedynyAkcjonariusz")), ("partner", d.get("wspolnicyPartnerzy"))):
            for w in L if isinstance(L, list) else [L] if L else []:
                if not isinstance(w, dict): continue
                n = " ".join(str(w.get("nazwa") or "").split()); v = money(w.get("posiadaneUdzialy")); pct = 100.0 if w.get("czyPosiadaCaloscUdzialow") or kind == "sole" else round(100 * v / c, 1) if v and c and v <= c else None
                if not n: st["individual_owners_not_named"] += 1; continue
                kn = str(w.get("krs", {}).get("krs") if isinstance(w.get("krs"), dict) else w.get("krs") or "")
                if re.match(r"\d{10}$", kn) and int(kn): x, m, cf = company_bid("PL-KRS", kn), "official_id", 1.0
                else: x, m, cf = foreign.bid(None, None, n)[0], "name", 0.6; stub[x] = {"bid": x, "kind": "company", "name": n, "identity": "unresolved", "ev": {"src": "pl-krs", "seen": AS_OF}}
                if x == b: continue
                l = {"from": x, "to": b, "type": "controls", "share_pct": pct, "share_band": "100%" if pct == 100 else None, "control": ["partner"] if kind == "partner" else None, "status": "active", "basis": "source_states", "conf": cf, "method": m, "ev": {"src": "pl-krs", "seen": AS_OF}}
                l = {q: z for q, z in l.items() if z is not None}; put("links", b, l); st["corporate_owners"] += 1; st["owners_with_stake"] += pct is not None
                if shard(x) != shard(b): put("links", x, l)
        for ev, x in (("insolvency_proceeding", bank), ("court_reorganisation", rest), ("liquidation", liq)):
            if x: put("links", b, {"from": b, "to": b, "type": "event", "event": ev, "from_date": first_date(x), "to_date": None, "status": "active", "basis": "source_states", "ev": {"src": "pl-krs", "seen": AS_OF}}); st[ev] += 1
    for x, r in stub.items(): put("entities", x, r); st["owners_by_name"] += 1
    return {k: "\n".join(v) + "\n" for k, v in out.items()}, st
if __name__ == "__main__":
    ks = sorted(k for k, _ in store.ls("src/reg-pl/")); print("slices", len(ks), flush=True)
    for k in sorted(k for k, _ in store.ls("src/reg-pl-new/")):
        for line in gzip.decompress(store.get(k)).decode().split("\n"):
            if line: r = json.loads(line); NEW[r["krs"]] = r
        AS_OF = k.split("/")[-1][:10]
    print("read again since", len(NEW), "up to", AS_OF, flush=True); L = sorted(x for x in NEW if not NEW[x].get("gone")); ks += [L[i:i + 2000] for i in range(0, len(L), 2000)]; W = Writer("pl-v1", ["entities", "ids", "links"]); st = collections.Counter()
    with get_context("fork").Pool(4, maxtasksperchild=40) as pool:
        for o, s in pool.imap_unordered(one, ks):
            st.update(s)
            for (kind, i), t in o.items(): W.f[(kind, i)].write(t); W.counts[kind] += t.count("\n")
    print("poland", dict(st), flush=True); W.close(dict(st))
