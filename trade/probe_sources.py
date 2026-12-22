"""Looks at candidate sources: forced-labour lists and further customs records that name the trader. Prints addresses, field names and counts only."""
import json, re, subprocess
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def get(u, *a, t=90): return subprocess.run(["curl", "-sSL", "--compressed", "--max-time", str(t), "-A", UA, *a, u], capture_output=True)
def text(u): return get(u).stdout.decode("utf8", "replace")
for u in ("https://www.dhs.gov/uflpa-entity-list", "https://www.dhs.gov/uflpa-entity-list-text", "https://www.cbp.gov/trade/forced-labor/withhold-release-orders-and-findings", "https://www.cbp.gov/trade/forced-labor/withhold-release-orders-findings"):
    t = text(u); print("P", u, len(t), t.count("<tr"), t.count("<li"), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:160], [x for x in re.findall(r'href="([^"]+)"', t) if re.search(r"\.(csv|xlsx|pdf|json)", x)][:8])
for host, qs in (("https://catalogodatos.gub.uy", ("aduana importaciones", "DUA", "aduanas")), ("https://www.datosabiertos.gob.ec", ("importaciones", "aduana")), ("https://datosabiertos.gob.pe", ("aduanas",)), ("https://datos.gob.cl", ("importaciones aduana", "registro de importacion")), ("https://datosabiertos.gob.cr", ("importaciones",)), ("https://www.datosabiertos.gob.pa", ("aduanas", "importaciones")), ("https://datos.gob.sv", ("importaciones",)), ("https://datos.aduana.gov.py", ("importaciones",))):
    for q in qs:
        b = text(f"{host}/api/3/action/package_search?q={q.replace(' ', '%20')}&rows=15")
        try:
            R = json.loads(b)["result"]["results"]; print("P cat", host, q, len(R))
            for d in R: print("P   ", d["name"][:70], "|", (d.get("organization") or {}).get("name"), "|", [(r.get("format"), r.get("url", "")[:110]) for r in d.get("resources", [])[:2]])
        except Exception: print("P cat", host, q, len(b), repr(re.sub(r"<[^>]+>|\s+", " ", b)[:100]))
