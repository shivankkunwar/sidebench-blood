#!/usr/bin/env python3
"""The first Sidebench (Tauri, a browser inside) against this one, on the same machine, in turns.

    python3 tests/compare.py OLD_PROGRAM NEW_PROGRAM [--runs 5]

Each run opens a real window on the same small git repository with one shell, notes when the program says
it is ready, lets it rest 20 seconds, then adds up all its processes. `memory_mb` counts what
several processes share once for each of them; `own_memory_mb` counts only what nobody shares, which is the
fair number. Needs `pip install psutil`.
"""
import argparse, json, os, pathlib, shutil, statistics, subprocess, tempfile, time
import psutil

SHELLS = {"pwsh.exe", "powershell.exe", "cmd.exe", "conhost.exe", "openconsole.exe", "bash", "zsh", "sh", "git.exe"}


def repo(d):
    d.mkdir()
    (d / "README.md").write_text("# demo\n")
    for a in (["init", "-q"], ["add", "."], ["-c", "user.name=Bot", "-c", "user.email=bot@localhost", "commit", "-qm", "first"]):
        subprocess.run(["git", *a], cwd=d, check=True)


def tree(p):
    out = []
    for q in [p, *p.children(recursive=True)]:
        try:
            m = q.memory_full_info()
            t = q.cpu_times()
            out.append((q.name().lower(), m.rss / 2**20, m.uss / 2**20, t.user + t.system))
        except psutil.Error:
            pass
    return out


def once(kind, exe):
    d = pathlib.Path(tempfile.mkdtemp(prefix="sb-compare-"))
    repo(d / "demo")
    log = d / "metrics.jsonl"
    env = dict(os.environ, SIDEBENCH_METRICS_FILE=str(log), SIDEBENCH_LAYOUT_PATH=str(d / "layout.json"), SIDEBENCH_DEFAULT_CWD=str(d / "demo"), WEBVIEW2_USER_DATA_FOLDER=str(d / "web"))
    cmd = [exe] if kind == "old" else [exe, "--config", str(d / "cfg"), str(d / "demo")]
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, env=env, cwd=d)
    seen = {}
    while time.perf_counter() - t0 < 60 and len(seen) < 2:
        text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        for name in ("boot_ready", "pty_first_byte"):
            if name not in seen and f'"{name}"' in text:
                seen[name] = (time.perf_counter() - t0) * 1000
        time.sleep(0.002)
    time.sleep(20)
    root = psutil.Process(p.pid)
    a = tree(root)
    time.sleep(6)
    b = tree(root)
    own = [r for r in b if r[0] not in SHELLS]
    row = {
        "app": kind, "ready_ms": round(seen.get("boot_ready", -1)), "shell_ms": round(seen.get("pty_first_byte", -1)),
        "memory_mb": round(sum(r[1] for r in own), 1), "own_memory_mb": round(sum(r[2] for r in own), 1), "processes": len(own),
        "with_shell_mb": round(sum(r[1] for r in b), 1),
        "idle_cpu_percent": round((sum(r[3] for r in own) - sum(r[3] for r in a if r[0] not in SHELLS)) / 6 * 100, 1),
    }
    for q in root.children(recursive=True) + [root]:
        try:
            q.kill()
        except psutil.Error:
            pass
    p.wait()
    time.sleep(1)
    shutil.rmtree(d, ignore_errors=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--runs", type=int, default=5)
    o = ap.parse_args()
    exes = {"old": str(pathlib.Path(o.old).resolve()), "new": str(pathlib.Path(o.new).resolve())}
    for k, e in exes.items():
        once(k, e)  # the first start fills the caches of the system
    rows = []
    for _ in range(o.runs):
        for k, e in exes.items():
            rows.append(once(k, e))
            print(json.dumps(rows[-1]), flush=True)
    for k, e in exes.items():
        mine = [r for r in rows if r["app"] == k]
        print("MEDIAN", json.dumps({"app": k, "program_mb": round(os.path.getsize(e) / 1e6, 2), **{f: statistics.median(r[f] for r in mine) for f in mine[0] if f != "app"}}), flush=True)


if __name__ == "__main__":
    main()
