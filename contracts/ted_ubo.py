"""Who owns the companies that win European public contracts, as the award notice itself states it (eForms, "ultimate beneficial owner" of the winner). Source: the monthly packages of Tenders Electronic Daily, Publications Office of the European Union, reuse allowed with the source named.
Kept: the company (name, number, country), the owner's name and nationality, the date and number of the notice. Never the address, the e-mail address or the telephone number of an owner.
Writes src/notices/ted_ubo/{month}.jl.gz. The log carries counts only.   Usage: ted_ubo.py probe 2026-11 | ted_ubo.py 2025-01 2025-02 ..."""
import collections, gzip, io, json, os, re, subprocess, sys, tarfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
import xml.etree.ElementTree as ET
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; loc = lambda e: e.tag.rsplit("}", 1)[-1]; clean = lambda x: " ".join(str(x or "").split())
def kids(e, n): return [c for c in e if loc(c) == n]
def deep(e, *path):
    L = [e]
    for n in path: L = [c for x in L for c in kids(x, n)]
    return clean(L[0].text) if L and L[0].text else None
def notice(b, st):
    r = ET.fromstring(b); orgs = [x for x in r.iter() if loc(x) == "Organizations"]; out = []
    if not orgs: return out
    num = next((clean(x.text) for x in r.iter() if loc(x) == "NoticePublicationID"), None); day = next((clean(x.text)[:10] for x in r.iter() if loc(x) == "PublicationDate"), None) or next((clean(x.text)[:10] for x in r.iter() if loc(x) == "IssueDate"), None)
    U = {}
    for o in orgs:
        for u in kids(o, "UltimateBeneficialOwner"):
            i = deep(u, "ID"); n = clean(f"{deep(u, 'FirstName') or ''} {deep(u, 'FamilyName') or ''}"); nat = [clean(x.text) for y in kids(u, "Nationality") for x in kids(y, "NationalityID")]
            if i and n: U[i] = (n, nat[0] if nat else None)
    st["owners stated"] += len(U); st["notices with an owner"] += bool(U)
    if not U: return out
    for o in orgs:
        for g in kids(o, "Organization"):
            R = [clean(x.text) for u in kids(g, "UltimateBeneficialOwner") for x in kids(u, "ID")]
            for c in kids(g, "Company"):
                nm = deep(c, "PartyName", "Name"); no = deep(c, "PartyLegalEntity", "CompanyID"); cc = deep(c, "PostalAddress", "Country", "IdentificationCode"); city = deep(c, "PostalAddress", "CityName")
                for i in R:
                    if i in U and nm: out.append({"n": nm, "no": no, "c": cc, "city": city, "o": U[i][0], "nat": U[i][1], "num": num, "d": day})
    return out
def month(m, probe=False):
    y, k = m.split("-"); u = f"https://ted.europa.eu/packages/monthly/{y}-{int(k)}"; f = f"/tmp/ted-{m}.tar.gz"; st = collections.Counter(); C = collections.Counter(); rows = []
    r = subprocess.run(["curl", "-sSL", "--fail", "--retry", "4", "--max-time", "5400", "-A", UA, "-o", f, "-w", "%{http_code} %{size_download} %{content_type}", u], capture_output=True, text=True); print(m, r.stdout, r.stderr[:200], flush=True)
    if r.returncode: return None
    with tarfile.open(f, "r:*") as t:
        for i in t:
            if not i.isfile(): continue
            d = t.extractfile(i).read(); L = [(i.name, d)]
            if i.name.endswith((".tar.gz", ".tgz")): L = [(j.name, z.extractfile(j).read()) for z in [tarfile.open(fileobj=io.BytesIO(d))] for j in z if j.isfile()]
            for n, b in L:
                if not n.endswith(".xml"): continue
                st["notices"] += 1
                if b"UltimateBeneficialOwner" not in b: continue
                try: rows += notice(b, st)
                except ET.ParseError: st["not readable"] += 1
    os.remove(f)
    for x in rows: C[x["c"]] += 1
    st["company and owner pairs"] = len(rows); st["companies"] = len({(x["n"], x["no"]) for x in rows}); st["with a company number"] = sum(1 for x in rows if x["no"]); print(m, dict(st), "by country", C.most_common(30), flush=True)
    if not probe: store.put(f"src/notices/ted_ubo/{m}.jl.gz", gzip.compress("\n".join(json.dumps(x, ensure_ascii=False) for x in rows).encode()))
    return st
if __name__ == "__main__":
    A = sys.argv[1:]; P = A[0] == "probe"
    for m in A[1:] if P else A: month(m, P)
