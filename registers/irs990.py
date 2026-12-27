"""Reads the yearly returns of America's tax-exempt organisations (Forms 990, 990-EZ and 990-PF), published whole by the Internal Revenue Service (https://www.irs.gov/charities-non-profits/form-990-series-downloads, US government work, public domain).
For each organisation the newest return of all years. Kept: number, name, state, year formed, website, staff, the last year's end; directors, trustees and officers by name and title; the organisations it owns, controls or is tied to; who it gave money to and how much; its best paid contractors.
Not kept: pay, hours, home addresses, telephones, donors, employees who hold no office, people who received help. Prints counts only.   Usage: irs990.py <year> [test folder]"""
import collections, csv, gzip, io, json, os, re, subprocess, sys, xml.etree.ElementTree as E, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "obliged_entities")); import store
Y = int(sys.argv[1]); LOCAL = sys.argv[2] if len(sys.argv) > 2 else None; P = "https://apps.irs.gov/pub/epostcard/990/xml"; UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; st = collections.Counter(); csv.field_size_limit(10**8)
FORMS = {"990": "990", "990EO": "990", "990O": "990", "990A": "990", "990EZ": "990EZ", "990PF": "990PF"}
def get(u, to):
    for t in range(6):
        if subprocess.run(["curl", "-sSL", "--fail", "--retry", "3", "--max-time", "3000", "-A", UA, "-o", to, u]).returncode == 0: return to
    raise SystemExit("not reachable, nothing saved: " + u)
PAGE = open("/tmp/irs.html", encoding="utf-8", errors="replace").read() if LOCAL else subprocess.run(["curl", "-sSL", "--fail", "--retry", "5", "-A", UA, "https://www.irs.gov/charities-non-profits/form-990-series-downloads"], capture_output=True).stdout.decode("utf-8", "replace")
def years(): return sorted({int(y) for y in re.findall(r"/index_(\d{4})\.csv", PAGE)})   # what the page offers: the site answers a missing file with a page of its own
def chosen():   # the newest return of each organisation, whatever the year it was put on the page; this job reads those of its own year
    best = {}
    for y in years():
        f = f"{LOCAL}/idx{y}.csv" if LOCAL else get(f"{P}/{y}/index_{y}.csv", f"/tmp/idx{y}.csv")
        for r in csv.DictReader(open(f, encoding="utf-8-sig", errors="replace")):
            if r["RETURN_TYPE"] not in FORMS: continue
            k, v = r["EIN"].zfill(9), (r["TAX_PERIOD"], r["OBJECT_ID"], y)
            if k not in best or v > best[k]: best[k] = v
    print("organisations with a return", len(best), flush=True); return {v[1]: k for k, v in best.items() if v[2] == Y}
tag = lambda e: e.tag.rpartition("}")[2]
class N:   # one element, asked by tag name
    __slots__ = ("k",)
    def __init__(self, e): self.k = collections.defaultdict(list); [self.k[tag(c)].append(c) for c in e]
    def t(self, n): L = self.k.get(n); return " ".join((L[0].text or "").split()) if L else ""
    def all(self, n): return self.k.get(n) or []
    def n(self, n): L = self.k.get(n); return N(L[0]) if L else NIL
NIL = N(E.Element("x")); amt = lambda s: int(float(s)) if re.fullmatch(r"-?\d+(\.\d+)?", s or "") else None; yes = lambda s: s in ("X", "1", "true")
def biz(x, *names):   # a business name in one or two lines
    for n in names:
        b = x.n(n); s = " ".join(v for v in (b.t("BusinessNameLine1Txt") or b.t("BusinessNameLine1"), b.t("BusinessNameLine2Txt") or b.t("BusinessNameLine2")) if v)
        if s: return s
    return ""
def place(x, us="USAddress", ab="ForeignAddress"):
    u, f = x.n(us), x.n(ab); return [u.t("CityNm"), u.t("StateAbbreviationCd"), u.t("ZIPCd")[:5], "US"] if u.k else [f.t("CityNm"), "", "", f.t("CountryCd")] if f.k else ["", "", "", ""]
