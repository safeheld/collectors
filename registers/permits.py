"""What each licensed firm may do, service by service, from the regulators' own open files. Each source is read alone; one that does not answer keeps its last copy.
mica: ESMA's interim register of crypto-asset service providers (services, countries it may serve, dates), by LEI
asic: Australian financial services licences with the full text of what each authorises (ASIC on data.gov.au, CC BY 3.0 AU), by licence number
eba: payment and e-money institutions with their services and the countries they serve (EBA Central Register), by reference and national number
fintrac: Canadian money services businesses with their services, from our own daily copy of FINTRAC's registry, by registration number
boc: payment service providers under Canada's Retail Payment Activities Act: registered, in review, refused and revoked (Bank of Canada's public registry), by name
mas: Singapore's Financial Institutions Directory, each firm's licences and the activities under them (one page a firm, three seconds apart; no staff names), by directory number
Saves src/serve/permits/<source>.json.gz. Firms only. Prints counts only.   Usage: permits.py [mica] [asic] [eba] [fintrac] [boc] [mas]"""
import collections, csv, gzip, io, json, os, re, sys, time, urllib.request, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import store
csv.field_size_limit(10**9); UA = {"User-Agent": "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; data@buckinghamcapitalconsulting.co.uk)"}; DAY = time.strftime("%Y-%m-%d")
def get(u, n=4):
    for t in range(n):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read()
        except urllib.error.HTTPError as e:
            print("answer", e.code, flush=True)
            if e.code in (401, 403, 429): return None
        except Exception as e: print("no answer", type(e).__name__, flush=True)
        time.sleep(30 * (t + 1))
    return None
def save(k, name, url, rows, least):
    print(k, "firms", len(rows), flush=True)
    if len(rows) < least: print(k, "too few: the last copy stays"); return
    store.put(f"src/serve/permits/{k}.json.gz", gzip.compress(json.dumps({"register": name, "url": url, "read": DAY, "rows": rows}, ensure_ascii=False).encode())); print(k, "saved", flush=True)
iso = lambda d: "-".join(reversed(d.split("/"))) if re.match(r"\d\d/\d\d/\d{4}$", d or "") else None
MICA = {"a": "Hold cryptoassets for clients (custody)", "b": "Run a trading platform for cryptoassets", "c": "Exchange cryptoassets for money", "d": "Exchange cryptoassets for other cryptoassets", "e": "Carry out clients' orders", "f": "Place cryptoassets with buyers", "g": "Receive clients' orders and pass them on", "h": "Give advice on cryptoassets", "i": "Manage portfolios of cryptoassets", "j": "Transfer cryptoassets for clients"}
PH = [("a", r"custody"), ("b", r"trading platform"), ("d", r"for other crypto|between crypto.?assets? and (other )?crypto"), ("c", r"for funds|and funds|for fiat"), ("e", r"execution of"), ("f", r"placing"), ("g", r"reception and transm|transmission of"), ("h", r"advice"), ("i", r"portfolio"), ("j", r"transfer serv")]
def services(t):   # by the words of each service as well as its letter; anything left unread is said, so that nothing is called missing by mistake
    out, odd = set(), 0
    for x in re.split(r"[|;/\n]", t):
        x = x.strip(" .\t")
        if len(x) < 6: continue
        w = {k for k, r in PH if re.search(r, x, re.I)}; m = re.match(r"\(?([a-j])\s*[.)]", x)
        if not w and m: w = {m.group(1)}
        if not w: odd += 1
        out |= w
    return out, odd
def mica():
    b = get("https://www.esma.europa.eu/sites/default/files/2024-12/CASPS.csv")
    if not b: return
    R = {}; st = collections.Counter()
    for r in csv.DictReader(io.StringIO(b.decode("utf-8-sig", "replace"))):
        r = {k: (v or "").strip() for k, v in r.items() if isinstance(v, str)}; l = r["ae_lei"].upper()
        if not re.match(r"[A-Z0-9]{20}$", l): st["no LEI"] += 1; continue
        s, odd = services(r["ac_serviceCode"]); end = iso(r["ac_authorisationEndDate"]); st["rows"] += 1
        if not s: st["services not read"] += 1
        if odd: st["a part not read"] += 1; print("part not read:", [x.strip()[:70] for x in re.split(r"[|;/\n]", r["ac_serviceCode"]) if len(x.strip()) >= 6 and not services(x)[0]][:2])
        x = R.setdefault(l, {"n": r["ae_lei_name"], "c": r["ae_homeMemberState"][:2], "by": r["ae_competentAuthority"], "s": [], "in": [], "from": None, "to": None, **({"odd": 1} if odd else {})}); f = iso(r["ac_authorisationNotificationDate"])
        if end and end <= DAY: st["ended"] += 1; x["to"] = max(x["to"] or "", end); continue
        x["s"] = sorted({*x["s"], *s}); x["in"] = sorted({*x["in"], *re.findall(r"\b[A-Z]{2}\b", r["ac_serviceCode_cou"].replace("EL", "GR"))}); x["from"] = min(x["from"] or "9", f or "9"); x["from"] = None if x["from"] == "9" else x["from"]
    for x in R.values():
        if x["s"]: x["to"] = None
    print("mica", dict(st), "with services now", sum(bool(x["s"]) for x in R.values()), "serving other countries", sum(len(x["in"]) > 1 for x in R.values()))
    save("mica", "ESMA interim MiCA register", "https://www.esma.europa.eu/esmas-activities/digital-finance-and-innovation/markets-crypto-assets-regulation-mica", R, 250)
