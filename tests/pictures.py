#!/usr/bin/env python3
"""Takes the README pictures: plays the real program on a small demo project.

    python3 tests/pictures.py --bin build/sidebench --out docs

Linux or macOS. Needs git, Node 20 or newer, and ffmpeg for the moving picture.
"""
import argparse, os, pathlib, platform, shutil, subprocess

ap = argparse.ArgumentParser()
ap.add_argument("--bin", default="build/sidebench")
ap.add_argument("--out", default="docs")
ap.add_argument("--fonts", help="a folder of .ttf files to use, Linux only")
o = ap.parse_args()
BIN, OUT = pathlib.Path(o.bin).resolve(), pathlib.Path(o.out).resolve()
TOP = pathlib.Path("/tmp/demo")
if TOP.exists():
    shutil.rmtree(TOP)
APP, SITE, RAW = TOP / "weather-app", TOP / "landing-page", TOP / "raw"
RAW.mkdir(parents=True), OUT.mkdir(exist_ok=True)

FORECAST = '''import { fetchJson } from "./http.js";

const API = "https://api.example.com/forecast";

/** The next days for a city, coldest temperature first. */
export async function forecast(city, days = 5) {
  const data = await fetchJson(`${API}?q=${city}&days=${days}`);
  return data.list.map((day) => ({
    date: day.date,
    low: day.min,
    high: day.max,
  }));
}

export function toFahrenheit(celsius) {
  return celsius * 1.8 + 32;
}

export function label(day) {
  return `${day.date}: ${day.low} to ${day.high}`;
}
'''
FORECAST_NEW = FORECAST.replace("${API}?q=${city}&days", "${API}?q=${encodeURIComponent(city)}&days").replace(
    "  return data.list.map", "  if (!data.list) throw new Error(`No forecast for ${city}`);\n  return data.list.map").replace(
    "  return celsius * 1.8 + 32;", "  return Math.round(celsius * 1.8 + 32);").replace(
    'export function label(day) {\n  return `${day.date}: ${day.low} to ${day.high}`;', 'export function label(day, unit = "°C") {\n  return `${day.date}: ${day.low} to ${day.high} ${unit}`;')
HTTP = '''export async function fetchJson(url) {
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`HTTP ${answer.status}`);
  return answer.json();
}
'''
TEST = '''import test from "node:test";
import assert from "node:assert/strict";
import { toFahrenheit, label } from "../src/forecast.js";

test("freezing point", () => assert.equal(toFahrenheit(0), 32));
test("boiling point", () => assert.equal(toFahrenheit(100), 212));
test("label names both ends", () => assert.match(label({ date: "Mon", low: 3, high: 9 }), /3 to 9/));
'''
SERVER = '''import { createServer } from "node:http";

createServer((req, res) => res.end("ok")).listen(5173, () => {
  console.log("\\n  \\x1b[32mready\\x1b[0m  weather-app\\n");
  console.log("  local  \\x1b[36mhttp://localhost:5173/\\x1b[0m\\n");
});
'''
# Stands in for any command line agent: it reports, then rings the bell because it needs an answer.
AGENT = r'''#!/bin/sh
p() { printf "$1\n"; sleep 0.15; }
p ""
p "\033[1m> make city names with spaces work\033[0m"
p ""
p "\033[32m*\033[0m Read src/forecast.js"
p "\033[32m*\033[0m Edited src/forecast.js"
p "    \033[32m+\033[0m encode the city name in the address"
p "    \033[32m+\033[0m clear error when a city is unknown"
p "    \033[32m+\033[0m round Fahrenheit, add the unit"
p "\033[32m*\033[0m 3 tests pass"
p ""
p "Commit these changes? (y/n)"
printf "\a"
read answer
'''


