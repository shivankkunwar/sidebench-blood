#!/usr/bin/env python3
"""Size, start time, memory and idle work of a build, as one line of JSON per run.

    python3 tests/measure.py --bin build/sidebench [--headless]

Opens a real window when there is a screen. Compare numbers from the same machine only: without a
graphics card the drawing runs on the processor, which costs far more time and memory.
"""
import argparse, json, os, pathlib, platform, shutil, subprocess, sys, tempfile, time

WINDOWS = platform.system() == "Windows"


def usage(pid):
    """(memory in MB, private memory in MB, processor seconds) of one process."""
    if WINDOWS:
        ps = f"$p = Get-Process -Id {pid}; \"$($p.WorkingSet64) $($p.PrivateMemorySize64) $($p.TotalProcessorTime.TotalSeconds)\""
        a, b, c = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.split()
        return int(a) / 2**20, int(b) / 2**20, float(c.replace(",", "."))
    if platform.system() == "Linux":
        info = dict(l.split(":", 1) for l in open(f"/proc/{pid}/smaps_rollup").read().splitlines()[1:])
        kb = lambda k: int(info[k].split()[0]) / 1024
        f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
        return kb("Rss"), kb("Private_Dirty"), (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")
    out = subprocess.run(["ps", "-o", "rss=,time=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    m, s = out[1].rsplit(":", 1)
    return int(out[0]) / 1024, int(out[0]) / 1024, int(m.split(":")[-1]) * 60 + float(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True)
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--runs", type=int, default=3)
    o = ap.parse_args()
    exe = pathlib.Path(o.bin).resolve()
    kinds = [True] if o.headless else [False, True]
    wrap = ["xvfb-run", "-a"] if platform.system() == "Linux" and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY") else []
    print(json.dumps({"os": platform.platform(), "binary_mb": round(exe.stat().st_size / 1e6, 2)}))
    for headless in kinds:
        if not headless and wrap and not shutil.which("xvfb-run"):
            continue
        for _ in range(o.runs):
            d = pathlib.Path(tempfile.mkdtemp(prefix="sb-measure-"))
            (d / "steps.txt").write_text("move 700 400\nwait 27000\nframes\nquit\n")
            log = d / "metrics.jsonl"
            cmd = ([] if headless else wrap) + [str(exe), "--config", str(d / "cfg"), "--script", str(d / "steps.txt")] + (["--headless"] if headless else []) + [str(d)]
            t0 = time.time()
            p = subprocess.Popen(cmd, env=dict(os.environ, SIDEBENCH_METRICS_FILE=str(log)), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(14)  # by now the caret rests too
            pid = p.pid
            if wrap and not headless:
                pid = int(subprocess.run(["pgrep", "-n", "-x", exe.name[:15]], capture_output=True, text=True).stdout or 0)
            row = {"window": not headless}
            try:
                a = usage(pid)
                time.sleep(4)
                b = usage(pid)
                row |= {"memory_mb": round(b[0], 1), "private_mb": round(b[1], 1), "idle_cpu_percent": round((b[2] - a[2]) / 4 * 100, 1)}
            except (ValueError, FileNotFoundError, IndexError, ProcessLookupError) as e:
                row["error"] = repr(e)
            out, err = p.communicate(timeout=90)
            events = {r["event"]: r for r in map(json.loads, log.read_text().splitlines())} if log.exists() else {}
            row["first_frame_ms"] = float(events["boot_ready"]["ms"]) if "boot_ready" in events else None
            if "pty_first_byte" in events and "boot_ready" in events:
                row["from_start_to_first_frame_ms"] = round(events["boot_ready"]["tsMs"] - t0 * 1000) if events["boot_ready"]["tsMs"] > 1e12 else None
            row["frames"] = out.strip()
            if p.returncode or err.strip():
                row["exit"], row["stderr"] = p.returncode, err.strip()[-400:]
            print(json.dumps(row), flush=True)
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
