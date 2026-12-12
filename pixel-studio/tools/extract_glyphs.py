"""Dev-only helper (needs `pip install fonttools brotli`): turns the two OFL pixel
fonts into SVG path data, so the generated images need no web fonts at all."""
import json, pathlib
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen

HERE = pathlib.Path(__file__).resolve().parent.parent / "fonts"
out = {}
for fam, f in (("P2P", "press-start-2p.woff2"), ("VT", "vt323.woff2")):
    font = TTFont(HERE / f)
    gs, cmap, hm = font.getGlyphSet(), font.getBestCmap(), font["hmtx"]
    glyphs = {}
    for cp in list(range(32, 127)) + [0xB7, 0xB0]:
        if cp not in cmap:
            continue
        name = cmap[cp]
        pen = SVGPathPen(gs, lambda v: f"{v:g}")
        gs[name].draw(pen)
        glyphs[chr(cp)] = [hm[name][0], pen.getCommands()]
    out[fam] = {"upm": font["head"].unitsPerEm, "glyphs": glyphs}
(HERE / "glyphs.json").write_text(json.dumps(out, separators=(",", ":")))
print("wrote", HERE / "glyphs.json")
