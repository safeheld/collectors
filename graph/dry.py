"""Runs a build for its counts only: everything is read, nothing is saved.   Usage: dry.py build_contracts.py [arguments]"""
import os, runpy, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here); import core
n = [0, 0]
def put(o, b, *a, **k): n[0] += 1; n[1] += len(b)
core.store.put = put; sys.argv = [os.path.join(here, sys.argv[1]), *sys.argv[2:]]
runpy.run_path(sys.argv[0], run_name="__main__"); print("DRY RUN: not saved", n[0], "files", round(n[1] / 1e6), "MB", flush=True)
