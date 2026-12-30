"""Identity of foreign company owners named in ownership registers. The filer types the registration number by hand, so it can be
junk ("N/A", "Delaware", ".") or repeat across courts and states (a German HRB number). A record is therefore country + usable
number + first distinctive name word; without a usable number it is country + name. Different companies are never folded together."""
import gzip, json, re, collections
from core import store, NS, company_bid, norm
from resolve_keys import SUF
def num(x): return re.sub(r"[^A-Z0-9]", "", str(x or "").upper()).lstrip("0")
def usable(x): n = num(x); return len(n) >= 4 and sum(ch.isdigit() for ch in n) >= 3
def word(name): return next((w for w in norm(name) if w not in SUF), "")
def bid(c, reg, name):
    if usable(reg): return company_bid("FOREIGN-REG2", f"{c}|{num(reg)}|{word(name)}"), "country+reg_no"
    return company_bid("FOREIGN-NAME", f"{c or 'ZZ'}|{' '.join(norm(name))}"), "country+name"
def keys(c, n):   # how one number may be written on either side
    out = {n}
    if c in ("AT", "NL") and re.match(r"(FN|KVK)0*\d", n): out.add(re.sub(r"^(FN|KVK)0*", "", n))   # "FN 88212 z", "KvK 24168970"
    if c == "BR" and len(n) >= 12: out.add(n.zfill(14)[:8].lstrip("0"))      # branch number -> company root
    if c == "JP" and len(n) == 13: out.add(n[1:].lstrip("0"))                # 13-digit corporate number = check digit + registry number
    if c == "IN" and re.fullmatch(r"[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}", n): out.add("IN" + n[6:12] + n[15:])   # an Indian number changes its first letters when a company lists, changes trade or class: state, year and running number stay
    if c == "CO" and re.fullmatch(r"\d{9,10}", n) and co_check(n): out.add(n[:-1])   # a Colombian tax number is often written with its check digit at the end; it is taken off only where it is the right digit
    return out
def co_check(n):   # the Colombian tax office's check digit
    w = (3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71); r = sum(int(d) * w[i] for i, d in enumerate(reversed(n[:-1]))) % 11
    return int(n[-1]) == (r if r < 2 else 11 - r)
def index(builds=("uk-v1", "ee-v1", "cz-v1", "ru-v1", "live-v1")):
    ix = collections.defaultdict(dict)
    for b in builds:
        for i in range(NS):
            d = store.get(f"src/graph/{b}/entities/{i:03d}.jl.gz")
            for line in gzip.decompress(d).decode().split("\n") if d else []:
                if '"country+reg_no"' not in line: continue
                e = json.loads(line)
                if e.get("identity") != "unresolved" or not usable(e.get("reg_no")): continue
                for k in keys(e.get("country"), num(e["reg_no"])): ix[(e.get("country"), k)][e["bid"]] = word(e.get("name"))
    print("foreign owners with usable numbers", len(ix), flush=True)
    return ix
