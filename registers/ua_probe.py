"""Canada FINTRAC MSB registry (open.canada.ca): list resources and print the XML structure of the first records."""
import json, urllib.request, io, zipfile, collections
import xml.etree.ElementTree as ET
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
def get(u, t=600): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
d = json.loads(get("https://open.canada.ca/data/api/3/action/package_show?id=8beacccf-3b54-4d12-9cf7-24e2ada90a83"))["result"]
for r in d["resources"]: print("ca res", r.get("format"), r.get("name", "")[:60], r.get("url"))
u = next(r["url"] for r in d["resources"] if (r.get("format") or "").upper() in ("XML", "ZIP") and "en" in (r.get("language") or ["en"]))
b = get(u); print("ca bytes", len(b))
if b[:2] == b"PK": z = zipfile.ZipFile(io.BytesIO(b)); b = z.open(z.namelist()[0]).read()
root = ET.fromstring(b); paths = collections.Counter()
def walk(e, p, d=0):
    if d > 4: return
    for c in e: paths[p + "/" + c.tag] += 1; walk(c, p + "/" + c.tag, d + 1)
walk(root, root.tag)
for k, v in paths.most_common(60): print("ca", v, k)
