"""Serving layer: re-partitions every graph build into 65,536 small files (by the first four hex characters of the permanent
ID) so one company and its links are read in a fraction of a second, and writes the name index with each record's company
group. The small files are saved together, 256 or more to a pack (graph/pack.py), under src/serve/pack/{version}/; graph/publish.py makes a finished version live.
Usage: serve.py <job> <jobs>   (VER = the version, the same for every job of one refresh)
       serve.py all <jobs> <at once>   on one machine: the company groups and ranks are read once, then every job runs from them"""
import collections, gzip, os, sys, time, json, threading
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(__file__)); from core import *
import groups, one; from pack import pack, places, slot
VER = os.environ.get("VER") or os.environ["GITHUB_RUN_ID"]; assert re.match(r"\d+$", VER); ROOT = f"src/serve/pack/{VER}"
builds = sorted({k.split("/")[2] for k, _ in store.ls("src/graph/") if k.endswith("meta.json") and k.count("/") == 3 and not k.split("/")[2].startswith(tuple(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "not_yet.json")))))})   # not_yet.json: builds that wait for their joining to the registers
have = {k for k, _ in store.ls("src/graph/")}
ALL = sys.argv[1:2] == ["all"]; JOB, JOBS = (0 if ALL else int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (0, 1)
builds.sort(key=lambda b: (not one.SOLO.match(b), b != "fr-v1", b))   # one-person businesses first, so that another source's mention of one is known for what it is
print("builds", builds, flush=True)
canon = groups.load()
# how well known a company is, so that "Monzo" finds the bank and not a shop of that name: its group, a stock market listing, licences,
# headlines, public contracts, the size of its accounts, and being on a sanctions list
WELL = collections.Counter(); USD = {"USD": 1, "EUR": 1.1, "GBP": 1.3, "DKK": 0.15, "NOK": 0.1, "SEK": 0.1, "CHF": 1.2, "JPY": 0.0067, "CAD": 0.73, "AUD": 0.66, "CNY": 0.14, "INR": 0.012, "BRL": 0.18, "KRW": 0.0007, "PLN": 0.25, "CZK": 0.044}
import math
def fame(o):
    out = collections.Counter(); d = store.get(o)
    for line in gzip.decompress(d).decode().split("\n") if d else []:
        if not line: continue
        try: l = json.loads(line)
        except ValueError: continue
        b, t = l.get("from"), l.get("type")
        if not b or not str(b).startswith("co_") or shard(b) != int(o[-9:-6]): continue
        b = canon.get(b, b)
        if t == "event" and l.get("event") in ("adverse_media", "news_mention"): out[(b, "n")] += min(40, l.get("copies") or 1)
        elif t == "holds_licence" and not re.search("(?i)warn|unauthor|without", str(l.get("licence_type"))): out[(b, "l")] += 1
        elif t == "sanctioned_as": out[(b, "s")] = 1
        elif t == "listed_on": out[(b, "q")] = 1
        elif t == "government_contract": out[(b, "g")] += l.get("awards") or 1
        elif t == "accounts":
            f = l.get("figures") or {}; v = max(f.get("turnover") or 0, f.get("total_assets") or 0) * USD.get(l.get("currency"), 0)
            if v > 1e7: out[(b, "a")] = max(out[(b, "a")], math.log10(v) - 7)
    return out
with ThreadPoolExecutor(12) as ex:
    A = collections.Counter()
    for c in ex.map(fame, [f"src/graph/{b}/links/{i:03d}.jl.gz" for b in ("news-v1", "licences-v1", "sanctions-v1", "listings-v1", "accounts-v1", "contracts-v1", "sec-v1", "dk-v1") if f"src/graph/{b}/meta.json" in have for i in range(NS)]):
        for k, v in c.items(): A[k] = max(A[k], v) if k[1] in "sqa" else A[k] + v
for (b, k), v in A.items(): WELL[b] += {"n": min(400, 4 * v), "l": 40 * min(3, v), "s": 80, "q": 200, "g": 12 * math.log10(1 + v), "a": 40 * v}[k]
for b, v in groups.KIDS.items(): WELL[canon.get(b, b)] += v
print("companies with a rank", len(WELL), "above 50", sum(v > 50 for v in WELL.values()), flush=True); del A
if ALL:   # each job in its own process, a few at a time; every one must finish
    left, on, bad = list(range(JOBS)), {}, []; sys.stdout.flush()
    while left or on:
        while left and len(on) < int(sys.argv[3]):
            JOB = left.pop(0); pid = os.fork()
            if not pid: break
            on[pid] = JOB
        else:
            pid, st = os.wait(); j = on.pop(pid); print("part", j, "finished" if not st else f"FAILED {st}", flush=True); bad += [j] if st else []; continue
        break
    else: raise SystemExit(f"parts that failed: {bad}" if bad else 0)
SECOND = re.compile(r"(public-contract-awards|eu-kohesio|climate-trace-ownership|se-fi-insider|overture-places|wikidata|us-nhtsa-vpic|eu-ted-owner)$")   # a name as an award notice, a plant list or a map writes it never stands before the register's own (the engine keeps the same list)
def rank(e): return int(WELL.get(canon.get(e["bid"], e["bid"]), 0) + (200 if e.get("tickers") else 0))
TITLES = {"MR", "MRS", "MS", "MISS", "DR", "SIR", "LORD", "LADY", "DAME", "PROF", "PROFESSOR", "REV", "BARONESS"}
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "AG", "PLC", "NV", "BV", "AB", "ASA", "AS", "OY", "OYJ", "SE", "SPA", "CORP", "CORPORATION", "CO", "COMPANY", "GROUP", "HOLDINGS", "HOLDING", "GMBH", "MBH", "KG", "SL", "SLU", "SAU", "SRL", "SARL", "SAS", "SASU", "LTDA", "PTY", "PTE", "SAB", "CV", "KK", "BVBA", "SPRL", "APS", "DOO", "SRO", "AD", "EOOD", "OU", "UAB", "SIA", "KFT", "SCA", "EIRL", "SPZOO", "OOO", "TOV", "LP", "LLP", "PLLC", "PC", "DAC", "PUBL", "INCORPORATED"}
LEADP = set("OU|OSAUHING|AKTSIASELTS|MTU|MITTETULUNDUSUHING|SIHTASUTUS|TULUNDUSUHISTU|SIA|SABIEDRIBA AR IEROBEZOTU ATBILDIBU|AKCIJU SABIEDRIBA|UAB|VSI|UZDAROJI AKCINE BENDROVE|AKCINE BENDROVE|VIESOJI ISTAIGA|TOV|TOVARYSTVO Z OBMEZHENOIU VIDPOVIDALNISTIU|PRYVATNE PIDPRYIEMSTVO|OBSHCHESTVO S OGRANICHENNOY OTVETSTVENNOSTYU|AKTSIONERNOE OBSHCHESTVO|PUBLICHNOE AKTSIONERNOE OBSHCHESTVO|ZAKRYTOE AKTSIONERNOE OBSHCHESTVO|OTKRYTOE AKTSIONERNOE OBSHCHESTVO|LIMITED LIABILITY COMPANY|JOINT STOCK COMPANY|PRIVATE JOINT STOCK COMPANY|PUBLIC JOINT STOCK COMPANY|OPEN JOINT STOCK COMPANY|CLOSED JOINT STOCK COMPANY|SOCIETE ANONYME|SOCIETE A RESPONSABILITE LIMITEE|SOCIETE PAR ACTIONS SIMPLIFIEE|SOCIETE CIVILE IMMOBILIERE|SCI|EURL|SASU|BESLOTEN VENNOOTSCHAP|NAAMLOZE VENNOOTSCHAP|AKTIESELSKABET|ANPARTSSELSKABET|OSAKEYHTIO|SOCIEDAD ANONIMA|CONG TY TNHH|CONG TY CO PHAN".split("|"))
LEAD = {"THE", "AKTIEBOLAGET", "AKTIEBOLAG", "AB", "AS", "SOCIETE", "SA", "SAS", "SARL", "PT", "OOO", "OAO", "ZAO", "AO", "PAO", "PJSC", "JSC", "KABUSHIKI", "KAISHA", "KK", "GMBH", "NV", "BV", "OY", "FIRMA", "STE", "ETS"}
fails, n, saved = [], 0, 0; gate = threading.Semaphore(6)   # bounded queue: a slow upload never piles the graph up in memory
def zipped(lines): return gzip.compress(("\n".join(lines) + "\n").encode(), 6)
WHERE = []   # where each bucket's company records start inside their pack: put together by publish.py, so that the service finds a piece without reading the pack's own list first
def save(o, pieces):   # one pack
    try:
        store.put(o, pack(pieces))
        if "/entities4/" in o: WHERE.extend((int(o[-2:] + k, 16), *x) for k, x in places(pieces).items())
    except BaseException as e: fails.append(o); print("upload failed", o, type(e).__name__, str(e)[:100], flush=True)
    finally: gate.release()
