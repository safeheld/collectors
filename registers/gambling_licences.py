"""Who is licensed for gambling, country by country, from each regulator's own public list. Saved one file a country in src/lic/live/, in the form the decision reads. Companies only: people, clubs' bingo nights and slot halls are left out.
se Sweden (Spelinspektionen, its Excel export) · dk Denmark (Spillemyndigheden, the list its page asks for) · es Spain (DGOJ, one page an operator, three seconds apart) · fr France (ANJ, its page) · on Ontario (iGaming Ontario, its page, filtered by operator)
A source that refuses or changes shape keeps its last copy. Prints counts only.   Usage: gambling_licences.py [se dk es fr on]"""
import collections, gzip, html, io, json, os, re, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "graph")); from core import store
UA = {"User-Agent": "BuckinghamIntelligence/1.0 (https://www.buckinghamcapitalconsulting.com; data@buckinghamcapitalconsulting.co.uk)"}; DAY = time.strftime("%Y-%m-%d")
class Stop(Exception): pass
def get(u, data=None):
    for t in range(4):
        try: time.sleep(3); return urllib.request.urlopen(urllib.request.Request(u, data=data, headers={**UA, **({"content-type": "application/json"} if data else {})}), timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429): raise Stop(f"refused {e.code}")
        except Exception: pass
        time.sleep(20 * (t + 1))
    raise Stop("no answer")
tx = lambda h: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split()); dom = lambda s: re.sub(r"^(https?:)?//(www\.)?|/.*$|\s|\?.*$", "", s.strip().lower())
def save(k, cc, name, url, R, least):
    print(k, "licences", len(R), "companies", len({r["n"] for r in R}), "websites", len({w for r in R for w in r["web"]}), dict(collections.Counter(r["act"] for r in R).most_common(6)), flush=True)
    if len({r["n"] for r in R}) < least: print(k, "too few: the last copy stays"); return
    store.put(f"src/lic/live/{k}.json.gz", gzip.compress(json.dumps({"register": name, "country": cc, "url": url, "read": DAY, "rows": R}, ensure_ascii=False).encode())); print(k, "saved", flush=True)
row = lambda n, act, web=(), tn=(), f=None, t=None, games=(): {"n": n, "ref": None, "act": act, "from": f, "to": t, "tn": sorted(set(tn)), "web": sorted({dom(w) for w in web if "." in w}), "games": list(games)}
def se():
    import openpyxl
    R = list(openpyxl.load_workbook(io.BytesIO(get("https://www.spelinspektionen.se/api/export/LicenseRegistryExcel")), read_only=True).active.iter_rows(values_only=True)); L = {}
    T = {"Kommersiellt online": "Online casino and games", "Kommersiellt vadhållning": "Betting", "Spelprogramvara": "Supply of game software", "Statligt lotteri": "State lottery", "Statligt värdeautomater": "State slot machines"}
    for r in R[1:]:
        d = dict(zip(R[0], r)); a = T.get(d["Licenstyp"])
        if not a or d["Status"] != "Aktiv" or not d["Aktör"]: continue
        x = L.setdefault((" ".join(d["Aktör"].split()), a, str(d["Licens fr.o.m"] or "")[:10], str(d["Licens t.o.m"] or "")[:10]), set()); [x.add(w) for w in re.split(r"[\s,;]+", d["Webbadress"] or "") if w]
    save("se_spel", "SE", "Swedish Gambling Authority (Spelinspektionen), licence register", "https://www.spelinspektionen.se/licens-o-tillstand/licensregister/", [row(n, a, w, (), f or None, t or None) for (n, a, f, t), w in L.items()], 100)
def dk():
    J = json.loads(get("https://spillemyndigheden.dk/api/indexSearch", json.dumps({"index": "spillemyndigheden-da", "parentGId": "84250812-4a71-42d1-baf2-c29000c08028", "query": "*", "tags": None, "types": None, "operatorForTagsAndTypes": "and", "sort": "title", "lang": "da"}).encode())); R = []
    T = [("onlinekasino", "Online casino and games"), ("vddeml", "Betting"), ("lotteri", "Lottery"), ("kasino", "Land casino")]
    for x in J:
        tags = [re.sub(r"[^a-z]", "", t.lower()) for t in x.get("tags") or []]; seen = set()
        for k, a in T:
            m = [t for t in tags if t.startswith(k)]
            if not m or a in seen: continue
            seen.add(a); R.append(row(" ".join(x["title"].split()), a + (" (income limited by the licence)" if all("indtgts" in t or "indtaegts" in t for t in m) else ""), (x.get("contentText") or "").split()))
    save("dk_spil", "DK", "Danish Gambling Authority (Spillemyndigheden), licensed operators", "https://spillemyndigheden.dk/spiludbydere-med-tilladelse", R, 40)
