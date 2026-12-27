"""Reads the Belgian markets authority's one-company overview of the current shareholding structure (text of the PDF from pdftotext -layout): each notification in force, each group of holders in it, who stands at its head, and who holds the votes directly."""
import re
flat = lambda s: re.sub(r"\s+", " ", s or "").strip()
pct = lambda s: float(s.replace(".", "").replace(",", "."))
def parse(t):
    L = [l.rstrip() for l in t.replace("\f", "\n").split("\n") if l.strip() and not re.match(r"^\s*\d+/\d+\s*$", l)]
    i = next((n for n, l in enumerate(L) if "notifications filed with the FSMA" in l), None); head = {"name": flat(L[i + 1]) if i is not None and i + 1 < len(L) else None, "as_of": None, "votes": None}; out = []; cur = grp = None; skip = False
    for l in L[(i or 0) + 1:]:
        s = flat(l); m = re.match(r"Overview of (\d\d)/(\d\d)/(\d{4})", s)
        if m: head["as_of"] = f"{m[3]}-{m[2]}-{m[1]}"; continue
        m = re.match(r"Current denominator:? ([\d.]+)", s)
        if m: head["votes"] = int(m[1].replace(".", "")); continue
        m = re.match(r"Notification of (\d\d)/(\d\d)/(\d{4})", s)
        if m: cur = {"day": f"{m[3]}-{m[2]}-{m[1]}", "groups": []}; out.append(cur); grp = None; skip = False; last = None; continue
        if cur is None: continue
        if re.search(r"(?i)equivalent financial instruments", s): skip = True; continue   # rights to buy shares are not shares
        if re.match(r"(?i)^(voting rights|holder\(s\) of voting rights.*)$", s): skip = False; continue
        if skip: continue
        m = re.match(r"(?i)^(SUBTOTAL|TOTAL(?: voting rights)?)\s+(?:[\d.]+\s+)?(\d+(?:[.,]\d+)?)\s?%$", s)
        if m:
            if m[1].upper() == "SUBTOTAL": grp and grp.update(total=pct(m[2]))
            else: cur["total"] = pct(m[2]); len(cur["groups"]) == 1 and cur["groups"][0].setdefault("total", pct(m[2]))
            continue
        if re.match(r"(?i)^(grand total|total|subtotal|exercising the)\b", s): continue
        m = re.match(r"^\s*(?:(\d{1,3})\s+)?(\S.*?)(?:\s{2,}([\d.]+)\s+(\d+(?:,\d+)?)\s?%)?$", l)
        if not m: continue
        n, who, sh, p = m[1], flat(m[2]), m[3], m[4]
        if n and l[:12].strip()[:len(n)] == n and (grp is None or int(n) == len(cur["groups"]) + 1): grp = {"rows": []}; cur["groups"].append(grp); last = None
        elif n: who = f"{n} {who}"
        if grp is None: grp = {"rows": []}; cur["groups"].append(grp)
        R = grp["rows"]; more = last is not None and (last[0].count("(") > last[0].count(")") or re.search(r"(?:,|&|\bof|\band|\bthe|\bde|\bvan|-)$", last[0]) or who[0].islower() or last[1] is not None and p is None and len(last[0]) >= 38 and len(who.split()) <= 3 and not n)   # a long name goes on on the next line
        if more:
            last[0] = flat(last[0] + " " + who)
            if p and last[1] is None: last[1] = pct(p)
        else: last = [who, pct(p) if p else None]; R.append(last)
    for c in out:
        for g in c["groups"]:
            g["rows"] = [(re.sub(r"\s*\((?:ex-?|formerly|voorheen)[^)]*\)|\s*\([A-Z][a-z]+ law\)|\*+", "", a).strip(), b) for a, b in g["rows"]]; g.setdefault("total", round(sum(b or 0 for _, b in g["rows"]), 2))
    return head, out