import shutil; NAMEDIR = f"/tmp/names-{VER}-{JOB}"; shutil.rmtree(NAMEDIR, ignore_errors=True); os.makedirs(NAMEDIR); nbuf, nsize = {}, 0   # begun afresh: on one machine a run never picks up the names an earlier run left behind
WORKERS = int(os.environ.get("SERVE_WORKERS") or (1 if ALL else 3)); ME = 0   # how many of this part's 32 slices are read at once, each in a process of its own (3 fit the 16 GB of the build machines)
def flush_names():
    global nsize
    os.makedirs(f"{NAMEDIR}/{ME}", exist_ok=True)
    for k, v in nbuf.items():
        with open(f"{NAMEDIR}/{ME}/{k}.jl", "a") as f: f.write("".join(v))
    nbuf.clear(); nsize = 0
NATIVE = re.compile("株式会社|有限会社|合同会社|合資会社|合名会社|股份有限公司|有限責任公司|有限责任公司|有限公司|公司$|בעמ$|ΛΙΜΙΤΕΔ|ΛΤΔ")
def native(s):   # a name in its own script (Japanese, Chinese, Hebrew, Greek), without its legal form, as one run of characters
    s = unicodedata.normalize("NFKC", str(s or "")).upper(); s = "".join(ch for ch in s if ch.isalnum()); t = NATIVE.sub("", s); return t or s
