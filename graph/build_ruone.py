"""ru-one-v1: Russia, the state register of individual entrepreneurs as it stood at the start of 2022 (Federal Tax Service, published as open data by ofdata.ru/open-data, CC BY-SA 4.0, "for any purpose"): everybody who traded in his own name on that day, or had stopped within the five years before it (since 1 January 2017).
Whoever stopped earlier is left out: five years is how far back a check under money laundering law looks, and nothing justifies keeping the names of private people for longer.
Kept: name, registration number, active or ended, first and last day, region of registration, trade code. Never written: the personal tax number, sex, citizenship, pension and insurance numbers, e-mail, licences, and the reason a business ended (death, illness and bankruptcy are nobody's business here).
Kept as a build of its own: the licence asks that a database made out of it is shared alike. Prints counts only.   Usage: build_ruone.py [path to the zip]"""
import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "orjson"]) if __import__("importlib.util").util.find_spec("orjson") is None else None
import collections, multiprocessing as mp, orjson, os, re, time, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from core import *; import one
URL = "https://ofdata.ru/open-data/download/egrip.json.zip"; Z = sys.argv[1] if len(sys.argv) > 1 else "/tmp/egrip.zip"; TMP = "/tmp/ruone"; os.makedirs(TMP, exist_ok=True); SRC = "ru-egrip"
REG = dict(x.split("=") for x in """01=Adygea;02=Bashkortostan;03=Buryatia;04=Altai Republic;05=Dagestan;06=Ingushetia;07=Kabardino-Balkaria;08=Kalmykia;09=Karachay-Cherkessia;10=Karelia;11=Komi;12=Mari El;13=Mordovia;14=Sakha (Yakutia);15=North Ossetia;16=Tatarstan;17=Tuva;18=Udmurtia;19=Khakassia;20=Chechnya;21=Chuvashia;22=Altai Krai;23=Krasnodar Krai;24=Krasnoyarsk Krai;25=Primorsky Krai;26=Stavropol Krai;27=Khabarovsk Krai;28=Amur Region;29=Arkhangelsk Region;30=Astrakhan Region;31=Belgorod Region;32=Bryansk Region;33=Vladimir Region;34=Volgograd Region;35=Vologda Region;36=Voronezh Region;37=Ivanovo Region;38=Irkutsk Region;39=Kaliningrad Region;40=Kaluga Region;41=Kamchatka Krai;42=Kemerovo Region;43=Kirov Region;44=Kostroma Region;45=Kurgan Region;46=Kursk Region;47=Leningrad Region;48=Lipetsk Region;49=Magadan Region;50=Moscow Region;51=Murmansk Region;52=Nizhny Novgorod Region;53=Novgorod Region;54=Novosibirsk Region;55=Omsk Region;56=Orenburg Region;57=Oryol Region;58=Penza Region;59=Perm Krai;60=Pskov Region;61=Rostov Region;62=Ryazan Region;63=Samara Region;64=Saratov Region;65=Sakhalin Region;66=Sverdlovsk Region;67=Smolensk Region;68=Tambov Region;69=Tver Region;70=Tomsk Region;71=Tula Region;72=Tyumen Region;73=Ulyanovsk Region;74=Chelyabinsk Region;75=Zabaykalsky Krai;76=Yaroslavl Region;77=Moscow;78=Saint Petersburg;79=Jewish Autonomous Region;83=Nenets Autonomous Area;86=Khanty-Mansi Autonomous Area;87=Chukotka;89=Yamalo-Nenets Autonomous Area""".split(";"))
LOW = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґў", "a b v g d e e zh z i y k l m n o p r s t u f kh ts ch sh shch _ y _ e yu ya i i ye g u".replace("_", "").split(" ")))
TI = str.maketrans({k.upper(): v.capitalize() for k, v in LOW.items()} | LOW); clean = lambda v: re.sub(r"\s+", " ", str(v or "").replace("\u00a0", " ")).strip(" ,;-.")
GOOD = re.compile(r"^(19|20)\d\d-\d\d-\d\d$"); day = lambda d: d if isinstance(d, str) and GOOD.match(d) else None; L = lambda x: x if isinstance(x, list) else [x] if x else []
def rec(r):
    d = r["data"]; o = re.sub(r"\D", "", str(r.get("ogrn") or d.get("ОГРНИП") or "")); f = (L((L(d.get("СвФЛ")) or [{}])[0].get("ФИОРус")) or [{}])[0]; n = clean(" ".join(x for x in (f.get("Фамилия"), f.get("Имя"), f.get("Отчество")) if x) or r.get("name")).title()
    if len(o) != 15 or len(n) < 5 or " " not in n or re.search(r"\d", n): return None
    q = L(d.get("СвПрекращ")); q = q[0] if q else None; z = (L(q.get("СвСтатус")) or [{}])[0] if q else {}; end = day(z.get("ДатаПрекращ") or z.get("ДатаПрекр") or (q or {}).get("ДатаПрекращ")); g = L(d.get("СвРегИП")); k = L((L(d.get("СвОКВЭД")) or [{}])[0].get("СвОКВЭДОсн"))
    return n, o, d.get("КодВидИП"), bool(q), end, day(d.get("ДатаОГРНИП") or (g[0].get("ДатаОГРНИП") if g else None)), REG.get(o[3:5]), k[0].get("КодОКВЭД") if k else None
