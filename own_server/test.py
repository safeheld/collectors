"""Every job that had a timetable on the rented machines is in a plan, or is named as left out; every job in a plan exists."""
import glob, os, re, sys
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, "own_server"); from plan import PLANS, LEFT_OUT
have = {next(w for w in c.split() if w.endswith(".py")) for p in PLANS.values() for s in p for c, _ in s["jobs"]}; lost = {}
for f in sorted(glob.glob(".github/workflows/*.yml")):
    t = open(f).read()
    if "cron:" not in t: continue
    want = set()
    for x in re.findall(r"python3 ([A-Za-z0-9_/${}. ]+?\.py|\$\{\{[^}]+\}\})", t):
        if x.startswith("${{") : want |= set(re.findall(r'"([a-z_]+/[a-z_]+\.py)', t))
        elif "$" in x:   # graph/build_$f.py or registers/${{ matrix.job }}.py: every value in the list
            pre, post = re.split(r"\$\{\{[^}]+\}\}|\$f", x)[:2]; m = re.findall(r"matrix: \{ *(?:b|t|s|job): \[([^\]]+)\]", t); vals = {v.strip(' "').split()[0] for g in m for v in g.split(",")}
            want |= {pre + v + post for v in vals if os.path.exists(pre + v + post)}
        else: want.add(x)
    miss = {w for w in want if w not in have and w not in LEFT_OUT}
    if miss: lost[f] = miss
gone = [w for w in have if not os.path.exists(w)]
print("jobs in the plans", sum(len(s["jobs"]) for p in PLANS.values() for s in p), "programs", len(have), "| not covered", lost, "| do not exist", gone); sys.exit(bool(lost or gone))
