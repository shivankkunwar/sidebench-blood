<img src="app/native/icon.png" width="64" height="64" alt="">

# Sidebench in Blood

Terminals for CLI agents on one side, git review on the other. This is [sidebench](https://github.com/shivankkunwar/sidebench)
written again in [Blood](https://blood-lang.org): one native program, no browser inside.

**Status:** new. Tested end to end on Linux. Windows and macOS builds run in CI.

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
