"""frseuil-v1: who holds 5% or more of France's listed companies, and who stands behind the holder. Every time a holder crosses a legal threshold (5%, 10%, 15%, 20%, 25%, 30%, 1/3, 50%, 2/3, 90%, 95%) the French markets authority (AMF)
publishes a decision that states the holder, the date, and the exact share of the capital and of the votes. All of them stand in the State's own library of regulated information, https://www.info-financiere.gouv.fr (DILA), under the
Etalab open licence 2.0 ("Sauf mention contraire, tous les contenus de ce site sont sous licence etalab-2.0", foot of every page). The list is read through the site's interface (100 a page), each decision is one short PDF.
Kept: for each company and holder the latest decision; at 5% or more it stands, below it the holding is kept as ended. A company that filed nothing in the last 14 months has left the exchange: its last holdings are written as stated on their day, never as today's. A group acting together is written member by member from the decision's own table. "Contrôlée par ..." in a note gives the
company or person behind the holder. The company is named by its LEI through leibid. Not kept: addresses. A holder's country is read from its address; a holder that is a company is joined to its LEI where one active company of that
country, or for a name with its legal form one in the whole file, carries exactly that name. What has been read is stored (src/frseuil/read.jl.gz), so a run reads only new decisions. Needs pdftotext (poppler-utils), as registers/gazettes.py does.
Prints counts only.   Usage: build_frseuil.py | build_frseuil.py test <folder with .txt of decisions and list.json>"""
import collections, concurrent.futures as cf, gzip, json, os, re, subprocess, sys, time, urllib.parse
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
import dated
import foreign, leibid, leinames; from frseuil_parse import parse
SITE = "https://www.info-financiere.gouv.fr"; API = SITE + "/api/explore/v2.1/catalog/datasets/flux-amf-new-prod/records?"; st = collections.Counter(); DIR = ARGS[0] if TEST else None
SEL = "uin_idt_uin,uin_dat_amf,identificationsociete_iso_nom_soc,identificationsociete_iso_cd_lei,identificationsociete_iso_cd_isi,url_de_recuperation"
def listing():
    if DIR: return json.load(open(os.path.join(DIR, "list.json")))
    out = []
    for w in [f'uin_dat_amf>="{y}-01-01" and uin_dat_amf<"{y + 1}-01-01"' for y in range(2017, int(DAY[:4]) + 1)] + ["uin_dat_amf is null"]:
        off = 0
        while True:
            for k in range(8):
                try: d = json.loads(curl(API + urllib.parse.urlencode({"limit": 100, "offset": off, "order_by": "uin_idt_uin", "select": SEL, "where": f'informationdeposee_inf_stp_pri="023000" and {w}'}), 120)); d["results"]; break
                except (ValueError, KeyError): time.sleep(5 * (k + 1))
            else: raise SystemExit("the list of decisions was not read whole: nothing written")
            out += d["results"]; off += 100
            if off >= d["total_count"] or off >= 9900: break
            time.sleep(.2)
    return out
def text(x):
    if DIR: p = os.path.join(DIR, x["uin_idt_uin"] + ".txt"); return open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else None
    for k in range(3):
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "90", "-A", UA, x["url_de_recuperation"]], capture_output=True)
        if r.stdout[:4] == b"%PDF": time.sleep(.3); return subprocess.run(["pdftotext", "-layout", "-", "-"], input=r.stdout, capture_output=True).stdout.decode("utf-8", "replace")
        if b"404" in r.stderr: st["decisions listed whose file is missing on the State's own server"] += 1; return None
        time.sleep(3 * (k + 1))
def filing():   # companies that filed anything at all in the last 14 months: a company that has left the exchange files no more, and its last holders are not today's
    out = set(); since = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 425 * 86400))
    for f in ("identificationsociete_iso_cd_isi", "identificationsociete_iso_cd_lei"):
        d = json.loads(curl(API + urllib.parse.urlencode({"select": f"{f},count(*) as n", "group_by": f, "where": f'uin_dat_amf>"{since}"', "limit": 5000}), 180)); out |= {r[f] for r in d["results"] if r.get(f) and not set(r[f]) <= {"9"}}
    return out
LIVE = filing()
if len(LIVE) < 600: raise SystemExit(f"only {len(LIVE)} codes of companies that still file: nothing written")
L = [x for x in listing() if x.get("url_de_recuperation")]; st["decisions listed"] = len(L); KEY = "src/frseuil/read.jl.gz"; have = {}
d = store.get(KEY) if not DIR else open(DIR + "/read.jl.gz", "rb").read() if os.path.exists(DIR + "/read.jl.gz") else None
for l in gzip.decompress(d).decode().split("\n") if d else []:
    if l: r = json.loads(l); have[r["id"]] = r
def one(x):
    t = text(x)
    if not t: return None
    o, T = parse(t); return {"id": x["uin_idt_uin"], "o": o, "t": T}
new = [x for x in L if x["uin_idt_uin"] not in have]
with cf.ThreadPoolExecutor(3) as ex:
    for r in ex.map(one, new):
        if r: have[r["id"]] = r
        else: st["decisions whose file did not open"] += 1
