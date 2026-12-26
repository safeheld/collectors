"""mx-psm-v1: who a Mexican company names as its controlling owner (Beneficiario Controlador), read from the company's own notice in the Ministry of Economy's
public notice system for companies (psm.economia.gob.mx: "anyone may consult the information and download the slips", its questions and answers, no. 7).
Since the 2025 change to the money laundering law every company must publish that notice.

THE SITE'S OWN LIMIT, as it answered on 25 December 2026: at most 5 downloads per address every 10 minutes. This job takes one slip every 125 seconds, runs one copy at a time
(the workflow's concurrency group), and waits 20 minutes if it is refused. It must never be run from several machines to go faster.

Kept: the notice's number and day, the company's name and its own tax number (twelve characters, a business number), the owners' names and percentages as the notice states them.
NEVER kept: the slips themselves, their text, people's tax numbers (thirteen characters), population numbers, home addresses, birth dates, passport numbers.
A notice the rules cannot read is left unread, never guessed. Counts only are printed.
Usage: mx_psm.py read <minutes>   reads new notices for that long, saves what it learned (src/mx/psm/state.jl.gz), prints DONE when none are left
       mx_psm.py build            writes mx-psm-v1 from everything learned so far"""
import collections, glob, gzip, html, http.cookiejar, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(__file__)); from core import *
STATE = "src/mx/psm/state.jl.gz"; KIND = "33"; KNAME = "Beneficiario Controlador"; PACE = 125; READER = 2   # moved on when the rules learn a new wording: what an older reader left unread is opened once more, after everything new
MONTH = "January February March April May June July August September October November December".split()
# ---- the site
class S:
    def __init__(s): s.j=http.cookiejar.CookieJar(); s.o=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(s.j)); s.o.addheaders=[("User-Agent","Mozilla/5.0 Buckingham-Intelligence/1.0")]
    def go(s,u,d=None,h=None):
        time.sleep(1.2); r=urllib.request.Request(u,data=urllib.parse.urlencode(d).encode() if d else None,headers=h or {}); x=s.o.open(r,timeout=60); s.url=x.geturl(); return x.read()
def fields(t,form):   # a form's own hidden and visible fields as the page holds them
    i=t.find(f'<form id="{form}"'); f=t[i:t.find('</form>',i)]; act=html.unescape(re.search(r'action="([^"]+)"',f).group(1)); d={}
    for m in re.finditer(r'<input([^>]*)>',f):
        a=dict(re.findall(r'(\w[\w:-]*)="([^"]*)"',m.group(1)))
        if a.get("name") and a.get("type") not in("submit","button","checkbox","radio","image"): d[a["name"]]=html.unescape(a.get("value",""))
    return act,d,f
