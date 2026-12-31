"""Client watchlists and alerts on top of the change engine.
A watchlist is src/watchlists/<client>.json: {"client": ..., "ids": ["GB-CH:02294747", "FR-SIREN:552032534", "co_..."], "depth": 1}.
Each day every signal written by the change engine (src/signals/<build>/<date>/) is matched against the watched companies
and, with depth 1, every company or person directly linked to them (owners, subsidiaries, officers, buyers, suppliers).
Alerts go to src/alerts/<client>/<date>.jl.gz with the reason: direct, or through which linked party."""
import concurrent.futures, gzip, json, os, re, sys, time, datetime, urllib.request, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "graph")); from core import *
import store, groups
day = sys.argv[1] if len(sys.argv) > 1 else time.strftime("%Y-%m-%d", time.gmtime())
def bid_of(x):
    if x.startswith(("co_", "pe_")): return x
    sch, _, v = x.partition(":")
    if "PERSON" in sch: return person_bid(x)
    h = h16(f"{sch}:{v.strip().upper()}")   # a number filed under another record of the company (an LEI, a tax number)
    for n in range(8):
        d = store.get(f"src/serve/ids/{h[:3]}.{n}.gz")
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if l.startswith(h[3:] + " "): return l.split(" ")[1]
    return company_bid(sch, v)
n_all = [0]; COVER = False   # set when any watchlist also wants newly covered companies
def lines(path, d=None):
    try: t = gzip.decompress(d or store.get(path)).decode()
    except BaseException: return []
    out = []; skip = ('{"signal": "restated_',) + (() if COVER else ('{"signal": "coverage_added', '{"signal": "entity_new'))
    for l in t.strip("\n").split("\n"):
        if l.startswith(skip): n_all[0] += 1; continue   # our own re-modelling or new coverage: counted, never an alert
        try: out.append(json.loads(l))
        except ValueError: pass
    return out
SKIP = {"consumer_complaints", "goods_trade", "holds_licence", "supervised_by", "government_contract", "event", "accounts", "sanctioned_as", "sanctions_exposure_via_ownership", "political_exposure", "intermediary_of", "connected_to", "listed_on", "emissions", "shares_people_with_failed"}
def neighbours(b):
    out = {}
    for l in lines(f"src/serve/links4/{b[3:7]}.jl.gz"):
        for o in ([l.get("to")] if l.get("from") == b else [l.get("from")] if l.get("to") == b else []):
            if not o: continue
            if l.get("status") == "historic": continue   # a dated publication is not a present connection
            t = l.get("type"); down = l.get("from") == b
            if t == "same_as": out[o] = "same company" if l.get("method") in groups.STRONG else out.get(o, "same_as"); continue
            if t in SKIP: continue   # a regulator's or a public buyer's other firms are not this company's business
            if out.get(o) != "same company": out[o] = {"officer_of": "company it directs" if down else "director or officer", "buys_from": "supplier" if down else "customer", "shipped_to": "customer" if down else "supplier"}.get(t) or ("subsidiary" if down else "owner or parent")
    return out
lists = [k for k, _ in store.ls("src/watchlists/") if k.endswith(".json")]
sig_files = [k for k, _ in store.ls("src/signals/") if f"/{day}/" in k and k.endswith(".jl.gz")]
print("watchlists", len(lists), "signal files today", len(sig_files), flush=True)
import glob
local = [("local", f) for f in glob.glob(os.path.join(os.path.dirname(__file__), "watchlists", "*.json"))]
W = []   # (client, settings, watched, via, alerts)
for src, wk in [("store", k) for k in lists] + local:
    w = json.loads(store.get(wk) if src == "store" else open(wk).read()); client = w.get("client") or wk.split("/")[-1][:-5]
    watched = {bid_of(x): x for x in w.get("ids", [])}; via = {}; w["roots"] = dict(watched)
    for b, label in list(watched.items()):   # every other record of the same company is watched too
        for o, t in neighbours(b).items():
            if t == "same company": watched.setdefault(o, label)
    if int(w.get("depth", 1)) >= 1:
        for b in watched:
            for o, t in neighbours(b).items():
                if o not in watched and t not in ("same company", "same_as"): via.setdefault(o, (b, t))
    W.append((client, w, watched, via, []))