def other(s): return any(ch.isalpha() and ord(ch) > 0x24F and not 0x400 <= ord(ch) <= 0x52F and not 0x1E00 <= ord(ch) <= 0x1EFF for ch in unicodedata.normalize("NFKC", str(s or "")))
solo, SOLOST, BRW = {}, collections.Counter(), None   # the one-person businesses of the file in hand: what their line in the name index says
def native_out(e, name):
    global nsize
    if e["bid"] in solo: return
    k = "u" + "".join(f"{ord(ch):04x}" for ch in native(name)[:6] if ord(ch) < 0x10000)
    if len(k) < 9: return
    en = e.get("name_en") or (e.get("name") if e.get("name") != name else None); r = {"b": e["bid"], "n": name, "c": (e.get("country") or "")[:2] or None, "k": "company", "a": "local", "l": en or name}
    if e["bid"] in canon: r["g"] = canon[e["bid"]]
    wt = rank(e)
    if wt: r["w"] = wt
    line = json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n"; nbuf.setdefault(k[:5], []).append(k[:15] + "\t" + line); nsize += len(line)
def name_out(e):
    for f in ("name", "name_local"):
        if e.get(f) is not None and not isinstance(e[f], str): e[f] = str(e[f])   # a company can be called by a number
    global nsize
    if e.get("kind") == "company" and not e.get("alias") and not e.get("_en"):
        for x in {e.get("name"), e.get("name_local")} - {None, ""}:
            if other(x): native_out(e, x)
    if e.get("name_en") and e.get("name_en") != e.get("name"): name_out({**e, "name": e["name_en"], "name_en": None, "_en": 1, **({"alias": "other", "legal": e.get("name")} if latin(e.get("name")) and e.get("kind") == "company" and not e.get("alias") else {})})   # also the English name (e.g. Japanese companies). Beside a name in our letters it is only another name the company filed: a small Russian company filed "ROSNEFT OIL COMPANY"
    if e.get("former_names") and e.get("kind") == "company" and not e.get("alias"):   # "Facebook Inc" finds Meta Platforms
        for f in e["former_names"][:3]:
            f = f.get("name") if isinstance(f, dict) else f
            if f and f != e.get("name"): name_out({"bid": e["bid"], "kind": "company", "name": f, "country": e.get("country"), "alias": "former", "legal": e.get("name_en") or e.get("name")})
    if e.get("kind") == "company" and not e.get("alias"):   # and the brand or short name the register itself gives
        for f in {e.get("short_name"), e.get("trading_name")} - {None, "", e.get("name")}: name_out({"bid": e["bid"], "kind": "company", "name": f, "country": e.get("country"), "alias": "trading", "legal": e.get("name_en") or e.get("name")})
    w = norm(e.get("name"))
    if not w or e.get("kind") not in ("company", "person", "regulator", "registration"): return
    if e.get("kind") == "person" and len(w) > 2 and w[0] in TITLES: w = w[1:]   # the UK register files people under "Mr" and "Mrs"
    if w[-3:] == ["P", "L", "C"] or w[-3:] == ["PUBLIC", "LIMITED", "COMPANY"]: w = w[:-3] + ["PLC"]
    if len(w) > 2 and len(w[-1]) == 1 and len(w[-2]) == 1: w = w[:-2] + [w[-2] + w[-1]]   # "S A" is one word
    while len(w) > 1 and w[-1] in SUF and len("".join(w[:-1])) >= 2: w = w[:-1]   # filed without its legal form, so "Vale" finds Vale S.A. however crowded its start is
    j = "".join(w); keys = {j} if len(j) >= 2 else set()      # each key is the name from one starting point; the file is its first three characters
    short = "".join(x for x in w if x not in SUF)
    if len(short) == 2: keys.add(short)                       # "BP" finds BP PLC
    k = 0
    while k < len(w) - 1:   # the legal form written first, in one word or several: "Aktsiaselts LHV Pank" is filed under LHV Pank too
        m = 1 if w[k] in LEAD else next((n for n in (6, 5, 4, 3, 2, 1) if " ".join(w[k:k + n]) in LEADP and k + n < len(w)), 0)
        if not m: break
        k += m
    if k and len("".join(w[k:])) >= 3: keys.add("".join(w[k:]))   # "Volvo" finds Aktiebolaget Volvo, "Boeing" finds The Boeing Company
    if e.get("kind") == "company" and re.search('["«„“”]', e.get("name") or ""):   # the brand in quotation marks: "Kyivstar" finds Private Joint-Stock Company "Kyivstar"
        for q in re.findall('["«„“]([^"»“”«„]{3,80})["»“”]', e["name"])[:2]:
            q = "".join(x for x in norm(q))
            if len(q) >= 3: keys.add(q)
    if not keys: return
    r = {"b": e["bid"], "n": e.get("name"), "c": (e.get("country") or "")[:2] or None if "-" in (e.get("country") or "") else e.get("country"), "k": e.get("kind")}
    if e["bid"] in canon: r["g"] = canon[e["bid"]]
    if e.get("identity") == "unresolved": r["u"] = 1          # only named by somebody else's record: a registered company of that name comes first
    if e.get("alias") and e["alias"] != "en": r["a"] = e["alias"]; r["l"] = e.get("legal")
    wt = rank(e) if e.get("kind") == "company" else 0; me = solo.get(e["bid"]) if r["k"] == "company" else None
    if me: r.update(me); wt = 0   # kept in an index of their own: millions of people's names never stand above, crowd or slow a company search
    if wt:
        r["w"] = wt
        for n, x in enumerate(w[1:4], 1):   # group parents and listed companies are found by any leading word: "Santander" finds Banco Santander
            if wt >= 8 and len(x) >= (3 if wt >= 50 else 4) and x not in SUF and x not in LEAD and x not in COMMON: keys.add("".join(w[n:]))
    line = json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n"; fam = "p-" if r["k"] == "person" else "o-" if me else ""   # people are kept apart, so a company search reads companies only
    for q in {(x[:3], x[:15]) for x in keys}: nbuf.setdefault(fam + q[0], []).append(q[1] + "\t" + line); nsize += len(line)
    if nsize > 400_000_000 // WORKERS: flush_names()
