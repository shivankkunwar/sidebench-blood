<img src="app/native/icon.png" width="64" height="64" alt="">

# Sidebench in Blood

Terminals for CLI agents on one side, git review on the other. This is [sidebench](https://github.com/shivankkunwar/sidebench)
written again in [Blood](https://blood-lang.org): one native program, no browser inside.

**Status:** new. 85 tests and 35 end-to-end scenarios pass on Windows, macOS and Linux. Not yet tried on many real PCs, and
the builds are not code-signed.

## Numbers

Both apps on the same Windows machine without a graphics card, median of 7 runs, with `tests/compare.py`:

| | First Sidebench | This one |
|---|---|---|
| Program file | 13.7 MB | 5.5 MB |
| Start to ready | 1.65 s | 0.42 s |
| Memory of its own, one window (shells not counted) | 174 MB | 40 MB |
| Memory with shared parts, summed over processes | 387 MB | 66 MB |
| Processes | 7 | 1 |
| Processor at rest | 0.3 % | 0.3 % |

## What it does

- **Run room:** split terminals per project, agent state dots, pinned startup commands, a space that follows `cd`.
- **Review room:** explorer, search, quick open, source control, commit graph, side-by-side and inline diffs you can edit.
- **Editor:** colours for the same languages as the original, folds, many carets, find with patterns, word suggestions, minimap, save with the project's own formatter.
- **Git:** stage files or single changes, commit, branches, tags, cherry-pick, fetch, pull, push.

Shortcuts start with `Alt` (`Cmd` on macOS). They are shown in the app next to each action.

## Build

1. Install [Blood](https://blood-lang.org) 0.0.25. On Windows also LLVM and the Visual Studio C++ tools.
2. Run `blood pkg fetch`, then `blood build sidebench.main -o sidebench` (`sidebench.exe` on Windows).
3. Start it: `./sidebench [FOLDER]`.

Linux also needs Clang 19, [wgpu-native](https://github.com/gfx-rs/wgpu-native) v29 and the packages listed in
[ci.yml](.github/workflows/ci.yml).

## Test

```sh
blood test core code app              # parts and single frames
python3 tests/verify.py --shots shots # plays the real program: mouse, keys, shells, git; saves pictures
python3 tests/measure.py --bin sidebench
tools/package.sh                      # a zip, .dmg or .deb in dist/
```

`sidebench --headless --script steps.txt` runs any steps without a window. The steps are listed in
[app/drive.blood](app/drive.blood).

## Where things are

| Folder | What |
|---|---|
| `core/` | git, files, search, layout, settings, agent state. No screen. |
| `code/` | text buffer, editing, colours, diffs. No screen, no files. |
| `app/` | the window: state, drawing, input, terminals. |
| `pkg/` | copies of three Blood packages, see [VENDOR.md](pkg/VENDOR.md). |
| `tests/` | end-to-end checks and measurements. |

Third-party parts: [THIRD_PARTY.md](THIRD_PARTY.md).
