# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow", "fonttools"]
# ///
"""Draw the profile SVGs out of contribution-graph cells.

Run: uv run scripts/build.py
"""
from collections import defaultdict
from datetime import date
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

HERE = Path(__file__).parent
OUT = HERE.parent / "assets"
FONT = TTFont(HERE / "Geist-Medium.woff")
GLYPHS, CMAP, UPM = FONT.getGlyphSet(), FONT.getBestCmap(), FONT["head"].unitsPerEm

THEMES = {
    "dark": dict(empty="#151b23", levels=["#033a16", "#196c2e", "#2ea043", "#56d364"], text="#f0f6fc", muted="#9198a1"),
    "light": dict(empty="#eff2f5", levels=["#aceebb", "#4ac26b", "#2da44e", "#116329"], text="#1f2328", muted="#59636e"),
}

LETTERS = {
    "H": ["##...##"] * 3 + ["#######"] * 2 + ["##...##"] * 4,
    "I": ["##"] * 9,
    "B": ["######.", "#######", "##...##", "######.", "######.", "##...##", "##...##", "#######", "######."],
    "K": ["##...##", "##..##.", "##.##..", "####...", "####...", "##.##..", "##..##.", "##...##", "##...##"],
    "T": ["######"] * 2 + ["..##.."] * 7,
    "A": [".#####.", "#######", "##...##", "##...##", "#######", "#######", "##...##", "##...##", "##...##"],
    "S": [".######", "#######", "##.....", "######.", ".######", ".....##", ".....##", "#######", "######."],
    "U": ["##...##"] * 7 + ["#######", ".#####."],
    "N": ["##...##", "###..##", "####.##", "#######", "##.####", "##..###", "##...##", "##...##", "##...##"],
    "O": [".#####.", "#######"] + ["##...##"] * 5 + ["#######", ".#####."],
}

CAREER_START = (2023, 4)
# lane name, [(role, first month, last month or None for now, level)]
CAREER = [
    ("coconala", [("Front-end", (2023, 4), (2023, 10), 1), ("Full-stack, new business", (2023, 11), (2026, 4), 2)]),
    ("Einja", [("Freelance full-stack", (2024, 9), (2026, 4), 2), ("Product manager", (2026, 5), None, 3)]),
    ("Beauty startup", [("Co-founder", (2026, 11), None, 3)]),
]


def text_width(s, size):
    return sum(GLYPHS[CMAP[ord(c)]].width for c in s) * size / UPM


def text(s, x, y, size, fill, anchor="start"):
    scale = size / UPM
    names = [CMAP[ord(c)] for c in s]
    x -= text_width(s, size) if anchor == "end" else 0
    pen = SVGPathPen(GLYPHS, lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for n in names:
        GLYPHS[n].draw(TransformPen(pen, (scale, 0, 0, -scale, x, y)))
        x += GLYPHS[n].width * scale
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>'


def portrait(rows, theme):
    """Return {(col, row): level} for the avatar, and its width in cells."""
    img = Image.open(HERE / "avatar.jpg").convert("L")
    mask = img.point(lambda v: 255 if v > 235 else v)
    for corner in [(0, 0), (399, 0), (0, 399), (399, 399)]:
        ImageDraw.floodfill(mask, corner, 1, thresh=0)
    inside = mask.point(lambda v: 0 if v == 1 else 255)
    left, top, right, _ = inside.getbbox()
    box = (left, top, right, top + 245)  # head and shoulders
    img, inside = img.crop(box), inside.crop(box)
    size = img.height / rows
    cols = round(img.width / size)
    cells = {}
    for r in range(rows):
        for c in range(cols):
            area = tuple(round(v * size) for v in (c, r, c + 1, r + 1))
            cover = list(inside.crop(area).get_flattened_data())
            if sum(cover) / len(cover) < 128:
                continue
            lum = list(img.crop(area).get_flattened_data())
            v = 0.75 * sum(lum) / len(lum) + 0.25 * min(lum)  # keep thin outlines
            tone = 0 if v < 48 else 1 if v < 130 else 2 if v < 205 else 3
            cells[c, r] = tone if theme == "dark" else 3 - tone
    return cells, cols


def word(s, col, row):
    cells = {}
    for ch in s:
        for r, line in enumerate(LETTERS[ch]):
            for c, on in enumerate(line):
                if on == "#":
                    cells[col + c, row + r] = 3
        col += len(LETTERS[ch][0]) + 1
    return cells


def svg(w, h, body, label, css="", defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}" height="{h:g}" role="img">'
            f"<title>{label}</title><style>{css}</style><defs>{defs}</defs>{body}</svg>\n")


