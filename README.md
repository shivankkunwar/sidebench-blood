<p align="center"><img src="app/native/icon.png" width="88" height="88" alt=""></p>
<h1 align="center">Sidebench</h1>
<p align="center"><b>Run your coding agents on one side. Check their work on the other.</b><br>
A small, fast desktop app for Windows, macOS and Linux.</p>

<p align="center"><img src="docs/tour.gif" width="900" alt="Three terminals, one with an agent that waits for an answer. Then the changed file side by side, staging it, writing a message and committing."></p>

<p align="center"><b><a href="https://github.com/shivankkunwar/sidebench-blood/releases/latest">Download Sidebench</a></b></p>

## What is it?

Coding agents such as Claude Code, Codex or OpenCode run in a terminal. They change your files quickly. You still have to
see which one needs you, and check what each one changed.

Sidebench puts both jobs in one window. Press <kbd>Alt</kbd>+<kbd>E</kbd> to jump between them.

### 1. Run room: your terminals

![Run room: an agent waits for an answer, next to a server and a test run](docs/run-room.png)

- Split the window into as many terminals as you need, one space per project.
- **An orange dot means "this agent needs you".** Green means it is working.
- Pin a command, such as `claude`, and it starts again the next time you open the app.
- See the branch, the number of changed files and the open ports of each project.

### 2. Review room: what changed

![Review room: changed files, commit history, and old and new code side by side](docs/review-room.png)

- See old and new code side by side, and edit the new side right there.
- Keep, undo or stage one change at a time, then commit, pull and push.
- See your branches as a graph.
- Search the project, open files by name, and edit them with colours, folds and many cursors.

## Install

Get the file for your system from the [latest release](https://github.com/shivankkunwar/sidebench-blood/releases/latest).

| System | File | Then |
|---|---|---|
| Windows, x64 | `…windows_x64.zip` | Unzip it and start `Sidebench.exe`. |
| macOS, Apple chip | `…macos_arm64.dmg` | Drag it to Applications, then run `xattr -cr /Applications/Sidebench.app` once. |
| Ubuntu 24.04 or newer | `….deb` | `sudo apt install ./sidebench_*.deb` |
| Other new Linux, x64 | `….tar.gz` | Unpack it and start `sidebench/sidebench`. |

The app is not signed yet, so Windows may warn you: choose **More info**, then **Run anyway**. You also need
[git](https://git-scm.com).

## Shortcuts to start with

On macOS use <kbd>Cmd</kbd> in place of <kbd>Alt</kbd>.

| Keys | What it does |
|---|---|
| <kbd>Alt</kbd>+<kbd>E</kbd> | Switch between Run and Review |
| <kbd>Alt</kbd>+<kbd>N</kbd> | New space for a project |
| <kbd>Alt</kbd>+<kbd>P</kbd> | Open a file by name |
| <kbd>Alt</kbd>+<kbd>Shift</kbd>+<kbd>G</kbd> | Changes and commits |
| <kbd>Alt</kbd>+<kbd>Shift</kbd>+<kbd>F</kbd> | Search the project |

## Small and fast

This is the [first Sidebench](https://github.com/shivankkunwar/sidebench) written again in [Blood](https://blood-lang.org).
The first one has a web browser inside. This one draws its own window.

| | First Sidebench | This one |
|---|---|---|
| Ready to use after | 1.65 s | **0.42 s** |
| Memory of its own | 174 MB | **40 MB** |
| Program file | 13.7 MB | **5.5 MB** |

<sub>Middle value of 7 runs each on the same Windows machine without a graphics card, shells not counted. Measured with
[tests/compare.py](tests/compare.py).</sub>

It is new: each release is tested on Windows, macOS and Linux, but few people have used it yet. If something looks wrong,
please [open an issue](https://github.com/shivankkunwar/sidebench-blood/issues).

<details>
<summary><b>For developers: build, test, find your way</b></summary>

### Build

1. Install [Blood](https://blood-lang.org) 0.0.25. On Windows also LLVM and the Visual Studio C++ tools.
2. Run `blood pkg fetch`, then `blood build sidebench.main -o sidebench` (`sidebench.exe` on Windows).
3. Start it: `./sidebench [FOLDER]`.

Linux also needs Clang 19, [wgpu-native](https://github.com/gfx-rs/wgpu-native) v29 and the packages listed in
[ci.yml](.github/workflows/ci.yml).

### Test

```sh
blood test core code app              # 85 tests of parts and single frames
python3 tests/verify.py --shots shots # 35 scenarios in the real program: mouse, keys, shells, git
python3 tests/measure.py --bin sidebench
python3 tests/pictures.py --bin sidebench  # the pictures on this page, from a demo project
tools/package.sh                      # a zip, .dmg or .deb in dist/
```

`sidebench --headless --script steps.txt` runs any steps without a window. The steps are listed in
[app/drive.blood](app/drive.blood).

### Where things are

| Folder | What |
|---|---|
| `core/` | git, files, search, layout, settings, agent state. No screen. |
| `code/` | text buffer, editing, colours, diffs. No screen, no files. |
| `app/` | the window: state, drawing, input, terminals. |
| `pkg/` | copies of three Blood packages, see [VENDOR.md](pkg/VENDOR.md). |
| `tests/` | end-to-end checks and measurements. |

Third-party parts: [THIRD_PARTY.md](THIRD_PARTY.md).

</details>

---

Thank you, [@kitlangton](https://github.com/kitlangton) ([on X](https://x.com/kitlangton)) and the team at Anomaly, for [Blood](https://github.com/anomalyco/blood). ❤️
