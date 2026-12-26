"""ukfood-v1: every place in England, Wales and Northern Ireland, and in Scotland, that sells, serves or makes food and has been inspected, with its hygiene rating. Source: Food Standards Agency, Food Hygiene Rating Scheme, one file a council, renewed daily (https://ratings.food.gov.uk/open-data);
licence: Open Government Licence v3.0 (https://data.food.gov.uk/catalog/datasets/38dd8d6a-5ab1-4f50-b753-ab33288e3200). Kept: trading name, the Agency's number, trade, council, postcode, rating and day of inspection. Not kept: street. The list does not name the owner or the company behind the sign, so each record stays `unresolved`.
Left out: names that read as a private person's (childminders, home cooks). Prints counts only.   Usage: build_ukfood.py [test] [file numbers, e.g. 297]"""
import collections, io, os, re, subprocess, sys, tempfile, time
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *; import readkit
from firmname import firm
B = "https://ratings.food.gov.uk/"; st = collections.Counter(); kind = collections.Counter(); rate = collections.Counter(); seen = set(); W = writer("ukfood-v1")
L = sorted(set(re.findall(r"FHRS\d+en-GB\.xml", curl(B + "open-data", 120).decode("utf-8", "replace")))); print("councils", len(L), flush=True)
if len(L) < 340: raise SystemExit("some councils are missing from the page: nothing written")
if ARGS: L = [x for x in L if x[4:].split("en")[0] in ARGS]
GIVEN = set("""JOHN DAVID PAUL MARK ANDREW PETER STEPHEN STEVEN MICHAEL ROBERT JAMES WILLIAM RICHARD THOMAS CHRISTOPHER DANIEL MATTHEW ANTHONY KEVIN BRIAN GARY SIMON IAN ALAN COLIN KEITH GRAHAM MARTIN NEIL STUART PHILIP NICHOLAS GEORGE JOSEPH SARAH JANE SUSAN KAREN JULIE HELEN JACQUELINE AMANDA LISA MICHELLE CLAIRE EMMA LOUISE NICOLA ANGELA DEBORAH TRACEY SHARON CAROL CAROLINE CATHERINE KATHERINE KATE ALISON JOANNE JOANNA RACHEL REBECCA
 LAURA GEMMA KELLY VICTORIA SAMANTHA ELIZABETH MARGARET MARY PATRICIA LINDA CHRISTINE SANDRA PAMELA JANET JANICE LESLEY LYNN LYNNE WENDY TINA DONNA DAWN ANNE ANN ANNA HEATHER FIONA KIRSTY LEANNE STACEY NATALIE NATASHA HAYLEY KERRY ZOE CHARLOTTE LUCY HANNAH JESSICA AMY SOPHIE CHLOE MELANIE MARIA THERESA TERESA MAUREEN BARBARA SHEILA GILLIAN VALERIE JEAN JOAN MARION DIANE DENISE YVONNE ANITA RUTH JENNIFER JENNY MOHAMMED MUHAMMAD FATIMA AYESHA""".split())
WORD = re.compile(r"CAF|COFFEE|TEA|BAR\b|PUB|INN|ARMS|HOTEL|SHOP|STORE|FOOD|KITCHEN|CATER|CAKE|BAK|BUTCH|PIZZA|KEBAB|FISH|CHIP|GRILL|RESTAUR|TAKE|SCHOOL|NURSER|CHILD|CARE|HOME|HOUSE|FARM|DELI|SWEET|TREAT|CLUB|CHURCH|HALL|CENTRE|MARKET|NEWS|WINE|ICE|CREAM|CHOC|CATERING|BBQ|DAIRY|EGG|FRUIT|VEG|&|\bAND\b|'S\b|S'|\bAT\b|\bTHE\b|\bOF\b|\d")
def person(nm): w = norm(nm); s = nm.upper(); return bool(re.match(r"(MR|MRS|MS|MISS|DR) ", " ".join(w))) and not WORD.search(s) or 2 <= len(w) <= 4 and w[0] in GIVEN and all(x.isalpha() for x in w) and not WORD.search(s) and not firm(nm) and not is_org(nm)
D = tempfile.mkdtemp()
for i in range(0, len(L), 12):   # twelve councils over one connection
    P = L[i:i + 12]
    for t in range(6):
        left = [x for x in P if not os.path.exists(f"{D}/{x}.ok")]
        if not left: break
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "900", "-A", readkit.UA, "-w", "%{urlnum} %{exitcode} %{http_code}\\n", "-K", "-"], input="".join(f'url = "{B}api/open-data-files/{x}"\noutput = "{D}/{x}"\n' for x in left).encode(), capture_output=True).stdout.decode()
        for j in (int(x.split()[0]) for x in r.splitlines() if x.split()[1:] == ["0", "200"]): os.rename(f"{D}/{left[j]}", f"{D}/{left[j]}.ok")
    else:
        if [x for x in P if not os.path.exists(f"{D}/{x}.ok")]: raise SystemExit("a council's file does not open: nothing written")
    for x in P:
        try: root = ET.parse(f"{D}/{x}.ok").getroot()
        except ET.ParseError: raise SystemExit(f"{x} is broken: nothing written")
        want = int(root.findtext("Header/ItemCount") or 0); got = 0
        for e in root.iter("EstablishmentDetail"):
            got += 1; st["places read"] += 1; n = e.findtext("FHRSID"); nm = clean(e.findtext("BusinessName")).strip(" .,-*"); ty = clean(e.findtext("BusinessType")); g = clean(e.findtext("RatingValue")); d = iso(e.findtext("RatingDate")); la = clean(e.findtext("LocalAuthorityName"))
            if not n or n in seen: st["no number, or twice"] += 1; continue
            seen.add(n)
            if len(nm) < 2 or not re.search(r"[A-Za-z]{2}|\d", nm): st["no name"] += 1; continue
            if person(nm): st["names that may be a person's, left out"] += 1; continue
            b = company_bid("GB-FHRS", n); W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"GB-FHRS:{n}"], "country": "GB", "status": "Trading (food hygiene register)", "activity": ty or None, "region": la or None, "postcode": clean(e.findtext("PostCode")).upper() or None, "food_hygiene_rating": g if re.fullmatch(r"[0-5]|Pass|Improvement Required|Pass and Eat Safe", g) else None, "food_hygiene_as_of": d if d and d > "2000" else None, "identity": "unresolved",
                "ev": {"src": "gb-fsa-food-hygiene", "seen": DAY, "url": f"https://ratings.food.gov.uk/business/{n}"}})); W.put("ids", b, {"id": f"GB-FHRS:{n}", "bid": b, "method": "official_id"}); st["businesses"] += 1; kind[ty] += 1; rate[g] += 1
        if got != want: raise SystemExit(f"{x}: {got} places, {want} stated: nothing written")
        os.unlink(f"{D}/{x}.ok")
print(kind.most_common(), "\n", rate.most_common(12), flush=True)
if not TEST and (ARGS or st["businesses"] < 480_000): raise SystemExit(f"too few, or a trial of some councils: {dict(st)}: nothing written")
W.close(dict(st))
