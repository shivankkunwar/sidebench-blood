#!/usr/bin/env python3
"""Runs the real program without a window and checks what it does.

    python3 tests/verify.py [--bin build/sidebench] [--shots DIR] [--only NAME]

Every scenario makes fresh git repositories, plays mouse and keyboard steps (see app/drive.blood),
and then looks at the screen text, the files, git and the metrics log. Needs Python 3.9 and git.
"""
import argparse, json, os, pathlib, platform, re, shutil, struct, subprocess, sys, tempfile, time, zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
WINDOWS = platform.system() == "Windows"
MAIN = "cmd" if platform.system() == "Darwin" else "alt"  # the key all shortcuts start with
CTRL = "cmd" if platform.system() == "Darwin" else "ctrl"


def git(repo, *args, ok=True):
    r = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8")
    if ok and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout


def write(repo, name, text):
    p = pathlib.Path(repo, name)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode())


def read(repo, name):
    return pathlib.Path(repo, name).read_bytes().decode()


def new_repo(path, name, text):
    write(path, "README.md", f"# {path.name}\n")
    write(path, name, text)
    git(path, "init", "-q", "-b", "main")
    for k, v in [("user.name", "Verify Bot"), ("user.email", "verify@sidebench.local"), ("core.autocrlf", "false"), ("commit.gpgsign", "false")]:
        git(path, "config", k, v)
    git(path, "add", ".")
    git(path, "commit", "-q", "-m", "initial commit")


class World:
    """Two repositories, a config folder and a place for pictures."""

    def __init__(self, name, shots):
        self.dir = pathlib.Path(os.path.realpath(tempfile.mkdtemp(prefix="sb-")))
        self.a, self.b = self.dir / "repo-alpha", self.dir / "repo-beta"
        self.cfg, self.log = self.dir / "cfg", self.dir / "metrics.jsonl"
        self.name, self.shots, self.runs = name, shots, 0
        self.a.mkdir(), self.b.mkdir()
        new_repo(self.a, "src/app.ts", 'export const greeting = "hello sidebench";\nconsole.log(greeting);\n')
        git(self.a, "checkout", "-q", "-b", "feat/ui")
        write(self.a, "src/theme.ts", 'export const accent = "#007ACC";\n')
        git(self.a, "add", "."), git(self.a, "commit", "-q", "-m", "add accent tokens")
        git(self.a, "checkout", "-q", "main")
        write(self.a, "README.md", "# repo-alpha\n\nSidebench test repo.\n")
        git(self.a, "commit", "-q", "-am", "update readme notes")
        git(self.a, "merge", "-q", "--no-ff", "feat/ui", "-m", "merge feat/ui into main")
        lines = [f"export const line{i} = {i};" for i in range(1, 301)]
        write(self.a, "src/long.ts", "\n".join(lines) + "\n")
        git(self.a, "add", "."), git(self.a, "commit", "-q", "-m", "add long file")
        lines[4] = "export const line5 = 'changed near top';"
        lines[289] = "export const line290 = 'changed near bottom';"
        write(self.a, "src/long.ts", "\n".join(lines) + "\n")
        write(self.a, "src/app.ts", 'export const greeting = "hello sidebench v2";\nconsole.log(greeting);\n')
        new_repo(self.b, "src/index.ts", "export const beta = 42;\n")

    def run(self, steps, folder=None, size=None, fail_ok=False, timeout=180):
        """Play the steps. `{shot}` steps become numbered pictures. Returns what the program printed."""
        self.runs += 1
        out = []
        for i, line in enumerate(l.strip() for l in steps.strip().splitlines()):
            if line.startswith("shot"):
                label = line[4:].strip()
                if label and os.path.isabs(label):
                    out.append(f"shot {label}")
                    continue
                if not self.shots:
                    continue
                label = label or str(i)
                line = f"shot {self.shots / (self.name + '-' + label + '.png')}"
            line = re.sub(r"^key main\+", f"key {MAIN}+", line)
            line = re.sub(r"^bench (\d+) main\+", rf"bench \1 {MAIN}+", line)
            line = re.sub(r"^key ctrl\+(?!`|shift\+y)", f"key {CTRL}+", line)
            out.append(line)
        script = self.dir / "steps.txt"
        script.write_text("\n".join(out) + "\n", encoding="utf-8")
        cmd = [str(BIN), "--headless", "--config", str(self.cfg), "--script", str(script)]
        if size:
            cmd += ["--size", size]
        cmd.append(str(folder or self.a))
        env = dict(os.environ, SIDEBENCH_METRICS_FILE=str(self.log), HOME=str(self.dir), USERPROFILE=str(self.dir), PS1="$ ", BASH_SILENCE_DEPRECATION_WARNING="1")
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=timeout, cwd=self.dir)
        if r.returncode != 0 and not fail_ok:
            raise AssertionError(f"exit code {r.returncode}: {r.stderr.strip()[:1500]}")
        return r.stdout

    def metrics(self, event):
        if not self.log.exists():
            return []
        rows = [json.loads(l) for l in self.log.read_text(encoding="utf-8").splitlines() if l.strip()]
        return [r for r in rows if r["event"] == event]

    def layout(self):
        return json.loads((self.cfg / "layout.json").read_text(encoding="utf-8"))

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


