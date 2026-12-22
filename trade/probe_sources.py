# open trade sources that name the trading company: sizes, headers and field names only
import subprocess, functools, re, json, zipfile, collections
print = functools.partial(print, flush=True); UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
def get(u, t=120, f=None):
    x = subprocess.run(["curl", "-sSLk", "--max-time", str(t), "-A", UA] + (["-o", f] if f else []) + [u], capture_output=True); return x.stdout.decode("utf8", "replace") or "ERR " + x.stderr.decode()[-120:]
for ds in ("n9v6-gdp6", "ekwr-p59j"): print("NY", ds, [c["fieldName"] for c in json.loads(get(f"https://data.ny.gov/api/views/{ds}.json"))["columns"]])
print("CHI", [c["fieldName"] for c in json.loads(get("https://data.cityofchicago.org/api/views/ezma-pppn.json"))["columns"]])
for p in ("Import?$count=true&$top=1", "Export?$count=true&$top=1", "Import?$count=true&$top=0&$filter=MonthId%20eq%20202610", "Trader?$top=1&$expand=Exports($top=2),Imports($top=2)", "TradeType", "FlowType", "Commodity?$top=1", "Commodity?$count=true&$top=0"):
    t = get("https://api.uktradeinfo.com/" + p)
    try: j = json.loads(t); print("GB", p, "count", j.get("@odata.count"), [{k: (v if k in ("MonthId", "CommodityId", "TradeTypeId", "FlowTypeId", "Hs8Code", "Hs2Code", "Description", "Hs6Description") else type(v).__name__) for k, v in x.items()} for x in j.get("value", [])[:4]], "next", str(j.get("@odata.nextLink"))[-60:])
    except ValueError: print("GB", p, len(t), t[:200])
t = get("https://api.uktradeinfo.com/$metadata"); print("GB meta", [re.findall(r'(?:Property|NavigationProperty) Name="(\w+)" Type="([\w.()]+)"', x) for x in re.findall(r'<EntityType Name="(?:Import|Export|Trade|Commodity)">.*?</EntityType>', t, re.S)])
get("https://www.uktradeinfo.com/media/ualnz3sd/importers2610.zip", f="/tmp/i.zip"); z = zipfile.ZipFile("/tmp/i.zip"); print("GB zip", z.namelist()); b = z.open(z.namelist()[0]).read().decode("latin-1").split("\n"); print("GB rows", len(b), [re.sub(r"[A-Za-z]", "A", re.sub(r"\d", "9", x))[:220] for x in b[:3]], collections.Counter(x.count("\t") for x in b).most_common(5))
