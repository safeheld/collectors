"""The Danish company register in full (CVR, Danish Business Authority, system-to-system access): every company with its status, form, address, industry,
owners with their stakes, directors and founders. Addresses of people are never kept. The password comes only from the repository's locked settings
and is never printed. Usage: denmark_cvr.py PART PARTS. Prints counts and field names only."""
import base64, collections, gzip, json, os, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
PW = (os.environ.get("CVR_PASSWORD") or "").strip(); part, parts = int(sys.argv[1]), int(sys.argv[2]); week = time.strftime("%G-%V"); done = f"src/reg/dk-cvr/{part}.meta.json"
if not PW: print("no password set yet: nothing done"); raise SystemExit(0)
m = store.get(done)
if m and json.loads(m)["week"] == week and not os.environ.get("FORCE"): print("already read this week"); raise SystemExit(0)
USER = store.get("src/notices/private/cvr_user.txt").decode().strip(); B = "https://distribution.virk.dk:8443"; H = {"Authorization": "Basic " + base64.b64encode(f"{USER}:{PW}".encode()).decode(), "Content-Type": "application/json", "User-Agent": "Buckingham Intelligence data@buckinghamcapitalconsulting.co.uk", "Accept-Encoding": "gzip"}
def ask(path, body):
    for t in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(B + path, data=json.dumps(body).encode(), headers=H), timeout=300) as r: d = r.read(); return json.loads(gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403): raise SystemExit(f"the register refused the sign-in ({e.code})")
            why = f"HTTP {e.code}"
        except Exception as e: why = type(e).__name__
        print("retry", why, flush=True); time.sleep(10 * (t + 1))
    raise SystemExit("register not available")
