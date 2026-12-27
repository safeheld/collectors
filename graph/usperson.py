"""A clean person's name out of an American register's field, or nothing where the field holds a firm, an office or a remark. Used by the readers of agents and officers."""
from readkit import *
BAD = re.compile(r"\b(PLC|AGENTS?|AGENCY|REGISTERED|LAW|LEGAL|FIRM|OFFICES?|ATTORNEYS?|ACCOUNTING|TAX|CPAS?|REALTY|REAL|ESTATE|SECRETARY|STATE|DEPARTMENT|CENTER|INCORPORATORS?|INCORPORATING|FILINGS?|CORPORATE|BUSINESS|CONSULTING|CONSTRUCTION|HOMES?|HOUSE|THE|OF|AND|FOR|MINISTR(Y|IES)|SCHOOL|UNITED|STATES|RANCH|FARMS?|SHOP|STUDIO|SALON|DESIGNS?|MEDIA|LOGISTICS|TRUCKING|TRANSPORT|NONE|SAME|VACANT|UNKNOWN|RESIGNED|MANAGER|MEMBER|PRESIDENT|OWNER|DIRECTOR)\b")
def person(first, mid=None, last=None):   # a clean person's name, or nothing
    n = clean(" ".join(x for x in (first, mid, last) if x)); n = re.sub(r"(?i)^(c/o|attn:?|attention:?|%)\s*", "", n)
    if last is None and n.count(",") == 1 and not re.search(r"(?i),\s*(jr|sr|ii|iii|iv|esq|cpa|md|m\.d|phd|dds|attorney|president|member|manager|owner)\b\.?", n): n = person_name(n)
    n = clean(re.sub(r"(?i),?\s*\b(esq(uire)?|cpa|m\.?d\.?|ph\.?d\.?|dds|president|ceo|chairman|owner|member|manager|attorney at law|r\.a\.)\b\.?", " ", n)).strip(" ,.;:-'\""); w = norm(n)
    if not 2 <= len(w) <= 5 or re.search(r"[\d@&/#]", n) or is_org(n) or BAD.search(" ".join(w)) or len(w[-1]) < 2 or len(w[0]) < 1 or max(map(len, w)) < 3: return None
    return re.sub(r"\b(Ii|Iii|Iv)\b", lambda m: m[0].upper(), n.title()) if n.isupper() or n.islower() else n
