"""Runs a plan on our own server, one machine, no outside services.  run.py daily | weekly | monthly   (run.py show daily: what it would do)
- every job has its own empty temporary folder, which the system clears when the job ends, and a ceiling on memory and time
- the client service comes first: jobs only get the processor and disk time it leaves
- a run that was cut short goes on where it stopped; a job that fails is tried once more, alone
- the outcome is written to jobs/last-<plan>.json, which the health check reads"""
import fcntl, json, os, re, shlex, shutil, signal, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.realpath(os.path.join(HERE, "..")); sys.path.insert(0, HERE); from plan import PLANS
JOBS = os.environ.get("BK_JOBS", "/srv/buckingham/jobs"); PY = os.environ.get("BK_PY", "/opt/bkpy/bin/python3"); ENVF = os.environ.get("BK_ENV", "/etc/buckingham/job.env"); SYSTEMD = os.environ.get("BK_SYSTEMD", "1") == "1"
MEM = float(os.environ.get("BK_MEM") or (os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30 - 3)); CPU = max(1, (os.cpu_count() or 2)); HOURS = float(os.environ.get("BK_JOB_HOURS") or 8)
def say(*a): sys.stdout.write(" ".join(map(str, (time.strftime("%H:%M:%S"), *a))) + "\n"); sys.stdout.flush()
def name(c): return re.sub(r"[^A-Za-z0-9]+", "-", c.replace(".py", "")).strip("-")
def command(c, mem, ver):   # what starts one job
    w = shlex.split(c); E = {"VER": ver}
    while re.fullmatch(r"[A-Z_]+=\S*", w[0]): k, _, v = w.pop(0).partition("="); E[k] = v
    if not re.fullmatch(r"[a-z_]+/[a-z0-9_]+\.py", w[0]) or not os.path.exists(f"{CODE}/{w[0]}"): raise SystemExit("no such job: " + c)
    if SYSTEMD: return ["systemd-run", "--quiet", "--wait", "--pipe", "--collect", f"--unit=bk-job-{name(c)}-{ver}-{int(time.time())}", *(f"-p{x}" for x in ("User=buckingham", "PrivateTmp=yes", "ProtectSystem=strict", "ReadWritePaths=/srv/buckingham/data", "ProtectHome=yes", "NoNewPrivileges=yes", "CPUWeight=20", "IOWeight=20",
        f"MemoryMax={mem:.0f}G", "MemorySwapMax=0", f"RuntimeMaxSec={int(HOURS * 3600)}", f"WorkingDirectory={CODE}", f"EnvironmentFile={ENVF}")), *(f"--setenv={k}={v}" for k, v in E.items()), "--setenv=PATH=" + os.path.dirname(PY) + ":/usr/bin:/bin", PY, "-u", *w]
    return ["unshare", "-m", "bash", "-c", 'mount -t tmpfs -o size=3g tmpfs /tmp && exec "$@"', "_", "timeout", "-k", "5", str(int(HOURS * 3600)), "env", *(f"{k}={v}" for k, v in E.items()), PY, "-u", *w]
