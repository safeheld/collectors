"""English job titles to the house roles. "Director" means a board seat only where the title says no more than that: "Director, Government Relations" is a staff post and stays an officer."""
import re
POST = [(r"(?:president|chair\w*|founder).{0,8}(?:ceo|chief exec)|(?:ceo|chief exec\w*(?: officer)?).{0,8}(?:president|chair)|pres\W+ceo", "President and chief executive"), (r"\bceo\b|chief exec", "Chief executive"), (r"vice[- ]?pres|\be?s?vp\b|\bavp\b|vice[- ]?chair", "Vice-president"),
        (r"executive director", "Executive director"), (r"managing director", "Managing director"), (r"\bcfo\b|chief financial", "Chief financial officer"), (r"\bcoo\b|chief operating", "Chief operating officer"), (r"president", "President"), (r"chair", "Chairman"), (r"managing partner", "Managing partner"),
        (r"general counsel|chief legal", "General counsel"), (r"^general manager|& general manager$", "General manager"), (r"\bowner\b|proprietor", "Owner"), (r"founder", "Founder"), (r"^(?:senior |general |founding )?partner$|^principal\b", "Partner or principal"), (r"^(?:corporate )?(?:secretary|treasurer)\b", "Secretary or treasurer"), (r"^(?:board |company )?director$|board member", "Director")]
def role(t, other="Senior officer"):
    t = " ".join(t.lower().split()); return next((e for p, e in POST if re.search(p, t)), other)