def work(names):
    st = collections.Counter(); out = collections.defaultdict(list); me = os.getpid()
    with zipfile.ZipFile(Z) as z:
        for f in names:
            for r in orjson.loads(z.read(f)):
                st["read"] += 1
                try: x = rec(r)
                except Exception as e: st["not read: " + type(e).__name__] += 1; continue
                if not x: st["no usable name or number"] += 1; continue
                n, o, kind, over, end, first, region, act = x
                if over and (end or "") < "2017": st["stopped before 2017, or no day given: left out"] += 1; continue
                b = company_bid("RU-OGRNIP", o); i = shard(b); lat = n.translate(TI)
                e = {"bid": b, "kind": "company", "one_person": True, "name": lat, "name_local": n if n != lat else None, "ids": [f"RU-OGRNIP:{o}"], "country": "RU", "legal_form": "Farm run by one person" if kind == "2" else "Individual entrepreneur", "status": "Ended" if over else "Active", "ended": end, "founded": first, "region": region, "activity_code": act, "ev": {"src": SRC, "seen": "2022-01-31", "url": "https://ofdata.ru/open-data"}}
                e = one.guard({k: v for k, v in e.items() if v}, st)
                if not e: st["left out by the privacy guard"] += 1; continue
                out[("entities", i)].append(orjson.dumps(e)); out[("ids", i)].append(orjson.dumps({"id": f"RU-OGRNIP:{o}", "bid": b, "method": "official_id"})); st["kept"] += 1; st["ended" if over else "trading at the start of 2022"] += 1; st["with a region"] += bool(region)
    for (k, i), v in out.items():   # each process has files of its own: joined and freed of doubles at the end
        with open(f"{TMP}/{k}-{i:03d}.{me}", "ab") as fh: fh.write(b"\n".join(v) + b"\n")
    return st
if __name__ == "__main__":
    t = time.time()
    if not os.path.exists(Z):
        if subprocess.run(["curl", "-sSL", "--fail", "--retry", "8", "--retry-all-errors", "-C", "-", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", Z, URL]).returncode: raise SystemExit("the file did not arrive: nothing written")
    N = [x for x in zipfile.ZipFile(Z).namelist() if x.endswith(".json")]; print("file", os.path.getsize(Z), "parts", len(N), round(time.time() - t), "s", flush=True); st = collections.Counter(); done = 0
    if os.environ.get("PARTS"): N = N[:int(os.environ["PARTS"])]
    with mp.Pool(os.cpu_count()) as P:
        for s in P.imap_unordered(work, [N[i:i + 40] for i in range(0, len(N), 40)]):
            st.update(s); done += 40
            if done % 2000 == 0: print(done, "parts", dict(st), round(time.time() - t), "s", flush=True)
    print(dict(st), flush=True)
    if os.environ.get("PARTS"): raise SystemExit("a trial: nothing written")
    if st["kept"] < 3_000_000 or st["no usable name or number"] + sum(n for k, n in st.items() if k.startswith("not read")) > .03 * st["read"]: raise SystemExit("too few: nothing written")
    W = Writer("ru-one-v1", ["entities", "ids"]); import glob
    for (k, i), fh in W.f.items():   # the same registration is written once
        seen = set()
        for p in sorted(glob.glob(f"{TMP}/{k}-{i:03d}.*")):
            for line in open(p, "rb"):
                a = line.find(b'"bid":"') + 7; key = line[a:a + 19]
                if key in seen: st["twice"] += k == "entities"; continue
                seen.add(key); fh.write(line.decode()); W.counts[k] += 1
            os.unlink(p)
    W.close(dict(st))
