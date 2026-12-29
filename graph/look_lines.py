"""Shows how the pages the business-line builds read are laid out: tags, headings and column titles only. Every cell of a table is masked. Prints no company."""
import re, subprocess, html, collections
U = "https://www.canada.ca/en/health-canada/services/drugs-medication/cannabis/industry-licensees-applicants/licensed-cultivators-processors-sellers.html"
r = subprocess.run(["curl", "-sSL", "-m", "120", "-A", "Buckingham-Intelligence/1.0", "-w", "\n%{http_code}", U], capture_output=True, text=True); t = r.stdout; print("bytes", len(t), "answer", t[-3:], r.stderr[:200])
T = lambda s: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())
m = lambda s: re.sub(r"[a-z]", "a", re.sub(r"[A-Z]", "A", re.sub(r"\d", "9", s)))
print("title", T(re.search(r"<title>(.*?)</title>", t, re.S)[1])); print("headings", [T(x)[:80] for x in re.findall(r"<h[1-4][^>]*>(.*?)</h[1-4]>", t, re.S)][:30])
print("data files", re.findall(r'(?:href|src|data-[a-z-]+)="([^"]+\.(?:json|csv|xlsx?)[^"]*)"', t)[:20]); print("wb-tables", re.findall(r'data-wb-tables=[\'"]([^\'"]{0,400})', t)[:5])
for x in re.findall(r"<table.*?</table>", t, re.S)[:6]:
    R = re.findall(r"<tr[^>]*>(.*?)</tr>", x, re.S); print("TABLE rows", len(R), "tag", re.match(r"<table[^>]*>", x)[0][:300]); print(" head", [T(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", R[0], re.S)] if R else None)
    for q in R[1:4]: print("  row", m(re.sub(r"\s+", " ", q))[:900])
