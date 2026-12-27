"""Serbia, Business Registers Agency: the open data interface (https://openapi.apr.gov.rs, listed on data.gov.rs, Serbian open data licence). This first run looks only: which files there are, their fields and how many rows. No values are printed.
The server leaves out its issuer's certificate. The certificate names where the issuer publishes it: it is fetched there, checked against this machine's own list of trusted authorities, and only then used. Checking is never switched off."""
import collections, json, re, subprocess, sys
H = "openapi.apr.gov.rs"; run = lambda *a, **k: subprocess.run(a, capture_output=True, **k)
p = run("openssl", "s_client", "-connect", f"{H}:443", "-servername", H, "-showcerts", input=b"").stdout.decode("utf-8", "replace"); pem = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", p, re.S); print("certificates sent", len(pem), flush=True)
if not pem: raise SystemExit("no answer")
open("/tmp/leaf.pem", "w").write(pem[0]); t = run("openssl", "x509", "-in", "/tmp/leaf.pem", "-noout", "-text", "-issuer").stdout.decode(); u = re.findall(r"CA Issuers - URI:(\S+)", t); print("issued by", re.findall(r"issuer=(.*)", t), u, flush=True)
if len(pem) == 1 and u:
    raw = run("curl", "-sSL", "--fail", "-m", "60", u[0]).stdout; open("/tmp/i.der", "wb").write(raw); f = "PEM" if raw.startswith(b"-----") else "DER"; open("/tmp/i.pem", "wb").write(run("openssl", "x509", "-inform", f, "-in", "/tmp/i.der").stdout)
    v = run("openssl", "verify", "/tmp/i.pem"); print("issuer's certificate:", v.stdout.decode().strip()[-40:], v.stderr.decode()[-200:], flush=True)
    if b": OK" not in v.stdout: raise SystemExit("not trusted: stopped")
    open("/tmp/ca.pem", "wb").write(open("/etc/ssl/certs/ca-certificates.crt", "rb").read() + b"\n" + open("/tmp/i.pem", "rb").read())
else: open("/tmp/ca.pem", "wb").write(open("/etc/ssl/certs/ca-certificates.crt", "rb").read())
def get(path, to): r = run("curl", "-sSL", "--fail", "-m", "900", "--cacert", "/tmp/ca.pem", "-A", "Mozilla/5.0 Buckingham-Intelligence/1.0", "-o", to, "-w", "%{http_code} %{size_download} %{content_type}", f"https://{H}{path}"); return r.stdout.decode() + " " + r.stderr.decode()[-160:]
def shape(o, d=0, p=""):
    if d > 4: return
    if isinstance(o, dict):
        for k, v in o.items(): print("  " * d + str(k), type(v).__name__, (len(v) if isinstance(v, (list, str, dict)) else ""), flush=True); shape(v, d + 1)
    elif isinstance(o, list) and o: shape(o[0], d + 1)
for path in ("/api/opendata/companies", "/api/opendata/entrepreneurs", "/api/opendata/associations", "/swagger/v1/swagger.json", "/swagger/index.html", "/api/opendata"):
    print("==", path, get(path, "/tmp/o"), flush=True)
    try: J = json.load(open("/tmp/o", encoding="utf-8-sig"))
    except Exception as e: print("not json", type(e).__name__, flush=True); continue
    if "swagger" in path: print(list(J.get("paths") or {}), flush=True); continue
    L = J if isinstance(J, list) else next((v for v in J.values() if isinstance(v, list)), []); print("rows", len(L), flush=True); shape(L[0] if L else J, 1)
    if L and isinstance(L[0], dict): print("filled", {k: sum(1 for r in L if r.get(k) not in (None, "", [])) for k in L[0]}, flush=True)
