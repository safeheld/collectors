"""Looks at candidate sources: what is there, how it is laid out, how large it is. Prints headers, field names and counts only."""
import json, re, subprocess, collections
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def get(u, *a, t=120): return subprocess.run(["curl", "-sSL", "--compressed", "--max-time", str(t), "-A", UA, *a, u], capture_output=True)
def js(u, *a):
    r = get(u, *a); b = r.stdout
    try: return json.loads(b)
    except Exception: print("P not json", u[:120], len(b), b[:160], r.stderr[:160]); return {}
# Hong Kong: live companies with their registered office
for i in ("hk-cr-crdata-list-addr", "hk-cr-crdata-list-newly-registered-companies-2526"):
    d = js("https://data.gov.hk/en-data/api/3/action/package_show?id=" + i).get("result") or {}
    for r in d.get("resources", [])[:12]: print("P HK", i[-20:], r.get("format"), r.get("name", "")[:80], r.get("url"))
B = "https://data.cr.gov.hk/cr/api/api/v1/api_builder/json/local/search?query[0][key1]=Brn&query[0][key2]=begins_with&query[0][key3]="
for q in ("0000", "3000", "7700"):
    r = get(B.replace("[", "%5B").replace("]", "%5D") + q)
    try: d = json.loads(r.stdout); x = d if isinstance(d, list) else next((v for v in d.values() if isinstance(v, list)), [d]); print("P HK api", q, type(d).__name__, len(x), list((x or [{}])[0])[:20] if x and isinstance(x[0], dict) else str(x)[:200])
    except Exception as e: print("P HK api", q, len(r.stdout), r.stdout[:200], r.stderr[:100])
t = get("https://data.cr.gov.hk/?lang=en").stdout.decode("utf8", "replace"); print("P HK home", len(t), sorted(set(re.findall(r'(?:href|src)="([^"]{4,120})"', t)))[:40])
# Bulgaria: the commercial register as daily files
E = "https://data.egov.bg/api/"
J = lambda m, b: js(E + m, "-X", "POST", "-H", "content-type: application/json", "-H", "accept: application/json", "-d", json.dumps(b))
d = J("listDatasets", {"locale": "bg", "criteria": {"keywords": "Търговски регистър"}, "records_per_page": 20, "page_number": 1}); print("P BG", list(d), d.get("total_records"))
for x in (d.get("datasets") or [])[:20]: print("P BG set", x.get("id"), x.get("uri"), str(x.get("name"))[:90], x.get("updated_at"))
d = J("searchDatasets", {"locale": "bg", "criteria": {"keywords": "Търговски регистър"}, "records_per_page": 20, "page_number": 1}); print("P BG search", list(d), d.get("total_records"))
for x in (d.get("datasets") or [])[:20]:
    print("P BG set", x.get("id"), x.get("uri"), str(x.get("name"))[:90], x.get("updated_at"))
    if re.search("ърговск", str(x.get("name"))):
        r = J("listResources", {"locale": "bg", "criteria": {"dataset_uri": x.get("uri")}, "records_per_page": 5, "page_number": 1}); print("P BG res", r.get("total_records"), [(y.get("uri"), str(y.get("name"))[:60], y.get("file_format")) for y in (r.get("resources") or [])[:5]])
# Russia: the small and medium business register, published monthly as open data
for u in ("https://www.nalog.gov.ru/opendata/7707329152-rsmp/", "https://file.nalog.ru/opendata/7707329152-rsmp/"):
    r = get(u, t=60); t = r.stdout.decode("utf8", "replace"); print("P RU", u, len(t), r.stderr[:160], re.findall(r'https?://[^"\s]+\.zip', t)[:5])
# Denmark, Belgium, New Zealand, India: what is open without an account
for u in ("https://www.stat.gov.kz/ru/juridical/", "https://data.gov.in/catalog/company-master-data", "https://kbopub.economie.fgov.be/kbo-open-data/", "https://datacvr.virk.dk/", "https://www.registryagency.bg/bg/registri/targovski-registar/", "https://opendata.registryagency.bg/"):
    r = get(u, "-I", t=60); print("P head", u, [l.strip()[:100] for l in r.stdout.decode("utf8", "replace").split("\n") if re.match(r"(HTTP|content-type|content-length|location)", l, re.I)][:6], r.stderr[:100])
