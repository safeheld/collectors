"""noethics-v1: listed companies on which Norway's Council on Ethics has given its opinion, with the kind of harm, the date and the link: human rights, severe environmental damage, war and conflict, gross corruption, climate, cluster munitions, nuclear weapons, landmines, tobacco, cannabis, arms sold to certain states. Since 2002, every country.
Source: the Council's own site, https://etikkradet.no/recommendations/ (robots.txt opens it; no terms of use on it). Legal basis: Norwegian Copyright Act (lov 15 June 2018 no. 40), section 14: statements in the exercise of public authority given by a publicly appointed council, and their official translations, carry no copyright; section 24 applies section 14 to databases too
(text read at https://www.stortinget.no/no/Saker-og-publikasjoner/Vedtak/Beslutninger/Lovvedtak/2017-2018/vedtak-201718-053/ ). THIS IS NOT the exclusion list of the fund's manager, Norges Bank: that list's terms forbid commercial use, it is not read here and must not be. The record says what the Council recommended, never that a company "is excluded".
The Council names the parent company, which is what an investor asks about; the harm is often done by a company of its group. No person is named or kept. Prints counts only.   Usage: build_noethics.py [test] [folder for the pages]"""
import collections, html, os, re, sys, time
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *; import foreign, pycountry
st = collections.Counter(); D = next((a for a in ARGS if os.path.isdir(a)), None); B = "https://etikkradet.no/"
def page(u):
    f = f"{D}/{re.sub(r'[^a-z0-9]+', '-', u.lower())[-140:]}.html" if D else None
    if f and os.path.exists(f): return open(f, encoding="utf8", errors="replace").read()
    b = curl(u, 90).decode("utf8", "replace"); time.sleep(.5); f and open(f, "w", encoding="utf8").write(b); return b
T = lambda s: clean(html.unescape(re.sub(r"<[^>]+>", " ", s or "")))
KIND = {"serious-violations-of-human-rights": "human rights", "severe-environmental-damage": "severe environmental damage", "serious-violations-of-individuals-rights-in-situations-of-war-or-conflict": "individuals' rights in war or conflict", "gross-corruption": "gross corruption and serious financial crime", "other-particular-serious-violation-of-fundamental-ethical-norms": "other serious breach of fundamental norms", "unacceptable-climate-gas-emissions": "unacceptable greenhouse gas emissions", "cluster-munitions": "cluster munitions", "nuclear-weapons": "nuclear weapons", "anti-personnel-landmines": "landmines", "tobacco-production": "tobacco", "cannabis-production": "cannabis", "sale-of-military-equipment-to-certain-states": "arms sold to certain states"}
home = page(B + "recommendations/"); S = {}; [S.setdefault(u.rstrip("/").split("/")[-1], u) for u, t in re.findall(r'<a[^>]+href="(https?://(?:etikkradet\.no|nettsteder\.regjeringen\.no)/[^"]+)"[^>]*>([^<]+)</a>', home) if re.search(r"(?i)violation|damage|corruption|emission|munition|weapons|landmines|tobacco|cannabis|military equipment", t)]; S.setdefault("other-particular-serious-violation-of-fundamental-ethical-norms", B + "recommendations/other-particular-serious-violation-of-fundamental-ethical-norms/"); st["kinds on the site"] = len(S)   # this ground has its English page (it is in the site's own map of pages) but the English index does not link to it: thirteen companies were missed until 29 December 2026
if len(S) < 10: raise SystemExit("the site has changed: nothing written")
ITEM = []
for s, u0 in S.items():
    h = page(re.sub(r"^https?://nettsteder\.regjeringen\.no/etikkradet3/", B, u0))
    for block in re.split(r'<h3 class="hogan-linklist-title">', h)[1:]:
        y = re.match(r"\s*(20\d\d)", block)
        for u, t in re.findall(r'<li class="hogan-linklist-item"><a href="([^"]+)"[^>]*>(.*?)</a>', block, re.S): ITEM.append((KIND.get(s) or next((v for k, v in KIND.items() if s[:9] == k[:9] and s[:7] != "serious"), "arms sold to certain states" if "military" in s else s.replace("-", " ")), y[1] if y else None, u, T(t)))