def latin(s): a = [ch for ch in str(s or "") if ch.isalpha()]; return not a or sum(ord(ch) < 0x250 or 0x1E00 <= ord(ch) <= 0x1EFF for ch in a) >= 0.6 * len(a)
def show(e): return e.get("name") if latin(e.get("name")) or not e.get("name_en") else e["name_en"]
STEPS = {3: 5, 5: 8, 8: 12, 12: 15}
def name_files(fn):   # (path, lines) for one starting triple; a crowded one ("SOCIEDAD", "INVERSIONES") is split again by more characters
    rows = [x.split("\t", 1) for w in range(WORKERS) if os.path.exists(f"{NAMEDIR}/{w}/{fn}") for x in open(f"{NAMEDIR}/{w}/{fn}").read().rstrip("\n").split("\n")]; pre = fn[:-3]; d = "names3p" if pre.startswith("p-") else "names3o" if pre.startswith("o-") else "names3"
    def part(pre, rows):
        n = STEPS.get(len(pre))
        if len(rows) < 12_000 or not n: yield f"{d}/{pre}", [l for _, l in rows]; return
        parts = collections.defaultdict(list)
        for q, l in rows:
            if len(q) >= n: parts[q[:n]].append((q, l))
        yield f"{d}/{pre}", [f'{{"split":{n}}}'] + [l for q, l in rows if len(q) < n or '"w":' in l]
        for q, r in parts.items(): yield from part(q, r)
    yield from part(pre.removeprefix("p-").removeprefix("o-"), rows)