B="https://psm.economia.gob.mx"
text=lambda s: re.sub(r'\s+',' ',html.unescape(re.sub(r'<script.*?</script>|<style.*?</style>|<[^>]+>',' ',s,flags=re.S)))
def rows(t):   # the result table: publication number, date, company, type
    i=t.find('id="tabla_data"'); b=t[i:t.find('</tbody>',i)]; out=[]
    for r in re.findall(r'<tr[^>]*data-ri="(\d+)"[^>]*>(.*?)</tr>',b,re.S): out.append((int(r[0]),[text(c).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>',r[1],re.S)],re.findall(r"\\?'(tabla:\d+:j_idt\d+)\\?'",r[1]) or re.findall(r'(tabla:\d+:j_idt\d+)',r[1])))
    m=re.search(r'rowCount:(\d+)',t); return out,int(m.group(1)) if m else None

def adv(s):
    t = s.go(B + "/PSM/index2.jsf").decode("utf8", "replace"); u, d, f = fields(t, "j_idt6"); d["j_idt6:busquedaAvanzada"] = "Búsqueda avanzada"; return s.go(B + u, d).decode("utf8", "replace")
def ask(s):
    t = adv(s); u, d, f = fields(t, "j_idt9"); d.update({"tipoPublicacionesGB": KIND, "calendar1": "", "calendar2": "", "pClave": "", "numPub": "", "j_idt18": "Buscar"}); return s.go(B + u, d).decode("utf8", "replace")
def page(s, t, first):   # the table's own "next page" call
    u, d, f = fields(t, "j_idt9"); d.update({"jakarta.faces.partial.ajax": "true", "jakarta.faces.source": "tabla", "jakarta.faces.partial.execute": "tabla", "jakarta.faces.partial.render": "tabla", "tabla": "tabla", "tabla_pagination": "true",
              "tabla_first": str(first), "tabla_rows": "20", "tabla_skipChildren": "true", "tabla_encodeFeature": "true", "tipoPublicacionesGB": KIND, "calendar1": "", "calendar2": ""})
    x = s.go(B + u, d, {"Faces-Request": "partial/ajax", "X-Requested-With": "XMLHttpRequest"}).decode("utf8", "replace"); st = re.search(r"ViewState[^>]*><!\[CDATA\[(.*?)\]\]>", x); return x, st.group(1) if st else None
def prow(x): return [(int(r[0]), [text(c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r[1], re.S)]) for r in re.findall(r'<tr[^>]*data-ri="(\d+)"[^>]*>(.*?)</tr>', x, re.S)]
# ---- a slip as text (in memory only), people's numbers cut
TAX=re.compile(r"\b[A-ZÑ&]{4}[ -]?\d{6}[ -]?[A-Z0-9]{3}\b"); CURP=re.compile(r"\b[A-Z]{4}\d{6}[HMX][A-Z]{5}[A-Z0-9]\d\b")
def body(p):
    n=int(re.search(r"Pages:\s+(\d+)",subprocess.run(["pdfinfo",p],capture_output=True,text=True).stdout).group(1)); out=[]; scan=False
    for i in range(1,n+1):
        t=subprocess.run(["pdftotext","-layout","-f",str(i),"-l",str(i),p,"-"],capture_output=True,text=True).stdout
        seal="CADENA ORIGINAL SOLICITANTE" in t or len(re.findall(r"^[A-Za-z0-9+/=]{60,}$",t,re.M))>8 or "FIRMA DIGITAL" in t or "FIRMAS ELECTR" in t
        x=re.split(r"CADENA ORIGINAL|FIRMAS ELECTR",t)[0]; x="\n".join(l for l in x.split("\n") if not re.match(r"^\s*[A-Za-z0-9+/=]{50,}\s*$",l))
        if len(x.split())<60 and not seal and len(t.split())<60:   # a page that is a picture
            with tempfile.TemporaryDirectory() as d:
                subprocess.run(["pdftoppm","-r","200","-gray","-f",str(i),"-l",str(i),"-png",p,d+"/p"],check=False)
                for f in sorted(glob.glob(d+"/p*.png")): x=subprocess.run(["tesseract",f,"-","-l","spa","--psm","6"],capture_output=True,text=True).stdout; scan=True
        out.append(x)
    t="\n".join(out); t=CURP.sub("[population number]",TAX.sub("[tax number]",t)); return re.sub(r"[ \t]+"," ",re.sub(r"\n\s*\n+","\n",t)),scan

def seal(p):   # the slip's own signed line: number|kind|kind's name|title|..|company tax number|company name|..
    t = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True, text=True).stdout; m = re.search(r"\n(\d{5,7})\|(\d{1,2})\|", t)
    if not m: return None
    f = re.sub(r"\s*\n\s*", " ", t[m.start() + 1:m.start() + 1500]).split("|")
    return {"id": f[0], "typ": f[1], "rfc": re.sub(r"\s", "", f[5])} if len(f) > 6 else None
# ---- who the notice names
W=r"(?:[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü]+|[A-ZÁÉÍÓÚÑÜ]{2,})"; P=r"(?:de la|de los|de las|del|de|y|DE LA|DE LOS|DE LAS|DEL|DE|Y)"
NAME=rf"{W}(?:\s+(?:{P}\s+)?{W}){{1,6}}"
BAD=re.compile(r"(?i)\b(secretar|sociedad|s\.?a\.?|c\.?v\.?|ley|federal|registro|beneficiario|controlador|persona|capital|social|acciones?|nacionalidad|mexicana?|representante|legal|administrador|[uú]nico|director|general|presente|domicilio|fecha|rfc|curp|identificaci|declarator|aviso|art[ií]culo|c[oó]digo|fiscal|notar|escritura|p[uú]blic|economia|econom[ií]a|hash|documento|firma|nombre|completo|titularidad|derechos|control|efectivo|consejo|propiedad|directa|estado|ciudad|colonia|calle|municipio|pa[ií]s|m[eé]xico|criterio|participaci|porcentaje|cargo|facultades|gesti[oó]n|datos|lugar|ocupaci|empresario|pasaporte|contribuyentes|clase|totales?|accionistas?|votos|serie|atentamente|asunto|quien|ostenta|presidente|comit[eé]|ejecutivo|vicepresident[ea]|tesorero|acuerdos|virtud|car[aá]cter|due[ñn]o|gerente|con un|mas|más|por|ciento|soy|el|la|yo|que)\b")
STEM=re.compile(r"(?i)\b(secretar|identificaci|declarator|notari|p[uú]blic|participaci|ocupaci|vicepresident|accionari|beneficiari|controlador|administra|representa|poseer|econom|mercantil|sociedad|porcentaj)")
TITLE=re.compile(r"^(?:el\s+|la\s+)?(?:L\.?C\.?P\.?|C\.?P\.?A?\.?|Lic\.?|Ing\.?|Dr\.?|Sr\.?|Sra\.?|Mtro\.?|Arq\.?)\s+",re.I)
def clean(n):
    n=TITLE.sub("",re.sub(r"\s+"," ",n).strip(" .,;:")); w=n.split()
    bad=lambda x: BAD.search(x) or STEM.search(x)
    while w and bad(w[-1]): w.pop()
    while w and bad(w[0]): w.pop(0)
    n=" ".join(w)
    return n if 2<=len([x for x in w if x.lower() not in("de","la","los","las","del","y")])<=6 and not BAD.search(n) and not STEM.search(n) else None
PCT=re.compile(r"(\d{1,3}(?:[.,]\d+)?)\s*%")
def pct(s):
    m=PCT.search(s)
    if not m: return None
    v=float(m.group(1).replace(",","."));  return v if 0<v<=100 else None
def owners(t):
    t=t.replace("ﬁ","fi").replace("ﬂ","fl"); out={}; L=[l.strip() for l in t.split("\n")]
    def add(n,p=None,why=""):
        n=clean(n)
        if not n: return
        k=n.upper(); o=out.setdefault(k,{"name":n,"pct":None,"by":why})
        if p and not o["pct"]: o["pct"]=p
    for i,l in enumerate(L):
        m=re.match(rf"^[-•\s\d.]*Nombre completo:?\s+({NAME})\s*$",l,re.I) or (re.match(rf"^[-•\s\d.]*NOMBRE(?: Y APELLIDOS)?\s*:\s*({NAME})\s*\.?$",l) if any(re.search(r"(?i)beneficiarios? controlador",x) for x in L[max(0,i-6):i]) else None)
        if m:   # a form: the percentage follows within a few lines
            p=None
            for x in L[i+1:i+26]:
                if re.search(r"(?i)nombre completo|^nombre\s*:",x): break
                if re.search(r"(?i)capital|participaci[oó]n directa|titularidad|voto|acciones",x) and pct(x): p=pct(x); break
            add(m.group(1),p,"form")
    flat=re.sub(r"\s+"," ",t.replace("ﬁ","fi"))
    TRIG=re.compile(r"(?:Beneficiarios? Controlador(?:es)?(?: de (?:la )?(?:empresa|sociedad)[^.]{0,120}?)?,? (?:es|son):?|se identifican? como beneficiarios? controlador(?:es)? [^:]{0,80}:|siguientes? personas? f[ií]sicas?[^:]{0,90}:)\s*",re.I)
    for m in ([] if out else TRIG.finditer(flat)):   # a filled-in form speaks first; free sentences only where there is none
        seg=flat[m.end():m.end()+520]
        if re.match(r"(?i)\s*(nombre|accionista|socio)\b",seg) or re.search(r"(?i)siguientes?",seg[:60]): continue   # a table follows: its rows break across lines and names would come out cut short
        seg=re.split(r"El presente|La identificaci[oó]n anterior|La sociedad conserva|Se hace constar|A continuaci[oó]n|HASH DOCUMENTO| Av\.? | Col\.? | C\.P\.| Tel| Calle | A\.[A-Z]\.",seg)[0]
        for n in re.finditer(rf"((?:C\.P\.A\.\s*)?{NAME})((?:(?!{NAME})[^;])*)",seg):
            add(n.group(1),pct(n.group(2)[:70]) if re.search(r"(?i)capital|participaci|accion",n.group(2)[:70]) else None,"sentence")
    for m in re.finditer(rf"identifica a ({NAME}) como beneficiario controlador",flat,re.I): add(m.group(1),None,"sentence")
    for m in re.finditer(rf"manifiesto que yo,? (?:el |la )?((?:L\.?C\.?P\.? |C\.?P\.?A?\.? |Lic\.? |Ing\.? |Dr\.? )?{NAME}),? soy (?:el|la) Beneficiari[oa] Controlador",flat): add(m.group(1),None,"sentence")
    for m in re.finditer(rf"({NAME}) (?:ejerce el control|posee|es titular|cuenta con).{{0,230}}?(\d{{1,3}}(?:[.,]\d+)?)\s*%",flat):
        if clean(m.group(1)) and clean(m.group(1)).upper() in out: out[clean(m.group(1)).upper()]["pct"]=out[clean(m.group(1)).upper()]["pct"] or float(m.group(2).replace(",","."))
    for i,l in enumerate(L):   # "1. Name, con clave ..., por: ... posee el 98% del capital"
        m=re.match(rf"^\d\.\s+({NAME}),",l)
        if m and re.search(r"(?i)beneficiarios? controlador",t[:t.find(l)][-600:]):
            p=None
            for x in L[i+1:i+14]:
                if re.match(r"^\d\.\s",x): break
                if re.search(r"(?i)capital",x) and pct(x): p=pct(x); break
            add(m.group(1),p,"numbered")
    for i,l in enumerate(L):   # "• Name, con RFC ..., quien ostenta dicho carácter en virtud de poseer participación accionaria del 33.33%"
        m=re.match(rf"^[•▪*-]\s*({NAME}), con RFC",l)
        if m:
            p=None
            for x in L[i:i+4]:
                if x is not l and re.match(r"^[•▪*-]\s",x): break
                if re.search(r"(?i)participaci|capital|acciones|voto",x) and pct(x): p=pct(x); break
            add(m.group(1),p,"numbered")
    if not out:   # "los C.C. A con Registro Federal ..., y B con Registro Federal ..., se identifican como Beneficiarios Controladores"
        for m in re.finditer(r"(?i)\bse identifican? como beneficiarios? controlador",flat):
            seg=flat[max(0,m.start()-1100):m.start()]; k=max(seg.rfind(" los accionistas "),seg.rfind(" los socios "),seg.rfind(" el accionista "),seg.rfind(" el socio "))
            if k>=0:
                for n in re.finditer(rf"({NAME}),? con (?:Registro Federal|R\.?F\.?C)",seg[k:]): add(re.sub(r"^(?:Los |C\.?\s*C\.?\s*)+","",n.group(1)),None,"sentence")
    if not out:   # no name in the words: a shareholder table inside the notice, one row a holder ("SOCIO ... %"). Only holders of 25% or more, the law's own line for control through votes
        for i, l in enumerate(L):
            m = re.match(rf"^[|\[\s\d.]*({NAME})\s+[|\[]?\s*(?:[\d.,$ |]+\s+)?(\d{{1,3}}(?:[.,]\d+)?)\s*%", l)
            if not m or not any(re.search(r"(?i)\b(socios?|accionistas?)\b", x) for x in L[max(0, i - 10):i]): continue
            p = float(m.group(2).replace(",", "."))
            if 25 <= p <= 100: add(m.group(1), p, "table")
    return list(out.values())

def learn(pdf):   # everything kept from one slip
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf); f.flush(); s = seal(f.name)
        if not s or s["typ"] != KIND: return {"kind": "other"}
        if not re.match(r"^[A-ZÑ&]{3}\d{6}[A-Z0-9]{3}$", s["rfc"]): return {"kind": "no company number"}   # twelve characters: a company's number, never a person's
        return {"rfc": s["rfc"], "owners": owners(body(f.name)[0])}
def load():
    d = store.get(STATE); return [json.loads(l) for l in gzip.decompress(d).decode().split("\n") if l] if d else []
def save(R): store.put(STATE, gzip.compress(("\n".join(json.dumps(r, ensure_ascii=False) for r in R) + "\n").encode()))
def read(minutes):
    R = load(); have = {r["no"] for r in R}; end = time.time() + minutes * 60; last = 0; new = 0; fails = 0; st = collections.Counter()
    while fails < 12:
        try:
            s = S(); t = ask(s); rw, n = rows(t); rw = [(r[0], r[1]) for r in rw]; first = 0; vs = None; print("notices listed", n, "already learned", len(have), flush=True)
            while first < n:
                if first:
                    x, v = page(s, t, first); rw = prow(x); vs = v or vs
                    if not rw: raise RuntimeError(f"no rows at {first}")
                for i, c in rw:
                    if c[3] in have: continue
                    if KNAME not in c[1]: st["listed under another kind"] += 1; continue   # a download is scarce: never spent on another kind of notice
                    if time.time() > end - PACE: raise TimeoutError
                    u, d, f = fields(t, "j_idt9"); k = f"tabla:{i}:j_idt37"; d[k] = k; d.update({"tipoPublicacionesGB": KIND, "calendar1": "", "calendar2": ""})
                    if vs: d["jakarta.faces.ViewState"] = vs
                    x = s.go(B + u, d).decode("utf8", "replace"); m = re.search(r"ServletMain\?id_pub=(\d+)", x)
                    if not m: st["no slip"] += 1; continue
                    w = last + PACE - time.time()
                    if w > 0: time.sleep(w)
                    last = time.time(); y = s.go(B + "/PSM/ServletMain?id_pub=" + m.group(1))
                    if y[:4] != b"%PDF": raise RuntimeError("not a slip")
                    k = learn(y); R.append({"id": m.group(1), "no": c[3], "on": c[4], "co": c[0], "v": READER, **k}); have.add(c[3]); new += 1; st["read" if k.get("owners") else "left unread" if "rfc" in k else k["kind"]] += 1
                    if new % 25 == 0: save(R); print("learned", new, dict(st), flush=True)
                first += 20
            again = {r["no"] for r in R if "rfc" in r and not r.get("owners") and r.get("v", 1) < READER}
            if again: print("left unread by an older reader, opened once more", len(again), flush=True); R = [r for r in R if r["no"] not in again]; have -= again; continue
            save(R); print("DONE", len(R), dict(st), flush=True); return
        except TimeoutError: break
        except urllib.error.HTTPError as e: fails += 1; print("again", e.code, flush=True); time.sleep(1200 if e.code == 429 else 60); last = time.time()
        except Exception as e: fails += 1; print("again", type(e).__name__, str(e)[:100], flush=True); time.sleep(min(300, 20 * fails))
    save(R); print("MORE", len(R), "new this run", new, dict(st), flush=True)
def build():
    W = Writer("mx-psm-v1", ["entities", "ids", "links"]); st = collections.Counter(); day = time.strftime("%Y-%m-%d"); seen = set()
    whole = collections.defaultdict(set)   # the national business directory's companies by whole legal name, legal form included: one company there of exactly that name is the same company
    for i in range(NS):
        d = store.get(f"src/graph/mx-v1/entities/{i:03d}.jl.gz")
        for l in gzip.decompress(d).decode().split("\n") if d else []:
            if '"MX-RS:' in l: e = json.loads(l); whole["".join(norm(e.get("name")))].add(e["bid"])
    for r in load():
        if r["no"] in seen: continue
        seen.add(r["no"]); st["notices"] += 1
        if not r.get("owners"): st["left unread or another kind"] += 1; continue
        d, m, y = r["on"].split("/"); cb = company_bid("MX-RFC", r["rfc"]); url = f"https://psm.economia.gob.mx/PSM/ServletMain?id_pub={r['id']}"
        W.put("entities", cb, {"bid": cb, "kind": "company", "name": r["co"].strip(' "'), "ids": [f"MX-RFC:{r['rfc']}"], "country": "MX", "ev": {"src": "mx-psm", "seen": day, "url": url}})
        W.put("ids", cb, {"id": f"MX-RFC:{r['rfc']}", "bid": cb, "method": "official_id"}); st["companies"] += 1
        T = whole.get("".join(norm(r["co"]))) if len(r["co"]) < 62 else None   # the notice system cuts a long name off
        if T and len(T) == 1: k = {"from": cb, "to": next(iter(T)), "type": "same_as", "method": "country+unique_legal_name", "basis": "buckingham_infers", "conf": 0.9, "ev": {"src": "buckingham-resolver", "seen": day}}; W.put("links", cb, k); W.put("links", k["to"], k); st["joined to the business directory"] += 1
        for o in r["owners"]:
            nm = " ".join(w.capitalize() if w.isupper() else w for w in o["name"].split()); pb = person_bid(f"MX-PSM-LOCAL:{r['rfc']}|{' '.join(norm(nm))}")
            W.put("entities", pb, {"bid": pb, "kind": "person", "name": nm, "country": "MX", "method": "unresolved_local"})
            k = {"from": pb, "to": cb, "type": "beneficial_owner_of", "from_date": f"{y}-{m}-{d}", "status": "active", "basis": "source_states", **({"share_pct": o["pct"]} if o.get("pct") else {}),
                 "said": f"Named by the company as its controlling beneficial owner in notice {r['no']}, published {int(d)} {MONTH[int(m) - 1]} {y}" + (f": {o['pct']:g}% of the capital" if o.get("pct") else ""),
                 "conf": 0.9 if o["by"] in ("form", "numbered") else 0.8, "method": "unresolved_local", "ev": {"src": "mx-psm", "seen": day, "url": url, "record": r["no"]}}
            W.put("links", pb, k); W.put("links", cb, k); st["beneficial_owner_of"] += 1; st["with a percentage"] += bool(o.get("pct"))
    W.close(dict(st)); print(dict(st), flush=True)
if __name__ == "__main__":
    read(float(sys.argv[2])) if sys.argv[1] == "read" else build()