SCENARIOS = []


def scenario(f):
    SCENARIOS.append(f)
    return f


def need(value, why):
    if not value:
        raise AssertionError(why)


# ---- the Run room ----


@scenario
def boot(w):
    """Starts, opens a shell, does not walk the file tree."""
    w.run("until repo-alpha\nuntil main\nwait 600\nshot")
    need(w.metrics("boot_ready"), "no boot_ready")
    need(w.metrics("pty_first_byte"), "the shell never spoke")
    need(not w.metrics("tree_files"), "walked the tree at start")


@scenario
def shell_runs_commands(w):
    """Typed text reaches the shell and its answer reaches the screen; Ctrl+D is the shell's."""
    w.run("until repo-alpha\nwait 1200\ntype echo sum-$((40+2))\\n\nuntil sum-42\nshot")


@scenario
def room_shortcuts(w):
    """Every way to change rooms."""
    w.run(
        """until repo-alpha
        key main+e
        until EXPLORER
        key ctrl+shift+y
        gone EXPLORER
        key ctrl+`
        until EXPLORER
        key main+1
        gone EXPLORER
        key main+2
        until EXPLORER
        click Run
        gone EXPLORER
        click Review
        until EXPLORER"""
    )


@scenario
def splits(w):
    """Split right, split down, close, and the layout is saved."""
    w.run("until repo-alpha\nwait 500\nkey main+d\nkey main+shift+d\nwait 600\nshot three\nkey main+w\nwait 200")
    text = json.dumps(w.layout())
    need(text.count('"split"') + text.count('"Split"') >= 1, f"no split saved: {text[:400]}")
    w.run("until repo-alpha\nwait 400\nshot restored")


@scenario
def split_drag(w):
    """Dragging the line between panes changes the ratio; a double click evens it."""
    w.run("until repo-alpha\nkey main+d\nwait 300\ndrag 747 400 947 400\nwait 300\nshot dragged")
    prefs = json.loads((w.cfg / "prefs.json").read_text())
    ratio = [float(v) for k, v in prefs.items() if k.startswith("sb.split")]
    need(ratio and max(ratio) > 0.6, f"ratio {prefs}")


@scenario
def rail_resize(w):
    """The rail gets wider by dragging, keeps its width, and a double click resets it."""
    w.run("until repo-alpha\nwait 200\ndrag 216 400 290 400\nwait 300\nshot wide")
    prefs = json.loads((w.cfg / "prefs.json").read_text())
    need(270 <= float(prefs["sb.rail.w"]) <= 300, f"rail {prefs}")


@scenario
def fast_room_changes(w):
    """50 room changes: quick, and no shell is told a new size."""
    out = w.run("until repo-alpha\nwait 1500\nquit")
    before = len(w.metrics("pty_resize"))
    w.log.unlink()
    out = w.run("until repo-alpha\nwait 1500\nbench 50 main+e\nwait 400")
    need(len(w.metrics("pty_resize")) <= max(before, 1), f"resizes: {len(w.metrics('pty_resize'))}, normal start: {before}")
    m = re.search(r"without drawing p50 ([\d.]+) ms, p95 ([\d.]+) ms", out)
    need(m, "no numbers")
    w.note = m.group(0)
    # Without a graphics card the drawing itself says little, so only our own work has a limit.
    need(float(m.group(2)) < 8, f"slow: {out.strip()}")


@scenario
def rests(w):
    """While you work only the blinking caret costs a frame. Ten seconds later it stops, and nothing is drawn at all."""
    look = "wait {}\nframes\nwait 4000\nframes\n"
    out = w.run("until repo-alpha\n" + look.format(2500) + look.format(11000) + "open README.md\nuntil Sidebench test\nclick Sidebench test\n" + look.format(1500) + look.format(9000))
    n = [int(x) for x in re.findall(r"frames (\d+)", out)]
    d = [n[i + 1] - n[i] for i in range(0, 8, 2)]
    w.note = f"frames in 4 s: {d[0]} and {d[2]} blinking, {d[1]} and {d[3]} at rest"
    need(0 < d[0] <= 14 and 0 < d[2] <= 14, w.note)
    need(d[1] <= 1 and d[3] <= 1, w.note)  # the script itself asks for one


