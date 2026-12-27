"""For a few open tables: the field names, and how many different values the fields that sort records have. Titles and counts only, never a line of a table."""
import json, urllib.parse, urllib.request
g = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}), timeout=200).read())
for d, i, F in (("data.ct.gov", "ngch-56tr", ["credentialtype", "active"]), ("data.delaware.gov", "khpy-2pnr", ["category"]), ("data.pa.gov", "ugeq-ckxd", []), ("data.colorado.gov", "u7sb-g482", ["entitystatus", "entitytype"]), ("data.colorado.gov", "7s5z-vewr", ["licensetype", "licensestatusdescription"])):
    m = g(f"https://{d}/api/views/{i}.json"); f = [c["fieldName"] for c in m["columns"]]; print("##", d, i, m["name"], "|", (m.get("license") or {}).get("name"), "|", ", ".join(f), flush=True)
    for k in F:
        if k not in f: print("   no field", k); continue
        try: r = g(f"https://{d}/resource/{i}.json?" + urllib.parse.urlencode({"$select": f"{k}, count(*) as n", "$group": k, "$order": "n desc", "$limit": 45})); print("  ", k, [(str(x.get(k))[:46], x["n"]) for x in r], flush=True)
        except Exception as e: print("   ", k, type(e).__name__)
