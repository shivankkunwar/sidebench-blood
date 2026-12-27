# Copied packages

`ui`, `vt` and `pty` come from [Blood](https://github.com/anomalyco/blood) v0.0.25 (MIT, see the `LICENSE` in each folder).
They are copied, not linked, so Sidebench can carry fixes before Blood ships them.

What differs from v0.0.25:

- Tests, examples and the parts for phones and browsers are left out. The `package.blood` files only name what is left.
- `ui/terminal/transport.blood`: only local shells. The web client is gone, so the program links no network stack.

To update: copy the three folders from the new tag, apply this list again, change `toolchain` in `workspace.blood`,
and run `blood pkg lock`, `blood test` and `tests/verify.py`.
