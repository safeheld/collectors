"""Insolvency and court proceedings into the graph, from official gazettes: The Gazette (UK, 2008 on) and BODACC (France, 2008 on).
Notices about one company are read in order and become one event per proceeding: what it is, when it opened, whether it is still
open, when it closed and how many notices back it. Joined on the official company number; a UK
notice printed without a number goes to the one company that carries, or carried, that legal name, which is unique by law.
Only companies already in the graph are kept, so sole traders in the French notices are left out."""
import collections, datetime, gzip, os, re, sys
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
TODAY = datetime.date.today(); D = datetime.date.fromisoformat
UK = {"2431": "solvent_liquidation", "2432": "solvent_liquidation", "2433": "solvent_liquidation", "2434": "solvent_liquidation", "2435": "solvent_liquidation",
      "2441": "insolvent_liquidation", "2442": "insolvent_liquidation", "2443": "insolvent_liquidation", "2444": "insolvent_liquidation", "2445": "insolvent_liquidation", "2446": "insolvent_liquidation", "2447": "insolvent_liquidation",
      "2450": "winding_up_petition", "2461": "petition_dismissed", "2452": "compulsory_liquidation", "2454": "compulsory_liquidation", "2455": "compulsory_liquidation", "2456": "compulsory_liquidation", "2458": "compulsory_liquidation", "2460": "compulsory_liquidation",
      "2410": "administration", "2411": "administration", "2412": "administration", "2421": "receivership"}
FINAL = {"2435", "2445", "2458"}
LIQ = ("solvent_liquidation", "insolvent_liquidation", "compulsory_liquidation")
NAME = {}   # UK companies as named in their latest notice: most have since left the live register
def years(n): return TODAY - datetime.timedelta(days=365 * n)
LONE = set()
def canon(n):
    s = " ".join(norm(str(n or "").replace("&", " and "))); s = re.sub(r"\bP L C\b", "PLC", s); s = re.sub(r"\bL L P\b", "LLP", s); return re.sub(r"\bLTD$", "LIMITED", re.sub(r"\bPUBLIC LIMITED COMPANY$", "PLC", s))
def byname(i):   # companies on the UK register whose present or past legal name appears in a notice that gives no number
    d = store.get(f"src/graph/uk-v1/entities/{i:03d}.jl.gz"); out = []
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if '"GB-CH:' not in line: continue
        e = json.loads(line); n = next((x[6:] for x in e.get("ids") or () if x.startswith("GB-CH:")), None)
        if not n: continue
        f = str(e.get("founded") or ""); f = "-".join(reversed(f.split("/"))) if "/" in f else f
        for j, nm in enumerate([e.get("name"), *[f.get("name") if isinstance(f, dict) else f for f in e.get("former_names") or []]]):
            k = canon(nm)
            if k in LONE: out.append((k, n, f, j > 0))
    return out
