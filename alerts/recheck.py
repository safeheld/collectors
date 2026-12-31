"""The daily look at signed client files. Each firm that uses the completed client file has its signed files looked at again against
today's lists and registers; a file whose client has changed for the worse (newly on a sanctions list, a new owner, a changed company
status, a higher risk level) comes due for review at once and the firm's own system is told. The service does the looking; this job
only asks, a few firms a call, and goes on until every firm's files have been looked at. Counts only are printed, never a name."""
import json
def run(ask, limit=20, most=2000):
    """ask(path, method, timeout) -> bytes. Returns the counts of the day."""
    n = {"firms": 0, "files": 0, "now_due_for_review": 0, "calls": 0, "not_finished": 0}
    def one(path):
        r = json.loads(ask(path, "POST", 300)); n["calls"] += 1
        n["files"] += r.get("files_looked_at", 0); n["now_due_for_review"] += r.get("now_due_for_review", 0)
        return r
    path = f"/gh/recheck?limit={limit}"
    while path and n["calls"] < most:
        r = one(path); n["firms"] += r.get("firms_looked_at", 0)
        for f in r.get("firms", []):   # a firm with more signed files than one call looks at: go on with that firm until none is left
            left = f.get("still_to_look_at", 0)
            while left and n["calls"] < most:
                x = one(f"/gh/recheck?limit={limit}&client={f['firm']}"); got = x.get("firms") or []
                if not got: break
                if got[0].get("still_to_look_at", 0) >= left: break   # nothing was taken off the pile: stop, never go round for ever
                left = got[0].get("still_to_look_at", 0)
            if left: n["not_finished"] += 1
        path = r.get("next")
    if path: n["not_finished"] += 1
    return n
def suppliers(ask, most=600):
    """Approved suppliers whose public record was last read a week ago or more are read again, three a call, until none is left. A failed call ends the day's look and is counted, never repeated for ever."""
    n = {"suppliers_read_again": 0, "opened_again": 0, "calls": 0, "left": 0}
    while n["calls"] < most:
        r = json.loads(ask("/gh/suppliers", "POST", 300)); n["calls"] += 1; got = r.get("read_again", 0)
        n["suppliers_read_again"] += got; n["opened_again"] += sum(1 for s in r.get("suppliers", []) if s.get("new_serious_findings")); n["left"] = r.get("still_to_read", 0)
        if not got or not n["left"]: break
    return n

def partners(ask, most=3000):
    """Monthly partner checks that are due are run, three customers a call, until none is left. A failed call ends the day's work; the next day goes on from there."""
    n = {"calls": 0, "customers_checked": 0, "rounds_finished": 0, "repeating": 0}
    while n["calls"] < most:
        r = json.loads(ask("/gh/partners", "POST", 300)); n["calls"] += 1; n["repeating"] = r.get("repeating", 0); s = r.get("step")
        if not s or s.get("error"): break
        n["customers_checked"] += 3; n["rounds_finished"] += s.get("state") == "finished"
        if not r.get("left"): break
    return n