def git(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="Sam", GIT_AUTHOR_EMAIL="sam@example.com", GIT_COMMITTER_NAME="Sam", GIT_COMMITTER_EMAIL="sam@example.com")
    subprocess.run(["git", *args], cwd=repo, check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def put(repo, name, text, commit=None):
    p = repo / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if commit:
        git(repo, "add", "."), git(repo, "commit", "-m", commit)


def project(repo):
    repo.mkdir()
    git(repo, "init", "-b", "main")
    put(repo, ".gitignore", "node_modules\nagent\n")


project(APP)
put(APP, "package.json", '{\n  "name": "weather-app",\n  "type": "module"\n}\n')
put(APP, "README.md", "# weather-app\n", "Start the project")
put(APP, "src/http.js", HTTP, "Add a small fetch helper")
git(APP, "tag", "v0.1.0")
git(APP, "checkout", "-b", "feat/forecast")
put(APP, "src/forecast.js", FORECAST, "Show the next five days")
put(APP, "tests/forecast.test.js", TEST, "Test the temperature maths")
git(APP, "checkout", "main")
put(APP, "server.js", SERVER, "Serve the page on port 5173")
git(APP, "merge", "--no-ff", "feat/forecast", "-m", "Merge feat/forecast")
git(APP, "checkout", "-b", "feat/dark-mode")
put(APP, "src/theme.css", ":root {\n  color-scheme: light dark;\n}\n", "Follow the system theme")
git(APP, "checkout", "main")
put(APP, "docs/usage.md", "# Usage\n\nRun `node server.js`.\n", "Write how to run it")
put(APP, "src/forecast.js", FORECAST_NEW)
put(APP, "README.md", "# weather-app\n\nA five day forecast for any city.\n")
put(APP, "agent", AGENT)
(APP / "agent").chmod(0o755)
project(SITE)
put(SITE, "index.html", "<h1>Hello</h1>\n", "First page")

# Name of each picture and how long it stays in the moving picture, in seconds.
FRAMES = [("run-1", 2.0), ("run-2", 1.6), ("run-3", 2.6), ("review-1", 3.0), ("review-2", 1.8), ("review-3", 2.4), ("quick", 1.8), ("editor", 2.4)]
STEPS = f"""
until weather-app
wait 900
type ./agent\\n
until Commit these
wait 500
shot {RAW}/run-1.png
click Split R
wait 900
type node server.js\\n
until localhost
wait 300
shot {RAW}/run-2.png
click Split B
wait 900
type node --test\\n
until duration_ms
wait 700
move 100 300
wait 100
shot {RAW}/run-3.png
key MAIN+shift+g
until forecast.js
wait 600
click forecast.js
until No forecas
wait 900
move 900 640
wait 200
shot {RAW}/review-1.png
hover forecast.js
wait 200
click Stage Changes
until STAGED
wait 500
click Message
type Handle city names with spaces
move 900 640
wait 200
shot {RAW}/review-2.png
key CTRL+enter
gone STAGED
wait 900
move 900 640
wait 200
shot {RAW}/review-3.png
key MAIN+p
wait 300
type fore
wait 500
shot {RAW}/quick.png
key enter
wait 600
key MAIN+shift+e
wait 900
move 900 640
wait 200
shot {RAW}/editor.png
wait 300
"""
MAC = platform.system() == "Darwin"
(TOP / "steps.txt").write_text(STEPS.replace("MAIN+", "cmd+" if MAC else "alt+").replace("CTRL+", "cmd+" if MAC else "ctrl+"))
for f in (".bashrc", ".bash_profile", ".profile"):
    (TOP / f).write_text("PS1='\\[\\033[36m\\]\\W\\[\\033[0m\\] $ '\n")
if o.fonts:
    shutil.copytree(o.fonts, TOP / ".fonts")
env = dict(os.environ, HOME=str(TOP), SHELL="/bin/bash", BASH_SILENCE_DEPRECATION_WARNING="1", GIT_AUTHOR_NAME="Sam", GIT_AUTHOR_EMAIL="sam@example.com", GIT_COMMITTER_NAME="Sam", GIT_COMMITTER_EMAIL="sam@example.com")
r = subprocess.run([BIN, "--headless", "--config", TOP / "cfg", "--script", TOP / "steps.txt", "--size", "1200x720", APP], env=env, cwd=TOP, capture_output=True, text=True)
if r.returncode:
    raise SystemExit(r.stderr[:3000])

# The bottom line shows how long this machine took to start, so it is cut off.
CUT = "crop=iw:ih-44:0:0"
for name, out in [("run-3", "run-room"), ("review-1", "review-room")]:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", RAW / f"{name}.png", "-vf", CUT, OUT / f"{out}.png"], check=True)
(TOP / "frames.txt").write_text("".join(f"file '{RAW}/{n}.png'\nduration {t}\n" for n, t in FRAMES) + f"file '{RAW}/{FRAMES[-1][0]}.png'\n")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", TOP / "frames.txt", "-vf",
                CUT + ",scale=1200:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=single[p];[b][p]paletteuse=dither=none:new=1", "-fps_mode", "vfr", OUT / "tour.gif"], check=True)
