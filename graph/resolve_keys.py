"""Shared legal-name key: country + cleaned legal name without company-type words."""
from core import norm
SUF = {"LTD", "LIMITED", "INC", "LLC", "SA", "S", "A", "SAS", "SL", "GMBH", "BV", "CO", "CORP", "CORPORATION", "SRL", "SPA", "AG", "NV", "DE", "CV",
       "THE", "PLC", "LLP", "AB", "AS", "OY", "SARL", "LTDA", "PTY", "KG", "SE", "BVBA", "SPRL", "SOCIEDAD", "ANONIMA", "COMPANY", "INCORPORATED"}
def key(c, n):
    w = [x for x in norm(n) if x not in SUF]
    return f"{c}|{' '.join(w)}" if c and len(w) >= 1 and len(" ".join(w)) >= 4 else None