def gb():   # {number: [(date, code, notice id)]}
    by, st = collections.defaultdict(list), collections.Counter(); blank, left = [], []; near = collections.defaultdict(list)
    for k, _ in sorted(store.ls("src/notices/gb/")):
        for line in gzip.decompress(store.get(k)).decode("utf-8", "ignore").split("\n"):
            x = line.split("\t")
            if len(x) < 6 or x[2] not in UK: continue
            n = re.sub(r"[^A-Z0-9]", "", x[5].upper()); st["notices"] += 1; nm = " ".join(norm(x[4]))
            if n.isdigit() and len(n) < 8: n = n.zfill(8)
            if not re.match(r"(\d{8}|[A-Z]{2}\d{6}|[A-Z]\d{7})$", n): blank.append((nm, x[1], x[2], x[0])); continue
            by[n].append((x[1], x[2], x[0])); near[nm].append((x[1], n)); NAME[company_bid("GB-CH", n)] = (n, x[4].strip())
    for nm, d, c, i in blank:   # a notice without a number belongs to the company of the same name whose numbered notice appeared within 60 days
        s = {n for e, n in near.get(nm, ()) if abs((D(e) - D(d)).days) <= 60}
        if len(s) == 1: by[s.pop()].append((d, c, i)); st["number_from_paired_notice"] += 1
        else: left.append((canon(nm), d, c, i))
    # a UK company name is unique by law: the one company that carried the name, and existed when the notice was published, is the company meant
    LONE.update(x[0] for x in left); reg = collections.defaultdict(set); past = collections.defaultdict(set)
    for b, (n, nm) in NAME.items(): past[canon(nm)].add(n)
    with get_context("fork").Pool(4) as pool:
        for r in pool.imap_unordered(byname, range(NS)):
            for k, n, f, old in r: reg[k].add((n, f))
    for k, d, c, i in left:
        s = {n for n, f in reg.get(k, ()) if f <= d} | past.get(k, set())
        if len(s) == 1 and len(k.split()) >= 2: by[s.pop()].append((d, c, i)); st["number_from_unique_name"] += 1
        else: st["no_number_two_companies" if s else "no_number"] += 1
    out = {}
    for n, L in by.items():
        ep = []
        for d, c, i in sorted(set(L)):
            t = UK[c]
            if t == "petition_dismissed":
                for e in ep:
                    if e["t"] == "winding_up_petition" and not e["end"]: e["end"] = d; e["how"] = "dismissed"
                continue
            e = next((e for e in reversed(ep) if e["t"] == t and (D(d) - D(e["last"])).days < 1500), None)
            if e: e["last"] = d; e["n"] += 1
            else:
                if t in LIQ:
                    for q in ep:
                        if q["t"] in ("winding_up_petition", "administration") and not q["end"]: q["end"] = d; q["how"] = "went into liquidation"
                e = {"t": t, "d": d, "last": d, "n": 1, "end": None, "how": None, "id": i}; ep.append(e)
            if c in FINAL: e["end"] = d; e["how"] = "final meeting held"
        for e in ep:
            if not e["end"]:
                lim = 0.5 if e["t"] == "winding_up_petition" else 2.5 if e["t"] in ("administration", "receivership") else 6
                if D(e["last"]) < years(lim): e["how"] = "no notice since"; e["end"] = e["last"]
        out[company_bid("GB-CH", n)] = [{**e, "url": "https://www.thegazette.co.uk/notice/" + e["id"], "src": "gb-the-gazette"} for e in ep]
    print("GB", dict(st), "companies", len(out), flush=True); return out
NAT = re.compile(r'"nature": "((?:[^"\\]|\\.)*)"'); DT = re.compile(r'"date": "(\d{4}-\d\d-\d\d)"')
def fr_kind(n):   # (event, what happens to the open proceeding)
    n = n.lower()
    if "interdiction" in n or "faillite personnelle" in n: return None
    if "infirmant" in n or "rétractation" in n: return ("*", "end", "decision overturned")
    if "clôture" in n or "mettant fin" in n: return ("*", "end", "closed for lack of assets" if "insuffisance" in n else "closed")
    if "liquidation judiciaire" in n and ("ouverture" in n and "liste" not in n or "conversion" in n or "résolution" in n or "extension" in n or "reprise" in n): return ("insolvent_liquidation", "open", None)
    if "redressement judiciaire" in n and ("ouverture" in n and "liste" not in n or "conversion" in n or "résolution" in n or "extension" in n): return ("court_reorganisation", "open", None)
    if "ouverture" in n and "sauvegarde" in n: return ("safeguard_proceeding", "open", None)
    if "plan de redressement" in n or "plan de sauvegarde" in n or "plan de continuation" in n: return ("*", "plan", "recovery plan approved by the court")
    if "plan de cession" in n: return ("*", "note", "sale plan approved by the court")
    return ("*", "note", None)
