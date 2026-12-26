"""mastr-v1: German companies as they are named TODAY, with register court, register number and VAT number, from the Federal Network Agency's register of everyone who owns or runs a power or gas installation or trades energy (Marktstammdatenregister).
Our own German register copy (de-v1) stops in 2017 to 2019; this one is renewed every day. Licence: Datenlizenz Deutschland, Namensnennung, 2.0 (business use and passing on allowed, source named), stated on
https://www.marktstammdatenregister.de/MaStR/Datendownload. The daily file is 3.3 GB: only the members that hold the parties are read, by byte range, about 180 MB. It names no directors.
Kept: name, legal form, court and number, VAT number, town, postcode, state, website, trade, small or not, day it registered. Not kept: private people (the file does not name them), street, telephone, e-mail, and one-person firms (e.K.).
Same identity as de-v1 where court and number are given (DE-HR). Prints counts only.   Usage: build_mastr.py [test] [how many of the party files to read, for a trial]"""
import os, sys, collections, re, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from readkit import *
import io, zipfile
PAGE = "https://www.marktstammdatenregister.de/MaStR/Datendownload"; st = collections.Counter(); by = collections.Counter(); N = next((int(a) for a in ARGS if a.isdigit()), None)
class Remote(io.RawIOBase):   # a zip on the web, read by byte ranges
    def __init__(s, u):
        s.u, s.p, s.c = u, 0, {}
        for t in range(8):
            h = subprocess.run(["curl", "-sSLI", "-m", "60", "-A", UA, u], capture_output=True, text=True).stdout.lower(); n = re.findall(r"content-length: (\d+)", h)
            if n: s.n = int(n[-1]); return
            time.sleep(10)
        raise SystemExit("the file cannot be reached: nothing written")
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.p
    def seek(s, o, w=0): s.p = o if w == 0 else s.p + o if w == 1 else s.n + o; return s.p
    def readinto(s, b):
        if s.p >= s.n: return 0
        k = s.p >> 22
        if k not in s.c:
            if len(s.c) > 3: s.c.pop(next(iter(s.c)))
            for t in range(6):
                r = subprocess.run(["curl", "-sSL", "--fail", "-m", "300", "-A", UA, "-r", f"{k << 22}-{min(s.n, (k + 1) << 22) - 1}", s.u], capture_output=True)
                if r.returncode == 0 and len(r.stdout) == min(s.n, (k + 1) << 22) - (k << 22): break
                time.sleep(5 * (t + 1))
            else: raise SystemExit("the file broke off: nothing written")
            s.c[k] = r.stdout
        o = s.p - (k << 22); d = s.c[k][o:o + len(b)]; b[:len(d)] = d; s.p += len(d); return len(d)
