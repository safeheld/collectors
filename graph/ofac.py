"""What the Treasury's advanced list file says beyond the short file: every register and tax number of a listed company, with its country,
and every name in its own script. The short file cuts long remarks and names only some kinds of number."""
import collections, re, xml.etree.ElementTree as ET
KEEP = re.compile(r"regist|company number|business number|tax id|\bnit\b|siren|c\.r\.|gazette|folio mercantil|v\.?a\.?t\.?|identification number|social credit|legal entity number|chamber of comm|enterprise number|\bruc\b|r\.?f\.?c|c\.i\.n|c\.r\. no|entity code|matricula|\brtn\b|\brif\b|\bein\b|\buen\b|trade license|commercial|cuit|fiscal|national id|\bd\.?u\.?i\b|organi[sz]ation", re.I)
DROP = re.compile(r"vessel|aircraft|passport|phone|swift|\bbic\b|permit|branch|driver|voter|birth|seaman|visa|residen|diplomatic|trademark|website|email|bank|securit|\bISIN\b|equity|mmsi|serial", re.I)
OWN = re.compile(r"[^\u0000-\u024F\u1E00-\u1EFF\W\d_]")
ns = lambda e: e.tag.split("}")[-1]
def more(path, iso):   # {profile: [(country, number)]} for companies, {profile: [name in its own script]} for everybody
    ref = collections.defaultdict(dict); docs = collections.defaultdict(list); N, S, kinds = {}, {}, collections.Counter()
    for _, e in ET.iterparse(path):
        t = ns(e)
        if t in ("IDRegDocType", "Country", "NamePartType"): ref[t][e.get("ID")] = (e.text or "").strip()
        elif t == "IDRegDocument":
            n = (next((x.text for x in e if ns(x) == "IDRegistrationNo"), "") or "").strip(); k = ref["IDRegDocType"].get(e.get("IDRegDocTypeID")) or ""
            if n: docs[e.get("IdentityID")].append((k, iso(ref["Country"].get(e.get("IssuedBy-CountryID"))), n))
            e.clear()
        elif t == "DistinctParty":
            for p in (x for x in e if ns(x) == "Profile"):
                u, own, regs = p.get("ID"), [], []
                for i in (x for x in p if ns(x) == "Identity"):
                    if p.get("PartySubTypeID") == "3":
                        for k, c, n in docs.get(i.get("ID"), ()):
                            v = re.sub(r"[^A-Za-z0-9]", "", n)
                            if c and len(v) >= 4 and re.search(r"\d", v) and KEEP.search(k) and not DROP.search(k): regs.append((c, v)); kinds[k] += 1
                    g = {q.get("ID"): ref["NamePartType"].get(q.get("NamePartTypeID")) for q in i.iter() if ns(q) == "NamePartGroup"}
                    for d in (x for x in i.iter() if ns(x) == "DocumentedName"):
                        P = [(g.get(v.get("NamePartGroupID")), (v.text or "").strip()) for v in d.iter() if ns(v) == "NamePartValue"]; w = " ".join(x for _, x in sorted(P, key=lambda q: q[0] not in ("Last Name", "Maiden Name")) if x)
                        if OWN.search(w) and w not in own: own.append(w)
                if regs: N[u] = sorted(set(regs))
                if own: S[u] = own[:12]
            e.clear()
        elif t in ("Location", "SanctionsEntry", "ProfileRelationship"): e.clear()
    return N, S, kinds