def fr():
    by, st = collections.defaultdict(list), collections.Counter()
    for k, _ in sorted(store.ls("src/notices/fr/")):
        for line in gzip.decompress(store.get(k)).decode("utf-8", "ignore").split("\n"):
            if "\tProcédures collectives\t" not in line: continue
            x = line.split("\t"); st["notices"] += 1; s = x[1].strip()
            m = NAT.search(line); d = DT.search(line); y = fr_kind(m.group(1)) if m else None
            if not re.match(r"\d{9}$", s) or not y: st["skipped"] += 1; continue
            dd = d.group(1) if d and "2000" < d.group(1) <= x[0] else x[0]
            r = (dd, x[0], y, '"type": "annulation"' in line)
            if r not in by[s][-12:]: by[s].append(r)
    out = {}
    for s, L in by.items():
        ep = []
        for d, pub, (t, a, how), cancelled in sorted(L, key=lambda z: (z[0], z[1])):
            if cancelled: continue
            if a == "open":
                e = next((e for e in reversed(ep) if e["t"] == t and not e["end"]), None)
                if e: e["n"] += 1; e["last"] = max(e["last"], pub); continue
                for q in ep:
                    if not q["end"]: q["end"] = d; q["how"] = "converted" if t == "insolvent_liquidation" else "replaced"
                ep.append({"t": t, "d": d, "last": pub, "n": 1, "end": None, "how": None})
            else:
                e = next((e for e in reversed(ep) if not e["end"]), None)
                if not e: continue
                e["n"] += 1; e["last"] = max(e["last"], pub)
                if a in ("end", "plan"): e["end"] = d; e["how"] = how
                elif how: e["how"] = how
        for e in ep:
            if not e["end"] and D(e["last"]) < years(8): e["end"] = e["last"]; e["how"] = "no notice since"
        if ep: out[company_bid("FR-SIREN", s)] = [{**e, "url": f"https://www.bodacc.fr/pages/annonces-commerciales/?q={s}", "src": "fr-bodacc"} for e in ep]
    print("FR", dict(st), "companies", len(out), flush=True); return out
WANT = {}
def known(t):   # which of the companies in the notices are companies in the graph
    b, i = t; d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz"); out = set()
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        p = line.find('"bid":"co_'); x = line[p + 7:p + 26]
        if p >= 0 and x in WANT and '"kind":"company"' in line: out.add(x)
    return out
if __name__ == "__main__":
    W = Writer("notices-v1", ["entities", "ids", "links"]); st = collections.Counter(); seen = time.strftime("%Y-%m-%d")
    G, F = gb(), fr(); WANT.update(G); WANT.update(F)
    with get_context("fork").Pool(4) as pool: have = set().union(*pool.imap_unordered(known, [(b, i) for b in ("uk-v1", "fr-v1") for i in range(NS)]))
    for src, M in (("GB", G), ("FR", F)):
        for b, ep in M.items():
            if b not in have:
                st[src + "_company_not_in_graph"] += 1
                if src == "FR" or not NAME.get(b): continue   # French notices also cover sole traders, so an unknown number is left out
                n, nm = NAME[b]; W.put("ids", b, {"id": "GB-CH:" + n, "bid": b, "method": "official_id"}); st["GB_past_companies"] += 1
                W.put("entities", b, {"bid": b, "kind": "company", "name": nm.upper(), "ids": ["GB-CH:" + n], "country": "GB", "status": "Dissolved, no longer on the live register", "ev": {"src": "gb-the-gazette", "seen": seen, **({"url": ep[-1]["url"]} if ep else {})}})
            st[src + "_companies"] += 1
            for e in ep:
                op = not e["end"]; st[f"{src}_{e['t']}" + ("_open" if op else "")] += 1
                W.put("links", b, {"from": b, "to": b, "type": "event", "event": e["t"], "from_date": e["d"], "to_date": e["end"], "status": "active" if op else "ended", "outcome": e["how"], "notices": e["n"],
                                   "basis": "source_states", "ev": {"src": e["src"], "url": e["url"], "seen": seen}})
    print("notices", dict(st), flush=True); W.close(dict(st))
