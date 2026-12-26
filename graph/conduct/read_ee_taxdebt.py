"""ee-tax-debt: Estonia, Tax and Customs Board, list of legal persons with tax debt (published daily as CSV): registry code, name, debt, the part disputed, the part on a payment plan and the
date of the oldest unpaid claim. Joins on EE-REG. Legal persons only, so no personal data. Run: python3 -I read_ee_taxdebt.py"""
import csv, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from conduct_core import *
page = get("https://www.emta.ee/eraklient/amet-uudised-ja-kontakt/uudised-pressiinfo-statistika/statistika-ja-avaandmed").decode("utf8", "replace")
u = re.search(r'href="(https://ncfailid\.emta\.ee/[^"]+maksuvolglaste_nimekiri\.csv)"', page).group(1); O = Out("ee-tax-debt", 5000)
for r in csv.reader(open(fetch(u, "ee_debt.csv"), encoding="utf-8-sig"), delimiter=";"):
    if len(r) < 8 or not r[1].strip().isdigit() or O.full(): continue
    debt, plan = money(r[3], True), money(r[5], True)
    O.put(day(r[0]), "Estonia, Tax and Customs Board", r[2], "tax_debt", "tax", debt, "https://www.emta.ee/eraklient/amet-uudised-ja-kontakt/uudised-pressiinfo-statistika/statistika-ja-avaandmed",
          f"Tax debt on the public list{', part on a payment plan' if plan else ''}; oldest unpaid claim due {day(r[7]) or 'not stated'}", "EUR", "EE", None, kind="company", id="EE-REG:" + r[1].strip(), oldest_due=day(r[7]), on_plan=plan, disputed=money(r[4], True))
O.close()