def jp_check(n): return 9 - sum(int(d) * (1 if i % 2 == 0 else 2) for i, d in enumerate(reversed(n))) % 9   # the National Tax Agency's published rule
def national(c, n):   # the register's own identifier, written the way the register writes it
    n = re.sub(r"[^A-Z0-9]", "", (n or "").upper()); n = n[2:] if n[:2] == c and len(n) > 6 else n
    if not n: return None
    if c == "FR" and re.match(r"\d{14}$", n): return "FR-SIREN:" + n[:9]
    if c == "FR" and re.match(r"\d{11}$", n): return "FR-SIREN:" + n[2:]
    if c == "FR" and re.match(r"\d{9}$", n): return "FR-SIREN:" + n
    if c in ("GB", "UK") and re.match(r"(\d{6,8}|(SC|NI|OC)\d{6})$", n): return "GB-CH:" + n.zfill(8)
    if c in ("SK", "CZ") and re.match(r"\d{6,8}$", n): return f"{c}-ICO:" + n.zfill(8)
    if c == "NO" and re.match(r"\d{9}", n): return "NO-ORG:" + n[:9]
    if c == "FI" and re.match(r"\d{7,8}$", n): n = n.zfill(8); return f"FI-YTUNNUS:{n[:7]}-{n[7]}"
    if c == "SE" and re.match(r"(16)?\d{10}$", n): return "SE-ORGNR:" + n[-10:]
    if c == "DK" and re.match(r"\d{8}$", n): return "DK-CVR:" + n
    if c == "EE" and re.match(r"\d{8}$", n): return "EE-REG:" + n
    if c == "LV" and re.match(r"\d{11}$", n): return "LV-REG:" + n
    if c == "CH" and re.match(r"(CHE)?\d{9}$", n): return "CH-UID:CHE" + n[-9:]
    if c == "IE" and re.match(r"\d{5,6}$", n): return "IE-CRO:" + n
    if c == "IN" and re.fullmatch(r"[LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6}", n): return "IN-CIN:" + n
    if c == "IN" and re.fullmatch(r"[A-Z]{3}-?\d{4}", n): return f"IN-LLPIN:{n[:3]}-{n[-4:]}"   # a limited liability partnership
    if c == "AU" and re.match(r"\d{11}$", n): return "AU-ABN:" + n
    if c == "RO" and re.match(r"\d{4,10}$", n): return "RO-CUI:" + n.lstrip("0")
    if c == "PL" and re.match(r"0000\d{6}$", n): return "PL-KRS:" + n
    if c == "PL" and re.match(r"\d{10}$", n): return "PL-NIP:" + n
    if c == "PL" and re.match(r"(\d{9}|\d{14})$", n): return "PL-REGON:" + n[:9]
    if c == "CY" and re.match(r"(HE|C)?\d{3,7}$", n): return "CY-HE:" + re.sub(r"^(HE|C)", "", n)
    if c == "SI" and re.match(r"\d{7}(000)?$", n): return "SI-MAT:" + n[:7]
    if c == "UA" and re.match(r"\d{8}$", n): return "UA-EDR:" + n
    if c == "MD" and re.match(r"1\d{12}$", n): return "MD-IDNO:" + n
    if c == "EC" and re.match(r"\d{13}$", n): return "EC-RUC:" + n
    if c == "GE" and re.match(r"\d{9}$", n): return "GE-ID:" + n
    if c == "LT" and re.match(r"\d{7,9}$", n): return "LT-REG:" + n
    if c == "KR" and re.match(r"\d{10}$", n): return "KR-BRN:" + n
    if c == "MN" and re.match(r"\d{7}$", n): return "MN-REG:" + n
    if c == "DO" and re.match(r"[1-4]\d{8}$", n): return "DO-RNC:" + n
    if c == "PY" and re.match(r"8\d{7}\d?$", n): return "PY-RUC:" + n[:8]
    if c == "SG" and re.match(r"(\d{8,9}[A-Z]|[TSR]\d{2}[A-Z]{2}\d{4}[A-Z])$", n): return "SG-UEN:" + n
    if c == "IL" and re.match(r"5\d{8}$", n): return "IL-RC:" + n
    if c == "TW" and re.match(r"\d{8}$", n): return "TW-BAN:" + n
    if c == "PE" and re.match(r"20\d{9}$", n): return "PE-RUC:" + n
    if c == "CL" and re.match(r"[5-9]\d{7}[0-9K]$", n): return f"CL-RUT:{n[:-1]}-{n[-1]}"
    if c == "AR" and re.match(r"3\d{10}$", n): return "AR-CUIT:" + n
    if c == "CO" and re.match(r"[89]\d{8,9}$", n): return "CO-NIT:" + n[:9]
    if c == "BR" and re.match(r"\d{14}$", n): return "BR-CNPJ:" + n[:8]
    if c == "JP" and re.match(r"\d{13}$", n): return "JP-CN:" + n
    if c == "JP" and re.match(r"\d{12}$", n): return f"JP-CN:{jp_check(n)}{n}"   # the registry's own twelve digits; the corporate number is the same with a check digit in front
    if c == "RU" and re.match(r"[15]\d{12}$", n): return "RU-OGRN:" + n
    if c == "RU" and re.match(r"\d{10}$", n): return "RU-INN:" + n
    if c == "BG" and re.match(r"\d{9}(\d{4})?$", n): return "BG-EIK:" + n[:9]
    if c == "KZ" and re.match(r"\d{12}$", n): return "KZ-BIN:" + n
    if c == "HK" and re.match(r"0{1,4}\d{4,7}$", n) and n.startswith("000"): return "HK-CR:" + n.lstrip("0").zfill(7)   # the companies registry's own number, filled up with noughts
    if c == "HK" and re.match(r"\d{8}(000\d{8}|000)?$", n): return "HK-BR:" + n[:8]   # the business registration number, with or without its branch part
    if c == "HK" and re.match(r"(CR)?\d{4,7}$", n): return "HK-CR:" + re.sub(r"^CR", "", n).zfill(7)
    return None