V = "Vrvirksomhed."; lo, hi = 10_000_000, 100_000_000; edge = [10_000_000, 20_000_000, 28_000_000, 35_000_000, 40_000_000, 100_000_000]; a, b = (edge[part], edge[part + 1]) if parts == 5 else (lo + (hi - lo) * part // parts, lo + (hi - lo) * (part + 1) // parts)
q = {"size": 500, "query": {"range": {V + "cvrNummer": {"gte": a, "lt": b}}}, "_source": [V + x for x in ("cvrNummer", "enhedsNummer", "reklamebeskyttet", "sidstOpdateret", "virksomhedMetadata", "livsforloeb", "binavne", "hjemmeside", "attributter", "deltagerRelation")]}
last = lambda L: next((x for x in reversed(L or []) if not (x.get("periode") or {}).get("gyldigTil")), (L or [None])[-1]); st = collections.Counter(); types = collections.Counter(); attrs = collections.Counter(); buf, nfile = [], 0
def adr(x): return {k: v for k, v in {"s": " ".join(str(y) for y in (x.get("vejnavn"), x.get("husnummerFra"), x.get("bogstavFra")) if y), "z": x.get("postnummer"), "c": x.get("postdistrikt"), "l": x.get("landekode"), "f": x.get("fritekst")}.items() if v} if x else None
def rel(r):
    d = r.get("deltager") or {}; person = d.get("enhedstype") == "PERSON"; nm = (last(d.get("navne")) or {}).get("navn")
    if not nm: return None
    o = {"t": d.get("enhedstype"), "i": d.get("enhedsNummer"), "n": nm, "k": None if person else d.get("forretningsnoegle"), "l": (last(d.get("beliggenhedsadresse")) or {}).get("landekode"), "r": []}
    for g in r.get("organisationer") or []:
        h = g.get("hovedtype"); types[h] += 1; e = {"h": h, "n": (last(g.get("organisationsNavn")) or {}).get("navn"), "a": []}
        for md in g.get("medlemsData") or []:
            for at in md.get("attributter") or []:
                attrs[at.get("type")] += 1; e["a"] += [[at.get("type"), v.get("vaerdi"), (v.get("periode") or {}).get("gyldigFra"), (v.get("periode") or {}).get("gyldigTil")] for v in at.get("vaerdier") or []]
        o["r"].append(e)
    return o
def flush():
    global buf, nfile
    if buf: store.put(f"src/reg/dk-cvr/{part}-{nfile:03d}.jl.gz", gzip.compress(("\n".join(buf) + "\n").encode())); nfile += 1; buf = []
if os.environ.get("COUNT"):   # how many companies the register holds in each range of numbers
    for lo in range(10, 100, 2):
        r = ask("/cvr-permanent/virksomhed/_search", {"size": 0, "query": {"range": {V + "cvrNummer": {"gte": lo * 10**6, "lt": (lo + 2) * 10**6}}}}); n = r["hits"]["total"]; n = n if isinstance(n, int) else n.get("value")
        if n or lo in (40, 42, 44, 46): print(lo, n, r.get("_shards"), r.get("timed_out"), flush=True)
    raise SystemExit(0)
def whole(j):   # a search that some of the register's machines did not answer is not a full answer
    s = j.get("_shards") or {}
    if s.get("failed") or j.get("timed_out"): raise SystemExit(f"the register answered only in part: {s}")
    return j
j = whole(ask("/cvr-permanent/virksomhed/_search?scroll=10m", q)); t = j["hits"]["total"]; t = t if isinstance(t, int) else t.get("value"); c = whole(ask("/cvr-permanent/virksomhed/_search", {"size": 0, "query": q["query"]}))["hits"]["total"]; c = c if isinstance(c, int) else c.get("value")
print("companies in this part", t, "counted apart", c, flush=True); first = True
if t < c * 0.999 or not t: raise SystemExit("the register returned fewer companies than it counts: try again later")
while j["hits"]["hits"]:
    for x in j["hits"]["hits"]:
        v = x["_source"]["Vrvirksomhed"]; md = v.get("virksomhedMetadata") or {}
        if first: first = False; print("fields", sorted(v), sorted(md), flush=True)
        lf = last(v.get("livsforloeb")) or {}; R = [y for y in map(rel, v.get("deltagerRelation") or []) if y]; st["companies"] += 1; st["with relations"] += bool(R); st["relations"] += len(R)
        buf.append(json.dumps({"cvr": str(v["cvrNummer"]), "u": v.get("enhedsNummer"), "n": (md.get("nyesteNavn") or {}).get("navn"), "b": [y.get("navn") for y in v.get("binavne") or [] if not (y.get("periode") or {}).get("gyldigTil")][:10], "f": (md.get("nyesteVirksomhedsform") or {}).get("langBeskrivelse"), "fk": (md.get("nyesteVirksomhedsform") or {}).get("kortBeskrivelse"), "s": md.get("sammensatStatus"), "d": md.get("stiftelsesDato") or (lf.get("periode") or {}).get("gyldigFra"), "e": (lf.get("periode") or {}).get("gyldigTil"),
            "a": adr(md.get("nyesteBeliggenhedsadresse")), "i": (md.get("nyesteHovedbranche") or {}).get("branchetekst"), "w": (last(v.get("hjemmeside")) or {}).get("kontaktoplysning"), "p": v.get("reklamebeskyttet"), "m": {k: (md.get(k) or {}).get("intervalKodeAntalAnsatte") for k in ("nyesteAarsbeskaeftigelse", "nyesteErstMaanedsbeskaeftigelse") if md.get(k)}, "r": R}, ensure_ascii=False, separators=(",", ":")))
    if len(buf) >= 20000: flush(); print(dict(st), flush=True)
    j = whole(ask("/_search/scroll", {"scroll": "10m", "scroll_id": j["_scroll_id"]}))
flush(); print(dict(st), "kinds", types.most_common(12), "attributes", attrs.most_common(30), flush=True); assert st["companies"] >= t * 0.999, "part not complete"
store.put(done, json.dumps({"week": week, "files": nfile, **st}).encode())