st["opinions listed"] = len(ITEM); LAND = sorted(((c.name, c.alpha_2) for c in pycountry.countries), key=lambda x: -len(x[0])) + [("South Korea", "KR"), ("Vietnam", "VN"), ("Russia", "RU"), ("Bolivia", "BO"), ("Democratic Republic of the Congo", "CD"), ("DRC", "CD"), ("West Bank", "PS"), ("Palestinian", "PS"), ("Laos", "LA"), ("Tanzania", "TZ"), ("Syria", "SY"), ("Iran", "IR"), ("Venezuela", "VE"), ("Burma", "MM")]
WHAT = [("lifted", r"revocation|revoke|re-?inclu|termination of (?:the )?observation|lift|no longer|reversal|ended"), ("observation", r"observation"), ("not to exclude", r"not (?:to )?exclu|do(?:es)? not recommend")]
def outcome(t, body):
    q = next((k for k, rx in WHAT if re.search(rx, t, re.I)), None)
    if q: return q
    m = re.search(r"recomm[^.]{0,260}", body); m = m[0] if m else ""
    return "lifted" if re.search(r"revok|lifted|reversed", m) else "observation" if re.search(r"observation", m) and not re.search(r"exclu", m) else "exclusion" if re.search(r"exclu", m) else "see the opinion"
FORM = r"Inc|Corp|Ltd|Co|plc|PLC|Bhd|SA|ASA|AG|NV|SE|Tbk|PCL|SpA|Group|Holdings?|Limited|Company|LLC|Plc"
GEN = set("SONS COMPANY INDUSTRY INDUSTRIES CONSTRUCTION ENGINEERING MINERALS RESOURCES TRADING ENERGY OIL GAS CHEMICAL CHEMICALS STEEL RETAIL BUSINESS MARINE SHIPPING CO LTD INC CORP PLC BHD SA AG NV SE GROUP HOLDING HOLDINGS LIMITED DEVELOPMENT INFRASTRUCTURE BUILDERS CARRIAGE COOPER PCL TBK ASA BERHAD SPA".split())
WHOLE = ["Oil and Natural Gas Corporation Ltd", "Shikun and Binui Ltd", "China Grand Pharmaceutical and Healthcare Holdings Ltd"]   # one company each: the "and" is part of the name
CLUSTER = ["General Dynamics Corp", "L-3 Communications Holdings Inc", "Raytheon Co", "Lockheed Martin Corp", "Alliant Techsystems Inc", "EADS", "Thales SA"]   # named in the Council's document of 16 June 2005, its first on cluster munitions; the page itself names none
def joint(t, h):   # one recommendation on a whole trade: the page lists the companies, a line each
    if re.search(r"(?i)exclude producers of cluster munitions", t): return CLUSTER
    if not re.search(r"(?i)exclude (?:tobacco|nuclear weapons) producers", t): return None
    m = re.search(r"recommended the exclusion of the following(.*?)Please find", h[max(0, h.find("<main")):], re.S); L = [T(x).strip(" .") for x in re.split(r"<br ?/?>|</p>", m[1])] if m else []
    L = [x for x in L if x and not x.endswith(":")]; st["companies in joint recommendations"] += len(L); return L
def names(t):
    t = re.sub(r"(?i)^recommendation (?:\d+ \w+ \d{4} )?to (?:exclude|revoke the exclusion of)\s+|\s*[-–—]?\s*revocation of exclusion$|\s*\(new assessment\)|^new assessment of the company\s+", "", t.strip())
    for x in WHOLE: t = t.replace(x, x.replace(" and ", " \x01 "))
    t = re.split(r"\s+[–—]\s+|\s+-\s+", t)[0]; t = re.sub(r"\((?:prev|formerly|now|tidl|previously)[^)]*\)|\b(?:20[012]\d)\b|\((?:revocation|reinclusion|observation)[^)]*\)|\(\s*\)", " ", t); t = re.sub(r"(?i)^(?:recommendations? (?:on|to|regarding|concerning)|the companies|exclusion of|observation of|re-?inclusion of|update on|(?:new )?assessment of(?: the company)?)\s+", "", t.strip()); st["read"] += 1
    P = re.split(r"\s*(?:,\s*(?!(?:Inc|Ltd|Corp|LLC|Co|S\.?A|L\.?P|N\.?V|PLC|Limited)\b)|;|\s/\s*|/\s+|\s+and\s+(?=(?:the )?[A-Z]))\s*", t)
    out = []
    for p in P:
        p = clean(p).strip(" .,;/&")
        if out and p and set(norm(p)) <= GEN: out[-1] += " and " + p
        elif p: out.append(p)
    return [x.replace("\x01", "and") for x in out]
