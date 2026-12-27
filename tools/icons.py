#!/usr/bin/env python3
"""Make app/icon_font.blood: the few codicons the app uses, as text inside the program.

    pip install fonttools
    python3 tools/icons.py codicon.ttf        # from github.com/microsoft/vscode-codicons

The icons it keeps are the IC_* constants in app/theme.blood.
"""
import base64, io, pathlib, re, sys
from fontTools import subset
from fontTools.ttLib import TTFont

root = pathlib.Path(__file__).resolve().parent.parent
codes = [int(x, 16) for x in re.findall(r"IC_\w+: u32 = 0x([0-9A-F]+)", (root / "app/theme.blood").read_text())]
opt = subset.Options()
opt.layout_features = []
font = TTFont(sys.argv[1])
s = subset.Subsetter(opt)
s.populate(unicodes=codes)
s.subset(font)
missing = [hex(c) for c in codes if c not in font.getBestCmap()]
assert not missing, missing
# Its own name, so an installed codicon font never gets in the way.
for r in font["name"].names:
    if r.nameID in (1, 4, 6, 16):
        r.string = "SidebenchIcons"
out = io.BytesIO()
font.save(out)
text = base64.b64encode(out.getvalue()).decode()
(root / "app/icon_font.blood").write_text(
    "/// Icons from microsoft/vscode-codicons (CC BY 4.0), cut down by tools/icons.py. Do not edit.\n"
    f'namespace sidebench\n\nconst ICON_FONT: str = "{text}"\n')
print(len(codes), "icons,", len(out.getvalue()), "bytes")