COMMON = {"BANCO", "BANK", "BANQUE", "GRUPO", "GROUPE", "GRUPPE", "COMPANIA", "COMPAGNIE", "GENERAL", "INTERNATIONAL", "INTERNACIONAL", "NATIONAL", "NACIONAL", "GLOBAL", "CAPITAL", "FINANCE", "FINANCIAL", "INVESTMENT", "INVESTMENTS", "INSURANCE", "ENERGY", "TECHNOLOGY", "TECHNOLOGIES", "SERVICES", "SYSTEMS", "INDUSTRIES", "PARTNERS", "TRUST", "FUND", "HOLDINGS", "MANAGEMENT", "PROPERTIES", "REAL", "ESTATE", "UNITED", "AMERICAN", "FIRST", "WITH", "PARA", "VON", "PRIVATE", "PUBLIC", "RESOURCES", "SOLUTIONS"}
alias = {}
NATIONAL = {"RA000025": "BE", "RA000017": "AT", "RA000463": "NL", "RA000407": "IT", "RA000092": "CN", "RA000487": "PT", "RA000391": "HU", "RA000560": "TR", "RA000432": "LU", "RA000466": "NZ", "RA000428": "LI", "RA000393": "IS", "RA000513": "SA", "RA000685": "GR", "RA000376": "GR",
            "RA000156": "HR", "RA000443": "MT", "RA000414": "JE", "RA000383": "GG", "RA000405": "IM", "RA000086": "KY", "RA000063": "VG", "RA000028": "BM", "RA000020": "BS", "RA000478": "PA", "RA000449": "MX", "RA000469": "NG", "RA000780": "ES", "RA000535": "ES", "RA000394": "IN", "RA000526": "SK"}   # the one main register of each country: a number there names one company
if any(b.startswith("br-one-v1") for b in builds):
    BRW = one.br_words(store.get); print("Brazil: words of people's names", BRW and {k: v if isinstance(v, int) else len(v) for k, v in BRW.items()}, flush=True)
