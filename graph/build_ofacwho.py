"""ofacwho-v1: who owns, controls or leads the companies on the United States sanctions lists, as the US Treasury itself states it, party to party, in its advanced list file (Office of Foreign Assets Control, US government work, public domain, renewed
on every change of the lists): https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN_ADVANCED.XML and CONS_ADVANCED.XML . sanctions-v1 already files these ties as "listed_link"; here the ones that say who owns or runs
a company become what they are: an owner, a parent or an officer, so the company's page names the person. Read as owner or controller: "Owned or Controlled By", "Owns, controls, or operates". Read as officer: "Leader or official of", "Principal
Executive Officer". Not read: support, family, acting for, vessels and aircraft, and ties the Treasury marks as former. The Treasury gives no share. Prints counts only.   Usage: build_ofacwho.py [test] [xml files]"""
import collections, os, re, sys
import xml.etree.ElementTree as ET
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]; from readkit import *
st = collections.Counter(); FILES = [a for a in ARGS if a.lower().endswith(".xml")]; URL = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/"
W = writer("ofacwho-v1"); seen = set(); KIND, NAME, SUB, REL, TIES, PART = {}, {}, {}, {}, [], {}
def read(path, lst):
    root = None
    for ev, e in ET.iterparse(path, events=("start", "end")):
        if ev == "start": root = e if root is None else root; continue
        t = e.tag.split("}")[-1]
        if t == "RelationType": REL[e.get("ID")] = (e.text or "").strip().lower()
        elif t == "NamePartType": PART[e.get("ID")] = (e.text or "").strip().lower()
        elif t == "PartyType": SUB["t" + e.get("ID")] = (e.text or "").strip()
        elif t == "PartySubType": SUB[e.get("ID")] = e.get("PartyTypeID")
        elif t == "DistinctParty":
            p = next(x for x in e if x.tag.endswith("Profile")); i = p.get("ID"); k = SUB.get("t" + str(SUB.get(p.get("PartySubTypeID")))); st["listed " + str(k).lower()] += 1
            a = next((a for a in p.iter() if a.tag.split("}")[-1] == "Alias" and a.get("Primary") == "true"), None)   # primary name, its parts in the order written
            n = ""
            if a is not None:   # the first way the name is written, in Latin letters; a person's given names before the family name
                T = {g.get("ID"): PART.get(g.get("NamePartTypeID"), "") for g in p.iter() if g.tag.split("}")[-1] == "NamePartGroup"}; dn = next((x for x in a.iter() if x.tag.split("}")[-1] == "DocumentedName"), a)
                V = [(T.get(x.get("NamePartGroupID"), ""), clean(x.text)) for x in dn.iter() if x.tag.split("}")[-1] == "NamePartValue" and x.text]; L = [v for v in V if re.search(r"[A-Za-z]", v[1])] or V
                if k == "Individual" and any(t.startswith("last") for t, _ in L): L = sorted(L, key=lambda v: 2 if v[0].startswith("suffix") else 1 if re.match("last|patronymic|matronymic", v[0]) else 0)
                n = clean(" ".join(v for _, v in L)); n = n.title() if k == "Individual" and n.isupper() else n
            KIND[i] = (lst, k); NAME[i] = n; e.clear()
        elif t == "ProfileRelationship":
            if e.get("Former") == "true": st["former ties, left out"] += 1
            else: TIES.append((lst, e.get("From-ProfileID"), e.get("To-ProfileID"), REL.get(e.get("RelationTypeID"), "")))
            e.clear()
        elif t in ("SanctionsEntry", "Location", "IDRegDocument"): e.clear()
if FILES:
    for f in FILES: read(f, "OFAC-CONS" if "CONS" in os.path.basename(f).upper() else "OFAC-SDN")
else:
    for f, lst in (("SDN_ADVANCED.XML", "OFAC-SDN"), ("CONS_ADVANCED.XML", "OFAC-CONS")): curl(URL + f, 1800, "/tmp/ofacwho.xml"); read("/tmp/ofacwho.xml", lst); os.remove("/tmp/ofacwho.xml")
bid = lambda i: company_bid("SANCTION", f"{KIND[i][0]}:{i}")   # the listing's own record in sanctions-v1
def owner(i, ev):   # a listed person becomes a person here, tied to the listing's record; a listed company is that record
    if KIND[i][1] != "Individual": return bid(i)
    x = person_bid(f"SANCTION:{KIND[i][0]}:{i}")
    if x not in seen:
        seen.add(x); ev = {**ev, "uid": i, "url": f"https://sanctionssearch.ofac.treas.gov/Details.aspx?id={i}"}; W.put("entities", x, {"bid": x, "kind": "person", "name": NAME[i], "method": "official_id", "ev": ev}); st["listed people who own or run a company"] += 1
        link(W, {"from": x, "to": bid(i), "type": "sanctioned_as", "list": KIND[i][0], "status": "active", "basis": "source_states", "conf": 1.0, "method": "official_id", "ev": ev})
    return x
owned, led = set(), set()
for lst, a, b, how in dict.fromkeys(TIES):
    if a not in KIND or b not in KIND or a == b: st["tie to a party not in the file"] += 1; continue
    if how == "owned or controlled by": co, by, ty, role = a, b, "controls", "Owns or controls it, as the US Treasury states"
    elif how == "owns, controls, or operates": co, by, ty, role = b, a, "controls", "Owns, controls or operates it, as the US Treasury states"
    elif how == "leader or official of": co, by, ty, role = b, a, "officer_of", "Leader or official, as the US Treasury states"
    elif how == "principal executive officer": co, by, ty, role = b, a, "officer_of", "Principal executive officer, as the US Treasury states"
    else: st["other kind of tie, left out"] += 1; continue
    if KIND[co][1] == "Individual" and KIND[by][1] == "Entity" and ty == "officer_of": co, by = by, co
    if KIND[co][1] != "Entity" or KIND[by][1] not in ("Individual", "Entity"): st["ship, aircraft or person as the owned party, left out"] += 1; continue
    who = KIND[by][1] == "Individual"; ev = {"src": "sanctions-" + lst.lower(), "uid": co, "seen": DAY, "url": f"https://sanctionssearch.ofac.treas.gov/Details.aspx?id={co}"}
    link(W, {"from": owner(by, ev), "to": bid(co), "type": ty, "role": role, "as_of": DAY, "status": "active", "basis": "source_states", "conf": 1.0, "method": "list_states", "ev": ev}); (led if ty == "officer_of" else owned).add(co) if who else st.update(["company above it named"])
    st[("person who owns or controls" if ty == "controls" else "person who leads") if who else "company or body " + ("above" if ty == "controls" else "as officer")] += 1
st["companies with a person as owner"] = len(owned); st["companies with a leader or chief executive"] = len(led); st["companies with a named person"] = len(owned | led)
if not TEST and len(owned | led) < 1500: raise SystemExit(f"too few: {dict(st)}: nothing written")
W.close(dict(st))