ES = {"Apuestas deportivas de contrapartida": "sports betting at fixed odds", "Apuestas deportivas mutuas": "pool sports betting", "Apuestas deportivas cruzadas": "exchange sports betting", "Apuestas hípicas de contrapartida": "horse racing betting at fixed odds", "Apuestas hípicas mutuas": "pool horse racing betting", "Apuestas hípicas cruzadas": "exchange horse racing betting", "Otras apuestas de contrapartida": "other betting at fixed odds", "Otras apuestas cruzadas": "other exchange betting", "Bingo": "bingo", "Black Jack": "blackjack", "Juegos complementarios": "complementary games", "Máquinas de azar": "slots", "Póquer": "poker", "Punto y banca": "baccarat", "Ruleta": "roulette"}; ESG = {"Apuestas": "Betting", "Otros juegos": "Casino and other games", "Concursos": "Contests"}
def es():
    B = "https://www.ordenacionjuego.es"; P = B + "/operadores-juego/operadores-licencia/operadores"; U = {}; R = []; bad = 0
    for p in range(0, 25):
        t = get(f"{P}?page={p}").decode("utf-8", "replace"); L = re.findall(r'views-field-title"><a href="(/operadores-juego/operadores-licencia/operadores/[^"]+)"[^>]*>([^<]+)</a>', t)
        if not L: break
        U.update({u: html.unescape(n).strip() for u, n in L})
    for u, n in U.items():
        t = get(B + u).decode("utf-8", "replace"); s = re.sub(r"(\| )+", "| ", " ".join(html.unescape(re.sub(r"<[^>]+>", " | ", re.sub(r"<script.*?</script>", "", t, flags=re.S))).split()))
        part = lambda a, z: [x.strip() for x in (re.search(re.escape("| " + a + " |") + r"(.*?)\| (?:" + "|".join(map(re.escape, z)) + r") \|", s) or [None, ""])[1].split("|") if x.strip()]
        END = ["Licencias singulares", "Lista de dominios", "Servicio Phishing Alert", "Autorización para desarrollar actividades publicitarias", "Marca o denominación comercial", "Resoluciones de operaciones societarias", "Resoluciones relativas a licencias y sistemas técnicos", "Pie de página"]
        g = part("Licencias generales", END); si = part("Licencias singulares", END[1:]); br = part("Marca o denominación comercial", END[5:]); web = [x for x in part("Lista de dominios", END[2:]) if "." in x and " " not in x]
        if not g: bad += 1
        for k in g:
            if k in ESG: R.append(row(n, ESG[k], web, br, games=[ES[x] for x in si if x in ES and ((ES[x].endswith("betting") or "betting at" in ES[x]) == (k == "Apuestas"))]))
    print("es operators", len(U), "no licence read", bad); save("es_dgoj", "ES", "Spain's gambling regulator (DGOJ), licensed operators", P, R, 50)
def fr():
    U = "https://anj.fr/offre-de-jeu-et-marche/operateurs-agrees"; s = re.sub(r"(\| )+", "| ", " ".join(html.unescape(re.sub(r"<[^>]+>", " | ", re.sub(r"<script.*?</script>|<style.*?</style>", "", get(U).decode("utf-8", "replace"), flags=re.S))).replace("\xa0", " ").split())); s = s[s.find("cliquant ici"):]; s = s[:s.find("Pour contacter les services")]; R = []
    T = {"Paris sportifs": "Betting", "Paris hippiques": "Horse racing betting", "Jeux de cercle": "Online poker"}
    for m in re.finditer(r"\| ([^|:]{2,80}?) \| Nom (?:du|des) sites? (?:\| )?:? ?(?:\| )?(.*?)\| Cat[ée]gories? (?:\| )?:? ?(?:\| )?(.*?)(?=\| [^|:]{2,80}? \| Nom (?:du|des) |$)", s):
        n, w, c = m.group(1).strip(), re.findall(r"[a-z0-9-]+\.fr", m.group(2).lower()), m.group(3)
        for k, a in T.items():
            if k.lower() in c.lower(): R.append(row(n, a, w))
    save("fr_anj", "FR", "France's gambling regulator (ANJ), approved online operators", U, R, 12)
def on():
    B = "https://igamingontario.ca/en/player/regulated-igaming-market"; t = get(B).decode("utf-8", "replace"); sel = re.search(r'name="field_legal_entity_name_target_id".*?</select>', t, re.S).group(0); R = []
    for v, n in re.findall(r'<option value="(\d+)"[^>]*>([^<]+)</option>', sel):
        p = get(f"{B}?field_legal_entity_name_target_id={v}&items_per_page=100").decode("utf-8", "replace"); A = collections.defaultdict(lambda: [set(), set()])
        for u, l in re.findall(r'<li class="operator-item"><a href="([^"]+)"[^>]*aria-label="Play ([^"]+)"', p):
            f = [x.strip() for x in html.unescape(l).split(",")]
            for o in f[1:]: A[o][0].add(u); A[o][1].add(f[0])
        T = {"Casino": "Online casino and games", "Sports Betting": "Betting", "Poker": "Online poker", "Bingo": "Online bingo", "Betting Exchange": "Betting exchange"}
        legal = re.sub(r"\s*\((?:dba|d/b/a)?\s*[^)]*\)(?=$| )|\s+\(dba\).*$", "", html.unescape(n)) if re.search(r"\(dba|\(Bet 99", n) else html.unescape(n)
        for o, (w, tn) in A.items(): R.append(row(" ".join(legal.split()), T.get(o, o), w, tn))
    save("ca_on", "CA", "iGaming Ontario, regulated market", B, R, 30)
for k in (sys.argv[1:] or ["se", "dk", "es", "fr", "on"]):
    try: globals()[k]()
    except Stop as e: print(k, str(e), "the last copy stays", flush=True)
    except Exception as e: print(k, "changed shape:", type(e).__name__, str(e)[:120], "the last copy stays", flush=True)