def main(plan):
    os.makedirs(f"{JOBS}/logs", exist_ok=True); lock = open(f"{JOBS}/lock", "w"); t0 = time.time()
    while True:   # one plan at a time: the next waits its turn
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); break
        except BlockingIOError:
            if time.time() - t0 > 20 * 3600: raise SystemExit("another plan has run for 20 hours; this one is left for next time")
            time.sleep(30)
    if SYSTEMD: subprocess.run(["systemctl", "stop", "bk-job-*"], timeout=90)   # nothing may be left over from a run that was cut off
    sf = f"{JOBS}/state-{plan}.json"; S = {}
    try: S = json.load(open(sf))
    except (OSError, ValueError): pass
    if S.get("ended") or time.time() - S.get("began", 0) > 30 * 3600 or not S: S = {"plan": plan, "ver": time.strftime("%Y%m%d%H%M%S", time.gmtime()), "began": time.time(), "jobs": {}}
    else: say("going on with the run of", S["ver"], "-", sum(x["ok"] for x in S["jobs"].values()), "jobs already done")
    def keep(): json.dump(S, open(sf + ".n", "w"), indent=1); os.replace(sf + ".n", sf)
    keep(); logs = f"{JOBS}/logs/{plan}-{S['ver']}"; os.makedirs(logs, exist_ok=True); mu = threading.Condition(); use = {"mem": 0.0, "n": 0}; live = set(); stopping = []
    def one(st, c, mem, again=False):
        need = min(mem, MEM); t = time.time()
        with mu:
            mu.wait_for(lambda: stopping or not use["n"] or not again and use["mem"] + need <= MEM and use["n"] < CPU)
            if stopping: return
            use["mem"] += MEM if again else need; use["n"] += 1
        t = time.time(); say("start ", c); lf = f"{logs}/{name(c)}{'.again' if again else ''}.log"
        try:
            with open(lf, "w") as f: p = subprocess.Popen(command(c, MEM if again else need, S["ver"]), stdout=f, stderr=subprocess.STDOUT, cwd=CODE, start_new_session=True); live.add(p); code = p.wait(); live.discard(p)
        finally:
            with mu: use["mem"] -= MEM if again else need; use["n"] -= 1; mu.notify_all()
        if stopping: return
        ok = code == 0; tail = open(lf, errors="replace").read()[-300:].strip().split("\n")[-1][:160]
        with mu: S["jobs"][f"{st}|{c}"] = {"ok": ok, "minutes": round((time.time() - t) / 60, 1), "code": code, **({} if ok else {"last": tail})}; keep()
        say("done  " if ok else "FAILED", c, f"{(time.time() - t) / 60:.1f} min", "" if ok else f"code {code}: {tail}"); return ok
    def halt(*_):
        stopping.append(1); say("stopping: the run goes on from here next time")
        if SYSTEMD: subprocess.run(["systemctl", "stop", "bk-job-*"], timeout=90)   # the jobs belong to the system, not to this program: they are ended by name
        for p in list(live):
            try: os.killpg(p.pid, signal.SIGTERM)
            except OSError: pass
        with mu: mu.notify_all()
    signal.signal(signal.SIGTERM, halt); signal.signal(signal.SIGINT, halt); good = {}
    for s in PLANS[plan]:
        st = s["stage"]; K = [(c, m) for c, m in s["jobs"]]
        if s.get("need") and not good.get(s["need"]): say("left out:", st, "because", s["need"], "did not finish"); good[st] = False; continue
        todo = [x for x in K if not (S["jobs"].get(f"{st}|{x[0]}") or {}).get("ok")]; T = [threading.Thread(target=one, args=(st, *x)) for x in todo]
        for x in T: x.start()
        for x in T:
            while x.is_alive(): x.join(1)
        for c, m in todo:
            if not stopping and not (S["jobs"].get(f"{st}|{c}") or {}).get("ok"): one(st, c, m, again=True)
        if stopping: keep(); return 5
        good[st] = all((S["jobs"].get(f"{st}|{c}") or {}).get("ok") for c, _ in K)
    bad = [k for k, v in S["jobs"].items() if not v["ok"]]; out = [s["stage"] for s in PLANS[plan] if not good.get(s["stage"]) and s.get("need")]
    S.update({"ended": time.time(), "hours": round((time.time() - S["began"]) / 3600, 2), "failed": bad, "left_out": out}); keep(); json.dump(S, open(f"{JOBS}/last-{plan}.json", "w"), indent=1)
    say(plan, "ended:", len(S["jobs"]) - len(bad), "jobs done,", len(bad), "failed", bad, "in", S["hours"], "hours"); return 1 if out else 0
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["show"]: [print(s["stage"].ljust(10), c, f"({m} GB)") for s in PLANS[a[1]] for c, m in s["jobs"]]; sys.exit()
    if len(a) != 1 or a[0] not in PLANS: raise SystemExit(__doc__)
    sys.exit(main(a[0]))
