"""uk-illegal-working: United Kingdom, Home Office Immigration Enforcement, quarterly reports of civil penalties on employers for employing people with no right to work: the liable employer, the business
name and place where the workers were found and the final penalty. Published on GOV.UK (Open Government Licence v3.0) as one page per quarter; every quarter still published is read.
A liable party that is not plainly an organisation is a sole trader named as a person: the trading name and business postcode are kept, the person's own name is not. Run: python3 -I read_uk_illegal_working.py"""
import html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
API = "https://www.gov.uk/api/content/government/publications/illegal-working-penalties-uk-report"; O = Out("uk-illegal-working", 100)
doc = json.loads(get(API)); pages = [a["url"] for a in doc["details"].get("attachments", []) if a.get("url", "").startswith("/government/publications/")]
txt = lambda s: clean(html.unescape(re.sub(r"<[^>]+>", " ", s))).replace("\u200b", "")
for u in pages:
    d = json.loads(get("https://www.gov.uk/api/content" + u)); body = d["details"].get("body") or ""; title = clean(d.get("title")); m = re.search(r"to (\d{1,2} \w+ \d{4})", title); mo = "January February March April May June July August September October November December".split()
    q = re.match(r"(\d{1,2}) (\w+) (\d{4})", m.group(1)) if m else None; when = f"{q.group(3)}-{mo.index(q.group(2)) + 1:02d}-{int(q.group(1)):02d}" if q and q.group(2) in mo else (d.get("first_published_at") or "")[:10]
    for row in re.findall(r"<tr.*?</tr>", body, re.S):
        c = [txt(x) for x in re.findall(r"<td.*?</td>", row, re.S)]
        if len(c) < 5 or not re.search(r"\d", c[4]): continue
        liable, trade, pc, amt = c[0], c[1], c[3], money(c[4]); org = looks_org(liable); nm = liable if org else trade
        if not nm: O.st["left out: no business name"] += 1; continue
        O.put(when, "UK Home Office, Immigration Enforcement", nm, "fined", "illegal working", amt, "https://www.gov.uk" + u, f"Civil penalty for employing illegal workers{' at ' + trade if org and trade and trade != liable else ''} (quarter to {when})", "GBP", "GB", None,
              kind="company" if org else "unknown", trading_as=trade if org and trade != liable else None, postcode=pc, city=clean(c[2].split(",")[-1]) if c[2] else None)
O.close()