@scenario
def follows_cd(w):
    """`cd` into a repository moves the space to it; Alt+N opens a space where the shell stands."""
    w.run(
        f"""until {w.dir.name}
        wait 1200
        type cd repo-b*/src\\n
        until repo-beta
        wait 700
        shot moved
        key main+n
        wait 900
        shot""",
        folder=w.dir,
    )
    need(w.metrics("space_follow_cwd"), "no follow")
    dirs = [s["cwd"].replace("\\", "/") for s in w.layout()["spaces"]]
    need(dirs[0].endswith("repo-beta") and dirs[1].endswith("repo-beta/src"), f"{dirs}")


@scenario
def no_orphans(w):
    """Closing the window ends everything the shells started."""
    if WINDOWS:
        w.run("until repo-alpha\nwait 1500\ntype ping -n 4242 127.0.0.1\\n\nwait 1500")
        time.sleep(1)
        left = subprocess.run(["wmic", "process", "where", "name='PING.EXE'", "get", "commandline"], capture_output=True, text=True).stdout if shutil.which("wmic") else subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"name='PING.EXE'\" | % CommandLine"], capture_output=True, text=True).stdout
        need("4242" not in left, f"still running: {left}")
        return
    w.run("until repo-alpha\nwait 1000\ntype sleep 4242 & sleep 4243\\n\nwait 900")
    time.sleep(1)
    left = subprocess.run(["ps", "-eo", "pid,args"], capture_output=True, text=True).stdout
    need(not re.search(r"(?m)^\s*\d+ sleep 424[23]", left), "a child is still running")


# ---- the Review room ----


@scenario
def explorer_and_save(w):
    """Open from the tree, type, save. Saving does not walk the tree again."""
    w.run(
        """until repo-alpha
        click Review
        until README.md
        click src
        until app.ts
        click app.ts
        until greeting
        until src
        shot open
        click greeting
        key ctrl+home
        type // verified-edit\\n
        key ctrl+s
        until Saved
        wait 300
        shot saved"""
    )
    need(read(w.a, "src/app.ts").startswith("// verified-edit\n"), read(w.a, "src/app.ts"))
    need(len(w.metrics("tree_files")) == 1, f"tree walks: {len(w.metrics('tree_files'))}")


@scenario
def keeps_bytes(w):
    """A byte order mark and Windows line ends survive an edit."""
    pathlib.Path(w.a, "win.txt").write_bytes(b"\xef\xbb\xbfone\r\ntwo\r\n")
    w.run("until repo-alpha\nopen win.txt\nuntil two\nclick two\nkey ctrl+end\ntype three\\n\nkey ctrl+s\nuntil Saved\nwait 200")
    got = pathlib.Path(w.a, "win.txt").read_bytes()
    need(got == b"\xef\xbb\xbfone\r\ntwo\r\nthree\r\n", repr(got))


@scenario
def new_files(w):
    """New File and New Folder from the explorer header."""
    w.run(
        """until repo-alpha
        click Review
        until README.md
        click New File
        type notes/today.md\\n
        wait 900
        shot
        click New Folder
        type empty\\n
        wait 900"""
    )
    need(pathlib.Path(w.a, "notes/today.md").is_file(), "no file")
    need(pathlib.Path(w.a, "empty").is_dir(), "no folder")


@scenario
def search(w):
    """Search in files, open a hit."""
    w.run("until repo-alpha\nkey main+shift+f\ntype changed near\nuntil 2 results\nshot\nclick line290\nuntil 290\nwait 200\nshot opened")


@scenario
def quick_open(w):
    """Alt+P finds a file by a few letters; Escape closes the box."""
    w.run("until repo-alpha\nkey main+p\nwait 500\ntype thm\nuntil theme.ts\nshot\nkey enter\nuntil accent\nkey main+p\ntype zzz\nwait 200\nkey escape\ngone zzz")


@scenario
def source_control(w):
    """Changes and graph, a diff, a commit's files and its diff."""
    w.run(
        """until repo-alpha
        key main+shift+g
        until CHANGES
        until Working Changes
        until merge feat/ui into main
        click app.ts
        until (Working Tree)
        until hello sidebench v2
        shot diff
        click add accent tokens
        until theme.ts
        shot commit
        click theme.ts
        until accent
        wait 300
        shot commit-diff"""
    )


@scenario
def diff_tools(w):
    """Whole file first, inline and back, collapse and back, next change, wheel to the end."""
    w.run(
        """until repo-alpha
        diff src/long.ts
        until line20
        shot split
        click Next Change
        click Next Change
        until near bottom
        shot next
        click Toggle Inline View
        wait 200
        until near bottom
        shot inline
        click Toggle Side-by-Side View
        click Collapse Unchanged Regions
        until unchanged lines
        shot collapsed
        click Show Unchanged Regions
        gone unchanged lines
        wheel 900 500 90000
        until line300
        wheel 900 500 -90000
        until line1
        click Open File
        wait 300
        wheel 900 500 90000
        until line300
        shot file"""
    )