W = writer("noethics-v1"); done, kinds, how = {}, collections.Counter(), collections.Counter(); rows = []
for kind, y, u, t in ITEM:
    u = re.sub(r"^https?://nettsteder\.regjeringen\.no/etikkradet3/", B, u)
    if not u.startswith(B) or u.lower().endswith(".pdf"): body, day, pdf = "", None, u if u.lower().endswith(".pdf") else None; st["opinion kept as a file elsewhere"] += 1
    else:
        try: h = page(u)
        except SystemExit: h = ""; st["page not reachable"] += 1
        i = h.find("<main"); main = h[i:] if i > 0 else h; body = T(main.split("Site footer")[0]); m = re.search(r"article:published_time[^0-9]{1,20}(\d{4}-\d\d-\d\d)", h) or re.search(r'datePublished"\s*:\s*"(\d{4}-\d\d-\d\d)', h); day = m[1] if m else None; pdf = next(iter(re.findall(r'href="([^"]+\.pdf)"', main)), None)
    w = outcome(t, body); ls = sorted({c for n, c in LAND if n != "Norway" and re.search(rf"\b{re.escape(n)}\b", body[:2500])}); s2 = [x for x in re.split(r"(?<=[a-z)])\.\s+(?=[A-Z])", body) if len(x) > 40]; why = next((x for x in s2[1:6] if not re.search(r"(?i)recommend|norges bank|GPFG|submitted|council.s assessment (?:is|concerns)|please find", x)), None)
    for n in joint(t, h if body else "") or names(t):
        if len(n) < 2 or not re.match(r"[A-Z0-9]", n) or re.match(r"(?i)recommendation|exclusion|opinion|letter|advice|companies|intelligent munition", n): st["not a name"] += 1; continue
        b = foreign.bid(None, None, n)[0]; ev = {"src": "no-council-on-ethics", "url": u, "document": pdf, "published": day, "seen": DAY}; ev = no(ev)
        if b not in done: done[b] = n; W.put("entities", b, {"bid": b, "kind": "company", "name": n, "identity": "unresolved", "ev": ev})
        link(W, {"from": b, "to": b, "type": "event", "event": "ethics_opinion", "from_date": day or (f"{y}-01-01" if y else None), "year": int(y) if y else None, "authority": "Council on Ethics, Norway (appointed by the Ministry of Finance)", "ground": kind, "recommended": w, "adverse": w in ("exclusion", "observation"), "places": ls[:8] or None, "why": clean(why)[:240] if why else None, "case": t, "status": "the Council's opinion to the fund's manager, not a court's finding", "basis": "source_states", "conf": .92, "method": "named_by_the_council", "ev": ev}); st["company and opinion records"] += 1; kinds[kind] += 1; how[w] += 1; rows.append((n, kind, y, w, ls[:3]))
st["COMPANIES"] = len(done); print("grounds", kinds.most_common()); print("recommended", how.most_common())
if TEST and os.environ.get("SHOW"):
    import random; random.seed(int(os.environ["SHOW"])); [print("  ", *r, sep=" | ") for r in random.sample(rows, min(40, len(rows)))]
if not TEST and len(done) < 100: raise SystemExit(f"too few: {dict(st)}: nothing written")
if not TEST:   # a part of the store that holds no company any more is emptied: the writer leaves an old file where the new one has no line
    import gzip; FULL = {(k, shard(z)) for z in done for k in ("entities", "links")}
    for k in ("entities", "links"):
        for i in range(NS):
            o = f"src/graph/noethics-v1/{k}/{i:03d}.jl.gz"
            if (k, i) not in FULL and (d := store.get(o)) and gzip.decompress(d).strip(): store.put(o, gzip.compress(b"")); st["old files emptied"] += 1
W.close(dict(st)); print(dict(st))
