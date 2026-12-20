"""Free national company registers, bulk downloads, stored as raw snapshots for the graph loaders.
NO: Brønnøysund Register Centre, all entities and all roles (board, CEO, owners of sole proprietorships).
EE: Estonian e-Business Register open data: company details, people on the registry card, beneficial owners."""
import os, sys, time, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
UA = {"User-Agent": "Mozilla/5.0 Buckingham-Intelligence/1.0"}
day = time.strftime("%Y-%m-%d")
SRC = {
  "no/enheter.json.gz": ["https://data.brreg.no/enhetsregisteret/api/enheter/lastned"],
  "no/underenheter.json.gz": ["https://data.brreg.no/enhetsregisteret/api/underenheter/lastned"],
  "no/roller.json.gz": ["https://data.brreg.no/enhetsregisteret/api/roller/totalbestand"],
  "ee/lihtandmed.csv.zip": ["https://avaandmed.ariregister.rik.ee/sites/default/files/avaandmed/ettevotja_rekvisiidid__lihtandmed.csv.zip"],
  "ee/kaardile_kantud_isikud.json.zip": ["https://avaandmed.ariregister.rik.ee/sites/default/files/avaandmed/ettevotja_rekvisiidid__kaardile_kantud_isikud.json.zip"],
  "ee/kasusaajad.json.zip": ["https://avaandmed.ariregister.rik.ee/sites/default/files/avaandmed/ettevotja_rekvisiidid__kasusaajad.json.zip"],
  "ee/osanikud.json.zip": ["https://avaandmed.ariregister.rik.ee/sites/default/files/avaandmed/ettevotja_rekvisiidid__osanikud.json.zip"],
}
only = sys.argv[1] if len(sys.argv) > 1 else ""
for name, urls in SRC.items():
    if only and not name.startswith(only): continue
    for u in urls:
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=1800); data = r.read()
            # large files go up in 90 MB parts (storage upload limit)
            parts = [data[i:i + 90_000_000] for i in range(0, len(data), 90_000_000)] or [b""]
            for i, p in enumerate(parts): store.put(f"src/reg/{day}/{name}.part{i:02d}", p)
            print(name, "bytes", len(data), "parts", len(parts), flush=True); break
        except Exception as e:
            print(name, "failed", type(e).__name__, str(e)[:100], flush=True)
