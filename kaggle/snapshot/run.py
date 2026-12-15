"""Kaggle kernel: fetch a snapshot of public postings with the project's adapters (internet on) and write it as checksummed parts.

Each target is fetched politely (identifying user agent, gap between requests). A failing target is recorded in report.json and
skipped. Output goes to /kaggle/working/out (parts of at most 2.5 MB, manifest.json, report.json, steps.json).
"""

import glob
import json
import os
import subprocess
import sys
import time

W = "/kaggle/working"
OUT = f"{W}/out"
os.makedirs(OUT, exist_ok=True)
steps = {}


def sh(name, cmd, cwd=None):
    t0 = time.time()
    print(f"=== {name}: {cmd}", flush=True)
    r = subprocess.run(cmd, shell=True, cwd=cwd, text=True)
    steps[name] = {"exit": r.returncode, "seconds": round(time.time() - t0, 1)}
    json.dump(steps, open(f"{OUT}/steps.json", "w"), indent=2)
    return r.returncode == 0


bundle = glob.glob("/kaggle/input/**/repo.bundle", recursive=True)[0]
sh("clone", f"git clone {bundle} {W}/src")
SRC = f"{W}/src"
sh("install", f"{sys.executable} -m pip install -q pydantic httpx pyyaml && {sys.executable} -m pip install -q -e . --no-deps", SRC)
sh("snapshot", f"{sys.executable} -m radar.snapshot_cli --config kaggle/snapshot/config.json --out {OUT} --gap 1.0", SRC)