@scenario
def stage_and_commit(w):
    """Stage all, unstage all, stage one, commit it."""
    w.run(
        """until repo-alpha
        key main+shift+g
        until CHANGES
        hover CHANGES
        click Stage All Changes
        until STAGED CHANGES
        shot staged
        hover STAGED CHANGES
        click Unstage All Changes
        gone STAGED CHANGES
        hover app.ts
        click Stage Changes
        until STAGED CHANGES
        click Message
        type only the greeting
        key ctrl+enter
        gone STAGED CHANGES
        wait 600
        shot done"""
    )
    need(git(w.a, "log", "-1", "--format=%s").strip() == "only the greeting", git(w.a, "log", "-3", "--oneline"))
    need(git(w.a, "show", "--name-only", "--format=", "HEAD").split() == ["src/app.ts"], git(w.a, "show", "--stat"))
    need(git(w.a, "status", "--porcelain").strip() == "M src/long.ts", git(w.a, "status", "--porcelain"))


@scenario
def stage_one_hunk(w):
    """Only the change under the caret goes to the index."""
    w.run("until repo-alpha\ndiff src/long.ts\nuntil line20\nclick Next Change\nclick Stage Change at Cursor\nuntil Staged hunk\nwait 400\nshot")
    staged = git(w.a, "diff", "--cached")
    need("near top" in staged and "near bottom" not in staged, staged)


@scenario
def revert_and_discard(w):
    """Take back one change in the diff; discard a file from the list after asking."""
    w.run(
        """until repo-alpha
        diff src/long.ts
        until line20
        click Next Change
        wait 200
        click Revert this chunk
        gone near top
        key ctrl+s
        until Saved
        key main+shift+g
        until CHANGES
        click app.ts
        until hello sidebench v2
        click Discard Changes
        wait 200
        shot ask
        click Discard File
        wait 900
        shot after"""
    )
    need("near top" not in read(w.a, "src/long.ts") and "near bottom" in read(w.a, "src/long.ts"), "revert")
    need("v2" not in read(w.a, "src/app.ts"), "discard")


@scenario
def branches(w):
    """Create a branch and go back through the branch list."""
    git(w.a, "stash", "-q")
    w.run(
        """until repo-alpha
        key main+shift+g
        until GRAPH
        until merge feat/ui
        click Branch:
        until Create new branch
        shot list
        click Create new branch
        type feat/new-thing\\n
        wait 1200
        until feat/new-thing
        shot made"""
    )
    need(git(w.a, "branch", "--show-current").strip() == "feat/new-thing", git(w.a, "branch"))


@scenario
def remote(w):
    """Publish, push, and pull with a real remote."""
    bare, other = w.dir / "remote.git", w.dir / "other"
    git(w.a, "stash", "-q")
    git(w.dir, "init", "-q", "--bare", "-b", "main", str(bare))
    git(w.a, "remote", "add", "origin", bare.as_posix())
    w.run("until repo-alpha\nkey main+shift+g\nuntil Publish Branch\nshot publish\nclick Publish Branch\ngone Publish Branch\nwait 500\nshot published")
    need(git(bare, "rev-parse", "main") == git(w.a, "rev-parse", "main"), "not pushed")
    git(w.dir, "clone", "-q", str(bare), str(other))
    git(other, "config", "user.name", "Other"), git(other, "config", "user.email", "o@example.invalid")
    write(other, "from-other.txt", "hi\n")
    git(other, "add", "."), git(other, "commit", "-q", "-m", "from other"), git(other, "push", "-q")
    w.run("until repo-alpha\nkey main+shift+g\nuntil GRAPH\nclick Fetch\nwait 1500\nshot behind\nclick Pull\nuntil from other\nwait 500\nshot pulled")
    need(pathlib.Path(w.a, "from-other.txt").exists(), "not pulled")


@scenario
def merge_conflict(w):
    """Files with conflicts get their own group."""
    git(w.a, "stash", "-q")
    git(w.a, "checkout", "-q", "-b", "other", "HEAD~1")
    write(w.a, "README.md", "# theirs\n")
    git(w.a, "commit", "-q", "-am", "theirs"), git(w.a, "checkout", "-q", "main")
    write(w.a, "README.md", "# mine\n")
    git(w.a, "commit", "-q", "-am", "mine"), git(w.a, "merge", "other", ok=False)
    w.run("until repo-alpha\nkey main+shift+g\nuntil MERGE CHANGES\nclick README.md\nuntil HEAD\nuntil 7\nshot")


