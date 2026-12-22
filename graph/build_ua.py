"""Ukraine into the graph: the Unified State Register of legal entities (Ministry of Justice of Ukraine, CC BY): companies, founders and
shareholders with their contribution, beneficial owners with their share, and directors. Names are romanised; the original name is
kept beside them. A founder's share is worked out from its contribution and the company's stated capital. Prints counts only."""
import collections, gzip, io, json, os, re, sys, tarfile, time
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import foreign
DAY = time.strftime("%Y-%m-%d"); AS_OF = "2026-12"; st = collections.Counter(); EV = {"src": "ua-edr", "seen": AS_OF}
def layer(name):
    n = json.loads(store.get(f"src/fin/layers/{name}/done.json"))["parts"]
    for p in range(n):
        t = tarfile.open(fileobj=io.BytesIO(store.get(f"src/fin/layers/{name}/p{p:03d}.tar")))
        for m in t: yield json.loads(gzip.decompress(t.extractfile(m).read()))
FORM = {"Komunalna orhanizatsiia (ustanova, zaklad)": "Municipal organisation", "Profspilka": "Trade union", "Inshi orhanizatsiino-pravovi formy": "Other legal form", "Obsluhovuiuchyi kooperatyv": "Service cooperative", "Orhan mistsevoho samovriaduvannia": "Local authority", "Dochirnie pidpryiemstvo": "Subsidiary enterprise",
        "Derzhavna orhanizatsiia (ustanova, zaklad)": "State organisation", "Politychna partiia": "Political party", "Orhan derzhavnoi vlady": "Government body", "Zakryte aktsionerne tovarystvo": "Closed joint-stock company", "Kolektyvne pidpryiemstvo": "Collective enterprise", "Vidkryte aktsionerne tovarystvo": "Open joint-stock company",
        "Spozhyvche tovarystvo": "Consumer society", "Advokatske biuro": "Law office", "Selianske (fermerske) hospodarstvo": "Farm", "Sadivnyche tovarystvo": "Gardening society", "Pidpryiemstvo obyednannia hromadian (relihiinoi orhanizatsii,profspilky)": "Enterprise of an association", "Asotsiatsiia": "Association",
        "Zhytlovo-budivelnyi kooperatyv": "Housing cooperative", "Pryvatna orhanizatsiia (ustanova, zaklad)": "Private institution", "Silskohospodarskyi vyrobnychyi kooperatyv": "Agricultural production cooperative", "Spilne pidpryiemstvo": "Joint venture", "Orhan vykonavchoi vlady": "Government body", "Kredytna spilka": "Credit union",
        "Orhan samoorhanizatsii naselennia": "Residents' body", "Advokatske obyednannia": "Law firm", "Silskohospodarskyi obsluhovuiuchyi kooperatyv": "Agricultural service cooperative", "Inozemne pidpryiemstvo": "Foreign-owned enterprise", "Korporatsiia": "Corporation", "Inshi obyednannia yurydychnykh osib": "Association of legal entities",
        "Tovarna birzha": "Commodity exchange", "Konsortsium": "Consortium", "Kontsern": "Concern", "Predstavnytstvo": "Representative office", "Kholdynhova kompaniia": "Holding company", "Orendne pidpryiemstvo": "Leasehold enterprise", "Kazenne pidpryiemstvo": "State-run enterprise", "Komunalna ustanova": "Municipal institution",
        "Derzhavna ustanova": "State institution", "Nederzhavnyi pensiinyi fond": "Private pension fund", "Hromadska spilka": "Public union", "Komunalne nekomertsiine tovarystvo": "Municipal non-profit company"}
STAT = {"Registered": "Active", "Being dissolved": "In dissolution", "Zareiestrovano, svidotstvo pro derzhavnu reiestratsiiu nediisne": "Registered, certificate no longer valid"}
NAT = {"Uzbekystan": "Uzbekistan", "Kanada": "Canada", "Hretsiia": "Greece", "Tadzhykystan": "Tajikistan", "Iran (Islamska Respublika)": "Iran", "Kyrhyzstan": "Kyrgyzstan", "Irak": "Iraq", "Seishelski Ostrovy": "Seychelles", "Slovachchyna": "Slovakia", "Niheriia": "Nigeria", "Norvehiia": "Norway", "Ispaniia": "Spain", "Cheska Respublika": "Czechia", "Turkmenystan": "Turkmenistan",
       "Shvetsiia": "Sweden", "Uhorshchyna": "Hungary", "Finliandiia": "Finland", "Respublika Koreia": "South Korea", "Beliz": "Belize", "Banhladesh": "Bangladesh", "osoba bez hromadianstva": "Stateless", "Khorvatiia": "Croatia", "Hambiia": "Gambia", "Vyetnam": "Vietnam", "Mavrykii": "Mauritius", "Palestynska terytoriia": "Palestinian territories", "Belhiia": "Belgium", "Syriiska Arabska Respublika": "Syria", "Indiia": "India", "Vidomosti vidsutni": None,
       "Serbiia": "Serbia", "Sloveniia": "Slovenia", "Livan": "Lebanon", "Yehypet": "Egypt", "Yordaniia": "Jordan", "Pakystan": "Pakistan", "Avstraliia": "Australia", "Yaponiia": "Japan", "Daniia": "Denmark", "Irlandiia": "Ireland", "Portuhaliia": "Portugal", "Malta": "Malta", "Liuksemburh": "Luxembourg"}