def asic():
    b = get("https://data.gov.au/data/api/3/action/package_show?id=asic-afs-licensee"); u = None
    try: u = next(x["url"] for x in json.loads(b)["result"]["resources"] if x["format"].upper() == "CSV")
    except Exception: print("asic: the site gives no file today"); return
    time.sleep(3); b = get(u)
    if not b: return
    R = {}; st = collections.Counter()
    for r in csv.DictReader(io.StringIO(b.decode("utf-8-sig", "replace"))):
        t = (r.get("AFS_LIC_CONDITION") or "").replace('"', ""); L = [re.sub(r"\s+", " ", x).strip(" ;") for x in re.split(r"~|\n", t)]; A, cur, who = [], None, None
        for x in L:
            m = re.match(r"\(([a-z]{1,4}|[A-Z]{1,3})\)\s*(.*)", x)
            if re.match(r"to (retail|wholesale)", x, re.I): who = x[3:].rstrip("."); continue
            if not m: continue
            k, w = m.group(1), re.sub(r"[;:,]?\s*(and|or)?\s*$", "", m.group(2)).strip(" ;:")
            top = k.islower() and len(k) == 1 and (k != "i" or (A and A[-1]["k"] == "h"))
            if top: cur = {"k": k, "do": re.sub(r"\s*(for|in respect of|by|on|in) the following( classes of financial products)?$|\s+by$", "", w), "p": []}; A.append(cur)
            elif cur is not None and w: cur["p"].append(re.sub(r"\s*(limited to|including)$", "", w))
        st["licences"] += 1; st["with activities read"] += bool(A); st["who for"] += bool(who)
        R[str(int(r["AFS_LIC_NUM"]))] = {"n": r["AFS_LIC_NAME"], "a": re.sub(r"\D", "", r.get("AFS_LIC_ABN_ACN") or ""), "from": iso(r.get("AFS_LIC_START_DT")), "may": [{"do": x["do"], "p": list(dict.fromkeys(x["p"]))[:40]} for x in A], "who": who}
    print("asic", dict(st)); save("asic", "ASIC Australian financial services licensees", "https://data.gov.au/data/dataset/asic-afs-licensee", R, 5000)
PS = {"010": "Take cash into a payment account", "020": "Pay cash out of a payment account", "03A": "Make direct debits", "03B": "Make card payments", "03C": "Make credit transfers and standing orders", "04A": "Make direct debits on credit", "04B": "Make card payments on credit", "04C": "Make credit transfers on credit", "05A": "Issue cards and other payment instruments", "05B": "Accept card payments for merchants (acquiring)", "060": "Send money (remittance)", "070": "Start payments from accounts at other banks", "080": "Show accounts held at other banks", "090": "Issue electronic money"}
def eba():
    b = get(f"https://euclid.eba.europa.eu/register/api/filemetadata?t={int(time.time()*1000)}", 2)
    try: u = json.loads(b)["golden_copy_path_context"]
    except Exception: print("eba: the register gives no file today"); return
    time.sleep(3); z = get(u)
    if not z: return
    z = zipfile.ZipFile(io.BytesIO(z)); J = json.loads(z.read(next(n for n in z.namelist() if n.endswith(".json")))); E = next(x for x in J if isinstance(x, list) and len(x) > 1000); R = {}; st = collections.Counter()
    for e in E:
        ty = e.get("EntityType") or ""; st[ty] += 1
        if ty not in ("PSD_PI", "PSD_EMI", "PSD_EPI", "PSD_EEMI", "PSD_AISP"): continue
        P = {k: v for d in e.get("Properties") or [] for k, v in d.items()}; one = lambda v: v[0] if isinstance(v, list) and v else v; S = collections.defaultdict(set)
        for d in e.get("Services") or []:
            for cc, v in d.items():
                for s in (v if isinstance(v, list) else [v]): S[cc[:2]].add(str(s).replace("PS_", ""))
        home = one(P.get("ENT_COU_RES")) or (e.get("CA_OwnerID") or "")[:2]
        R[str(e.get("EntityCode"))] = {"n": one(P.get("ENT_NAM")), "c": home, "t": ty[4:], "ref": one(P.get("ENT_NAT_REF_COD")), "s": sorted(S.get(home) or set().union(*S.values()) if S else []), "in": sorted(S)}
    print("eba", dict(st.most_common(12))); print("codes", sorted({s for x in R.values() for s in x["s"]})[:30]); save("eba", "EBA Central Register", "https://euclid.eba.europa.eu/register/pir/search", R, 2500)
