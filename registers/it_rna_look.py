"""Looks, without keeping anything, whether Italy's register of state aid (https://www.rna.gov.it) answers here and what its open-data page offers. Prints addresses, sizes and page words only, never a line of a file."""
import html, re, subprocess
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def get(u, m="60"): r = subprocess.run(["curl", "-sSL", "-m", m, "-A", UA, "-w", "\n%{http_code} %{url_effective}", u], capture_output=True); t = r.stdout.decode("utf-8", "replace"); b, _, c = t.rpartition("\n"); return b, c or r.stderr.decode()[-120:]
for u in ("https://www.rna.gov.it/robots.txt", "https://www.rna.gov.it/open-data", "https://www.rna.gov.it/trasparenza", "https://www.rna.gov.it/trasparenza/open-data", "https://www.rna.gov.it/open-data/aiuti", "https://www.rna.gov.it/sites/PortaleRNA/it_IT/open_data", "https://dati.mise.gov.it", "https://opendata.mimit.gov.it"):
    b, c = get(u); print("==", c, len(b)); 
    if u.endswith("robots.txt"): print(b[:400]); continue
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", b)))); i = t.lower().find("open data"); print("  words:", t[max(0, i - 100):i + 700]); print("  licence words:", sorted(set(re.findall(r"(?i)iodl[^ ]*|creative commons[^.]{0,40}|cc[- ]by[^ ]*|licenza[^.]{0,60}", t)))[:8])
    L = sorted(set(re.findall(r'(?:href|src)="([^"]+)"', b))); print("  links:", [x for x in L if re.search(r"(?i)open|xml|zip|csv|data|\.js", x)][:40])
    for j in [x for x in L if x.endswith(".js")][:6]:
        s, d = get(j if j.startswith("http") else "https://www.rna.gov.it/" + j.lstrip("/")); P = sorted(set(re.findall(r'["\'`](/?(?:api|rest|open|trasparenza)[A-Za-z0-9_/{}.$-]{3,80})', s))); print("   ", j[-40:], d[:40], len(s), P[:40])