def hero(theme, cols, rows, pitch, face_rows, face_at, name_at, role_at, role_size):
    t = THEMES[theme]
    gap = pitch * 0.2
    side = pitch - gap
    face, _ = portrait(face_rows, theme)
    cells = {(c + face_at[0], r + face_at[1]): v for (c, r), v in face.items()}
    cells |= word("HIBIKI", *name_at) | word("TATSUNO", name_at[0], name_at[1] + 12)

    # Text sits on a clear strip of the grid, so leave those cells out.
    clear_from = int((role_at[1] - role_size) / pitch)
    clear_to = int((role_at[1] + role_size * 0.4) / pitch)
    clear_cols = range(name_at[0] - 1, cols) if role_at[0] > 50 else range(cols)

    def rect(c, r):
        return f"M{c * pitch:.1f} {r * pitch:.1f}h{side:.1f}v{side:.1f}h-{side:.1f}z"

    empty = "".join(rect(c, r) for r in range(rows) for c in range(cols)
                    if (c, r) not in cells and not (clear_from <= r <= clear_to and c in clear_cols))
    by_col = defaultdict(lambda: defaultdict(str))
    for (c, r), v in sorted(cells.items()):
        by_col[c][v] += rect(c, r)
    body = f'<path fill="{t["empty"]}" d="{empty}"/>'
    for c, levels in by_col.items():
        paths = "".join(f'<path fill="{t["levels"][v]}" d="{d}"/>' for v, d in levels.items())
        body += f'<g class="c" style="animation-delay:{c * 14}ms">{paths}</g>'
    body += text("Product manager & full-stack engineer", *role_at, role_size, t["text"])
    css = ("@keyframes in{from{opacity:0}}.c{animation:in .5s ease-out both}"
           "@media(prefers-reduced-motion:reduce){.c{animation:none}}")
    w, h = cols * pitch - gap, rows * pitch - gap
    return svg(w, h, body, "Hibiki Tatsuno, product manager and full-stack engineer", css)


def career(theme, width, size):
    t = THEMES[theme]
    month = lambda ym: (ym[0] - CAREER_START[0]) * 12 + ym[1] - CAREER_START[1]
    today = date.today()
    now = month((today.year, today.month))
    pitch = width / (now + 1)
    side = pitch * 0.8
    lane_h = size * 3.4 + side
    body = ""
    for i, (company, roles) in enumerate(CAREER):
        top = i * lane_h
        y = top + size * 2.7
        used = {}
        free_from = 0  # keeps a label clear of the one before it
        for role, start, end, level in roles:
            a, b = month(start), now if end is None else month(end)
            used |= {m: level for m in range(a, b + 1)}
            at_end = end is None
            x = width - pitch * 0.2 if at_end else max(a * pitch, free_from)
            anchor = "end" if at_end else "start"
            body += text(role, x, top + size * 2.2, size, t["muted"], anchor)
            free_from = x + text_width(role, size) + size * 0.6
            if role == roles[0][0]:
                body += text(company, x, top + size * 0.95, size * 1.1, t["text"], anchor)
        for m in range(now + 1):
            fill = t["levels"][used[m]] if m in used else t["empty"]
            body += f'<rect x="{m * pitch:.1f}" y="{y:.1f}" width="{side:.1f}" height="{side:.1f}" rx="{side * 0.18:.1f}" fill="{fill}"/>'
    axis = len(CAREER) * lane_h + size * 0.8
    body += text(str(CAREER_START[0]), 0, axis, size, t["muted"])
    for year in range(CAREER_START[0] + 1, today.year + 1):
        body += text(str(year), month((year, 1)) * pitch, axis, size, t["muted"])
    return svg(width, axis + size * 0.4, body, "Career by month, 2023 to now")


OUT.mkdir(exist_ok=True)
for theme in THEMES:
    files = {
        "hero": hero(theme, 140, 57, 6, 54, (6, 3), (68, 13), (68 * 6, 252), 22),
        "hero-mobile": hero(theme, 60, 84, 6.5, 50, (6, 2), (3, 55), (3 * 6.5, 529), 19.2),
        "career": career(theme, 840, 15),
        "career-mobile": career(theme, 390, 13),
    }
    for name, content in files.items():
        (OUT / f"{name}-{theme}.svg").write_text(content)
