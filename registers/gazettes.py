"""Daily notices from three official gazettes, kept in the same shape as the yearly history the graph is built from:
gb  The Gazette, corporate insolvency notices      fr  BODACC, insolvency proceedings      es  BORME section A, acts of the company registers
Usage: gazettes.py gb|fr|es [days back, default 8]. Output: src/notices/<cc>/d<today>.tsv.gz. Prints counts only."""
import csv, datetime, gzip, html, io, json, os, re, subprocess, sys, time, urllib.parse, urllib.request, concurrent.futures as cf
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
csv.field_size_limit(10**9); UA = {"User-Agent": "Buckingham Intelligence info@buckinghamcapitalconsulting.co.uk", "Accept": "*/*"}
BACK = int(sys.argv[2]) if len(sys.argv) > 2 else 8; TODAY = datetime.date.today(); START = TODAY - datetime.timedelta(days=BACK)
def get(u, t=90, tries=6):
    for i in range(tries):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
        except Exception as e:
            if getattr(e, "code", 0) == 404: return None
            time.sleep(8 * (i + 1))
    return None
def gb():
    out, page = [], 1
    while True:
        t = get(f"https://www.thegazette.co.uk/insolvency/notice/data.feed?categorycode=G205010000&results-page-size=100&results-page={page}&start-publish-date={START}&end-publish-date={TODAY}&sort-by=oldest-date")
        if t is None: raise SystemExit("The Gazette did not answer")
        ents = re.findall(r"(?s)<entry>(.*?)</entry>", t.decode("utf-8", "replace"))
        for e in ents:
            g = lambda rx: (re.search(rx, e) or [None, ""])[1]
            body = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", g(r"(?s)<content[^>]*>(.*?)</content>"))))
            cn = re.search(r"(?i)(?:company|registered)\s+(?:registration\s+)?(?:number|no\.?)\s*[:.]?\s*((?:SC|NI|OC|SO|NC|R0|FC|IP|LP|SL)?\s?\d{5,8})", body)
            out.append([g(r"<id>[^<]*/notice/(\d+)</id>"), g(r"<published>([^<]{10})"), g(r"<f:notice-code>(\d+)"), html.unescape(g(r'<category term="([^"]*)"')), re.sub(r"\s+", " ", html.unescape(g(r"(?s)<title>(.*?)</title>"))).strip(), cn.group(1).replace(" ", "") if cn else ""])
        if len(ents) < 100: return out
        page += 1; time.sleep(0.3)
def fr():
    q = urllib.parse.urlencode({"where": f"dateparution>=date'{START}' AND familleavis_lib='Procédures collectives'", "delimiter": ";", "select": "id,dateparution,familleavis_lib,registre,commercant,jugement"})
    t = get("https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/exports/csv?" + q, 900)
    if t is None: raise SystemExit("BODACC did not answer")
    out = []
    for r in csv.DictReader(io.StringIO(t.decode("utf-8-sig", "replace")), delimiter=";"):
        d = re.sub(r"\D", "", str(r.get("registre") or "").split(",")[0])
        out.append([r["dateparution"], d[:9] if len(d) >= 9 else "", (r.get("commercant") or "").strip(), r["familleavis_lib"], "", "", (r.get("jugement") or "")[:400]])
    return out
ACT = re.compile(r"(Nombramientos|Ceses/Dimisiones|Revocaciones|Reelecciones|Declaración de unipersonalidad|Cambio de identidad del socio único|Pérdida del caracter de unipersonalidad|Constitución|Disolución|Extinción|Situación concursal|Fusión por absorción|Escisión|Cambio de denominación social|Cambio de domicilio social|Ampliación de capital|Reducción de capital|Transformación de sociedad|Datos registrales)\.", re.U)
ROLE = re.compile(r"([A-ZÁÉÍÓÚÑa-záéíóúñ\.\s/]{2,40}?):\s*([^:]+?)(?=\.\s+[A-ZÁÉÍÓÚÑ][A-Za-záéíóúñ\.\s/]{1,40}:|\.\s*$|$)")
ENTRY = re.compile(r"(?m)^\s*(\d{5,7})\s*-\s*(.+?)\.\s*$"); PEOPLE = {"Nombramientos", "Ceses/Dimisiones", "Revocaciones", "Reelecciones", "Declaración de unipersonalidad", "Cambio de identidad del socio único"}
def acts(text, day, prov):
    out, S = [], list(ENTRY.finditer(text))
    for i, m in enumerate(S):
        body = re.sub(r"\s+", " ", text[m.end(): S[i + 1].start() if i + 1 < len(S) else len(text)]); co = re.sub(r"\s+", " ", m.group(2)).strip()
        if len(co) < 3: continue
        A = list(ACT.finditer(body))
        for j, a in enumerate(A):
            if a.group(1) == "Datos registrales": break
            seg = body[a.end(): A[j + 1].start() if j + 1 < len(A) else len(body)].strip()
            if a.group(1) in PEOPLE:
                for r in ROLE.finditer(seg): out += [[day, prov, co, a.group(1), r.group(1).strip(), p] for p in [p.strip(" .") for p in r.group(2).split(";") if p.strip(" .")][:40]]
            else: out.append([day, prov, co, a.group(1), "", seg[:300]])
    return out
def es():
    def pdfs(day):
        raw = get("https://www.boe.es/datosabiertos/api/borme/sumario/" + day.strftime("%Y%m%d")); out = []
        def walk(x, a=False):
            if isinstance(x, dict):
                a = a or str(x.get("codigo", "")).upper() == "A" or "PRIMERA" in str(x.get("nombre", "")).upper()
                for k, v in x.items():
                    if k == "url_pdf" and a: out.append((v.get("texto") if isinstance(v, dict) else v, x.get("titulo") or x.get("nombre") or ""))
                    else: walk(v, a)
            elif isinstance(x, list): [walk(v, a) for v in x]
        try: walk(json.loads(raw)) if raw else None
        except ValueError: pass
        return [(u if u.startswith("http") else "https://www.boe.es" + u, re.sub(r"^.*?-\s*", "", t), day.isoformat()) for u, t in out if u and "BORME-A" in u]
    def one(x):
        raw = get(x[0]); return acts(subprocess.run(["pdftotext", "-", "-"], input=raw, capture_output=True).stdout.decode("utf-8", "replace"), x[2], x[1]) if raw else []
    days = [START + datetime.timedelta(days=i) for i in range(BACK + 1)]; out = []
    UA["Accept"] = "application/json"; J = [p for d in days if d.weekday() < 5 for p in pdfs(d)]; UA["Accept"] = "*/*"
    with cf.ThreadPoolExecutor(8) as ex:
        for r in ex.map(one, J): out += r
    print("documents", len(J), flush=True); return out
if __name__ == "__main__":
    cc = sys.argv[1]; R = {"gb": gb, "fr": fr, "es": es}[cc](); print(cc, "from", START, "rows", len(R), "last day", max((r[1] if cc == "gb" else r[0] for r in R), default=None), flush=True)
    if R: store.put(f"src/notices/{cc}/d{TODAY}.tsv.gz", gzip.compress(("\n".join("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in r) for r in R) + "\n").encode()))
