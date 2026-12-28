"""ininsol-v1: India, companies in insolvency or voluntary liquidation since 2016: the day, the kind of process, who asked for it and the insolvency professional in charge.
Insolvency and Bankruptcy Board of India, public announcements: https://ibbi.gov.in/en/public-announcement . Reuse: "Material featured on this site may be reproduced free of charge in any format or media without requiring specific permission", source named (https://ibbi.gov.in/home/website-policy). robots.txt leaves these pages open.
The announcement prints the company's name, not its number: it is tied by name inside India (a company name is unique on the Indian register), marked unresolved until joined. Applicants who are private persons are not kept. The professional's office address is not kept.
Prints counts only.   Usage: build_ininsol.py [test] [pages, for a trial]"""
import collections, html, os, re, sys, time
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "/home/claude/collectors/graph"]; from readkit import *
from firmname import firm
U = "https://ibbi.gov.in/en/public-announcement"; st = collections.Counter(); ev = {"src": "in-ibbi", "seen": DAY, "url": U}; MOST = next((int(a) for a in ARGS if a.isdigit()), 3 if TEST else None)
KIND = [("Voluntary", "voluntary_liquidation", "Voluntary liquidation begun"), ("Pre-packaged", "insolvency_opened", "Pre-packaged insolvency process opened"), ("Fast Track", "insolvency_opened", "Fast-track insolvency process opened"), ("Liquidation", "liquidation_opened", "Liquidation ordered"), ("Corporate Insolvency", "insolvency_opened", "Insolvency process opened"), ("Bankruptcy", None, None), ("Individual", None, None), ("Personal", None, None)]
def page(n):
    t = curl(f"{U}?page={n}").decode("utf-8", "replace"); m = re.search(r"Total Records\s*-?\s*:?\s*(\d+)", re.sub(r"<[^>]+>", " ", t)); out = []
    for tr in re.findall(r"<tr.*?</tr>", t, re.S):
        c = [clean(html.unescape(re.sub(r"<[^>]+>", " ", x))) for x in re.findall(r"<td.*?</td>", tr, re.S)]
        if len(c) >= 6: out.append((c, next(iter(re.findall(r"https://ibbi\.gov\.in/+uploads/[^\"' ]+\.pdf", tr)), None)))
    return int(m.group(1)) if m else 0, out
total, R = page(1); per = len(R); last = -(-total // per) if per else 0
if total < 14000 or per < 5: raise SystemExit("the page changed: nothing written")
for n in range(2, min(last, MOST or last) + 1): time.sleep(1); R += page(n)[1]
st["announcements stated"] = total; st["announcements read"] = len(R)
if not MOST and len(R) < 0.98 * total: raise SystemExit(f"{len(R)} of {total} read: nothing written")
W = writer("ininsol-v1"); made, done = set(), set()
def day(s): m = re.match(r"(\d\d)-(\d\d)-(\d{4})", s); return f"{m[3]}-{m[2]}-{m[1]}" if m else None
def ent(b, rec):
    if b not in made: made.add(b); W.put("entities", b, no({"bid": b, **rec})); return True
for c, pdf in R:
    kind, d, nm, who, ip = c[0], day(c[1]), c[3].strip(" .,"), c[4].strip(" .,"), re.sub(r"^(Mr|Mrs|Ms|Shri|Smt|CA|CS|Dr|Adv)\b\.?\s*", "", c[5]).strip(); how = next((k for k in KIND if k[0].lower() in kind.lower()), ("", None, None))
    st["kind: " + (kind or "?")] += 1
    if not how[1] or not norm(nm) or not firm(nm): st["a person's case or no company name: left out"] += 1; continue
    k = (nm.upper(), d, how[1])
    if k in done: st["the same announcement twice"] += 1; continue
    done.add(k); b = company_bid("FOREIGN-NAME", f"IN|{' '.join(norm(nm))}"); st["companies"] += bool(ent(b, {"kind": "company", "name": nm, "country": "IN", "identity": "unresolved", "ev": ev}))
    ap = who if firm(who) and norm(who) != norm(nm) else None; st["asked for by a named company or bank"] += bool(ap)
    W.put("links", b, no({"from": b, "to": b, "type": "event", "event": "insolvency", "kind_of_action": how[1], "subject": "insolvency", "headline": how[2] + (f", on the application of {ap}" if ap else ", on its own application" if norm(who) == norm(nm) else ""), "authority": "India, Insolvency and Bankruptcy Board", "from_date": d, "status": "recorded", "register": "public announcements", "basis": "source_states", "conf": 0.9, "method": "as_named", "ev": {**ev, "url": pdf or U}})); st["events"] += 1
    if ip and not firm(ip) and len(norm(ip)) > 1:
        x = person_bid(f"IN-IBBI-IP:{' '.join(norm(ip))}"); st["insolvency professionals"] += bool(ent(x, {"kind": "person", "name": ip.title() if ip.isupper() else ip, "country": "IN", "method": "name_only"}))
        link(W, {"from": x, "to": b, "type": "officer_of", "role": "Insolvency professional in charge (public announcement)", "from_date": d, "status": "recorded", "basis": "source_states", "conf": 0.9, "method": "name_only", "ev": ev})
W.close(dict(st))
