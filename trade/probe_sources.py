"""Looks at candidate sources: what is there, how it is laid out, how large it is. Prints headers, field names and counts only."""
import json, re, subprocess, time, urllib.parse
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def get(u, *a, t=280): return subprocess.run(["curl", "-sSgL", "--compressed", "--max-time", str(t), "-A", UA, "-w", "\n%{http_code} %{time_total} %{size_download}", *a, u], capture_output=True)
B = "https://data.cr.gov.hk/cr/api/api/v1/api_builder/json/{k}/search?query[0][key1]=Comp_name&query[0][key2]=begins_with&query[0][key3]={c}"
for k, c in (("local", "CHI"), ("local", "CHINA"), ("local", "HO"), ("local", "Q"), ("local", "AB"), ("local", "ABC"), ("local", "中"), ("local", "香港"), ("foreign", "A"), ("foreign", "B")):
    r = get(B.format(k=k, c=urllib.parse.quote(c))); t = r.stdout.decode("utf8", "replace"); body, _, code = t.rpartition("\n")
    try: d = json.loads(body); print("P HK", k, c, code, len(d), len({x.get("Brn") for x in d}), sum(1 for x in d if x.get("English_Company_Name")), sum(1 for x in d if x.get("Chinese_Company_Name")))
    except Exception: print("P HK", k, c, code, len(body), r.stderr[:200])
import collections
t = get("https://data.gov.hk/en-data/api/3/action/package_search?q=newly%20incorporated%20companies%20registry&rows=50").stdout.decode("utf8", "replace").rpartition("\n")[0]
for d in (json.loads(t).get("result") or {}).get("results", []):
    R = [r for r in d.get("resources", []) if r.get("format") == "CSV"]; print("P set", d["name"], len(R), (R or [{}])[0].get("url"), (R or [{}])[-1].get("url"))
