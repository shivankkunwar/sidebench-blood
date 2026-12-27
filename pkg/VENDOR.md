# Copied packages

`ui`, `vt` and `pty` come from [Blood](https://github.com/anomalyco/blood) v0.0.25 (MIT, see the `LICENSE` in each folder).
They are copied, not linked, so Sidebench can carry fixes before Blood ships them.

What differs from v0.0.25:

- Tests, examples and the parts for phones and browsers are left out. The `package.blood` files only name what is left.
- `ui/terminal/transport.blood`: only local shells. The web client is gone, so the program links no network stack.
- `vt/encode.blood`: in the Windows key mode every typed character is a press and a release, so `..` never arrives as `...`.
- `ui/terminal/session.blood`: the cursor stops blinking after 10 quiet seconds, not 60, so a resting window draws nothing.
- `ui/win/`: two frame buffers in place of three, six of the eight pipelines are built when first used, and the glyph sheet
  starts at 1024 pixels and doubles when full. Less memory and a faster start. The ideas are from the community patches
  `win-memory-440` and `win-startup-5176` by robertbalazs (a public gist), written again here; their switch from software
  to hardware drawing during start is left out on purpose, as it can lose the first key press.

To update: copy the three folders from the new tag, apply this list again, change `toolchain` in `workspace.blood`,
and run `blood pkg lock`, `blood test` and `tests/verify.py`.