def slices(mine):
  global n, saved
  with ThreadPoolExecutor(max(4, 16 // WORKERS)) as ex:
    for i in mine:
        solo.clear(); also = {}   # official numbers filed under another number (the LEI of a UK company): shown on the company, and they lead to it
        for b in builds:
            p = f"src/graph/{b}/ids/{i:03d}.jl.gz"
            if p not in have: continue
            for line in gzip.decompress(store.get(p)).decode().split("\n"):
                if not line: continue
                try: r = json.loads(line)
                except ValueError: continue
                sch, _, v = str(r.get("id") or "").partition(":")
                if not v or "PERSON" in sch or company_bid(sch, v) == r["bid"]: continue
                h = h16(f"{sch}:{v.strip().upper()}"); alias.setdefault(h[:3], []).append(f"{h[3:]} {r['bid']}")
                if re.match(r"LEI|[A-Z]{2}-[A-Z]", sch): also.setdefault(r["bid"], {})[r["id"]] = 1
        for kind in ("entities", "links"):
            buckets, cnt, nm, loose = {}, {}, {}, set()
            for b in builds:
                p = f"src/graph/{b}/{kind}/{i:03d}.jl.gz"
                if p not in have: continue
                d = store.get(p); once = set() if b == "fr-v1" and kind == "links" else None   # the French register was read in several passes: one office of one person is served once
                if d is None: raise SystemExit("listed but missing: " + p)
                for line in gzip.decompress(d).decode().split("\n"):
                    if not line: continue
                    try: obj = json.loads(line)
                    except ValueError: continue
                    if once is not None:
                        q = (obj.get("from"), obj.get("to"), obj.get("role"), obj.get("name"))
                        if q in once: continue
                        once.add(q)
                    if b == "ro-v1" and kind == "entities" and obj.get("status") not in (None, "Active", "Struck off"): obj.pop("status"); line = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))   # status codes whose meaning is not confirmed are not shown
                    if b == "fr-v1" and kind == "entities" and obj.get("kind") == "company" and obj.get("legal_form") == "1000": obj["one_person"] = True   # sole traders already held: their street address is often their home
                    if kind == "entities" and obj.get("one_person"):
                        obj = one.guard(obj, SOLOST)   # an e-mail or a telephone number written into a trading name is never shown
                        if obj is None: continue
                        SOLOST["served"] += 1; own = one.own_name(obj, BRW); SOLOST["the name is the owner's own"] += own; obj["legal_form"] = one.LABEL
                        if own: obj["owner_named"] = True
                        line = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
                        solo[obj["bid"]] = {"o": 2 if own else 1, **({"t": obj.get("city") or obj["region"]} if obj.get("city") or obj.get("region") else {}), **({"x": 1} if re.search("clos|cancel|inactive|null", str(obj.get("status"))) else {})}
                    if kind == "entities" and b in ("uk-v1", "fr-v1") and obj.get("country"):   # a company known by its LEI is also found by its number on its own country's register, however the number is written
                        for x in obj.get("ids") or ():
                            s_, _, v_ = str(x).partition(":")
                            if NATIONAL.get(s_) == obj["country"][:2]:
                                v_ = re.sub(r"[^A-Z0-9]", "", v_.upper()); v_ = v_.removeprefix("FN") if s_ == "RA000017" else v_
                                if len(re.sub(r"\D", "", v_)) >= 4: h = h16(f"NR-{obj['country'][:2]}:{v_}"); alias.setdefault(h[:3], []).append(f"{h[3:]} {obj['bid']}")
                    if kind == "entities":
                        keys = {obj["bid"][3:7]}; name_out(obj); q = obj["bid"]; have_ = nm.get(q); weak = obj.get("identity") == "unresolved" or bool(SECOND.match((obj.get("ev") or {}).get("src") or ""))   # a small card per record (name, kind, country, birth, nationality), read when it is somebody's neighbour
                        if have_ is None or q in loose and not obj.get("alias") and not weak:   # the register's own record replaces a mention of the company in somebody else's ("REVOLYUT LTD" in a Russian filing)
                            if not obj.get("alias"): (loose.add if weak else loose.discard)(q); nm[q] = [show(obj), obj.get("kind") or "", (obj.get("country") or "")[:2], str(obj.get("birth") or "")[:7], obj.get("nationality") or ""]
                        elif obj.get("alias") == "en" and not latin(have_[0]): have_[0] = obj["name"]
                        more = [x for x in also.get(obj["bid"], ()) if x not in (obj.get("ids") or ())] if obj.get("ids") else None
                        if more: obj["ids"] = obj["ids"] + more[:8]; line = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
                    else:   # under every end in this shard; a hub (a formation agent, a nominee owner) keeps its first 4,000 so one record never slows its neighbours
                        keys = set()
                        for x in {obj.get("from"), obj.get("to"), *(obj.get("candidates") or [])} - {None}:
                            if not x or shard(x) != i: continue
                            cnt[x] = cnt.get(x, 0) + 1
                            if cnt[x] <= 4000 or obj.get("type") in ("same_as", "sanctioned_as", "accounts", "ultimate_parent_of"): keys.add(x[3:7])
                    for k in keys: buckets.setdefault(k, []).append(line)
            ks = list(buckets); P = dict(zip((k[2:] for k in ks), ex.map(zipped, buckets.values()))); buckets.clear(); n += len(P)
            if P: gate.acquire(); ex.submit(save, f"{ROOT}/{kind}4/{i:02x}", P); saved += 1
            cards = {}
            for q, v in nm.items(): cards.setdefault(q[3:7], []).append("\t".join([q, *(str(x).replace("\t", " ").replace("\n", " ") for x in v)]))
            ks = list(cards); P = dict(zip((k[2:] for k in ks), ex.map(zipped, cards.values()))); n += len(P)
            if P: gate.acquire(); ex.submit(save, f"{ROOT}/cards/{i:02x}", P); saved += 1
        if (i // JOBS) % 8 == 7: print("shard", i, "files", n, "failed", len(fails), flush=True)
def worker(k):   # one process: its slices, its names, its list of numbers and places, handed back in a file
    global ME
    ME = k; slices(range(JOB + k * JOBS, NS, JOBS * WORKERS)); flush_names(); import pickle, resource
    pickle.dump((n, saved, fails, dict(alias), WHERE, dict(SOLOST)), open(f"{NAMEDIR}/back.{k}", "wb"), 5); print("process", k, "done, largest memory MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024, flush=True)
if WORKERS == 1: slices(range(JOB, NS, JOBS))
else:
    import pickle, gc; gc.freeze(); sys.stdout.flush(); kids = {}
    for k in range(WORKERS):
        pid = os.fork()
        if not pid:
            code = 1
            try: worker(k); code = 0
            except BaseException as e: print("process", k, "stopped", type(e).__name__, str(e)[:200], flush=True)
            finally: sys.stdout.flush(); os._exit(code)
        kids[pid] = k
    lost = []
    while kids:
        pid, st = os.wait(); k = kids.pop(pid, None)
        if st and k is not None: lost.append(k)
    if lost: raise SystemExit(f"processes that did not finish: {lost}")
    for k in range(WORKERS):
        n_, s_, f_, a_, w_, o_ = pickle.load(open(f"{NAMEDIR}/back.{k}", "rb")); n += n_; saved += s_; fails += f_; WHERE.extend(w_); SOLOST.update(o_)
        for q, v in a_.items(): alias.setdefault(q, []).extend(v)
        os.remove(f"{NAMEDIR}/back.{k}")
flush_names(); size = collections.Counter()
for w in range(WORKERS):
    for x in os.listdir(f"{NAMEDIR}/{w}") if os.path.isdir(f"{NAMEDIR}/{w}") else (): size[x] += os.path.getsize(f"{NAMEDIR}/{w}/{x}")
names = sorted(size, key=lambda x: -size[x]); nf = 0
def name_batch(k):   # one of four processes, each with its own packs: a start and all its finer splits are in the same pack
    n = m = big = 0; bad = []
    for sl in range(k, 256, 4):
        P = {}
        for fn in SLOTS.get(sl, ()):
            for key, ls in name_files(fn): P[key] = zipped(ls); n += 1
        if not P: continue
        b = pack(P); m += 1; big = max(big, len(b))
        try: store.put(f"{ROOT}/names.{JOB}/{sl:02x}", b)
        except BaseException as e: bad.append(sl); print("upload failed names", sl, type(e).__name__, flush=True)
    return n, m, big, bad
SLOTS = collections.defaultdict(list)
for fn in names: SLOTS[slot(fn[:-3].removeprefix("p-").removeprefix("o-")[:3])].append(fn)
import multiprocessing
with multiprocessing.get_context("fork").Pool(4) as pool:
    for n_, m_, big_, f_ in pool.imap_unordered(name_batch, range(4)): nf += n_; saved += m_; fails += f_; print("name pieces", nf, "packs", m_, "largest MB", round(big_ / 1e6, 1), "failed", len(fails), flush=True)
for x in "0123456789abcdef":
    P = {k: zipped(v) for k, v in alias.items() if k[0] == x}
    if P: gate.acquire(); save(f"{ROOT}/ids.{JOB}/{x}", P); saved += 1
print("one-person businesses", dict(SOLOST), flush=True)
print("aliases", sum(map(len, alias.values())), "pieces", n, "name pieces", nf, "files saved", saved, "failed", len(fails), flush=True)
if fails: raise SystemExit(f"{len(fails)} files failed to upload")
import struct
store.put(f"{ROOT}/where.e.{JOB}", b"".join(struct.pack("<HII", *x) for x in sorted(WHERE)))
store.put(f"{ROOT}/meta.{JOB}.json", json.dumps({"builds": builds, "pieces": n + nf, "files": saved, "aliases": sum(map(len, alias.values())), "jobs": JOBS, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}).encode())
shutil.rmtree(NAMEDIR, ignore_errors=True)