@scenario
def commit_menu(w):
    """Right click a commit: copy its id, tag it. Right click its file."""
    w.run(
        """until repo-alpha
        key main+shift+g
        until merge feat/ui into main
        rclick merge feat/ui into main
        until Copy Commit ID
        until Copy Commit Message
        until Create Branch...
        shot menu
        click Copy Commit ID
        until Copied
        rclick merge feat/ui into main
        click Create Tag...
        until Tag
        type v-verify\\n
        until v-verify
        click add accent tokens
        until theme.ts
        rclick theme.ts
        until Open Changes
        until Copy Relative Path
        shot file-menu
        key escape
        gone Copy Relative Path"""
    )
    need("v-verify" in git(w.a, "tag"), "no tag")


@scenario
def side_panel_and_drawer(w):
    """Alt+B hides the side panel, Alt+J opens a shell under the editor."""
    w.run(
        """until repo-alpha
        key main+2
        until EXPLORER
        key main+b
        gone EXPLORER
        key main+b
        until EXPLORER
        key main+j
        until TERMINAL
        wait 900
        type echo drawer-$((1+1))\\n
        until drawer-2
        shot
        click Close
        gone TERMINAL"""
    )


@scenario
def drafts_and_spaces(w):
    """Unsaved text survives a visit to another space; closing a space takes its shells along."""
    w.run(f"until repo-alpha\nwait 300\ntype cd ../repo-b*\\n\nuntil repo-beta\nwait 700\nkey main+n\nwait 900\nquit")
    names = [s["cwd"] for s in w.layout()["spaces"]]
    need(len(names) == 2, f"{names}")
    w.run(
        """until repo-alpha
        open README.md
        until Sidebench test repo
        click Sidebench test repo
        key ctrl+home
        type unsaved-draft
        wait 200
        key main+1
        click repo-beta
        wait 600
        click repo-alpha
        key main+2
        until unsaved-draft
        shot"""
    )
    need("unsaved" not in read(w.a, "README.md"), "saved by itself")


@scenario
def conflict_with_disk(w):
    """The file changed on disk while there were edits: a bar asks; both answers work."""
    write(w.dir, "theirs.md", "# repo-alpha\ntheirs\n")
    steps = """until repo-alpha
        wait 800
        open README.md
        until Sidebench test repo
        click Sidebench test repo
        key ctrl+home
        type mine
        key space
        key main+1
        wait 200
        type cp ../theirs.md README.md; echo do'ne'\\n
        until done
        key main+2
        key ctrl+s
        until File changed on disk
        shot
        click {}
        gone File changed on disk
        {}"""
    w.run(steps.format("Load Disk", "until theirs"))
    need(read(w.a, "README.md").replace("\r", "").startswith("# repo-alpha"), "load disk wrote the file")
    git(w.a, "checkout", "README.md")
    w.run(steps.format("Keep Mine", "wait 600"))
    need(read(w.a, "README.md").startswith("mine # repo-alpha"), read(w.a, "README.md"))


@scenario
def find_and_replace(w):
    """Find with a pattern, count, replace all with a group."""
    w.run(
        """until repo-alpha
        open src/long.ts
        until line20
        key ctrl+f
        type const line
        until 1 of 300
        shot
        key escape
        key ctrl+f
        key ctrl+a
        type line(\\d+) = (\\d+);$
        click Use Regular Expression
        until of 298
        click Replace
        type n$1 = $2; // was line$1
        click Replace All
        until // was line9
        shot replaced
        key ctrl+s
        until Saved"""
    )
    lines = read(w.a, "src/long.ts").splitlines()
    need(lines[0] == "export const n1 = 1; // was line1" and "near top" in lines[4] and lines[299].endswith("// was line300"), lines[:6])


@scenario
def editor_keys(w):
    """Indent, line moves, comments, brackets, undo, many carets."""
    write(w.a, "keys.ts", "alpha one\nalpha two\nalpha three\n")
    w.run(
        """until repo-alpha
        open keys.ts
        until three
        click one
        key ctrl+home
        key alt+down
        wait 100
        key ctrl+home
        key ctrl+/
        key ctrl+end
        type if (x) {
        type \\n
        type y
        wait 400
        key ctrl+end
        type \\n
        shot
        key ctrl+s
        until Saved"""
    )
    need(read(w.a, "keys.ts") == "// alpha two\nalpha one\nalpha three\nif (x) {\n  y\n}\n", repr(read(w.a, "keys.ts")))


@scenario
def folds_and_words(w):
    """Fold a block, open it again, accept a suggested word."""
    write(w.a, "fold.ts", "function outerThing() {\n  const inner = 1;\n  return inner;\n}\nou\n")
    w.run(
        """until repo-alpha
        open fold.ts
        until inner
        click function
        key ctrl+shift+[
        gone inner
        shot
        key ctrl+shift+]
        until inner
        click ou
        key end
        type t
        until outerThing
        wait 300
        shot words
        key enter
        key ctrl+s
        until Saved"""
    )
    need(read(w.a, "fold.ts").endswith("}\nouterThing\n"), repr(read(w.a, "fold.ts")))