page = curl(PAGE).decode("utf-8", "replace"); U = max(re.findall(r'https://download[^"]+/Gesamtdatenexport_\d{8}_[\d.]+\.zip', page), key=lambda u: re.search(r"_(\d{8})_", u)[1]); d8 = re.search(r"_(\d{8})_", U).group(1); as_of = f"{d8[:4]}-{d8[4:6]}-{d8[6:]}"
if "Datenlizenz Deutschland" not in page: raise SystemExit("the licence line is gone: nothing written")
Z = zipfile.ZipFile(io.BufferedReader(Remote(U), 1 << 20)); CAT = {k: html.unescape(html.unescape(v)) for k, v in re.findall(r"<Id>(\d+)</Id><Wert>([^<]*)</Wert>", Z.read("Katalogwerte.xml").decode("utf-16"))}
F = sorted((i for i in Z.infolist() if re.match(r"Marktakteure_\d+\.xml", i.filename)), key=lambda i: int(re.search(r"\d+", i.filename)[0])); print("as of", as_of, "party files", len(F), flush=True); F = F[::max(1, len(F) // N)][:N] if N else F
if len(F) < 5 and not N: raise SystemExit("the party files are missing: nothing written")
W = writer("mastr-v1"); seen = set(); SOLE = re.compile(r"\bE\.? ?K(FM|FR|FFR)?\.?(\s*[,(]|$)|EINGETRAGENER? KAUF|EINZELUNTERNEHM", re.I); val = lambda r, k: html.unescape((re.search(f"<{k}>([^<]*)<", r) or [0, ""])[1]).strip()
def records(i):
    f, tail = io.TextIOWrapper(Z.open(i), "utf-16"), ""
    while True:
        x = f.read(1 << 21)
        if not x: break
        P = (tail + x).split("</Marktakteur>"); tail = P.pop(); yield from P
for i in F:
    for r in records(i):
        st["parties"] += 1
        if "<Firmenname>" not in r: st["private people, not named by the file"] += 1; continue
        nm = clean(val(r, "Firmenname")); form = CAT.get(val(r, "Rechtsform"), "") or val(r, "SonstigeRechtsform"); land = CAT.get(val(r, "Land"), ""); num, pre = re.sub(r"\D", "", val(r, "Registernummer")).lstrip("0"), CAT.get(val(r, "RegisternummerPraefix"), val(r, "RegisternummerPraefix")); court = clean(re.sub(r"^(Amtsgericht|AG)\s+", "", CAT.get(val(r, "Registergericht"), "")))
        if len(nm) < 3: continue
        if SOLE.search(nm) or re.search(r"Einzelunternehm|Kaufm|Kauffrau|e\.\s?K", form): st["one-person firms left out"] += 1; continue
        if land and land != "Deutschland": st["foreign"] += 1; continue
        st["companies and bodies"] += 1; by[form or "not stated"] += 1
        if not (num and court and pre in ("HRB", "HRA", "GnR", "VR", "PR", "GsR")): st["no court number: left out"] += 1; continue
        n0 = f"{court} {pre} {num}"; b = company_bid("DE-HR", n0)
        if b in seen: st["second entry of one company"] += 1; continue
        seen.add(b); vat = re.sub(r"\W", "", val(r, "Umsatzsteueridentifikationsnummer")).upper(); web = re.sub(r"^(https?://)?(www\.)?", "", val(r, "Webseite").lower()).split("/")[0]
        W.put("entities", b, no({"bid": b, "kind": "company", "name": nm, "ids": [f"DE-HR:{n0}"] + ([f"DE-VAT:{vat}"] if re.fullmatch(r"DE\d{9}", vat) else []), "country": "DE", "legal_form": form or None, "status": f"Registered, as stated to the Federal Network Agency on {as_of}", "status_as_of": as_of, "city": val(r, "Ort") or None, "postcode": val(r, "Postleitzahl") or None, "region": CAT.get(val(r, "Bundesland")),
            "activity": CAT.get(val(r, "HauptwirtdschaftszweigAbteilung")), "website": web if re.fullmatch(r"[\w.-]+\.[a-z]{2,}", web) else None, "founded_activity": val(r, "Taetigkeitsbeginn") or None, "ev": {"src": "de-bnetza-mastr", "as_of": as_of, "seen": DAY, "url": "https://www.marktstammdatenregister.de/MaStR/Akteur/Marktakteur/IndexOeffentlich", "id": val(r, "MastrNummer")}}))
        W.put("ids", b, {"id": f"DE-HR:{n0}", "bid": b, "method": "official_id"}); st["companies with court and number"] += 1; st["with a VAT number"] += bool(re.fullmatch(r"DE\d{9}", vat)); st["with a website"] += bool(web)
    print(i.filename, dict(st)["companies with court and number"], flush=True)
print("legal forms", by.most_common(12), flush=True)
if not TEST and (N or st["companies with court and number"] < 100_000): raise SystemExit(f"a trial, or too few: {dict(st)}: nothing written")
W.close({**dict(st), "as_of": as_of})
