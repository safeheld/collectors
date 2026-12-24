"""Accounts a police force or a court named as holding stolen coins: the FBI's lists after the thefts from Binance (October 2026), Bybit (February 2025) and several firms in 2023, and the accounts in
the US Justice Department's court claim over the Binance theft. US government works, free to use. Every account has to pass its own check digits (addrcheck.py). Writes src/watchlists/official_wallets.jl.gz
Also the list of accounts that hold or have held the coins stolen from Binance, which the Abu Dhabi Global Market court ordered to be published every day (order of 18 November 2026, case ADGMCFI-PCA 2026-007,
paragraph 11). Writes src/watchlists/court_wallets.txt.gz, one line an account: account, first seen, x for the thieves' own and - for the rest."""
import collections, csv, gzip, html, io, json, os, re, subprocess, sys, time
D = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(D, "..", "obliged_entities"), D]; import store
from addrcheck import good
IC3 = "https://www.ic3.gov/PSA/2025/PSA250226"; FBI = "https://www.fbi.gov/investigate/cyber/alerts/2026/north-korea-responsible-for-6-billion-binance-attack"
F23 = "https://www.fbi.gov/news/press-releases/fbi-identifies-cryptocurrency-funds-stolen-by-dprk"; DOJ = "https://www.justice.gov/usao-dc/media/1473936/dl"
R = {}
def add(a, case, by, on, url, who, day=None, owner=None): R.setdefault(a if a[0] in "T13bA" else a.lower(), []).append({"a": a, "t": "victim" if owner else "theft", "case": case, "by": by, "on": on, "url": url, "who": who, "day": day, **({"owner": owner} if owner else {})})
NK = "North Korean hackers, the group known as TraderTraitor or Lazarus"
for a in open(os.path.join(D, "fbi_2026-10-31.txt")).read().split(): add(a, "Binance", "FBI", "2026-10-31", FBI, NK, "2026-10-29")   # the FBI's page does not serve machines: its list, read on 24 December 2026, is kept beside this script
s = subprocess.run(["curl", "-sL", "--retry", "3", IC3], capture_output=True, text=True).stdout; L = sorted(set(re.findall(r"0x[0-9a-fA-F]{40}", html.unescape(s)))); assert len(L) >= 51, len(L)
for a in L: add(a, "Bybit", "FBI", "2025-02-26", IC3, NK, "2025-02-21")
for a in "3LU8wRu4ZnXP4UM8Yo6kkTiGHM9BubgyiG 39idqitN9tYNmq3wYanwg3MitFB5TZCjWu 3AAUBbKJorvNhEUFhKnep9YTwmZECxE4Nk 3PjNaSeP8GzLjGeu51JR19Q2Lu8W2Te9oc 3NbdrezMzAVVfXv5MTQJn4hWqKhYCTCJoB 34VXKa5upLWVYMXmgid6bFM4BaQXHxSUoL".split():
    add(a, "several crypto firms in 2023", "FBI", "2023-08-22", F23, NK)
# the court claim names accounts the thieves held, and two of Binance's own that they took over
subprocess.run(["curl", "-sL", "--retry", "3", "-o", "/tmp/claim.pdf", DOJ], check=True); t = subprocess.run(["pdftotext", "-layout", "/tmp/claim.pdf", "-"], capture_output=True, text=True).stdout
own = {"0x28c6c06298d514db089934071355e5743bf21d60", "0xee7ae85f2fe2239e27d9c1e23fffe168d63b4055"}; C = {}
for a in re.findall(r"0x[0-9a-fA-F]{40}", t): C.setdefault(a.lower(), a)
assert len(C) >= 7 and own <= set(C), C
for k, a in C.items(): add(a, "Binance", "US Department of Justice", "2026-11-23", DOJ, NK, "2026-10-29", "Binance" if k in own else None)
bad = [x[0]["a"] for x in R.values() if not good(x[0]["a"])]; assert not bad, bad
n = [x for v in R.values() for x in v]; print("accounts", len(R), "records", len(n), dict(collections.Counter((x["case"], x["by"], x["t"]) for x in n)), flush=True)
# the thefts themselves, for the page of the exchange that was robbed
CASES = [{"t": "case", "case": "Binance", "day": "2026-10-29", "usd": 6e9, "over": True, "by": "FBI", "on": "2026-10-31", "url": FBI, "who": NK}, {"t": "case", "case": "Bybit", "day": "2025-02-21", "usd": 1.5e9, "over": False, "by": "FBI", "on": "2025-02-26", "url": IC3, "who": NK},
         {"t": "case", "case": "Bitget", "day": "2026-09", "usd": 387e6, "over": False, "by": "US Department of Justice", "on": "2026-11-23", "url": DOJ, "who": None}]
store.put("src/watchlists/official_wallets.jl.gz", gzip.compress(("\n".join(json.dumps(x, separators=(",", ":")) for x in CASES + n) + "\n").encode()))
LIVE = "https://exploiter-api.investigation.hashdit.io/v1/export?format=csv"; r = subprocess.run(["curl", "-sfL", "--retry", "4", "--max-time", "180", LIVE], capture_output=True, text=True); G = {}; bad = 0
for x in csv.DictReader(io.StringIO(r.stdout)) if r.returncode == 0 else []:
    a = x["address"].strip()
    if x["status"] != "listed" or not re.fullmatch(r"[A-Za-z0-9._\-]{20,90}", a): bad += x["status"] == "listed"; continue
    k = a.lower() if a.startswith("0x") else a; was = G.get(k); d = x["first_seen_at"][:10]; G[k] = (min(filter(None, (was[0] if was else "", d)), default=""), "x" if x["role"] == "exploiter" or was and was[1] == "x" else "-")
old = store.get("src/watchlists/court_wallets.txt.gz"); m = len(gzip.decompress(old).decode().split("\n")) - 3 if old else 0; print("court list", len(G), "not read", bad, "before", m, flush=True)
if len(G) > 20000 and len(G) > 0.7 * m:   # a list that suddenly shrank is not believed without a look
    store.put("src/watchlists/court_wallets.txt.gz", gzip.compress(("#" + time.strftime("%Y-%m-%d", time.gmtime()) + "\n" + "\n".join(f"{k},{d},{x}" for k, (d, x) in sorted(G.items())) + "\n").encode()))
else: print("COURT LIST NOT RENEWED", r.returncode, len(G), m, flush=True)
