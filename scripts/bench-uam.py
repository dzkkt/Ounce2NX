#!/usr/bin/env python3
"""Benchmark two o2n-uam binaries on one shader pack work directory.

usage: python scripts/bench-uam.py <work dir> <uam A> <uam B>
                [--rounds N] [--seed S] [--keep-temp]

<work dir> is a shader work dir (o2n_shbuild.py's build directory: the folder
holding jobs.json, glsl/ and failed.txt; the game work folder holding build/
is accepted too). The work dir is only read.

The shaders are 30 with the largest GLSL sources plus 300 picked at random
with a fixed seed, skipping keys in failed.txt. Both binaries compile every
shader; results must match byte for byte (the .dksh SHA-256, return code and
combined stdout/stderr). Timing is sequential, A and B alternated per shader
and round (at least 2 rounds), with peak working set recorded per process.

Decision gates from HANDOFF-uam-mimalloc.md: use the new binary only when the
total wall time improves by at least 5% and peak RAM grows by no more than 10%.
"""
import argparse
import ctypes
import gzip
import hashlib
import json
import math
import os
import random
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import time

UAM_STAGE = {"vs": "vert", "ps": "frag", "cs": "comp", "gs": "geom",
             "hs": "tess_ctrl", "ds": "tess_eval"}
TOP_COUNT = 30
RANDOM_COUNT = 300
DEFAULT_SEED = 12345
MIN_SPEEDUP_PCT = 5.0
MAX_RAM_GROWTH_PCT = 10.0
RUN_ENV_EXTRA = {"UAM_RA_RETRIES": "16"}

if os.name == "nt":
    from ctypes import wintypes

    class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]


def die(msg, code=2):
    sys.exit("bench-uam: " + msg)


def find_work(path):
    """(work dir with jobs.json/glsl, description) from the given path."""
    path = os.path.abspath(path)
    for cand in (path, os.path.join(path, "build")):
        if os.path.isfile(os.path.join(cand, "jobs.json")) and \
                os.path.isdir(os.path.join(cand, "glsl")):
            return cand
    die("%s has no jobs.json and glsl/ (pass the shader work dir or its parent)" % path)


def failed_keys(work):
    keys = set()
    p = os.path.join(work, "failed.txt")
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                w = line.rstrip("\n").split("\t")
                if w and w[0].strip():
                    keys.add(w[0].strip())
    except OSError:
        pass
    return keys


def gzip_isize(path):
    """Uncompressed size of a gzip file from its 4-byte ISIZE trailer."""
    with open(path, "rb") as f:
        f.seek(-4, os.SEEK_END)
        return struct.unpack("<I", f.read(4))[0]


def pick_shaders(work, seed):
    jobs = json.load(open(os.path.join(work, "jobs.json"), encoding="utf-8"))
    failed = failed_keys(work)
    glsl_dir = os.path.join(work, "glsl")
    rows = []
    skipped_failed = 0
    skipped_missing = 0
    for j in jobs:
        key, stage = j.get("key"), j.get("stage")
        if not key or stage not in UAM_STAGE:
            continue
        if key in failed:
            skipped_failed += 1
            continue
        p = os.path.join(glsl_dir, key + ".glsl.gz")
        try:
            size = gzip_isize(p)
        except OSError:
            skipped_missing += 1
            continue
        rows.append({"key": key, "stage": stage, "size": size, "gz": p})
    if not rows:
        die("no usable shaders in %s" % glsl_dir)
    rows.sort(key=lambda r: (-r["size"], r["key"]))
    largest = rows[:TOP_COUNT]
    rest = rows[TOP_COUNT:]
    rng = random.Random(seed)
    random_pick = rng.sample(rest, min(RANDOM_COUNT, len(rest)))
    for r in largest:
        r["group"] = "largest"
    for r in random_pick:
        r["group"] = "random"
    selected = largest + random_pick
    print("bench-uam: %d jobs (%d failed, %d missing GLSL); picked %d largest + %d random "
          "(seed %d) = %d shaders, %.1f MiB GLSL" % (
              len(jobs), skipped_failed, skipped_missing, len(largest), len(random_pick),
              seed, len(selected), sum(r["size"] for r in selected) / (1 << 20)), flush=True)
    stages = {}
    for r in selected:
        stages[r["stage"]] = stages.get(r["stage"], 0) + 1
    print("bench-uam: stages: %s" % ", ".join("%s=%d" % kv for kv in sorted(stages.items())),
          flush=True)
    return selected