def read(b):
    r = N(E.fromstring(b)); h, d = r.n("ReturnHeader"), r.n("ReturnData"); f = h.n("Filer"); o = {"e": f.t("EIN"), "n": biz(f, "BusinessName"), "a": place(f), "y": h.t("TaxPeriodEndDt"), "f": h.t("ReturnTypeCd")}
    m = d.n("IRS990") if d.k.get("IRS990") else d.n("IRS990EZ") if d.k.get("IRS990EZ") else d.n("IRS990PF"); W, R, G, C = [], [], [], []
    o.update(w=m.t("WebsiteAddressTxt") or m.n("StatementsRegardingActyGrp").t("WebsiteAddressTxt"), fy=m.t("FormationYr"), dom=m.t("LegalDomicileStateCd"), emp=amt(m.t("TotalEmployeeCnt")), dba=biz(m, "DoingBusinessAsName"))
    if d.k.get("IRS990"):
        for x in m.all("Form990PartVIISectionAGrp"):
            x = N(x); role = "D" * yes(x.t("IndividualTrusteeOrDirectorInd")) + "T" * yes(x.t("InstitutionalTrusteeInd")) + "O" * yes(x.t("OfficerInd")) + "K" * yes(x.t("KeyEmployeeInd")); past = yes(x.t("FormerOfcrDirectorTrusteeInd"))
            if role or past: W.append([x.t("PersonNm"), x.t("TitleTxt"), role + ("P" if past else ""), biz(x, "BusinessName")])   # whoever is listed only for being well paid is left out
        for x in m.all("ContractorCompensationGrp"):
            x = N(x); c = x.n("ContractorName"); n = biz(c, "BusinessName")
            if n: C.append([n, x.t("ServicesDesc"), amt(x.t("CompensationAmt")), place(x.n("ContractorAddress"))])
    elif d.k.get("IRS990EZ"):
        for x in m.all("OfficerDirectorTrusteeEmplGrp"): x = N(x); W.append([x.t("PersonNm"), x.t("TitleTxt"), "O", biz(x, "BusinessName")])
    else:
        i = m.n("OfficerDirTrstKeyEmplInfoGrp")
        for x in i.all("OfficerDirTrstKeyEmplGrp"): x = N(x); W.append([x.t("PersonNm"), x.t("TitleTxt"), "O", biz(x, "BusinessName")])
        for x in i.all("CompensationOfHghstPdCntrctGrp"):
            x = N(x); n = biz(x, "BusinessName")
            if n: C.append([n, x.t("ServiceTypeTxt"), amt(x.t("CompensationAmt")), place(x)])
        for x in m.n("SupplementaryInformationGrp").all("GrantOrContributionPdDurYrGrp"):
            x = N(x); n = biz(x, "RecipientBusinessName"); a = amt(x.t("Amt"))
            if n and a and a > 0: G.append([n, "", a, x.t("GrantOrContributionPurposeTxt")[:80], place(x, "RecipientUSAddress", "RecipientForeignAddress")])
    for x in d.n("IRS990ScheduleI").all("RecipientTable"):
        x = N(x); n = biz(x, "RecipientBusinessName"); a = (amt(x.t("CashGrantAmt")) or 0) + (amt(x.t("NonCashAssistanceAmt")) or 0)
        if n and a > 0: G.append([n, x.t("RecipientEIN"), a, x.t("PurposeOfGrantTxt")[:80], place(x)])
    q = d.n("IRS990ScheduleR")
    for k, L in (("own", q.all("IdDisregardedEntitiesGrp")), ("tax-exempt", q.all("IdRelatedTaxExemptOrgGrp")), ("partnership", q.all("IdRelatedOrgTxblPartnershipGrp")), ("company", q.all("IdRelatedOrgTxblCorpTrGrp"))):
        for x in L:
            x = N(x); n = biz(x, "DisregardedEntityName", "RelatedOrganizationName", "NameOfDisregardedEntity"); s = x.t("OwnershipPct")
            if n: R.append([k, n, x.t("EIN"), x.t("LegalDomicileStateCd") or x.t("LegalDomicileForeignCountryCd"), x.t("PrimaryActivitiesTxt")[:80], float(s) if re.fullmatch(r"\d*\.?\d+", s) else None, x.t("ControlledOrganizationInd") in ("1", "true"), biz(x, "DirectControllingEntityName"), x.t("DirectControllingNACd"), place(x)])
    o.update(P=W, R=R, G=G, C=C); st["returns read"] += 1; st["people and firms in office"] += len(W); st["related organisations"] += len(R); st["grants"] += len(G); st["contractors"] += len(C); return {k: v for k, v in o.items() if v not in (None, "", [])}
def files(p):   # some files are packed in a way Python does not read: those go through 7z
    z = zipfile.ZipFile(p); I = [i for i in z.infolist() if i.filename.endswith(".xml")]
    if all(i.compress_type in (0, 8) for i in I):
        for i in I:
            o = os.path.basename(i.filename).split("_")[0]
            if o in WANT: yield o, z.read(i)
        return
    d = p + ".d"; subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", "-o" + d, p], check=True); os.remove(p)
    for a, _, F in os.walk(d):
        for f in F:
            o = f.split("_")[0]
            if o in WANT: yield o, open(os.path.join(a, f), "rb").read()
    subprocess.run(["rm", "-rf", d])
if __name__ == "__main__":
    WANT = chosen(); print("to read from", Y, len(WANT), flush=True); out, part = [], 0
    if LOCAL: Z = [f"{LOCAL}/i990/s.zip"]
    else: Z = sorted(set(re.findall(rf"{re.escape(P)}/{Y}/[^\"]+?\.zip", PAGE)))
    if not Z: raise SystemExit("no files on the page for this year: nothing saved")
    def flush():
        global out, part
        if out and not LOCAL: store.put(f"src/reg/irs990/{Y}-{part:02d}.jl.gz", gzip.compress("\n".join(out).encode(), 6))
        part += bool(out); out = []
    for u in Z:
        p = u if LOCAL else get(u, "/tmp/z.zip")
        for o, b in files(p):
            try: x = read(b)
            except E.ParseError: st["not well formed"] += 1; continue
            WANT.pop(o, None); out.append(json.dumps(x, ensure_ascii=False, separators=(",", ":")))
            if len(out) >= 60000: flush()
        if not LOCAL and os.path.exists(p): os.remove(p)
        print(u.split("/")[-1], dict(st), flush=True)
    if LOCAL: open("/tmp/i990/out.jl", "w").write("\n".join(out))
    flush(); print("done", Y, dict(st), "named in the index and not in any file", len(WANT), flush=True)
    if not LOCAL: store.put(f"src/reg/irs990/{Y}.meta", json.dumps({"parts": part, **st}).encode())
