"""uknmw-v1: employers named by the British government for paying less than the minimum wage: firm, trading name, town, sum owed, number of workers. Rounds since 2014, from GOV.UK news pages read through GOV.UK's own content interface, Open Government Licence v3.0 (commercial use allowed, source named).
Named under the National Minimum Wage Naming Scheme (National Minimum Wage Act 1998). People trading in their own name are left out, as are public bodies. The firm is matched later by name, town and postcode area. Prints counts only.   Usage: build_uknmw.py [test] [folder for the pages]"""
import collections, html, json, os, re, sys, time, urllib.parse
G = os.environ.get("GRAPH") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, G if os.path.exists(os.path.join(G, "readkit.py")) else "/home/claude/collectors/graph"); from readkit import *; import foreign; from firmname import firm
st = collections.Counter(); D = next((a for a in ARGS if os.path.isdir(a)), None); A = "https://www.gov.uk/api/"
def get(name, u):
    f = f"{D}/{re.sub(r'[^a-z0-9]+', '-', name)[-120:]}.json" if D else None
    if f and os.path.exists(f): return json.load(open(f))
    b = curl(u, 60); time.sleep(.3); f and open(f, "wb").write(b); return json.loads(b)
P = {}
for q in ("national minimum wage employers named and shamed", "minimum wage naming round employers list", "named employers national minimum wage underpaid workers list", "employers named for failing to pay minimum wage", "national minimum wage naming scheme round", "employers underpaying workers penalties named"):
    for off in (0, 100):
        for r in get(f"s-{q}-{off}", f"{A}search.json?q={urllib.parse.quote(q)}&count=100&start={off}&fields=title,link,public_timestamp").get("results") or []:
            t = r["title"].lower()
            if re.match(r"/government/(news|publications)/", r["link"]) and re.search(r"wage|underpa|employer", t) and re.search(r"nam(?:e|ed|es|ing)\b|sham|offender|penalt|underpa|rogue|fail", t): P[r["link"]] = r["public_timestamp"][:10]
LINE = re.compile(r"^(?:\d{1,3}\.\s*)?(.{3,220}?),?\s+(?:neglected|failed|failing)\s+to pay\s+£\s?([\d,]+(?:\.\d+)?)\s*(?:in total\s*)?to\s+(?:approximately\s*)?([\d,]+|one|a|two|three)\s+(?:former\s+)?(?:workers?|employees?|apprentices?)", re.I)
PUB = re.compile(r"(?i)\b(council|borough|nhs|police|fire (?:and|&) rescue|primary school|high school|academy trust|university|college)\b"); PER = re.compile(r"(?i)^(mr|mrs|ms|miss|dr|messrs|sir|lady)\b\.?"); COUNT = {"one": 1, "a": 1, "two": 2, "three": 3}
W = writer("uknmw-v1"); done, seen = {}, set(); rounds = collections.Counter()
for u, day in sorted(P.items(), key=lambda x: x[1]):
    try: d = get(u, A + "content" + u)
    except SystemExit: st["page not reachable"] += 1; continue
    day = (d.get("first_published_at") or day)[:10]; b = d["details"].get("body") or ""; b = b if isinstance(b, str) else ""; t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"</(?:p|li|h\d|tr)>|<br\s*/?>", "\n", b))); n0 = st["employers named"]
    for l in t.split("\n"):
        m = LINE.match(clean(l))
        if not m: continue
        st["employers named"] += 1; who = clean(m[1]); parts = [clean(x) for x in who.split(",")]; pc = parts.pop() if len(parts) > 1 and re.fullmatch(r"[A-Z]{1,2}\d{1,2}[A-Z]?(?: \d[A-Z]{2})?", parts[-1]) else None
        ta = re.search(r"(?i)\btrading as\s+(.+)$", ", ".join(parts)); town = None
        i = next((k for k in range(len(parts)) if re.search(r"(?i)\b(ltd|limited|llp|plc|lp|cic|inc)\b\.?$", re.sub(r"(?i)\s+trading as.*", "", parts[k]))), None); nm = ", ".join(parts[:i + 1]) if i is not None else parts[0]; rest = parts[i + 1:] if i is not None else parts[1:]
        nm = re.split(r"(?i),?\s+(?:trading as|t/a|formerly|previously)\s+", nm)[0]; rest = [x for x in rest if not re.match(r"(?i)trading as", x)]; town = rest[-1] if rest and len(rest[-1]) < 40 else None; brand = clean(ta[1].split(",")[0]) if ta else None
        nm = clean(re.sub(r"(?i)\s*(?:\((?:in (?:liquidation|administration)|now |previously|formerly|dissolved|ceased|under new|company )[^)]*\)|[-–] ?(?:in (?:liquidation|administration)|dissolved).*$)", "", nm)).strip(" ,-")
        if PER.match(nm) or not (firm(nm) or is_org(nm)) and len(norm(nm)) in (2, 3): st["people trading in their own name, left out"] += 1; continue
        if PUB.search(nm): st["public bodies and schools left out"] += 1; continue
        k = (nm.lower(), m[2], m[3])
        if k in seen: st["printed twice"] += 1; continue
        seen.add(k); b_ = foreign.bid("GB", None, nm)[0]; url = "https://www.gov.uk" + u; ev = {"src": "uk-minimum-wage-naming", "url": url, "published": day, "seen": DAY}; owed = float(m[2].replace(",", "")); w = COUNT.get(m[3].lower()) or int(m[3].replace(",", ""))
        if b_ not in done: done[b_] = nm; W.put("entities", b_, no({"bid": b_, "kind": "company", "name": nm, "country": "GB", "city": town, "postcode_area": pc, "names": [brand] if brand and norm(brand) != norm(nm) else None, "identity": "unresolved", "ev": ev}))
        link(W, {"from": b_, "to": b_, "type": "event", "event": "pay_and_hours", "from_date": day, "authority": "HM Revenue and Customs and the Department for Business and Trade, United Kingdom", "what": "paid less than the minimum wage", "back_pay": owed, "workers": w, "currency": "GBP", "site": town, "status": "named by the government", "basis": "source_states", "conf": .95, "method": "named_by_the_government", "ev": ev}); st["records"] += 1
    if st["employers named"] > n0: rounds[day] += st["employers named"] - n0
st["ROUNDS"] = len(rounds); st["COMPANIES"] = len(done); print("rounds", sorted(rounds.items()))
if TEST and os.environ.get("SHOW"):
    import random; random.seed(2); [print("  ", x) for x in random.sample(sorted(done.values()), 40)]
if not TEST and len(done) < 1200: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st)); print(dict(st))
