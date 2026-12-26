"""Seven national registers into the graph, each from the country's own open data: Singapore (ACRA), Taiwan (Ministry of Finance),
Ireland (CRO), Israel (Registrar of Companies), Peru (SUNAT), Chile (Register of Companies and Societies) and Argentina (Justice Ministry).
Legal entities only: Peruvian records that carry no organisation word, and Argentine building co-owner consortia, are left out."""
import collections, gzip, os, re, sys, time
from multiprocessing import get_context
sys.path.insert(0, os.path.dirname(__file__)); from core import *
DAY = time.strftime("%Y-%m-%d")
C = {"sg": ("SG", "SG-UEN", "sg-acra"), "tw": ("TW", "TW-BAN", "tw-mof"), "ie": ("IE", "IE-CRO", "ie-cro"), "il": ("IL", "IL-RC", "il-registrar"), "pe": ("PE", "PE-RUC", "pe-sunat"), "cl": ("CL", "CL-RUT", "cl-res"), "ar": ("AR", "AR-CUIT", "ar-justicia")}
STAT = {"A": "Active", "C": "Closed", "מחוסלת מרצון": "Dissolved voluntarily", "בפרוק מרצון": "In voluntary liquidation", "חיסול ע~י בימ~ש": "Dissolved by the court", "בפרוק ע~י בימ~ש": "In liquidation by the court", "מחוסלת עקב מיזוג": "Dissolved on merger",
        "פעילה זמנית": "Active, temporary", "נגרעה מהמרשם": "Struck off", "Suspension Temporal": "Temporarily suspended", "Inhabilitado-Vent.Un": "Disqualified by the tax authority"}
FORM = {"有限公司": "Limited company", "股份有限公司": "Company limited by shares", "合夥": "Partnership", "其他": "Other organisation", "外國公司在台之分公司": "Branch of a foreign company", "合作社": "Cooperative", "有限合夥": "Limited partnership", "無限公司": "Unlimited company",
        "ישראלית חברה פרטית": "Private company", "חוץ חברה פרטית": "Foreign private company", "ישראלית חברה ציבורית": "Public company", "ישראלית חברה אגח": "Bond company"}
PE = re.compile(r"\b(S ?A ?C|S ?A ?A|S ?A|S ?R ?L|S ?R ?LTDA|S ?C ?R ?L(TDA)?|E ?I ?R ?L|LTDA|INC|LLC|CORP|SOCIEDAD|EMPRESA|COMPANIA|CIA|CORPORACION|GRUPO|CONSORCIO|ASOCIACION|ASOC|COOPERATIVA|COOP|FUNDACION|UNIVERSIDAD|MUNICIPALIDAD|BANCO|CAJA|FONDO|COMITE|COMUNIDAD|SINDICATO|CLUB|IGLESIA|PARROQUIA|COLEGIO|INSTITUTO|INSTITUCION|CENTRO|JUNTA|ORGANIZACION|FEDERACION|MINISTERIO|GOBIERNO|HOSPITAL|CLINICA|POLICLINICO|INVERSIONES|NEGOCIOS|SERVICIOS|COMERCIAL|INDUSTRIAS?|INMOBILIARIA|TRANSPORTES?|CONSTRUCTORA|AGENCIA|ESTUDIO|FARMACIA|HOTEL|RESTAURANT|SUCURSAL|PROYECTO|PROGRAMA)\b")
READ = {}   # the day each country's file was stored: the register is not read again when the build runs
def one(t):
    c, lo, hi = t; cc, sch, src = C[c]; out = collections.defaultdict(list); st = collections.Counter()
    for line in gzip.decompress(store.get(f"src/notices/reg/{c}.tsv.gz")).decode("utf-8", "ignore").split("\n")[lo:hi]:
        x = line.split("\t")
        if len(x) != 9 or not x[0].strip() or not x[1].strip(): st["bad"] += 1; continue
        n, nm, en, ty, sta, formed, closed, act, city = (v.strip() for v in x); up = " ".join(norm(nm))
        if c == "pe" and not PE.search(up): st["pe_no_organisation_word"] += 1; continue
        if c == "ar" and up.startswith("CONSORCIO"): st["ar_building_consortia"] += 1; continue
        if c == "il": nm = nm.replace("~", '"')
        b = company_bid(sch, n); s = STAT.get(sta, sta) or None
        e = {"bid": b, "kind": "company", "name": nm, "name_en": en or None, "ids": [f"{sch}:{n}"], "country": cc, "legal_form": FORM.get(ty, ty) or None, "status": s, "founded": formed or None, "dissolved": closed or None, "activity_code": re.sub(r"\.0$", "", act) or None, "city": city or None, "ev": {"src": src, "seen": READ.get(c) or DAY}}
        out[("entities", shard(b))].append(json.dumps({k: v for k, v in e.items() if v}, ensure_ascii=False, separators=(",", ":")))
        out[("ids", shard(b))].append(json.dumps({"id": f"{sch}:{n}", "bid": b, "method": "official_id"}, separators=(",", ":"))); st[cc] += 1; st[f"{cc}_{'active' if s == 'Active' else 'other'}"] += 1
    return {k: "\n".join(v) + "\n" for k, v in out.items()}, st
if __name__ == "__main__":
    READ.update({c: store.stored(f"src/notices/reg/{c}.tsv.gz") for c in C})
    W = Writer("ww-v1", ["entities", "ids"]); st = collections.Counter()
    with get_context("fork").Pool(4, maxtasksperchild=2) as pool:
        for o, s in pool.imap_unordered(one, [(c, i, i + 400_000) for c in C for i in range(0, 2_800_000, 400_000)]):
            st.update(s)
            for (kind, i), t in o.items(): W.f[(kind, i)].write(t); W.counts[kind] += t.count("\n")
    print("registers", dict(st), flush=True); W.close(dict(st))
