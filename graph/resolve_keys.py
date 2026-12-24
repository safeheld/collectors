"""Shared legal-name key: country + cleaned legal name without company-type words."""
import re, unicodedata
from core import norm
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "SAS", "SL", "GMBH", "BV", "CO", "CORP", "CORPORATION", "SRL", "SPA", "AG", "NV", "DE", "CV",
       "THE", "PLC", "LLP", "AB", "AS", "OY", "SARL", "LTDA", "PTY", "KG", "SE", "BVBA", "SPRL", "SOCIEDAD", "ANONIMA", "COMPANY", "INCORPORATED"} | set(
       "SIA UAB OU AD EAD EOOD OOD DOO DOOEL KFT ZRT NYRT SPOL TOV TDV SHPS SHPK TOO MCHJ MMC PTE PVT SDN BHD LDA EIRL SCA SNC UG OHG APS EHF LP LLLP FZE FZCO DMCC WLL OYJ ASA PUBL AKTIEBOLAG AKTIEBOLAGET AKTIENGESELLSCHAFT AKTIESELSKAB SOCIETE ANONYME SPOLKA AKCYJNA "
       "GESELLSCHAFT MIT BESCHRANKTER HAFTUNG RESPONSABILIDAD LIMITADA SIMPLIFICADA SOCIETATEA SOCIETATE RASPUNDERE ACTIUNI TOVARYSTVO OBMEZHENOYU VIDPOVIDALNISTYU KORLATOLT FELELOSSEGU TARSASAG RESZVENYTARSASAG BESLOTEN VENNOOTSCHAP".split())
def other_script(n):
    return any(ch.isalpha() and ord(ch) > 0x24F and not 0x1E00 <= ord(ch) <= 0x1EFF for ch in unicodedata.normalize("NFKC", str(n or "")))
def key(c, n):
    if other_script(n): return None   # the Latin letters inside a Japanese, Greek or Cyrillic name are not the name
    w = [x for x in norm(n) if x not in SUF]
    return f"{c}|{' '.join(w)}" if c and len(w) >= 1 and len(" ".join(w)) >= 4 else None
def skey(c, n):   # a whole name in another script, legal form included, compared as written
    if not c or not other_script(n): return None
    x = re.sub(r"[\s・.,()«»\"'\-]", "", unicodedata.normalize("NFKC", str(n))).upper().replace("證", "証").replace("髙", "高")
    return f"{c}|={x}" if len(x) >= 6 else None
def tight(k):   # the same key without its spaces: how a company's name is written in its web address
    if not k or "|=" in k: return None
    c, w = k.split("|", 1); w = re.sub(r"( [A-Z]){1,3}$", "", w).replace(" ", ""); return f"{c}|~{w}" if len(w) >= 5 else None
def domain_key(c, d):   # airpowergroup.com in Italy: IT|~AIRPOWERGROUP
    lab = "".join(ch for ch in str(d or "").split(".")[0].upper() if ch.isalnum()); return f"{c}|~{lab}" if c and len(lab) >= 5 else None

def abroad(e):   # a register's record of a foreign company's branch (a Norwegian number for an Irish company): it repeats its head office's name and is no rival for it
    c = str(e.get("country") or "")[:2].upper(); at = {"US" if x.startswith("SEC-") else "GB" if x.startswith("UK-") else x[:2] for x in (str(i).partition(":")[0] for i in e.get("ids") or []) if re.match(r"[A-Z]{2,3}-", x)}
    if not c or not at or c in at or "LEI" in {str(i).partition(":")[0] for i in e["ids"]}: return 0
    return 2 if at == {"US"} and any(str(i).startswith("SEC-") for i in e["ids"]) else 1   # 2: a foreign company filing in the US, useful only where no home record is held