W = Writer("ua-v1", ["entities", "ids", "links"]); cap = {}; live = {}
money = lambda x: float(re.sub(r"[^\d.]", "", re.sub(r"\s", "", x).replace(",", ".")) or 0)
for f in layer("ua-companies"):
    for group in f.values():
        for e in group:
            i = (e.get("i") or "").strip()
            if not re.match(r"\d{8}$", i) or i in live: st["skipped"] += 1; continue
            b = company_bid("UA-EDR", i); an = e.get("an") or []; lat = next((x for x in an if x.isascii() and len(x) >= 5), None); cyr = next((x for x in an if not x.isascii()), None); s = STAT.get(e.get("s"), e.get("s")); ev = dict(EV)
            c = money(e["cap"]) if e.get("cap") else 0; live[i] = e.get("s") != "Dissolved" and e.get("s") != "Registration cancelled"
            if c > 0: cap[i] = c
            r = {"bid": b, "kind": "company", "name": lat or e["n"], "name_en": e["n"] if lat else None, "name_local": cyr, "ids": [f"UA-EDR:{i}"], "country": "UA", "legal_form": FORM.get(e.get("t"), e.get("t")), "status": s, "founded": e.get("d"), "dissolved": e.get("x"), "capital": e.get("cap"), "ev": ev}
            W.put("entities", b, {k: v for k, v in r.items() if v}); W.put("ids", b, {"id": f"UA-EDR:{i}", "bid": b, "method": "official_id"}); st["companies"] += 1
print("companies", dict(st), flush=True)
ORG = re.compile(r"\b(TOVARYSTVO|PIDPRYIEMSTVO|TOV|PP|PRAT|PAT|AT|TDV|DP|KOMPANIIA|FIRMA|LTD|LIMITED|LLC|INC|GMBH|AG|SA|BV|CORP|HOLDING\w*|FOND|FUND|BANK|KORPORATSIIA|ORHANIZATSIIA|SPILKA|MINISTERSTVO|AHENTSTVO|DEPARTAMENT|UPRAVLINNIA|VIDDILENNIA|KOMITET|RADA|AKADEMIIA|UNIVERSYTET|INSTYTUT|KOOPERATYV|HOSPODARSTVO|OBYEDNANNIA|ASOTSIATSIIA|PARTIIA|HROMADA|SLUZHBA|KONTSERN|KOMBINAT|ZAVOD|ZAT|VAT|TRUST|INVEST\w*|SP Z O O|S R O|OOD|EOOD|SIA|UAB|OU|LP|LLP)\b")
VAGUE = re.compile(r"^(FIZYCHNI OSOBY|FIZYCHNA OSOBA|CHLENY|ZAHALNA KILKIST|NEVYZNACHENA|TRUDOVYI KOLEKTYV|\[?ZASNOVNYK|HROMADIANY|KERIVNYK|VIDSUTN|AKTSIONERY|UCHASNYKY)")
UAORG = re.compile(r"\b(TOVARYSTVO|PIDPRYIEMSTVO|TOV|PRAT|PAT|TDV|MINISTERSTVO|RADA|ORHANIZATSIIA|KOOPERATYV|HOSPODARSTVO|UPRAVLINNIA|DEPARTAMENT|OBYEDNANNIA)\b")
for f in layer("ua-people"):
    for k, ps in f.items():
        i = k.partition(":")[2]
        if i not in live: st["people_without_company"] += len(ps); continue
        b = company_bid("UA-EDR", i); main = {norm(p[0]).__str__() for p in ps if p[1] != "authorised representative"}; done = set()
        for p in ps:
            nm, role, share, _, nat, _, a, z = (p + [""] * 8)[:8]; nm = " ".join(nm.split()); nk = " ".join(norm(nm)); 
            if len(nk) < 5 or VAGUE.match(nk): st["not_a_name"] += 1; continue
            if role == "authorised representative" and norm(nm).__str__() in main: continue
            if (nk, role) in done: continue
            done.add((nk, role)); nat = NAT.get(nat, nat) or None
            if ORG.search(nk) and role != "director":
                c = "UA" if UAORG.search(nk) else None; x = foreign.bid(c, None, nm)[0]; m, cf = "name", 0.6
                W.put("entities", x, {k: v for k, v in {"bid": x, "kind": "company", "name": nm.upper(), "country": c, "identity": "unresolved", "ev": EV}.items() if v}); st["company_owners"] += 1
            else:
                x = person_bid(f"UA-PERSON-LOCAL:{i}|{nk}"); m, cf = "unresolved_local", 0.5; W.put("entities", x, {k: v for k, v in {"bid": x, "kind": "person", "name": nm, "nationality": nat, "method": m}.items() if v})
            l = {"from": x, "to": b, "status": "active" if live[i] and not z else "ended", "from_date": a or None, "to_date": z or None, "basis": "source_states", "conf": cf, "method": m, "ev": EV}
            if role == "beneficial owner":
                pc = [float(v.replace(",", ".")) for v in re.findall(r"owns ([\d.,]+)%", share)]; l.update(type="beneficial_owner_of", share_pct=min(100, round(sum(pc), 2)) if pc else None, control=["indirect influence" if share.startswith("indirect") else "direct influence"]); st["beneficial_owners"] += 1
            elif role == "founder or shareholder":
                v = money(share) if "UAH" in share else 0; l.update(type="controls", share_pct=round(100 * v / cap[i], 2) if v and cap.get(i) and v <= cap[i] * 1.001 else None, control=["founder or shareholder"]); st["founders"] += 1; st["founders_with_share"] += l["share_pct"] is not None
            else: l.update(type="officer_of", role="Director" if role == "director" else "Authorised representative"); st["officers"] += 1
            l = {k: v for k, v in l.items() if v is not None}; W.put("links", b, l)
            if shard(x) != shard(b): W.put("links", x, l)
print("ukraine", dict(st), flush=True); W.close(dict(st))
