"""Shared by the readers of foreign factories and their importers: country names in Portuguese and Chinese, one record for each factory, one link for each importer and factory. Everything else is readkit.py."""
import os, sys, re, unicodedata, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readkit import *; from foreign import bid as foreign_bid; from firmname import firm; import supply_shape
plain = lambda x: re.sub(r"[^A-Z ]+", " ", unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().upper())
PT = {k: v for k, v in (x.split("=") for x in ("ALEMANHA=DE|ANGOLA=AO|ARGENTINA=AR|ARGELIA=DZ|ARMENIA=AM|AUSTRALIA=AU|AUSTRIA=AT|BANGLADESH=BD|BARBADOS=BB|BELARUS=BY|BIELORRUSSIA=BY|BELGICA=BE|BOLIVIA=BO|BOSNIA HERZEGOVINA=BA|BULGARIA=BG|CABO VERDE=CV|CAMBOJA=KH|CANADA=CA|CATAR=QA|CHILE=CL|CHINA=CN|CHIPRE=CY|COLOMBIA=CO|COREIA DO SUL=KR|COREIA=KR|COREIA DO SUL REPUBLICA DA=KR|"
    "COSTA RICA=CR|CROACIA=HR|CUBA=CU|DINAMARCA=DK|DOMINICANA=DO|EGITO=EG|EL SALVADOR=SV|EMIRADOS ARABES UNIDOS=AE|EQUADOR=EC|ESLOVACA=SK|REPUBLICA ESLOVACA=SK|ESLOVAQUIA=SK|ESLOVENIA=SI|ESPANHA=ES|ESTADOS UNIDOS=US|ESTADOS UNIDOS DA AMERICA=US|ESTONIA=EE|FAROE ILHAS=FO|FILIPINAS=PH|FINLANDIA=FI|FRANCA=FR|GEORGIA=GE|GRECIA=GR|GROENLANDIA=GL|GUATEMALA=GT|HOLANDA=NL|"
    "HOLANDA PAISES BAIXOS=NL|PAISES BAIXOS HOLANDA=NL|PAISES BAIXOS=NL|HONDURAS=HN|HONG KONG=HK|HONGKONG=HK|HUNGRIA=HU|ILHAS VIRGENS BRITANICAS=VG|INDIA=IN|INDONESIA=ID|INGLATERRA REINO UNIDO=GB|INGLATERRA=GB|IRLANDA=IE|IRLANDA DO NORTE REINO UNIDO=GB|IRA=IR|ISLANDIA=IS|ISRAEL=IL|ITALIA=IT|JAPAO=JP|JORDANIA=JO|LATVIA=LV|LETONIA=LV|LIBANO=LB|LIECHTENSTEIN=LI|LITUANIA=LT|"
    "LUXEMBURGO=LU|MALASIA=MY|MALTA=MT|MAN ILHA=IM|MARROCOS=MA|MAURICIO=MU|MAURITANIA=MR|MEXICO=MX|MOLDOVA=MD|MONACO=MC|NICARAGUA=NI|NIGERIA=NG|NAMIBIA=NA|MOCAMBIQUE=MZ|SENEGAL=SN|NORUEGA=NO|NOVA ZELANDIA=NZ|OMA=OM|PANAMA=PA|PAQUISTAO=PK|PARAGUAI=PY|PERU=PE|POLONIA=PL|PORTO RICO=PR|PORTO RICO ESTADOS UNIDOS=PR|PORTUGAL=PT|QUENIA=KE|REINO UNIDO=GB|"
    "REINO UNIDO DE GRA BRETANHA E IRLANDA DO NORTE=GB|UNITED KINGDOM REGION=GB|UNITED KINGDOM NON METROPOLITAN REGION=GB|REPUBLICA CHECA=CZ|TCHECA=CZ|TCHECA REPUBLICA=CZ|ROMENIA=RO|RUSSIA=RU|RUSSIA FEDERACAO RUSSA=RU|SAN MARINO=SM|SERVIA=RS|CINGAPURA=SG|SINGAPURA=SG|SRI LANKA=LK|SUECIA=SE|SUICA=CH|TAILANDIA=TH|TAIWAN=TW|TAIWAN ILHA FORMOSA=TW|TUNISIA=TN|"
    "TURQUIA=TR|UCRANIA=UA|URUGUAI=UY|VENEZUELA=VE|VIETNA=VN|VIETNAME=VN|AFRICA DO SUL=ZA|ARABIA SAUDITA=SA|KUWEIT=KW|MACEDONIA=MK|MACAU=MO|GRA BRETANHA=GB|IRLANDA DO NORTE=GB|JAMAICA=JM|REPUBLICA DOMINICANA=DO|COREIA DO NORTE=KP").split("|"))}
def pt(x):   # "CHINA, REPÚBLICA POPULAR" and "China" are CN
    a = clean(plain(x)); b = clean(re.sub(r"\b(REPUBLICA|REINO|FEDERACAO|POPULAR|DA|DE)\b", " ", clean(plain(str(x or "").split(",")[0])))); return PT.get(a) or PT.get(clean(plain(str(x or "").split(",")[0]))) or PT.get(b)
JUNK = re.compile(r"^(N A|NA|NAO|NONE|NULL|UNKNOWN|VARIOS|DIVERSOS|SEE|SAME AS|MESMO|O MESMO|IDEM|XX+|TBA|NIL|NOT APPLICABLE|NAO INFORMADO)\b")
def usable(nm): return 3 <= len(nm) <= 160 and bool(re.search(r"[^\W\d_]{2}", nm)) and not JUNK.search(" ".join(norm(nm)))
def tidy(nm): return clean(re.sub(r"\s+([,.;)])", r"\1", clean(nm).strip(" .;,-/*\"'"))).strip(" ,;-")
def place(c, nm):   # one record for a factory: its country and its name as published; a name in Chinese script is keyed exactly as in build_pdlorg.py, so the two meet
    if re.search(r"[\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]", nm) or len("".join(norm(nm))) < 3: return company_bid("FOREIGN-NAME", f"{c or 'ZZ'}|" + re.sub(r"\W+", "", nm.casefold()))
    return foreign_bid(c, None, nm)[0]
def day(x):   # 20/02/2002 (day first), 2002/02/20, 20020220, 2002-02-20
    x = clean(x); m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", x)
    if m: a, b, y = map(int, m.groups()); return f"{y}-{b:02d}-{a:02d}" if b <= 12 and a <= 31 and 1900 < y < 2100 else None
    m = re.match(r"(\d{4})[-/]?(\d\d)[-/]?(\d\d)", x); return "-".join(m.groups()) if m and "1900" < m.group(1) < "2100" and "01" <= m.group(2) <= "12" and "01" <= m.group(3) <= "31" else None
class Pairs:   # approvals added up for each importer and factory
    def __init__(self): self.d = {}
    def add(self, a, b, what=None, on=None, live=None, n=1):
        q = self.d.setdefault((a, b), {"n": 0, "a": None, "z": None, "live": 0, "w": collections.Counter()}); q["n"] += n; q["live"] += bool(live)
        if on: q["a"] = min(q["a"] or on, on); q["z"] = max(q["z"] or on, on)
        if what: q["w"][clean(what)[:90]] += n