anyw = set().union(*[set(x[2]) | set(x[3]) for x in W]) if W else set()
COVER = any(x[1].get("include_coverage") for x in W); n = 0
recent = (datetime.date.fromisoformat(day) - datetime.timedelta(days=5)).isoformat()
gazette = (datetime.date.fromisoformat(day) - datetime.timedelta(days=45)).isoformat()   # official gazettes publish court proceedings weeks after they open
def fetch(k):   # a file written after we changed how a source is read holds only our own re-modelling: seen from its first line and left
    d = store.get(k)
    if not d: return k, []
    head = zlib.decompressobj(31).decompress(d, 4096)
    if head.startswith(b'{"signal": "restated_'): return k, None
    return k, lines(None, d)
def batches():   # 48 files at a time: a heavy rebuild day writes tens of millions of signals
    with concurrent.futures.ThreadPoolExecutor(12) as ex:
        for a in range(0, len(sig_files), 48): yield from ex.map(fetch, sig_files[a:a + 48])
skipped = 0; BEFORE = {}   # how each running case stood in the last build
for k, L in batches():
    build = k.split("/")[2]
    if L is None: skipped += 1; continue
    for s in L:
        n += 1
        ends = [x for x in (s.get("from"), s.get("to"), s.get("bid")) if x]
        if not any(x in anyw for x in ends): continue
        for client, w, watched, via, alerts in W:
            if s.get("signal") in ("coverage_added", "entity_new") and not w.get("include_coverage"): continue
            if str(s.get("signal", "")).startswith("restated_"): continue
            if build.startswith("resolve") and not w.get("include_matching"): continue
            lk = s.get("link") or {}
            if lk.get("type") == "accounts" and s.get("signal") == "link_removed": continue   # last year's accounts giving way to this year's
            if lk.get("event") == "conduct_case":   # a company's running case: told when it opens, moves to a new stage or spreads; quiet cases stay quiet
                if s.get("signal") == "link_removed": BEFORE[(lk["from"], lk["issue"], lk["from_date"])] = lk; continue
                if not lk.get("q") or str(lk.get("last_date") or "") < recent: continue   # q: passed the reading rules now in force
            elif lk.get("event") in ("workplace_safety", "mine_safety", "pay_and_hours"):   # one line a year, which changes when a regulator adds a case
                if s.get("signal") == "link_removed" or str(lk.get("last_date") or "") < gazette: continue
            elif lk.get("type") == "event" and (lk.get("event") in ("news_mention", "solvent_liquidation") or s.get("signal") == "link_removed"
                                              or max(str(lk.get("from_date") or ""), str(lk.get("to_date") or "")) < (recent if lk.get("event") == "adverse_media" else gazette)): continue   # only fresh adverse events alert
            hit = next((x for x in ends if x in watched), None)
            if hit: alerts.append({"client": client, "date": day, "reason": "direct", "watched": watched[hit], "build": build, "signal": s}); continue
            hit = next((x for x in ends if x in via), None)
            if hit:
                root, rel = via[hit]
                alerts.append({"client": client, "date": day, "reason": f"linked party ({rel})", "watched": watched[root], "linked_party": hit, "build": build, "signal": s})
print("signals read", n + n_all[0], "real changes", n, "files of our own re-modelling left", skipped, flush=True)
def story(a):   # headlines about one company, one theme and one day are one alert, with the number of stories
    l = a["signal"].get("link") or {}
    return (a["watched"], a.get("linked_party"), l.get("from"), l.get("from_date"), tuple(l.get("categories") or ())) if l.get("event") == "adverse_media" else id(a)
def cases(alerts):   # say what moved in a running case, and let the case speak for that party's single headlines of the day
    has = {(a["watched"], a.get("linked_party")) for a in alerts if (a["signal"].get("link") or {}).get("event") == "conduct_case"}
    for a in alerts:
        l = a["signal"].get("link") or {}
        if l.get("event") != "conduct_case": continue
        o = BEFORE.get((l["from"], l["issue"], l["from_date"])); a["case_moved"] = "opened" if not o else "new_stage" if o["stage"] != l["stage"] else "spread"
        if o: a["case_before"] = {k: o.get(k) for k in ("stage", "publishers", "languages", "last_date")}
    return [a for a in alerts if (a["signal"].get("link") or {}).get("event") != "adverse_media" or (a["watched"], a.get("linked_party")) not in has]