def fintrac():
    R = {}; st = collections.Counter()
    for r in csv.DictReader(io.StringIO(gzip.decompress(store.get("src/lic/extra/ca_fintrac_msb.csv.gz")).decode())):
        d = json.loads(r["detail"] or "{}"); st[r["status"]] += 1; s = [x.strip() for x in (d.get("services") or "").split(",") if x.strip()]
        R[r["reference"]] = {"n": r["name"], "s": s, "st": r["status"], "from": d.get("registered") or None, "to": d.get("expiry") or None, "gone": d.get("revoked") or None}
    print("fintrac", dict(st), dict(collections.Counter(x for v in R.values() for x in v["s"]).most_common(12))); save("fintrac", "FINTRAC Money Services Business Registry", "https://fintrac-canafe.canada.ca/msb-esm/reg-eng", R, 5000)
def boc():
    pg = get("https://www.bankofcanada.ca/regulatory-oversight/retail-payments/psp-registry/")
    if not pg: return
    v = re.search(rb"currentCIFVersion\s*=\s*'([a-z0-9/]*)'", pg); time.sleep(2); b = get("https://www.bankofcanada.ca/rps-api/" + (v.group(1).decode() if v else "") + "accounts/list")
    if not b: return
    A = json.loads(b)["accounts"]; R = {}; st = collections.Counter()
    for g, L in A.items():
        for x in (L if isinstance(L, list) else L.values()):
            n = [y.strip() for y in (x.get("en_legal_name"), x.get("fr_legal_name")) if (y or "").strip()]
            if not n: continue
            st[g] += 1; R[x["id"]] = {"n": list(dict.fromkeys(n)), "tn": (x.get("main_trade_name") or "").strip() or None, "c": x.get("head_office_country"), "g": g, "st": x.get("status"), "from": (x.get("registration_date") or "")[:10] or None, "on": (x.get("created_on") or "")[:10] or None, "v": int(x.get("has_violations") or 0), "more": {k: y for k, y in x.items() if re.search(r"refus|revo|reason|decision", k) and y} or None}
    print("boc", dict(st), "with a violation", sum(x["v"] > 0 for x in R.values())); save("boc", "Bank of Canada registry of payment service providers", "https://www.bankofcanada.ca/regulatory-oversight/retail-payments/psp-registry/", R, 200)
def mas():
    import html
    U = {}
    for r in csv.DictReader(io.StringIO(gzip.decompress(store.get("src/lic/extra/sg_mas_fid.csv.gz")).decode())): U[r["reference"]] = (r["name"], r["source_url"])
    R, miss, st = {}, 0, collections.Counter(); tx = lambda h: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())
    for k, (n, u) in sorted(U.items()):
        time.sleep(3); b = get(u, 2)
        if not b:
            miss += 1
            if miss > 25: raise SystemExit("mas: the directory stopped answering: the last copy stays")
            continue
        t = b.decode("utf-8", "replace"); i = t.find("Licence Type/Status")
        if i < 0: st["no licence part"] += 1; continue
        j = min([x for x in (t.find('<div class="category"', i), t.find("Key Personnel", i)) if x > 0] or [len(t)]); L = []
        for m in re.finditer(r"<h3[^>]*>(.*?)</h3>|<h4[^>]*>(.*?)</h4>|<li[^>]*>(.*?)</li>", t[i:j], re.S):
            if m.group(1) is not None: L.append({"t": tx(m.group(1)), "a": []})
            elif m.group(2) is not None and L: L[-1]["a"].append({"do": tx(m.group(2)), "p": []})
            elif m.group(3) is not None and L and L[-1]["a"]: L[-1]["a"][-1]["p"].append(tx(m.group(3)))
        R[k] = {"n": n, "u": u, "lic": L}; st["read"] += 1; st["with activities"] += any(x["a"] for x in L)
        if st["read"] % 300 == 0: print("mas", dict(st), flush=True)
    print("mas", dict(st), "not answered", miss, dict(collections.Counter(a["do"] for v in R.values() for x in v["lic"] if "Payment" in x["t"] for a in x["a"]).most_common(12))); save("mas", "MAS Financial Institutions Directory", "https://eservices.mas.gov.sg/fid", R, 2000)
for f in (sys.argv[1:] or ["mica", "asic", "eba", "fintrac", "boc"]): globals()[f]()
