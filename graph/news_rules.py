"""Which headlines are adverse, and of what kind. Input is an upper-case, accent-free headline (core.norm words joined by spaces).
Only a company named in the headline itself can carry a risk event; the matched words are kept as the evidence."""
import re
NOISE = re.compile(r"\b(LOST MONEY ON|JOIN CLASS ACTION|INVESTOR UPDATE|DEADLINE APPROACHING|(ADVISES|URGES|INVITES|REMINDS) (\w+ ){1,6}INVESTORS|INVESTORS TO INQUIRE|SECURITIES FRAUD INVESTIGATION|SECURITIES (FRAUD )?CLASS ACTION (RELATED|ALERT|LAWSUIT FILED)|INVESTORS? (HAVE|HAS) OPPORTUNITY|CLASS ACTION SUIT SEEKING|RIGHTS LAW FIRM|CLAIMS ON BEHALF OF|INVESTIGATING (POTENTIAL )?CLAIMS|LOSS ALERT|SHAREHOLDER (ALERT|INVESTIGATION|NOTICE)|SUEWALLST|LLP PROBES|INVESTORS CLASS ACTION|INVESTOR ALERT|INVESTOR NOTICE|LAW FIRM|LAW OFFICES|REMINDS (INVESTORS|SHAREHOLDERS)|ENCOURAGES \w+( \w+){0,4} INVESTORS|CLASS ACTION (DEADLINE|REMINDER)|DEADLINE (ALERT|REMINDER)|LEAD PLAINTIFF|LLP (URGES|REMINDS|ANNOUNCES|INVESTIGATES)|(SHAREHOLDERS|INVESTORS|STOCKHOLDERS) WHO (LOST|SUFFERED)|CONTACT THE FIRM|SUBSTANTIAL LOSSES|ROBBINS|ROSEN|POMERANTZ|HAGENS BERMAN|BRONSTEIN|LEVI KORSINSKY|FARUQI|GLANCY|KESSLER TOPAZ)\b")
# the company is warning about, fighting or helping victims of fraud, not accused of it
HELPER = re.compile(r"\b(WARN(S|ED|ING|INGS)?|ALERTS?|BEWARE|PREVENT\w*|PROTECT\w*|TACKL\w*|COMBAT\w*|FIGHT\w*|CRACK(S|ING)? DOWN|DETECT\w*|STOPS?|STOPPED|AVOID|HELPS?|TIPS|HOW TO|AWARENESS|LAUNCH\w*|PARTNERS|DEFEN[CS]E\w*|DEFEND\w*|AGAINST|EASIER|RISE OF|IMPERSONAT\w*|POSING AS|ANTI (FRAUD|SCAM|MONEY|CORRUPTION|BRIBERY)|NAO CAIA|EVITE|CUIDADO)\b")
# an ordinary crime that happened at a shop, branch or car park of the company
PLACE = re.compile(r"\b(ARSON|FIRE THAT|GUNFIRE|MAN|WOMAN|MEN|WOMEN|TEEN|TEENS|SUSPECTS?|PAIR|DUO|SHOOTING|SHOT|ROBBERY|ROBBED|STABB\w*|SHOPLIFT\w*|POLICE SAY|PARKING LOT|CAR PARK|MURDER|THEFT)\b")
ACCUSED = re.compile(r"\b(WARNED BY|FAIL\w*|FINED|ACCUSED|CHARGED|LAPSES|BREACH(ES|ED)?|GUILTY|SETTLE\w*|PROBED?|INVESTIGAT\w*|PENALT(Y|IES)|ALLEG\w*|SUED|LAWSUIT|HIT BY|AFFECTED|EXPOSED|STOLEN|SUFFERS?)\b")
# a crash, an arrest or a fire at the company's premises, or a supplier's product recalled from its shelves, says nothing about the company
STREET = re.compile(r"\b(CRASH\w*|DEADLY|FATAL|KILLED|POLICE|SHERIFF|DEPUTIES|ARREST\w*|BRAWL|FIGHT|ASSAULT\w*|GUN\w*|KNIFE|FIRE|VEHICLE|PEDESTRIAN|TRUCK HITS|COUNTERFEIT (CARDS|BILLS|MONEY)|BOMB THREAT|EVACUAT\w*|KIDNAP\w*|MISSING|UNDERCOVER)\b")
RECALL = re.compile(r"\bRECALL\w*\b.*\bSOLD\b|\bSOLD\b.*\bRECALL\w*\b|\bRECALL\w* .*\b(FROM|AT) (STORES|SHELVES|SUPERMARKETS)\b")
RULES = {
  "financial_crime": r"FRAUD\w*|DEFRAUD\w*|LAUNDER\w*|BRIB\w*|CORRUPT\w*|EMBEZZL\w*|PONZI|SANCTIONS|TAX EVASION|TAX DODG\w*|INSIDER (TRADING|DEALING)|MARKET (ABUSE|MANIPULATION)|RATE RIGGING|SCAMS?|TERROR\w* FINANC\w*|CARTEL|FRAUDE\w*|BLANQUEO|LAVADO DE|LAVAGEM DE|BLANCHIMENT|CORRUPCAO|CORRUZIONE|RICICLAGGIO|GELDWASCHE|BETRUG\w*|KORRUPTION|BESTECHUNG\w*|SOBORNOS?|SUBORNO|PROPINA",
  "environment": r"OIL SPILLS?|CHEMICAL SPILLS?|SPILLED|SPILLAGE|POLLUT\w*|TOXIC|CONTAMINAT\w*|DEFOREST\w*|GREENWASH\w*|SEWAGE|ILLEGAL (LOGGING|MINING|DUMPING)|(EMISSIONS?|DIESEL) (CHEAT\w*|SCANDAL|FINES?)|DIESELGATE|CONTAMINACION|CONTAMINACAO|POLUICAO|INQUINAMENTO|DERRAME DE|DESMATAMENTO",
  "labour_and_human_rights": r"(ON|GO ON|WORKERS|STAFF|UNION|PILOTS|DRIVERS|CREW) STRIKE|STRIKE (ACTION|OVER|VOTE|BALLOT|THREAT)|WALKOUT|FORCED LABOU?R|CHILD LABOU?R|SLAVERY|SLAVE LABOU?R|HUMAN TRAFFICKING|SWEATSHOPS?|DISCRIMINAT\w*|HARASS\w*|UNPAID WAGES|UNFAIR DISMISSAL|WORKERS? (KILLED|DIES?|DEAD|INJURED|DEATHS?)|HUMAN RIGHTS (ABUSES?|VIOLATIONS?)|HUELGA|EN GREVE|EM GREVE|SCIOPERO|WARNSTREIK|TRABALHO ESCRAVO|TRABAJO (FORZOSO|INFANTIL)",
  "governance_and_legal": r"LAWSUITS?|SUED|SUES|SUING|CLASS ACTION|PROBE[SD]?|PROBING|INVESTIGAT\w*|FINED|FINES|FINE (OF|FOR|OVER)|(MILLION|BILLION|BN|M|CRORE|LAKH|RECORD|HEFTY|HUGE) FINE|PENALT(Y|IES)|ANTITRUST|ANTI TRUST|INDICT\w*|CHARGED (WITH|OVER)|PLEADS? GUILTY|FOUND GUILTY|CONVICTED|PROSECUT\w*|ARRESTED|RAID(ED|S)?|SCANDALS?|MISCONDUCT|MIS SELLING|MISLEAD\w*|MISLED|WHISTLEBLOWERS?|CENSURED|BANKRUPTCY|INSOLVENCY|INSOLVENT|(INTO|IN|ENTERS|FACES) (ADMINISTRATION|RECEIVERSHIP|LIQUIDATION)|RECALLS|RECALLED|LICEN[CS]E (REVOKED|SUSPENDED)|DEMANDA (CONTRA|COLECTIVA|JUDICIAL)|DEMANDAD[AO]|MULTA(DA|DO|S)?|INVESTIGACION|INVESTIGACAO|INVESTIGADA|AMENDE|POURSUIVIE?|KLAGE|BUSSGELD|ERMITTLUNGEN|INDAGINE|MULTATA|QUIEBRA|FAILLITE|INSOLVENZ|PLEITE|FALENCIA",
  "cyber_security": r"DATA (BREACH|LEAK)|HACKED|HACKERS?|RANSOMWARE|CYBER ?ATTACK\w*|CYBERATTACK\w*|CIBERATAQUE|CYBERANGRIFF",
}
RX = {c: re.compile(r"\b(" + p + r")\b") for c, p in RULES.items()}
def judge(t, name):
    """t: normalised headline; name: the company's words in it. Returns (categories, matched words); empty when not adverse to it."""
    if NOISE.search(t): return [], []
    if re.search(r"\b(FABRICAT\w*|FAKED?|FORGED?|IMPERSONAT\w*|COUNTERFEIT|BOGUS|PHON(E)?Y) (\w+ ){0,2}?" + re.escape(name) + r"\b", t): return [], []   # somebody forged the company's papers: it is the victim
    t = re.sub(r"\bNOT (AN? )?(ACTS? OF )?(FRAUD\w*|CORRUPT\w*|BRIBERY|GUILTY)\b", " ", t)
    who = re.match(r"(\w+ ){0,4}?(MAN|WOMAN|MEN|WOMEN|TEEN|TEENS|TEENAGER|SUSPECTS?|PAIR|DUO|COUPLE|MOTHER|FATHER|MOM|DAD|BOY|GIRL|SHOPPER|SHOPLIFTER|CUSTOMER)\b", t)
    if who and who.end() < t.find(name) and re.search(r"\b(AT|NEAR|OUTSIDE|INSIDE|BEHIND|FROM|IN|OF|AFTER) (\w+ ){0,4}?" + re.escape(name) + r"\b", t) and not re.search(r"\b(SUES|SUING|LAWSUIT|SUED|EMPLOYEES?|WORKERS?|EXECUTIVES?|CEO|DIRECTORS?|STAFF|BANKERS?|TRADERS?|MANAGERS?|EXEC)\b", t): return [], []   # a person on trial for something that happened at a shop
    if PLACE.search(t) and not re.search(r"\b(LAWSUIT|SUED|FINED|SETTLE\w*|PENALT\w*)\b", t) \
            and not re.search(re.escape(name) + r"( \w+){0,2} (PLEADS? GUILTY|CHARGED|CONVICTED|FACES|ADMITS)\b", t): return [], []
    at = re.search(r"\b(AT|NEAR|OUTSIDE|INSIDE|BEHIND|BY|IN|FROM) (\w+ ){0,4}?" + re.escape(name) + r"\b", t)
    if at and (STREET.search(t) or RECALL.search(t)) and not re.search(r"\b(LAWSUIT|SUED|FINED|SETTLE\w*|PENALT\w*|EMPLOYEES?|WORKERS?|EXECUTIVES?|CEO|DIRECTORS?|STAFF|BANKERS?|TRADERS?|OFFICES)\b", t): return [], []
    cats, words = [], []
    for c, rx in RX.items():
        m = [x.group(0) for x in rx.finditer(t)]
        if c in ("financial_crime", "cyber_security") and m and HELPER.search(t) and not ACCUSED.search(t): m = []
        if c == "governance_and_legal":   # the company bringing the case is not the accused
            m = [x for x in m if not (x in ("SUES", "SUING") and t.find(name) < t.find(x))]
            m = [x for x in m if not re.search(re.escape(name) + r"\b.*\bTO " + re.escape(x), t)]   # "X hires staff to probe AI threat"
        if m:   # the accusing word must stand near the company's name: a long headline can hold two unrelated things
            ws = [len(t[:x.start()].split()) for x in re.finditer(re.escape(name), t)]
            m = [x for x in m if any(abs(len(t[:y.start()].split()) - a) <= 10 for y in re.finditer(r"\b" + re.escape(x) + r"\b", t) for a in ws)] if ws else m
        if m: cats.append(c); words += m
    return cats, sorted(set(words))