TELLS = ("share_band", "share_pct", "role", "control", "status", "class")   # what a reader would call a change in an existing relationship
def settle(alerts):   # one relationship removed and added again on one day is a change to it, or nothing at all, never an ending and a beginning
    pair = {}
    for a in alerts:
        s = a["signal"]; l = s.get("link") or {}
        if s.get("signal") in ("link_added", "link_removed") and l.get("type") not in (None, "event", "accounts"): pair.setdefault((a["watched"], l.get("from"), l.get("to"), l["type"], l.get("licence_type"), l.get("flow")), {}).setdefault(s["signal"], []).append(a)
    drop = set()
    for g in pair.values():
        if len(g) < 2: continue
        old, new = g["link_removed"][0]["signal"]["link"], g["link_added"][0]["signal"]["link"]; diff = {k: [old.get(k), new.get(k)] for k in TELLS if old.get(k) != new.get(k) and (old.get(k) or new.get(k))}
        for a in g["link_removed"] + g["link_added"][1:]: drop.add(id(a))
        if diff: g["link_added"][0]["signal"] = {**g["link_added"][0]["signal"], "signal": "link_changed", "changed": diff}
        else: drop.add(id(g["link_added"][0]))
    return [a for a in alerts if id(a) not in drop]
LISTN = {"OFAC-SDN": "US Treasury, Specially Designated Nationals", "OFAC-CONS": "US Treasury, other sanctions lists", "UK-FCDO": "UK Sanctions List", "UN": "United Nations", "EU": "European Union", "CH-SECO": "Switzerland", "CA-SEMA": "Canada", "AU-DFAT": "Australia", "UFLPA": "US forced-labour import ban list (UFLPA)"}
def record(b):   # the name and country a reader knows a party by
    best = None
    for l in lines(f"src/serve/entities4/{b[3:7]}.jl.gz"):
        if l.get("bid") == b and l.get("name") and not l.get("alias"): best = l if not best or best.get("identity") == "unresolved" else best
    return b, {k: v for k, v in {"id": b, "name": best.get("name_en") or best["name"], "country": best.get("country")}.items() if v} if best else None
def weight(a):   # what a compliance officer must read first
    s = a["signal"]; l = s.get("link") or {}; t = l.get("type") or s.get("type"); k = s.get("signal")
    if t in ("sanctioned_as", "sanctions_exposure_via_ownership"): return 1 if k != "link_removed" else 2
    if k == "risk_changed": return 2 if s["after"]["score"] > s["before"]["score"] else 4
    if t == "holds_licence" and (k == "link_removed" or re.search("(?i)warn|revok|cancel|suspend|withdraw", f"{l.get('licence_type')} {l.get('status')}")): return 2
    if l.get("event") == "conduct_case": return 2 if l.get("stage") in ("court_case", "criminal_action", "penalty") or (l.get("publishers") or 0) >= 25 else 3
    if t == "event" and l.get("event") not in ("adverse_media",) or k == "entity_changed" and s["before"].get("status") != s["after"].get("status"): return 2
    if t in ("controls", "beneficial_owner_of", "parent_of", "ultimate_parent_of", "holds_licence", "supervised_by", "political_exposure"): return 3
    return 4 if t == "event" else 5
def tell(alerts, watched):   # every alert carries the names of its parties, so it reads without another call
    want = {x for a in alerts for x in (a.get("linked_party"), a["signal"].get("from"), a["signal"].get("to"), a["signal"].get("bid"), next((b for b, l in watched.items() if l == a["watched"]), None)) if x}
    with concurrent.futures.ThreadPoolExecutor(12) as ex: who = dict(ex.map(record, want))
    for a in alerts:
        s = a["signal"]; l = s.get("link") or {}; a["priority"] = weight(a)
        a["company"] = who.get(next((b for b, x in watched.items() if x == a["watched"]), None))
        if a.get("linked_party"): a["party"] = {**(who.get(a["linked_party"]) or {"id": a["linked_party"]}), "relation": (re.search(r"\((.+)\)", a["reason"]) or [None, None])[1]}
        other = next((x for x in (s.get("from"), s.get("to")) if x and x != a.get("linked_party") and x not in watched), None)
        if other and other != a.get("linked_party") and l.get("type") not in ("event", "sanctioned_as", "accounts"): a["other_party"] = who.get(other)
        if l.get("type") == "sanctioned_as":
            day0 = l.get("listed_on"); a["listing"] = {k: v for k, v in {"list": LISTN.get(l.get("list"), "US export-control and State Department lists" if str(l.get("list")).startswith("US-") else l.get("list")), "listed_on": day0, "new_listing": bool(l.get("new_listing")), "listed_name": l.get("listed_name"),
                "url": f"https://sanctionssearch.ofac.treas.gov/Details.aspx?id={l['ev']['uid']}" if str(l.get("list")).startswith("OFAC") and str((l.get("ev") or {}).get("uid") or "").isdigit() else None}.items() if v not in (None, "")}
    alerts.sort(key=lambda a: (a["priority"], a["reason"] != "direct"))