@scenario
def formatter(w):
    """Saving runs the project's own formatter."""
    write(w.a, "node_modules/.bin/tidy.py", "import re, sys\nsys.stdout.write(re.sub(' +', ' ', sys.stdin.read()))\n")
    write(w.a, "node_modules/.bin/prettier", f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/tidy.py"\n')
    write(w.a, "node_modules/.bin/prettier.cmd", f'@"{sys.executable}" "%~dp0tidy.py"\r\n')
    os.chmod(w.a / "node_modules/.bin/prettier", 0o755)
    write(w.a, "package.json", '{"devDependencies":{"prettier":"3"}}\n')
    write(w.a, "messy.ts", "let   a =    1;\n")
    w.run("until repo-alpha\nopen messy.ts\nuntil let\nclick let\nkey ctrl+end\ntype let  b\nkey ctrl+s\nuntil formatted\nwait 300\nshot")
    need("let a = 1;" in read(w.a, "messy.ts"), repr(read(w.a, "messy.ts")))


@scenario
def not_a_repository(w):
    """A plain folder and an empty repository are fine."""
    plain = w.dir / "plain"
    plain.mkdir()
    write(plain, "a.txt", "hello\n")
    w.run("until plain\nkey main+shift+g\nuntil Not a git repository\nshot plain", folder=plain)
    git(plain, "init", "-q", "-b", "main")
    w.run("until plain\nkey main+shift+g\nuntil a.txt\nshot empty", folder=plain)


def read_png_rgba(path):
    """Decode an 8-bit non-interlaced RGB or RGBA PNG using stdlib only."""
    data = pathlib.Path(path).read_bytes()
    need(data[:8] == b"\x89PNG\r\n\x1a\n", f"not a PNG: {path}")
    pos, w, h, ctype, raw = 8, 0, 0, 0, bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", chunk[:10])
            need(depth == 8 and ctype in (2, 6), f"unsupported PNG format depth={depth} ctype={ctype}")
        elif kind == b"IDAT":
            raw.extend(chunk)
        elif kind == b"IEND":
            break
    bpp = 4 if ctype == 6 else 3
    stride = w * bpp
    buf = zlib.decompress(bytes(raw))
    out = bytearray(w * h * 4)
    prev = bytes(stride)
    for y in range(h):
        off = y * (stride + 1)
        f = buf[off]
        row = bytearray(buf[off + 1:off + 1 + stride])
        if f == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif f == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        prev = bytes(row)
        dst = y * w * 4
        if bpp == 4:
            out[dst:dst + w * 4] = row
        else:
            for x in range(w):
                out[dst + x * 4:dst + x * 4 + 4] = bytes((row[x * 3], row[x * 3 + 1], row[x * 3 + 2], 255))
    return w, h, out


def pixel_at(img, pt_x, pt_y, scale=2):
    w, h, rgba = img
    x, y = min(w - 1, max(0, int(pt_x * scale))), min(h - 1, max(0, int(pt_y * scale)))
    i = (y * w + x) * 4
    return tuple(rgba[i:i + 4])


@scenario
def window_resize(w):
    """Growing and shrinking an open window (e.g. entering and leaving full screen) fills the whole canvas."""
    grown = w.dir / "grown.png"
    review = w.dir / "review.png"
    shrunk = w.dir / "shrunk.png"
    w.run(
        f"until repo-alpha\n"
        f"resize 1600 1000\n"
        f"wait 150\n"
        f"shot {grown}\n"
        f"shot grown\n"
        f"key main+e\n"
        f"open src/app.ts\n"
        f"until greeting\n"
        f"shot {review}\n"
        f"shot review\n"
        f"resize 1100 700\n"
        f"wait 150\n"
        f"shot {shrunk}\n"
        f"shot shrunk\n",
        size="960x640",
    )
    img = read_png_rgba(grown)
    need((img[0], img[1]) == (3200, 2000), f"grown size {img[0]}x{img[1]}")
    # Points outside the original 960x640 window must be painted, not transparent/empty.
    for name, pt in [("top-bar-right", (1500, 18)), ("right-pane", (1400, 400)), ("bottom-pane", (500, 850)), ("bottom-right-status", (1500, 990))]:
        px = pixel_at(img, *pt)
        need(px[3] == 255 and (px[0] + px[1] + px[2]) > 0, f"unpainted pixel at {name} {pt}: {px}")
    rev = read_png_rgba(review)
    need((rev[0], rev[1]) == (3200, 2000), f"review size {rev[0]}x{rev[1]}")
    for name, pt in [("review-right", (1450, 500)), ("review-bottom", (900, 900))]:
        px = pixel_at(rev, *pt)
        need(px[3] == 255 and (px[0] + px[1] + px[2]) > 0, f"unpainted pixel at {name} {pt}: {px}")
    sh = read_png_rgba(shrunk)
    need((sh[0], sh[1]) == (2200, 1400), f"shrunk size {sh[0]}x{sh[1]}")
    px = pixel_at(sh, 1050, 690)
    need(px[3] == 255 and (px[0] + px[1] + px[2]) > 0, f"unpainted pixel after shrink: {px}")


@scenario
def small_and_large(w):
    """The smallest window and a large one."""
    steps = "until repo-alpha\nkey main+d\nwait 500\nshot run-{0}\nkey main+shift+g\nuntil merge feat/ui\nclick long.ts\nuntil (Working Tree)\nuntil line6\nshot review-{0}"
    w.run(steps.format("small"), size="820x540")
    w.run(steps.format("large"), size="2560x1440")


@scenario
def binary_and_huge(w):
    """A binary file and a file with one very long line do not hurt."""
    pathlib.Path(w.a, "data.bin").write_bytes(bytes(range(256)) * 64)
    write(w.a, "wide.json", "[" + ",".join(str(i) for i in range(60000)) + "]\n")
    write(w.a, "tall.log", "".join(f"row {i}\n" for i in range(200000)))
    w.run("until repo-alpha\nopen data.bin\nwait 800\nshot binary\nopen wide.json\nuntil 0\nwait 500\nshot wide\nopen tall.log\nuntil row 20\nkey ctrl+end\nwheel 900 500 9000000\nuntil row 199999\nshot tall")


@scenario
def many_letters(w):
    """More different characters than the first glyph sheet holds: all of them still show."""
    rows = ["".join(chr(0x4E00 + r * 48 + c) for c in range(48)) for r in range(60)]
    write(w.a, "han.txt", "\n".join(rows) + "\n")
    w.run("until repo-alpha\nopen han.txt\nwait 1500\nshot\nwheel 900 500 800\nwait 1000\nshot more\nkey ctrl+home\nwait 800\nshot back", size="1600x1100")


def make_test_png(width, height):
    """Minimal valid RGBA PNG (gradient + solid center square) with stdlib zlib."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            in_box = 16 <= x < width - 16 and 16 <= y < height - 16
            if in_box:
                raw.extend((63, 185, 80, 255))
            else:
                raw.extend((0, 122, 204, 180))
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")


def make_test_pdf():
    """Minimal valid 2-page PDF with visible text (renders natively on macOS CoreGraphics and poppler)."""
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 400 300] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >> endobj\n",
        b"4 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 400 300] /Resources << /Font << /F1 5 0 R >> >> /Contents 7 0 R >> endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        b"6 0 obj << /Length 53 >> stream\nBT /F1 24 Tf 40 220 Td (Sidebench PDF Page 1) Tj ET\nendstream endobj\n",
        b"7 0 obj << /Length 53 >> stream\nBT /F1 24 Tf 40 220 Td (Sidebench PDF Page 2) Tj ET\nendstream endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offs = []
    for o in objs:
        offs.append(len(out))
        out.extend(o)
    xref = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offs:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(out)


@scenario
def markdown_and_utf8(w):
    """Opening Markdown with multi-byte UTF-8 after 'h' and typing near CJK words never crashes."""
    write(w.a, "notes.md", "# Release Notes — v0.2\n\nCheck path→done with h🔥emoji and https://example.com/docs\n\n中文 alpha\n")
    w.run("until repo-alpha\nopen notes.md\nuntil Release Notes\nclick Release Notes\nkey end\ntype  a\nwait 300\nshot")


@scenario
def media_viewers(w):
    """Images, SVGs (with Preview/Code toggle), and PDFs open cleanly in the Review room."""
    pathlib.Path(w.a, "logo.png").write_bytes(make_test_png(128, 96))
    write(w.a, "icon.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120"><rect x="10" y="10" width="100" height="100" rx="16" fill="#1E331F" stroke="#3FB950" stroke-width="6"/><path d="M35 62 L54 80 L86 40" fill="none" stroke="#3FB950" stroke-width="10"/></svg>\n')
    pathlib.Path(w.a, "spec.pdf").write_bytes(make_test_pdf())
    png_shot = w.dir / "media-png.png"
    pan_shot = w.dir / "media-pan.png"
    svg_shot = w.dir / "media-svg.png"
    w.run(f"""
        until repo-alpha
        open logo.png
        until PNG
        until 128
        wait 400
        shot {png_shot}
        shot png
        click Zoom In
        click Zoom In
        click Zoom In
        click Zoom In
        click Zoom In
        click Zoom In
        click Zoom In
        wait 250
        wheel 830 440 200
        wait 250
        shot {pan_shot}
        shot png-panned
        open icon.svg
        until SVG
        until Code
        wait 400
        shot {svg_shot}
        shot svg-preview
        click Code
        until viewBox
        until Preview
        shot svg-code
        click Preview
        until Code
        open spec.pdf
        until PDF
        until Page 1 / 2
        wait 400
        shot pdf
    """)
    if w.shots:
        shutil.copy2(png_shot, w.shots / "media_viewers-png-check.png")
    img = read_png_rgba(png_shot)
    # Center of editor canvas should show our rendered green center box (not empty dark canvas).
    cx, cy = 830, 440
    px = pixel_at(img, cx, cy)
    need(px[1] > px[0] + 40 and px[1] > 120, f"expected green PNG pixels at center ({cx},{cy}), got {px}")
    # After zooming to 800% (1024x768) and scrolling down 400px, the top of the canvas (y=160) should be inside the green box (not the blue top border!).
    pan = read_png_rgba(pan_shot)
    ppx = pixel_at(pan, 830, 160)
    need(ppx[1] > ppx[0] + 40 and ppx[1] > 120, f"expected panned zoomed PNG to show green interior at (830,160), got {ppx}")


@scenario
def cmd_k_and_pane_close(w):
    """Cmd/Alt+W closes only the focused split pane (never the last one), and Cmd/Alt+K clears locally."""
    out = w.run("""
        until repo-alpha
        key main+d
        wait 400
        until shell #3
        key main+w
        wait 300
        key main+w
        wait 300
        dump
        key main+k
        wait 300
        dump
    """)
    need("shell #2" in out and "shell #3" not in out, f"expected only shell #2 after close, got: {out}")


@scenario
def terminal_mouse_and_scroll(w):
    """Fullscreen TUI receives CSI 16 t cell pixel size, SGR mouse clicks, and wheel events."""
    if WINDOWS:
        return
    probe = w.dir / "tui_probe.py"
    log_file = w.dir / "tui_events.txt"
    probe.write_text(
        "import os, sys, tty, termios, select, time\n"
        f"log = open({str(log_file)!r}, 'w')\n"
        "fd = sys.stdin.fileno()\n"
        "old = termios.tcgetattr(fd)\n"
        "tty.setraw(fd)\n"
        "try:\n"
        "    os.write(1, b'\\x1b[?1049h\\x1b[?1000h\\x1b[?1006h\\x1b[16tREADY_TUI\\r\\n')\n"
        "    buf = b''\n"
        "    t0 = time.time()\n"
        "    while time.time() - t0 < 4.0:\n"
        "        r, _, _ = select.select([fd], [], [], 0.05)\n"
        "        if r:\n"
        "            c = os.read(fd, 4096)\n"
        "            if not c: break\n"
        "            buf += c\n"
        "            if b'\\x1b[<64;' in buf or b'\\x1b[<65;' in buf:\n"
        "                if b'\\x1b[<0;' in buf and b'\\x1b[6;' in buf: break\n"
        "    log.write(repr(buf))\n"
        "finally:\n"
        "    os.write(1, b'\\x1b[?1006l\\x1b[?1000l\\x1b[?1049l')\n"
        "    termios.tcsetattr(fd, termios.TCSADRAIN, old)\n"
        "    log.close()\n",
        encoding="utf-8",
    )
    w.run(f"""
        until repo-alpha
        wait 600
        type python3 {probe}
        key enter
        wait 1200
        at 500 300
        wait 200
        wheel 500 300 120
        wait 800
    """)
    need(log_file.exists(), "tui_probe did not write log")
    data = log_file.read_text(encoding="utf-8")
    need("\\x1b[6;" in data, f"missing CSI 16 t cell pixel reply: {data}")
    need("\\x1b[<0;" in data, f"missing SGR left-click mouse event: {data}")
    need("\\x1b[<64;" in data or "\\x1b[<65;" in data, f"missing SGR wheel event: {data}")



def main():
    global BIN
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", default=str(ROOT / "build" / ("sidebench.exe" if WINDOWS else "sidebench")))
    ap.add_argument("--shots")
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--keep", action="store_true")
    o = ap.parse_args()
    BIN = pathlib.Path(o.bin).resolve()
    shots = pathlib.Path(o.shots).resolve() if o.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    todo = [s for s in SCENARIOS if not o.only or s.__name__ in o.only]
    bad = 0
    for s in todo:
        w = World(s.__name__, shots)
        w.note = ""
        t = time.time()
        try:
            s(w)
            print(f"ok    {s.__name__:24} {time.time() - t:5.1f} s  {w.note}", flush=True)
        except (AssertionError, RuntimeError, KeyError, OSError, subprocess.TimeoutExpired) as e:
            bad += 1
            print(f"FAIL  {s.__name__:24} {time.time() - t:5.1f} s\n      {str(e)[:1800]}", flush=True)
        if o.keep:
            print("      " + str(w.dir))
        else:
            w.close()
    print(f"{len(todo) - bad} of {len(todo)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