def peak_rss(proc):
    """PeakWorkingSetSize of a finished Popen, read before its handle closes."""
    if os.name != "nt":
        return 0
    handle = getattr(proc, "_handle", None)
    if not handle:
        return 0
    ctrs = PROCESS_MEMORY_COUNTERS()
    ctrs.cb = ctypes.sizeof(ctrs)
    try:
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(handle), ctypes.byref(ctrs), ctrs.cb)
    except Exception:
        return 0
    return int(ctrs.PeakWorkingSetSize) if ok else 0


def run_uam(uam, stage, src, dst, env):
    """(rc, stdout, stderr, wall secs, peak bytes) for one uam compile."""
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    t0 = time.perf_counter()
    p = subprocess.Popen([uam, "-s", UAM_STAGE[stage], "-o", dst, src],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, encoding="utf-8",
                         errors="replace", env=env, **kw)
    out, err = p.communicate()
    secs = time.perf_counter() - t0
    peak = peak_rss(p)
    return p.returncode, out, err, secs, peak


def file_sha256(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def p95(values):
    s = sorted(values)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


def pct(new, old):
    return (new - old) / old * 100.0 if old else 0.0


def main():
    ap = argparse.ArgumentParser(description="Benchmark two o2n-uam binaries")
    ap.add_argument("work_dir")
    ap.add_argument("uam_a", help="baseline uam binary (A)")
    ap.add_argument("uam_b", help="candidate uam binary (B)")
    ap.add_argument("--rounds", type=int, default=2, help="timed rounds, at least 2 (default 2)")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED, help="random seed for the 300 shaders")
    ap.add_argument("--keep-temp", action="store_true", help="keep the temporary input/output folder")
    a = ap.parse_args()
    if a.rounds < 2:
        die("--rounds must be at least 2")
    for label, path in (("A", a.uam_a), ("B", a.uam_b)):
        if not os.path.isfile(path):
            die("uam %s not found: %s" % (label, path))
    work = find_work(a.work_dir)
    uam_a, uam_b = os.path.abspath(a.uam_a), os.path.abspath(a.uam_b)
    selected = pick_shaders(work, a.seed)

    env = dict(os.environ)
    env.update(RUN_ENV_EXTRA)
    tmp = tempfile.mkdtemp(prefix="o2n-bench-")
    dirs = {}
    for label in ("A", "B"):
        for sub in ("in", "out", "warm"):
            d = os.path.join(tmp, label, sub)
            os.makedirs(d, exist_ok=True)
            dirs[(label, sub)] = d
    times = {"A": {r["key"]: [] for r in selected}, "B": {r["key"]: [] for r in selected}}
    peak = {"A": [], "B": []}
    mismatches = []
    engines = {"A": uam_a, "B": uam_b}
    try:
        # Unpack every selected GLSL once; both binaries read the same file.
        for r in selected:
            with gzip.open(r["gz"], "rb") as f:
                data = f.read()
            r["src"] = os.path.join(dirs[("A", "in")], r["key"] + ".glsl")
            with open(r["src"], "wb") as f:
                f.write(data)
        # Warm up file caches and both binaries on the first shader (not timed).
        first = selected[0]
        for label in ("A", "B"):
            run_uam(engines[label], first["stage"], first["src"],
                    os.path.join(dirs[(label, "warm")], "first.dksh"), env)

        t_all = time.perf_counter()
        for rnd in range(a.rounds):
            print("bench-uam: round %d/%d" % (rnd + 1, a.rounds), flush=True)
            for i, r in enumerate(selected):
                key = r["key"]
                order = ("A", "B") if (rnd + i) % 2 == 0 else ("B", "A")
                results = {}
                for label in order:
                    out_path = os.path.join(dirs[(label, "out")], key + ".dksh")
                    try:
                        os.remove(out_path)
                    except OSError:
                        pass
                    rc, out, err, secs, pk = run_uam(
                        engines[label], r["stage"], r["src"], out_path, env)
                    times[label][key].append(secs)
                    peak[label].append(pk)
                    if rnd == 0:
                        results[label] = (rc, out, err, file_sha256(out_path))
                if rnd == 0:
                    ra, rb = results["A"], results["B"]
                    if ra != rb:
                        mismatches.append({
                            "key": key, "stage": r["stage"],
                            "A": (ra[0], ra[1], ra[2], ra[3]),
                            "B": (rb[0], rb[1], rb[2], rb[3]),
                        })
                if (i + 1) % 50 == 0 or i + 1 == len(selected):
                    print("bench-uam:   %d/%d shaders" % (i + 1, len(selected)), flush=True)
        wall_all = time.perf_counter() - t_all
    finally:
        if a.keep_temp:
            print("bench-uam: temporary files kept in %s" % tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)

    # --- correctness ---
    print("\n=== correctness ===")
    print("shaders compared: %d; mismatches: %d" % (len(selected), len(mismatches)))
    for m in mismatches[:10]:
        print("MISMATCH %s (%s):" % (m["key"], m["stage"]))
        for label in ("A", "B"):
            rc, out, err, digest = m[label]
            print("  %s: rc=%s dksh=%s" % (label, rc, digest))
            if out.strip():
                print("     stdout: " + out.strip()[:300].replace("\n", " | "))
            if err.strip():
                print("     stderr: " + err.strip()[:300].replace("\n", " | "))
    if mismatches:
        print("RESULT: FAIL (outputs differ)")
        return 1

    # --- timing (per shader totals across rounds) ---
    per = {"A": [sum(times["A"][r["key"]]) for r in selected],
           "B": [sum(times["B"][r["key"]]) for r in selected]}
    total = {k: sum(sum(v) for v in times[k].values()) for k in ("A", "B")}
    speedup = (total["A"] - total["B"]) / total["A"] * 100.0 if total["A"] else 0.0
    print("\n=== timing (sequential, %d rounds, A/B alternated) ===" % a.rounds)
    print("A: %s  total %.3f s" % (os.path.basename(uam_a), total["A"]))
    print("B: %s  total %.3f s" % (os.path.basename(uam_b), total["B"]))
    print("B vs A total wall time: %+.2f%% (%s)" % (
        pct(total["B"], total["A"]),
        "faster" if total["B"] < total["A"] else "slower"))
    print("speedup (A-B)/A: %.2f%%  [gate: >= %.1f%%]" % (speedup, MIN_SPEEDUP_PCT))
    for label in ("A", "B"):
        print("%s per shader total: median %.4f s, p95 %.4f s, max %.4f s" % (
            label, statistics.median(per[label]), p95(per[label]), max(per[label])))
    print("overhead (script + wall around rounds): %.3f s" % (
        wall_all - total["A"] - total["B"]))

    # --- peak RAM ---
    print("\n=== peak RAM per uam process ===")
    stats = {}
    for label in ("A", "B"):
        vals = [v for v in peak[label] if v > 0]
        if not vals:
            stats[label] = None
            print("%s: unavailable" % label)
            continue
        stats[label] = {
            "max": max(vals), "mean": sum(vals) / len(vals),
            "min": min(vals), "n": len(vals),
        }
        print("%s: peak max %.1f MiB, mean %.1f MiB, min %.1f MiB (n=%d)" % (
            label, stats[label]["max"] / (1 << 20), stats[label]["mean"] / (1 << 20),
            stats[label]["min"] / (1 << 20), stats[label]["n"]))
    ram_ok = True
    if stats["A"] and stats["B"]:
        max_growth = pct(stats["B"]["max"], stats["A"]["max"])
        mean_growth = pct(stats["B"]["mean"], stats["A"]["mean"])
        print("B vs A peak max: %+.2f%%; peak mean: %+.2f%%  [gate: <= +%.1f%%]" % (
            max_growth, mean_growth, MAX_RAM_GROWTH_PCT))
        ram_ok = max_growth <= MAX_RAM_GROWTH_PCT and mean_growth <= MAX_RAM_GROWTH_PCT
    else:
        print("peak RAM unavailable; RAM gate not evaluated")

    # --- decision ---
    speed_ok = speedup >= MIN_SPEEDUP_PCT
    print("\n=== decision ===")
    print("speed gate: %s (%.2f%% >= %.1f%%)" % (
        "PASS" if speed_ok else "FAIL", speedup, MIN_SPEEDUP_PCT))
    print("RAM gate:   %s (both max and mean growth <= %.1f%%)" % (
        "PASS" if ram_ok else "FAIL", MAX_RAM_GROWTH_PCT))
    ok = speed_ok and ram_ok
    print("RESULT: %s" % ("PASS - candidate is faster without a RAM penalty of over 10%"
                          if ok else "FAIL - do not adopt; see gates above"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
