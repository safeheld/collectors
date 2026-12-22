# open trade sources that name the trading company: sizes, headers and field names only
import subprocess, functools, re, json
print = functools.partial(print, flush=True); UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
def get(u, t=90, r=None):
    x = subprocess.run(["curl", "-sSLk", "--max-time", str(t), "-A", UA] + (["-r", r] if r else []) + [u], capture_output=True); return x.stdout.decode("utf8", "replace") or "ERR " + x.stderr.decode()[-120:]
def head(u): return [x.strip()[:140] for x in subprocess.run(["curl", "-sSLkI", "--max-time", "60", "-A", UA, u], capture_output=True).stdout.decode("utf8", "replace").split("\n") if re.match(r"(HTTP|content-(type|length)|last-mod)", x, re.I)][-4:]
for p in ("Trader?$top=1", "Trader?$count=true&$top=0", "Importer?$top=1", "Exporter?$top=1", "$metadata"):
    t = get("https://api.uktradeinfo.com/" + p.replace(" ", "%20")); 
    try: j = json.loads(t); print("GB", p, "count", j.get("@odata.count"), [sorted(x) for x in j.get("value", [])[:1]], "next" , bool(j.get("@odata.nextLink")))
    except ValueError: print("GB", p, len(t), re.findall(r'EntityType Name="(\w+)"', t)[:20], re.findall(r'<EntityType Name="(?:Trader|Importer|Exporter)">.*?</EntityType>', t, re.S)[:3] if "metadata" in p else t[:160])
t = get("https://www.uktradeinfo.com/trade-data/latest-bulk-data-sets/"); L = re.findall(r'href="([^"]*(?:porters|control|trader)[^"]*\.(?:zip|txt|csv))"', t); print("GB bulk", L[:12]); 
if L: print("GB bulk head", head("https://www.uktradeinfo.com" + L[0] if L[0].startswith("/") else L[0]))
for u in ("https://www.gov.br/mdic/pt-br/assuntos/comercio-exterior/estatisticas/empresas-brasileiras-exportadoras-e-importadoras", "https://www.gov.br/mdic/pt-br/assuntos/comercio-exterior/estatisticas/outras-estatisticas-de-comercio-exterior-1"):
    t = get(u); print("BR", len(t), list(dict.fromkeys(re.findall(r'href="([^"]*(?:\.xlsx|\.csv|\.zip|\.xls)[^"]*)"', t)))[:14])
for u in ("https://www.accessdata.fda.gov/scripts/importrefusals/", "https://www.fda.gov/industry/import-refusals/import-refusal-report-data-files", "http://www.aduanet.gob.pe/aduanas/informae/aepr_ano.htm", "https://datosabiertos.gob.pe/api/3/action/package_search?q=importaciones%20aduanas&rows=3", "https://www.aduana.gob.ec/"): t = get(u); print("P", u[:70], len(t), re.findall(r'href="([^"]*(?:\.zip|\.csv|\.xlsx|\.dbf)[^"]*)"', t, re.I)[:8])
for q in ("importers exporters companies", "importadores", "exportadores empresas"):
    t = get(f"https://data.europa.eu/api/hub/search/search?q={q.replace(' ', '%20')}&limit=12&filter=dataset")
    try: print("EU", q, [(x["title"].get("en") or list(x["title"].values())[0])[:70] for x in json.loads(t)["result"]["results"]])
    except (ValueError, KeyError): print("EU", q, t[:80])
