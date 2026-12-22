# Brazil's published list of exporting and importing companies: where the files are, their size and headers
import subprocess, functools, re
print = functools.partial(print, flush=True); UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
def get(u, t=90): return subprocess.run(["curl", "-sSLk", "--max-time", str(t), "-A", UA, u], capture_output=True).stdout.decode("utf8", "replace")
def head(u): return [x.strip()[:140] for x in subprocess.run(["curl", "-sSLkI", "--max-time", "60", "-A", UA, u], capture_output=True).stdout.decode("utf8", "replace").split("\n") if re.match(r"(HTTP|content-(type|length)|last-mod)", x, re.I)][-3:]
for u in ("https://www.gov.br/mdic/pt-br/assuntos/comercio-exterior/estatisticas/outras-estatisticas-de-comercio-exterior-1", "https://www.gov.br/mdic/pt-br/assuntos/comercio-exterior/estatisticas/empresas-brasileiras-exportadoras-e-importadoras", "https://www.gov.br/mdic/pt-br/assuntos/comercio-exterior/estatisticas"):
    t = get(u); print("BR", u[-60:], len(t), sorted(set(x for x in re.findall(r'href="([^"]+)"', t) if re.search(r"empresa|export|import|balanca", x, re.I)))[:40])
for f in ("https://balanca.economia.gov.br/balanca/bd/tabelas/EMPRESAS_CADASTRO.csv", "https://balanca.economia.gov.br/balanca/outras/empresas/EXP_2025.xlsx", "https://balanca.economia.gov.br/balanca/bd/tabelas/TABELAS_AUXILIARES.xlsx"): print("BR head", f[-50:], head(f))
for u in ("https://www.stat.gov.kz/ru/juridical/filial/", "https://stat.gov.kz/ru/juridical/by/filial/", "https://register.gov.ge/en/", "https://www.skatturinn.is/fagadilar/api/", "https://datacatalog.cookcountyil.gov/resource/"): t = get(u); print("P", u, len(t), re.findall(r'href="([^"]*(?:\.xlsx|\.zip|\.csv)[^"]*)"', t)[:6])