d = gzip.compress("\n".join(json.dumps(r, ensure_ascii=False) for r in have.values()).encode()); store.put(KEY, d) if not DIR else open(DIR + "/read.jl.gz", "wb").write(d)
st["decisions read"] = sum(x["uin_idt_uin"] in have for x in L)
# a company listed only by its share code: the same company's LEI from any other decision
ISIN = {x["identificationsociete_iso_cd_isi"]: x["identificationsociete_iso_cd_lei"] for x in L if x["identificationsociete_iso_cd_isi"] and re.fullmatch(r"[A-Z0-9]{18}\d\d", x["identificationsociete_iso_cd_lei"] or "")}
H, NAME, ALIVE = {}, {}, set()   # (company, holder) -> the latest
for x in sorted(L, key=lambda x: x.get("uin_dat_amf") or ""):
    r = have.get(x["uin_idt_uin"]); lei = x["identificationsociete_iso_cd_lei"] or ""
    if not r: continue
    lei = lei if re.fullmatch(r"[A-Z0-9]{18}\d\d", lei) else ISIN.get(x["identificationsociete_iso_cd_isi"]); co = lei or "N:" + " ".join(norm(x["identificationsociete_iso_nom_soc"])); NAME[co] = clean(x["identificationsociete_iso_nom_soc"]); {x["identificationsociete_iso_cd_isi"], lei} & LIVE and ALIVE.add(co); st["decisions with a holding read"] += bool(r["o"])
    if not r["o"]: continue
    filed = (x.get("uin_dat_amf") or "")[:10] or re.sub(r".*_(\d{4})(\d\d)(\d\d)$", r"\1-\2-\3", x["uin_idt_uin"]); P = []
    for o in r["o"]:
        if o["group"]:
            for n, c, v in r["t"]: P.append({"holder": n, "land": None, "person": not is_org(n) and len(n.split()) < 5 and not re.search(r"(?i)famille|holding|financi|invest|sociét|capital|\d", n), "capital": c, "votes": v, "day": o["day"], "behind": None, "concert": True})
            st["groups acting together, members read" if r["t"] else "groups acting together, no table"] += 1
        else: P.append(o)
    for o in P: H[(co, " ".join(norm(o["holder"])))] = dict(o, day=o["day"] if o["day"] and o["day"] <= filed else filed, url=x["url_de_recuperation"])
of = leibid.load() if not TEST else (lambda v: company_bid("LEI", v))
FIRMS = {(o["land"], o["holder"]) for o in H.values() if not o["person"] and o["land"]} | {(o["land"] or "FR", o["behind"][0]) for o in H.values() if o.get("behind") and not o["behind"][1]}; N = leinames.load(FIRMS)
W = writer("frseuil-v1"); seen = set()
def firm(name, land, ev):
    r = N.find(land, name) if land else None
    if r: st["holders joined to an LEI"] += 1; return of(r[0]), "country+legal_name_unique", .8
    b = foreign.bid(land, None, name)[0]
    if b not in seen: seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": name, "country": land, "identity": "unresolved", "ev": ev}))
    return b, "country+name", .6
def man(name, near, ev):
    x = person_bid(f"FR-AMF-LOCAL:{near}|{' '.join(norm(name))}")
    if x not in seen: seen.add(x); W.put("entities", x, {"bid": x, "kind": "person", "name": name, "method": "unresolved_local", "ev": ev})
    return x, "unresolved_local", .5
live = set(); FRESH = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 425 * 86400))   # who stands behind a holder does not depend on the holding: true for 14 months after the notice
for (co, hk), o in sorted(H.items()):
    ev = {"src": "fr-amf-seuils", "seen": DAY, "url": o["url"], "as_of": o["day"]}; b = of(co) if not co.startswith("N:") else foreign.bid("FR", None, NAME[co])[0]
    if b not in seen:
        seen.add(b); W.put("entities", b, no({"bid": b, "kind": "company", "name": NAME[co], "country": None if not co.startswith("N:") else "FR", "ids": None if co.startswith("N:") else [f"LEI:{co}"], "identity": "unresolved" if co.startswith("N:") else None, "listed_note": "Shares traded in Paris" if co in ALIVE else "Its shares were traded in Paris", "ev": ev})); st["companies"] += 1
    x, how, sure = man(o["holder"], b, ev) if o["person"] else firm(o["holder"], o["land"], ev)
    if x == b: continue
    cap, votes = o["capital"], o["votes"]; top = max(cap or 0, votes or 0); on = top >= 5; big = top >= 25; now = on and co in ALIVE; st["holdings of 5% or more that stand" if now else "last holdings of companies that have left the exchange" if on else "holdings that fell below 5%"] += 1; st["of these 25% or more"] += now and big
    link(W, {"from": x, "to": b, "type": "controls" if big else "holds_shares", "role": "Shareholder" + (", acting together with others" if o.get("concert") else ""), "share_pct": cap if big else None, "pct": None if big else cap, "votes_band": f"{votes:g}%" if votes is not None and votes != cap else None, "as_of": o["day"], "status": "active" if now else "ended", **(dated.owner(o["day"], o["holder"], NAME[co], top, "A notice of the French markets authority", "the shares" if (cap or 0) >= (votes or 0) else "the votes") if on and not now else {}), "basis": "source_states", "conf": sure, "method": how, "ev": ev})
    if now: live.add(b)
    if o.get("behind") and x != b:
        y, m2, s2 = man(o["behind"][0], x, ev) if o["behind"][1] else firm(o["behind"][0], o["land"] or "FR", ev)
        if y not in (x, b): st["who controls the holder"] += 1; link(W, {"from": y, "to": x, "type": "controls", "role": "Controls, as stated to the markets authority", "as_of": o["day"], "status": "active", **({} if now or o["day"] >= FRESH else dated.owner(o["day"], o["behind"][0], o["holder"], None, "A notice of the French markets authority")), "basis": "source_states", "conf": min(s2, sure), "method": m2, "ev": ev})
st["companies with a holder of 5% or more"] = len(live)
if not TEST and (st["decisions read"] < 7500 or len(live) < 250): raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
