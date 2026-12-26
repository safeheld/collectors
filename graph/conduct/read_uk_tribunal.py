"""uk-employment-tribunal: Great Britain, HM Courts and Tribunals Service, every Employment Tribunal decision published on GOV.UK since February 2017 (Open Government Licence v3.0),
read from GOV.UK's own search interface: the employer the claim was brought against, the decision date, the kinds of claim (unfair dismissal, discrimination, unpaid wages...) and the link to the judgment.
The list does not say who won: each row is "a tribunal decided a claim against this employer", and the judgment behind the link gives the outcome.
The claimant (a private person) is never kept; a respondent that is not plainly an organisation is left out. Run: python3 -I read_uk_tribunal.py   (LIMIT=3000 for a sample; the whole list is about 140 calls)."""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
API = "https://www.gov.uk/api/search.json?filter_format=employment_tribunal_decision&order=-public_timestamp&count=1000&fields=title,link,tribunal_decision_decision_date,tribunal_decision_categories,tribunal_decision_country&start="
O = Out("uk-employment-tribunal", 80000); start = 0
while not O.full():
    res = json.loads(get(API + str(start)))["results"]
    if not res: break
    for d in res:
        O.st["read"] += 1; t = clean(d["title"]); m = re.match(r"(.+?)\s+v[s]?\.?\s+(.+?)(?::\s*[\dA-Z/ ,&-]+)?$", t)
        if not m: O.st["left out: title not in the usual form"] += 1; continue
        case = re.search(r":\s*([\dA-Z/ ,&-]+)$", t); cats = [c.replace("-", " ") for c in d.get("tribunal_decision_categories") or []]
        for nm in re.split(r"\s+and\s+(?:others?\b)?|\s*&\s*others?|;\s*", re.sub(r"\(.*?\)", "", m.group(2))):
            nm = clean(nm).strip(" ,.")
            if not looks_org(nm): O.st["left out: respondent may be a private person"] += 1; continue
            O.put(d.get("tribunal_decision_decision_date"), "UK Employment Tribunal" + (" (Scotland)" if d.get("tribunal_decision_country") == "scotland" else ""), nm, "judgment", "employment", None, "https://www.gov.uk" + d["link"],
                  "Employment Tribunal decision in a claim against the employer: " + (", ".join(cats) or "kind of claim not stated") + " (outcome in the judgment)", "GBP", "GB", None, kind="company", ref=clean(case.group(1)) if case else None, claims=cats)
    start += len(res); time.sleep(0.3)
O.close()
