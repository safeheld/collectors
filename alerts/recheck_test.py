"""python3 alerts/recheck_test.py : the daily look at signed files, against a stand-in for the service."""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__)); import recheck
ok = [0]
def check(what, cond):
    ok[0] += 1
    if not cond: print("FAILED:", what); sys.exit(1)
def service(piles, per=5, stuck=()):   # piles: firm -> signed files waiting; due: one in every seven files looked at has changed
    seen = []
    def ask(path, method, timeout):
        assert method == "POST"; seen.append(path); q = dict(p.split("=") for p in path.split("?")[1].split("&")); lim = int(q["limit"])
        firms = [q["client"]] if "client" in q else sorted(f for f in piles if f > q.get("after", ""))
        part, out = firms[:per], []
        for f in part:
            take = 0 if f in stuck and "client" in q else min(lim, piles.get(f, 0))
            if f in stuck and "client" not in q: take = min(lim, piles[f])
            if f not in stuck or "client" not in q: piles[f] = piles.get(f, 0) - take
            if take: out.append({"firm": f, "looked_at": take, "now_due_for_review": take // 7, "still_to_look_at": piles[f]})
        return json.dumps({"firms_looked_at": len(out), "files_looked_at": sum(x["looked_at"] for x in out), "now_due_for_review": sum(x["now_due_for_review"] for x in out),
                           "firms": out, "next": f"/gh/recheck?limit={lim}&after={part[-1]}" if len(firms) > len(part) and "client" not in q else None}).encode()
    return ask, seen
# no firm at all
ask, seen = service({}); n = recheck.run(ask)
check("nothing to do is one call and no counts", n == {"firms": 0, "files": 0, "now_due_for_review": 0, "calls": 1, "not_finished": 0})
# twelve firms, five a call, one of them with far more files than one call looks at
piles = {f"firm{i:02d}": 3 for i in range(12)}; piles["firm04"] = 95; total = sum(piles.values())
ask, seen = service(piles); n = recheck.run(ask)
check("every firm is reached", n["firms"] == 12)
check("every file is looked at, the large firm's too", n["files"] == total and all(v == 0 for v in piles.values()))
check("it follows next and then goes on with the large firm", sum("after=" in p for p in seen) == 2 and sum("client=firm04" in p for p in seen) == 4)
check("nothing left unfinished", n["not_finished"] == 0)
check("the count of files now due is carried", n["now_due_for_review"] > 0)
# a firm whose pile does not go down is left, and said so: the job never goes round for ever
piles = {"a": 2, "b": 60}; ask, seen = service(piles, stuck=("b",)); n = recheck.run(ask)
check("a pile that does not shrink stops the job on that firm", n["not_finished"] == 1 and n["calls"] <= 3)
# a ceiling on calls
piles = {f"f{i:03d}": 1 for i in range(40)}; ask, seen = service(piles); n = recheck.run(ask, most=3)
check("the ceiling on calls holds and is reported", n["calls"] == 3 and n["not_finished"] == 1)
print(f"alerts/recheck: all {ok[0]} checks pass")
