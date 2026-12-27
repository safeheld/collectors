"""Japan into the graph from the National Tax Agency corporate number register (full data): every organisation with a
13-digit corporate number, with name (and English name where given), kind, prefecture, city, postcode, assignment date,
closure date and cause, and successor (merger) links."""
import csv, io, os, sys, zipfile, collections
sys.path.insert(0, os.path.dirname(__file__)); from core import *
keys = [k for k, _ in store.ls("src/reg/")]
day = sorted({k.split("/")[2] for k in keys if k.count("/") > 3 and k.split("/")[3] == "jp"})[-1]
data = b"".join(store.get(p) for p in sorted(k for k in keys if k.startswith(f"src/reg/{day}/jp/all.zip.part")))
z = zipfile.ZipFile(io.BytesIO(data)); del data
KIND = {"101": "National government body", "201": "Local government", "301": "Kabushiki kaisha (stock company)", "302": "Yugen kaisha (limited company)",
        "303": "Gomei kaisha (general partnership company)", "304": "Goshi kaisha (limited partnership company)", "305": "Godo kaisha (limited liability company)",
        "399": "Other registered corporation", "401": "Foreign company", "499": "Other organisation"}
CLOSE = {"01": "liquidation completed", "11": "merged", "21": "registry record closed", "31": "other"}
W = Writer("jp-v1", ["entities", "ids", "links"]); st = collections.Counter()
for n in z.namelist():
    if not n.lower().endswith(".csv"): continue
    raw = z.open(n).read(4)
    enc = "utf-8-sig" if raw[:3] == b"\xef\xbb\xbf" else "utf-8"
    try: z.open(n).read(200000).decode(enc)
    except UnicodeDecodeError: enc = "cp932"
    for r in csv.reader(io.TextIOWrapper(z.open(n), encoding=enc, errors="ignore")):
        if len(r) < 24 or not r[1].isdigit(): continue
        if r[23] == "0": continue   # superseded history row
        num, kind = r[1], r[8]
        b = company_bid("JP-CN", num)
        W.put("entities", b, {"bid": b, "kind": "company" if kind not in ("101", "201") else "government_body", "name": r[6], "name_en": (r[24] if len(r) > 24 else "") or None,
                              "ids": [f"JP-CN:{num}"], "country": "JP" if kind != "401" else None, "legal_form": KIND.get(kind, kind),
                              "region": r[9], "city": r[10], "postcode": r[15] or None, "founded": r[22] or None,
                              "status": f"closed ({CLOSE.get(r[19], r[19])})" if r[18] else "active", "dissolved": r[18] or None, "ev": {"src": "jp-nta-corporate-number", "seen": day}})
        W.put("ids", b, {"id": f"JP-CN:{num}", "bid": b, "method": "official_id"}); st["organisations"] += 1; st["closed"] += bool(r[18])
        if r[20]:
            sb = company_bid("JP-CN", r[20])
            l = {"from": b, "to": sb, "type": "succeeded_by", "from_date": r[18] or None, "basis": "source_states", "ev": {"src": "jp-nta-corporate-number", "seen": day}}
            W.put("links", b, l); W.put("links", sb, l); st["successor_links"] += 1
    print(n, dict(st), flush=True)
W.close(dict(st))
