"""Finland (PRH open data: all companies) and Latvia (Register of Enterprises open data: companies, officers, members,
beneficial owners). Raw snapshots to src/reg/<day>/ for the graph loaders. Prints sizes only."""
import os, sys, time, json, urllib.request, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
day = time.strftime("%Y-%m-%d")
def get(u, t=1800): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
def save(name, data):
    parts = [data[i:i + 90_000_000] for i in range(0, len(data), 90_000_000)] or [b""]
    for i, p in enumerate(parts): store.put(f"src/reg/{day}/{name}.part{i:02d}", p)
    print(name, "bytes", len(data), "parts", len(parts), flush=True)
which = sys.argv[1]
if which == "fi":
    for u in ("https://avoindata.prh.fi/opendata-ytj-api/v3/all_companies", "https://avoindata.prh.fi/opendata-ytj-api/v3/all_companies?format=json"):
        try: save("fi/all_companies.zip", get(u)); break
        except Exception as e: print("fi failed", u, type(e).__name__, str(e)[:100], flush=True)
if which == "lv":
    api = "https://data.gov.lv/dati/api/3/action/package_search?rows=50&q=" + urllib.parse.quote("Uzņēmumu reģistrs")
    try: res = json.loads(get(api, 120))["result"]["results"]
    except Exception as e: res = []; print("lv search failed", type(e).__name__, str(e)[:100], flush=True)
    want = {"liquidations": "liquidations", "insolvency_legal_person_proceeding": "insolvency", "register": "companies", "officers": "officers", "members": "members", "beneficial_owners": "beneficial_owners", "stockholders": "stockholders"}
    got = set()
    for pkg in res:
        for r in pkg.get("resources", []):
            url = r.get("url") or ""; base = url.rsplit("/", 1)[-1].lower()
            for k, v in want.items():
                if base == k + ".csv" and v not in got:
                    try: save(f"lv/{v}.csv", get(url)); got.add(v)
                    except Exception as e: print("lv failed", base, type(e).__name__, flush=True)
    for pk in ("officers", "members", "stockholders"):   # published as their own datasets
        if pk in got: continue
        try:
            d = json.loads(get("https://data.gov.lv/dati/api/3/action/package_show?id=" + pk, 120))["result"]
            for r in d.get("resources", []):
                if (r.get("format") or "").upper() == "CSV" and "metadata" not in (r.get("url") or ""):
                    data = get(r["url"]); save(f"lv/{pk}.csv", data); got.add(pk)
                    print("lv", pk, "columns:", data[:300].decode("utf-8-sig", "ignore").split("\n")[0], flush=True); break
        except Exception as e: print("lv failed", pk, type(e).__name__, str(e)[:80], flush=True)
    print("lv packages", len(res), "files", sorted(got), flush=True)
