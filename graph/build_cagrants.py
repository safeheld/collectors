"""cagrants-v1: Canada, companies and organisations that hold a grant, contribution or other transfer agreement of a federal department, one line per organisation and department.
Treasury Board Secretariat, Proactive Disclosure - Grants and Contributions, renewed daily: https://open.canada.ca/data/en/dataset/432527ab-7aac-45b5-81d6-7597107a7013 , "Open Government Licence - Canada" (commercial use allowed, source named). 1,383,317 lines on 28 December 2026.
Where the department printed the Business Number (first nine digits, check digit tested) the organisation is tied by number, else by name. Left out: individuals, governments, school boards, lines without a clear name, agreements reported empty.
An agreement changed later stands once for every change: only its newest line counts. The sum is what was agreed, not what was paid. Kept: name, trading name, town, province, country, number, department, programmes, sums, dates. Prints counts only.   Usage: build_cagrants.py [test]"""
import collections, csv, os, re, sys
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
from firmname import firm; import foreign
st = collections.Counter(); SET = "432527ab-7aac-45b5-81d6-7597107a7013"; PAGE = "https://open.canada.ca/data/en/dataset/" + SET; U = f"https://open.canada.ca/data/dataset/{SET}/resource/1d15a62f-5656-49ad-8c88-f40ce689d831/download/grants.csv"
KIND = {"F": "For-profit organization", "N": "Not-for-profit organization or charity", "A": "Indigenous recipient", "S": "Academia", "I": "International organization", "O": "Other recipient", "": "Recipient, kind not stated"}; FORM = {"G": "grant", "C": "contribution", "O": "other transfer"}
def bn(x):   # nine digits with a check digit
    d = re.sub(r"\D", "", x or "")[:9]
    if len(d) != 9 or len(set(d)) < 3: return None
    t = sum(sum(divmod(int(c) * (1 + i % 2), 10)) for i, c in enumerate(d)); return d if t % 10 == 0 else None
A = {}
for r in csv.DictReader(curl_lines(U, "utf-8-sig")):
    st["lines"] += 1; k = r["recipient_type"].strip().upper()
    if k in ("P", "G"): st["individuals and governments: left out"] += 1; continue
    nm = clean((r["recipient_legal_name"] or "").split("|")[0]).strip(' ,"'); w = " ".join(norm(nm)); num = bn(r["recipient_business_number"])
    if len(nm) < 4 or re.search(r"(?i)\b(batch report|various|multiple recipients|not applicable|individuals?|recipients?|confidential|undisclosed)\b", nm): st["no single name: left out"] += 1; continue
    if not firm(nm) and not is_org(nm) and not num and k not in ("F", "S", "I"): st["may be a private person: left out"] += 1; continue
    try: v = float(re.sub(r"[^\d.\-]", "", r["agreement_value"] or "") or 0)
    except ValueError: v = 0
    q = (r["owner_org"], r["ref_number"] or r["agreement_number"], w); a = int(r["amendment_number"]) if (r["amendment_number"] or "").isdigit() else 0
    if q in A and A[q][0] >= a: st["an earlier state of the same agreement"] += 1; continue
    A[q] = (a, nm, num, k, v, iso(r["agreement_start_date"]), clean((r["owner_org_title"] or "").split("|")[0]), clean(r["prog_name_en"])[:90], clean(r["recipient_operating_name"].split("|")[0]), clean(r["recipient_city"].split("|")[0]).title(), clean(r["recipient_province"]).upper()[:2], clean(r["recipient_country"]).upper()[:2] or "CA", r["agreement_type"])
    if TEST and "all" not in ARGS and st["lines"] >= 150000: break
if st["lines"] < 1_200_000 and not TEST: raise SystemExit(f"only {st['lines']} lines arrived: nothing written")
C, L = {}, {}
for (org, ref, w), (a, nm, num, k, v, d, title, prog, trade, town, prov, land, typ) in A.items():
    b, how = (company_bid("CA-BN", num), "official_id") if num else foreign.bid(land, None, nm); o = C.setdefault(b, {"n": nm, "num": num, "how": how, "k": k, "t": trade, "c": town, "p": prov, "l": land}); st["agreements"] += 1
    l = L.setdefault((b, org), {"n": 0, "v": 0, "a": None, "z": None, "p": collections.Counter(), "f": collections.Counter(), "t": title}); l["n"] += 1; l["v"] += max(v, 0); l["p"][prog] += 1; l["f"][FORM.get(typ, "transfer")] += 1
    if d and "1990" < d < "2040": l["a"] = min(filter(None, (l["a"], d)), default=None); l["z"] = max(filter(None, (l["z"], d)), default=None)
W = writer("cagrants-v1"); ev = {"src": "ca-grants", "seen": DAY, "url": PAGE}
for b, o in C.items():
    st["organisations"] += 1; st["with a Business Number"] += bool(o["num"]); st["for-profit"] += o["k"] == "F"; st["outside Canada"] += o["l"] != "CA"
    W.put("entities", b, no({"bid": b, "kind": "company", "name": o["n"], "trade_names": [o["t"]] if o["t"] and norm(o["t"]) != norm(o["n"]) else None, "ids": [f"CA-BN:{o['num']}"] if o["num"] else None, "country": o["l"], "region": o["p"] if o["l"] == "CA" else None, "city": o["c"], "legal_form": KIND.get(o["k"]), "identity": None if o["num"] else "unresolved", "method": o["how"], "ev": ev}))
    if o["num"]: W.put("ids", b, {"id": f"CA-BN:{o['num']}", "bid": b, "method": "official_id"})
for (b, org), l in L.items():
    W.put("links", b, no({"from": b, "to": b, "type": "government_contract", "class": "grants", "status": "awarded", "buyer": l["t"], "value": round(l["v"]) or None, "currency": "CAD", "awards": l["n"], "from_date": l["a"], "to_date": l["z"], "programmes": [p for p, _ in l["p"].most_common(4) if p], "forms": [f for f, _ in l["f"].most_common()], "basis": "source_states", "conf": 1.0 if C[b]["num"] else .8, "method": C[b]["how"], "ev": ev}))
if not TEST and st["organisations"] < 60_000: raise SystemExit(f"only {st['organisations']} organisations: nothing written")
W.close(dict(st))
