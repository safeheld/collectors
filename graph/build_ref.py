"""Small reference tables used when a profile is read: the plain names of four-digit product codes (UK Trade Info, Open Government Licence)."""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__)); from core import *
u, D = "https://api.uktradeinfo.com/Commodity", {}
while u:
    r = subprocess.run(["curl", "-sSf", "--compressed", "--retry", "5", "--max-time", "300", "-A", "Buckingham-Intelligence/1.0", u], capture_output=True, check=True); j = json.loads(r.stdout); u = j.get("@odata.nextLink")
    for x in j["value"]:
        c = x["Hs4Code"] or (x["Cn8Code"] or "")[:4]; t = " ".join((x["Hs4Description"] or "").split())
        if re.match(r"\d{4}$", c) and len(t) > len(D.get(c, "")): D[c] = t
print("product names", len(D), list(D.items())[:3], sorted(map(len, D.values()))[-5:]); assert len(D) > 1000
store.put("src/ref/hs4.json", json.dumps(D, ensure_ascii=False).encode())
