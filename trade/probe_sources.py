"""Looks at candidate sources: what is there, how it is laid out, how large it is. Prints headers, field names and counts only."""
import json, re, subprocess, time
UA = "Mozilla/5.0 Buckingham-Intelligence/1.0"
def get(u, *a, t=120): return subprocess.run(["curl", "-sSgL", "--compressed", "--max-time", str(t), "-A", UA, "-w", "\n%{http_code} %{time_total}", *a, u], capture_output=True)
B = "https://data.cr.gov.hk/cr/api/api/v1/api_builder/{f}/{k}/search?query[0][key1]={a}&query[0][key2]={b}&query[0][key3]={c}"
for f, k, a, b, c in (("json", "local", "Brn", "equal", "C1572528"), ("json", "local", "Brn", "begins_with", "C15725"), ("json", "local", "Brn", "begins_with", "300"), ("json", "local", "Brn", "begins_with", "3000"), ("csv", "local", "Brn", "begins_with", "3000"), ("json", "local", "Comp_name", "begins_with", "HSBC"), ("json", "foreign", "Brn", "begins_with", "75"), ("csv", "foreign", "Brn", "begins_with", "7569")):
    s = time.time(); r = get(B.format(f=f, k=k, a=a, b=b, c=c)); t = r.stdout.decode("utf8", "replace"); body, _, code = t.rpartition("\n")
    try: d = json.loads(body); x = d if isinstance(d, list) else [d]; print("P HK", f, k, a, b, c, code, type(d).__name__, len(x), {k_: (v if k_ in ("Brn", "Company_Type", "Date_of_Incorporation") else type(v).__name__) for k_, v in x[0].items()} if x and isinstance(x[0], dict) else str(x)[:150])
    except Exception: print("P HK", f, k, a, b, c, code, len(body), repr(re.sub(r"<[^>]+>|\s+", " ", body)[:300]))
r = get("https://www.cr.gov.hk/docs/wrpt/RNC063/RNC063L_20250106.csv"); print("P HK csv", r.stdout[:400])