for client, w, watched, via, alerts in W:
    alerts[:] = cases(settle(alerts)); first = {}
    for a in alerts:
        x = first.setdefault(story(a), a)
        if x is not a: x["stories"] = x.get("stories", 1) + 1
    alerts[:] = first.values()
    # risk movement: today's score for every watched company against the last one stored for this client
    prev = json.loads(store.get(f"src/alerts/{client}/scores.json") or b"{}"); now = {}
    def risk(b):
        for t in range(3):
            try: return b, json.loads(store.ask(f"/gh/risk?bid={b}"))
            except Exception: time.sleep(3 * (t + 1))
        return b, None
    with concurrent.futures.ThreadPoolExecutor(6) as ex: scored = dict(ex.map(risk, w["roots"]))   # one score per company: its other records are read with it
    for b, label in w["roots"].items():
        rk = scored.get(b)
        if not rk: continue
        now[b] = {"score": rk["score"], "band": rk["band"], "factors": [f["factor"] for f in rk["factors"]], "model": rk.get("method")}
        p = prev.get(b)
        if p and p.get("model") == rk.get("method") and (p["band"] != rk["band"] or abs(p["score"] - rk["score"]) >= 15):
            alerts.append({"client": client, "date": day, "reason": "risk change", "watched": label, "signal": {"signal": "risk_changed", "bid": b,
                           "before": p, "after": now[b], "new_factors": [f for f in now[b]["factors"] if f not in p.get("factors", [])]}})
    # one party on several lists, or filed under several numbers, is one alert per list
    seen, keep = set(), []
    for a in alerts:
        l = a["signal"].get("link") or {}; k = (a["watched"], a["signal"].get("signal"), l.get("list"), l.get("to")) if l.get("type") == "sanctioned_as" else id(a)
        if k not in seen: seen.add(k); keep.append(a)
    # the job runs twice a day: a change of risk is seen by the run that meets it, so what an earlier run of the day saw stays in the day's file
    keep += [x for x in lines(f"src/alerts/{client}/{day}.jl.gz") if x.get("reason") == "risk change" and not any(y.get("reason") == "risk change" and y["signal"]["bid"] == x["signal"]["bid"] and y["signal"]["after"] == x["signal"]["after"] for y in keep)]
    alerts[:] = keep; tell(alerts, watched)
    store.put(f"src/alerts/{client}/scores.json", json.dumps({**prev, **now}).encode())
    store.put(f"src/alerts/{client}/{day}.jl.gz", gzip.compress(("\n".join(json.dumps(a, ensure_ascii=False, default=str) for a in alerts) + "\n").encode()))
    print("client", client, "watched", len(watched), "linked parties", len(via), "alerts", len(alerts), flush=True)
if day >= (datetime.date.today() - datetime.timedelta(days=1)).isoformat():   # deliver to every customer that set an address; an old day run again is never sent
    try: print("delivery", store.ask(f"/gh/notify?day={day}", timeout=300).decode()[:300], flush=True)
    except Exception as e: print("delivery not completed", type(e).__name__, getattr(e, "code", ""), flush=True)
    # signed client files are looked at again against today's lists and registers: a file whose client has changed for the worse comes due for review at once
    try: import recheck; print("signed client files looked at again", json.dumps(recheck.run(store.ask)), flush=True)
    except Exception as e: print("look at signed client files not completed", type(e).__name__, getattr(e, "code", ""), flush=True)
    try: import recheck; print("approved suppliers read again", json.dumps(recheck.suppliers(store.ask)), flush=True)
    except Exception as e: print("weekly look at suppliers not completed", type(e).__name__, getattr(e, "code", ""), flush=True)
    try: import recheck; print("monthly partner checks", json.dumps(recheck.partners(store.ask)), flush=True)
    except Exception as e: print("monthly partner checks not completed", type(e).__name__, getattr(e, "code", ""), flush=True)
