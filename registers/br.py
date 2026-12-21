"""Brazil: CNPJ open data from the Receita Federal (companies, establishments, partners and administrators).
Latest monthly folder from the official public WebDAV share. Raw zips to src/reg/<day>/br/ in 90MB parts. Prints sizes only."""
import os, sys, time, re, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
day = time.strftime("%Y-%m-%d")
BASE = "https://arquivos.receitafederal.gov.br/public.php/webdav/"
AUTH = ["-u", "YggdBLfdninEJX9:"]   # public share token published by the Receita Federal for the open CNPJ data
def curl(args, out=None):
    return subprocess.run(["curl", "-sSfL", "--retry", "5", "-C", "-", *AUTH, *args] + (["-o", out] if out else []), capture_output=out is None)
def propfind(u):
    for a in range(8):   # the share sometimes answers empty under load: retry
        t = subprocess.run(["curl", "-sS", *AUTH, "-X", "PROPFIND", "-H", "Depth: 1", u], capture_output=True).stdout.decode("utf-8", "ignore")
        if "<d:href>" in t or "<D:href>" in t or "href>" in t: return t
        time.sleep(30 * (a + 1))
    return ""
ls = propfind(BASE)
months = sorted(set(re.findall(r"/(\d{4}-\d{2})/", ls)))
print("br months", months[-3:], flush=True)
m = months[-1]
lf = propfind(BASE + m + "/")
files = sorted(set(re.findall(r"/((?:Empresas|Socios|Estabelecimentos|Naturezas|Qualificacoes|Paises|Municipios)\d*\.zip)", lf)))
which = sys.argv[1] if len(sys.argv) > 1 else "all"
for f in files:
    if which != "all" and not f.startswith(which): continue
    tmp = f"/tmp/{f}"
    for a in range(10):
        if subprocess.run(["curl", "-sSfL", "--retry", "5", "-C", "-", *AUTH, "-o", tmp, BASE + m + "/" + f]).returncode == 0: break
        time.sleep(20)
    data = open(tmp, "rb").read(); os.remove(tmp)
    parts = [data[i:i + 90_000_000] for i in range(0, len(data), 90_000_000)] or [b""]
    for i, p in enumerate(parts): store.put(f"src/reg/{day}/br/{f}.part{i:02d}", p)
    print("br", m, f, "bytes", len(data), "parts", len(parts), flush=True)
