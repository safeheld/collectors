import subprocess, functools, re
print = functools.partial(print, flush=True)
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"; B = "https://www.data.gov.cy"
def g(u, n=900000, r=None):
    x = subprocess.run(["curl", "-sSL", "--connect-timeout", "20", "--max-time", "60", "-A", UA] + (["-r", r] if r else []) + [u], capture_output=True).stdout; return x[:n].decode("utf-8", "replace").replace("\0", "")
for h in ("/en/dataset/1026", "/en/dataset/832", "/en/dataset/753"):
    b = g(B + h); t = re.search(r"<title>(.*?)</title>", b, re.S); R = list(dict.fromkeys(re.findall(r'(?:href|data-[a-z-]+|value)="([^"]+)"', b))); print("CY", h, t and " ".join(t.group(1).split()), [x for x in R if re.search(r"\.(csv|zip|xlsx?|json|xml|txt)|/files/|download|drcor|resource", x, re.I)][:20])
    for r in [x for x in R if re.search(r"\.(csv|txt)", x, re.I)][:6]:
        u = (r if r.startswith("http") else B + r).replace(" ", "%20"); print("CY csv", u[-90:], g(u, 900, "0-900").split("\n")[0][:600])
