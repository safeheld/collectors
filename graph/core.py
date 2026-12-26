"""Buckingham graph core (see GRAPH-SCHEMA.md). Permanent IDs, links with provenance, sharded output."""
import hashlib, json, gzip, os, re, unicodedata, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "obliged_entities")); import store
NS = 256
def h16(s): return hashlib.sha1(s.encode()).hexdigest()[:16]
def company_bid(scheme, value): return "co_" + h16(f"{scheme}:{value.strip().upper()}")
def person_bid(key): return "pe_" + h16(key)
def shard(bid): return int(bid[3:5], 16)
def birth7(x):   # "1963-9", "1963-09-02" and "1963-09" are one birth month
    m = re.match(r"(\d{4})-(\d{1,2})(?!\d)", str(x or "")); return f"{m.group(1)}-{int(m.group(2)):02d}" if m else ""
def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9 ]+", " ", s).split()
class Writer:
    """Appends records to per-shard temp files, then gzips and uploads them."""
    def __init__(self, root, kinds):
        self.root, self.tmp = root, f"/tmp/graph/{root.replace('/', '_')}"
        os.makedirs(self.tmp, exist_ok=True)
        self.f = {(k, i): open(f"{self.tmp}/{k}-{i:03d}.jl", "w") for k in kinds for i in range(NS)}   # begun afresh: what an earlier run left behind is never added to
        self.counts = {k: 0 for k in kinds}
    def put(self, kind, bid, rec):
        self.f[(kind, shard(bid))].write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"); self.counts[kind] += 1
    def close(self, meta):
        for fh in self.f.values(): fh.close()
        day = time.strftime("%Y-%m-%d", time.gmtime()); run = time.strftime("%H%M%S", time.gmtime()); sig = {"added": 0, "removed": 0, "changed_entities": 0, "first_build_shards": 0}
        # if the loader code changed since the last build, differences are our own restatement, not changes in the world
        # (core_base.txt stands for this file in the fingerprint: it is refreshed only when a change here alters what the builds write)
        me = os.path.abspath(__file__); base = os.path.join(os.path.dirname(me), "core_base.txt")
        code = hashlib.sha1(b"".join(open(base if f == me else f, "rb").read() for f in sorted({os.path.abspath(sys.argv[0]), me}))).hexdigest()[:12]
        try: pm = json.loads(store.get(f"src/graph/{self.root}/meta.json"))
        except BaseException: pm = {}
        prev = pm.get("code")
        # a source that broke off half way must never replace a good build
        for k, n in self.counts.items():
            was = (pm.get("counts") or {}).get(k) or 0
            if was > 1000 and n < 0.7 * was and not (os.environ.get("ALLOW_SHRINK") or getattr(self, "allow_shrink", False)): raise SystemExit(f"REFUSED {self.root}: {k} fell from {was} to {n}; the last good build stays in place")
        sig["restatement"] = bool(prev and prev != code) or prev is None
        meta["code"] = code
        from concurrent.futures import ThreadPoolExecutor   # the last build is fetched and the new one saved eight files at a time; the comparison itself stays one after another
        def last(t):
            if t[0] not in ("links", "entities"): return None
            try: return gzip.decompress(store.get(f"src/graph/{self.root}/{t[0]}/{t[1]:03d}.jl.gz")).decode()
            except BaseException: return None
        T = list(self.f); saving = []; first = not pm.get("counts")   # nothing to compare with: nothing is asked for
        def keep(o, b): store.put(o, gzip.compress(b))
        with ThreadPoolExecutor(8) as get, ThreadPoolExecutor(8) as put:
            ahead = []
            for n, (k, i) in enumerate(T):
                while not first and len(ahead) < 8 and n + len(ahead) < len(T): ahead.append(get.submit(last, T[n + len(ahead)]))
                old = None if first else ahead.pop(0).result(); new = open(f"{self.tmp}/{k}-{i:03d}.jl", "rb").read()
                if k in ("links", "entities"):
                    if old is None: sig["first_build_shards"] += 1
                    else:
                        out = diff_shard(k, i, old, new.decode(), day, sig)
                        if out and sig["restatement"]:
                            out = [x.replace('"signal": "', '"signal": "restated_', 1) for x in out]
                        if out: saving.append(put.submit(keep, f"src/signals/{self.root}/{day}/{k}-{i:03d}-{run}.jl.gz", ("\n".join(out) + "\n").encode()))
                if len(new): saving.append(put.submit(keep, f"src/graph/{self.root}/{k}/{i:03d}.jl.gz", new))
                while len(saving) > 16: saving.pop(0).result()   # a file that cannot be saved stops the build here
            for x in saving: x.result()
        sig.pop("_new_entities", None); meta["signals"] = sig
        store.put(f"src/signals/{self.root}/{day}/meta.json", json.dumps(sig).encode())
        meta.update({"counts": self.counts, "built": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        store.put(f"src/graph/{self.root}/meta.json", json.dumps(meta).encode()); print("graph", self.root, self.counts, flush=True)

# Change engine: compare a shard with the previous build and record what changed as dated signals.
LINK_KEEP = ("from", "to", "type", "share_band", "role", "status", "control", "to_date", "class", "list")
def _lkey(l):
    x = [l.get(k) for k in LINK_KEEP]
    if l.get("type") == "event": x += [l.get("event"), l.get("from_date"), (l.get("ev") or {}).get("url")]        # each event is its own fact
    if l.get("event") == "conduct_case":   # a case is one fact that moves: new when it opens, when it reaches a new stage, and when it spreads to 5, 25 or 100 publishers
        p = l.get("publishers") or 0; x = [l.get("from"), "conduct_case", l.get("issue"), l.get("from_date"), l.get("stage"), sum(p >= n for n in (5, 25, 100))]
    if l.get("event") in ("workplace_safety", "mine_safety", "pay_and_hours"): x = [l.get("from"), l.get("event"), l.get("from_date"), l.get("cases")]   # one line a year: it changes when another case is added
    if l.get("type") == "holds_licence": x += [l.get("licence_type"), l.get("reference")]                        # so is each licence
    elif l.get("type") == "goods_trade": x += [l.get("flow")]                                                      # imports and exports are two facts
    return json.dumps(x, separators=(",", ":"), default=str)
def diff_shard(kind, i, old_t, new_t, day, sig):
    out = []
    if kind == "links":
        def load(t):
            m = {}
            for line in t.strip("\n").split("\n"):
                if not line: continue
                l = json.loads(line); a = l.get("from") or l.get("to")
                if a and shard(a) == i: m[_lkey(l)] = l      # each link counted once, in its first end's shard
            return m
        o, n = load(old_t), load(new_t)
        newe = sig.setdefault("_new_entities", set())
        for key in n.keys() - o.keys():
            l = n[key]; sig["added"] += 1
            cov = l.get("type") != "sanctioned_as" and (l.get("from") in newe or l.get("to") in newe)   # (a new sanctions listing is the change itself); an end first seen in this build: new coverage, not a change in the world
            sig["added_coverage" if cov else "added_change"] = sig.get("added_coverage" if cov else "added_change", 0) + 1
            out.append(json.dumps({"signal": "coverage_added" if cov else "link_added", "date": day, "type": l.get("type"), "from": l.get("from"), "to": l.get("to"), "link": l}, ensure_ascii=False, default=str))
        for key in o.keys() - n.keys():
            l = o[key]; sig["removed"] += 1
            out.append(json.dumps({"signal": "link_removed", "date": day, "type": l.get("type"), "from": l.get("from"), "to": l.get("to"), "link": l}, ensure_ascii=False, default=str))
    else:
        def load(t):
            m = {}
            for line in t.strip("\n").split("\n"):
                if line: e = json.loads(line); m[e["bid"]] = (e.get("name"), e.get("status"))
            return m
        o, n = load(old_t), load(new_t)
        for b in n.keys() & o.keys():
            if n[b] != o[b]:
                sig["changed_entities"] += 1
                out.append(json.dumps({"signal": "entity_changed", "date": day, "bid": b, "before": {"name": o[b][0], "status": o[b][1]}, "after": {"name": n[b][0], "status": n[b][1]}}, ensure_ascii=False))
        for b in n.keys() - o.keys():
            sig.setdefault("_new_entities", set()).add(b); sig["new_entities"] = sig.get("new_entities", 0) + 1
            out.append(json.dumps({"signal": "entity_new", "date": day, "bid": b, "name": n[b][0]}, ensure_ascii=False))
    return out
