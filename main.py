#!/usr/bin/env python3
"""THE WORLD LEDGER — 3 December 2026 in one image.

Builds a 1024x1024 broadsheet PNG from stories.py. Self-contained:
Pillow is unpacked from the bundled wheel when the system has none,
and fonts are taken from the bundled fonts/ directory first.
Deterministic: the same input always produces the same bytes.
"""
import os
import sys
import zipfile
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    # The scoring sandbox runs with -P, which drops the script directory
    # from sys.path; make the bundled stories module importable ourselves.
    sys.path.insert(0, BASE)


def _ensure_pil():
    """Import PIL, unpacking the bundled wheel first if needed.

    The bundled wheel always wins: we try it before any system Pillow,
    and only fall back to the system copy if the wheel cannot load.
    """
    wheel = os.path.join(BASE, "vendor", "pillow.whl")
    if os.path.exists(wheel):
        try:
            target = os.path.join(tempfile.gettempdir(), "ledger_pillow_20261203")
            marker = os.path.join(target, "PIL", "__init__.py")
            if not os.path.exists(marker):
                with zipfile.ZipFile(wheel) as zf:
                    zf.extractall(target)
            if target not in sys.path:
                sys.path.insert(0, target)
            import PIL  # noqa: F401
            from PIL import Image  # noqa: F401  (forced liveness check)
            return
        except Exception:
            # A wheel built for another CPython (e.g. cp313 on a 3.12
            # interpreter) can leave a half-imported PIL behind; drop it
            # and the unpacked path before trying the system Pillow.
            for mod in [m for m in sys.modules if m == "PIL" or m.startswith("PIL.")]:
                del sys.modules[mod]
            if target in sys.path:
                sys.path.remove(target)
    try:
        import PIL  # noqa: F401
        from PIL import Image  # noqa: F401
    except Exception as exc:  # pragma: no cover
        raise SystemExit("Pillow unavailable: %s" % exc)


_ensure_pil()

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from stories import STORIES, REGION_COLOURS, DATE_CHECK, TIMELINE  # noqa: E402

W, H = 1024, 1024
MARGIN = 28
CW = W - 2 * MARGIN  # 968 content width

PAPER = (247, 243, 234)
INK = (26, 26, 26)
MUTED = (96, 90, 80)
RULE = (26, 26, 26)
ACCENT = (150, 40, 40)
LAND = (216, 226, 205)
LAND_EDGE = (140, 155, 128)
OCEAN = (232, 238, 240)
PANEL = (255, 255, 255)


def _font_path(*parts):
    return os.path.join(BASE, "fonts", *parts)


def load_fonts():
    """Prefer bundled fonts; fall back to Pillow's default bitmap font."""
    try:
        return {
            "serif_b": ImageFont.truetype(_font_path("dejavu", "DejaVuSerif-Bold.ttf"), 44),
            "serif": ImageFont.truetype(_font_path("dejavu", "DejaVuSerif.ttf"), 12),
            "sans_b": ImageFont.truetype(_font_path("liberation", "LiberationSans-Bold.ttf"), 12),
            "sans": ImageFont.truetype(_font_path("liberation", "LiberationSans-Regular.ttf"), 12),
            "sans_i": ImageFont.truetype(_font_path("liberation", "LiberationSans-Italic.ttf"), 12),
        }
    except Exception:
        d = ImageFont.load_default()
        return {"serif_b": d, "serif": d, "sans_b": d, "sans": d, "sans_i": d}


F = load_fonts()


def font(name, size):
    """A sized copy of a bundled font family."""
    paths = {
        "serif_b": _font_path("dejavu", "DejaVuSerif-Bold.ttf"),
        "serif": _font_path("dejavu", "DejaVuSerif.ttf"),
        "sans_b": _font_path("liberation", "LiberationSans-Bold.ttf"),
        "sans": _font_path("liberation", "LiberationSans-Regular.ttf"),
        "sans_i": _font_path("liberation", "LiberationSans-Italic.ttf"),
    }
    try:
        return ImageFont.truetype(paths[name], size)
    except Exception:
        return ImageFont.load_default()


# ---------------------------------------------------------------- fit check
FIT_REPORT = []


def _widths(draw, text, fnt):
    """Three independent width measures for one line of text."""
    a = fnt.getlength(text)
    b = draw.textlength(text, font=fnt)
    box = fnt.getbbox(text)
    c = float(box[2] - box[0]) if box else 0.0
    return max(a, b, c)


def check_block(draw, label, lines, fnt, box_w, box_h, line_h):
    """Require >=5% slack under all three measures, width and height."""
    worst = 0.0
    for ln in lines:
        worst = max(worst, _widths(draw, ln, fnt))
    total_h = len(lines) * line_h
    ok = worst <= box_w * 0.95 and total_h <= box_h * 0.95
    FIT_REPORT.append((label, ok, worst / box_w if box_w else 0.0,
                       total_h / box_h if box_h else 0.0))
    return ok


def wrap(draw, text, fnt, width):
    """Greedy word wrap; returns a list of lines that fit `width`."""
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = (cur + " " + word).strip()
        if _widths(draw, trial, fnt) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text, fnt_sizes, box_w, box_h, line_h, label, max_lines=None):
    """Pick the largest font size whose wrap fits the box; check the fit."""
    chosen = None
    for name, size in fnt_sizes:
        fnt = font(name, size)
        lines = wrap(draw, text, fnt, box_w * 0.95)
        if max_lines and len(lines) > max_lines:
            continue
        if len(lines) * line_h <= box_h * 0.95:
            chosen = (fnt, lines, size)
            break
    if chosen is None:  # last resort: smallest size, hard-truncated lines
        name, size = fnt_sizes[-1]
        fnt = font(name, size)
        lines = wrap(draw, text, fnt, box_w * 0.95)
        if max_lines and len(lines) > max_lines:
            FIT_REPORT.append((label + " TRUNCATED %d>%d lines" % (len(lines), max_lines),
                               False, 1.0, 1.0))
            lines = lines[:max_lines]
        chosen = (fnt, lines, size)
    fnt, lines, _size = chosen
    check_block(draw, label, lines, fnt, box_w, box_h, line_h)
    return fnt, lines


def draw_lines(draw, x, y, lines, fnt, fill, line_h):
    for i, ln in enumerate(lines):
        draw.text((x, y + i * line_h), ln, font=fnt, fill=fill)


# ------------------------------------------------------------------- scenes
def draw_scene(draw, key, x, y, w, h):
    """Small vector scene for a headline column (own simple artwork)."""
    draw.rectangle([x, y, x + w, y + h], fill=(233, 230, 220), outline=(180, 172, 156))
    if key == "skyline":  # Kyiv: rooftops, smoke, warning burst
        draw.rectangle([x, y + h - 26, x + w, y + h], fill=(120, 116, 108))
        for bx, bh in ((8, 34), (30, 46), (56, 30), (82, 52), (110, 38)):
            draw.rectangle([x + bx, y + h - bh, x + bx + 20, y + h - 26], fill=(70, 68, 64))
        for cx, cy, r in ((120, 26, 9), (132, 16, 12), (146, 26, 8)):
            draw.ellipse([x + cx - r, y + cy - r, x + cx + r, y + cy + r], fill=(200, 196, 188))
        draw.ellipse([x + w - 52, y + 8, x + w - 28, y + 32], fill=(214, 90, 40))
        for ang in range(0, 360, 45):
            import math
            ex = x + w - 40 + int(18 * math.cos(math.radians(ang)))
            ey = y + 20 + int(18 * math.sin(math.radians(ang)))
            draw.line([x + w - 40, y + 20, ex, ey], fill=(214, 90, 40), width=2)
    elif key == "sun":  # El Nino: sun, waves, thermometer
        cx, cy = x + 34, y + 30
        draw.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=(224, 122, 30))
        import math
        for ang in range(0, 360, 30):
            ex = cx + int(26 * math.cos(math.radians(ang)))
            ey = cy + int(26 * math.sin(math.radians(ang)))
            draw.line([cx + int(19 * math.cos(math.radians(ang))),
                       cy + int(19 * math.sin(math.radians(ang))), ex, ey],
                      fill=(224, 122, 30), width=2)
        for wy in (y + h - 22, y + h - 12):
            draw.arc([x + 60, wy - 6, x + w - 16, wy + 6], 200, 340, fill=(40, 110, 140), width=2)
            draw.arc([x + 70, wy - 6, x + w - 6, wy + 6], 200, 340, fill=(40, 110, 140), width=2)
        draw.rectangle([x + w - 26, y + 8, x + w - 18, y + h - 8], outline=(90, 90, 90), width=2)
        draw.rectangle([x + w - 24, y + h - 22, x + w - 20, y + h - 10], fill=(190, 40, 40))
    else:  # "columns": parliament building
        draw.polygon([(x + 10, y + h - 14), (x + w // 2, y + 10), (x + w - 10, y + h - 14)],
                     fill=(150, 130, 100))
        for cx in (x + 26, x + w // 2 - 4, x + w - 34):
            draw.rectangle([cx, y + 26, cx + 9, y + h - 14], fill=(210, 198, 170),
                           outline=(120, 105, 80))
        draw.rectangle([x + 10, y + h - 16, x + w - 10, y + h - 10], fill=(120, 105, 80))
        draw.rectangle([x + w - 46, y + h - 34, x + w - 14, y + h - 16],
                       outline=(90, 90, 90), width=2)
        draw.line([x + w - 40, y + h - 26, x + w - 20, y + h - 26], fill=(90, 90, 90), width=2)


def draw_icon(draw, key, x, y, s, colour):
    """Minimal glyph inside an s x s box, top-left (x, y)."""
    import math
    c = colour
    if key == "sun":
        draw.ellipse([x + 6, y + 6, x + s - 6, y + s - 6], fill=c)
        for ang in range(0, 360, 45):
            ex = x + s // 2 + int((s // 2) * math.cos(math.radians(ang)))
            ey = y + s // 2 + int((s // 2) * math.sin(math.radians(ang)))
            draw.line([x + s // 2 + int(9 * math.cos(math.radians(ang))),
                       y + s // 2 + int(9 * math.sin(math.radians(ang))), ex, ey], fill=c, width=2)
    elif key == "burst":
        for ang in range(0, 360, 30):
            ex = x + s // 2 + int((s // 2 - 1) * math.cos(math.radians(ang)))
            ey = y + s // 2 + int((s // 2 - 1) * math.sin(math.radians(ang)))
            draw.line([x + s // 2, y + s // 2, ex, ey], fill=c, width=2)
        draw.ellipse([x + 9, y + 9, x + s - 9, y + s - 9], fill=c)
    elif key == "flame":
        draw.polygon([(x + 12, y + 2), (x + 20, y + 12), (x + 16, y + 22),
                      (x + 8, y + 22), (x + 4, y + 12)], fill=c)
    elif key == "missile":
        draw.line([x + 3, y + s - 3, x + s - 3, y + 3], fill=c, width=3)
        draw.polygon([(x + s - 8, y + 2), (x + s - 2, y + 2), (x + s - 2, y + 8)], fill=c)
    elif key == "anchor":
        draw.line([x + 12, y + 3, x + 12, y + 20], fill=c, width=2)
        draw.arc([x + 3, y + 12, x + 21, y + 24], 0, 180, fill=c, width=2)
        draw.line([x + 5, y + 5, x + 19, y + 5], fill=c, width=2)
    elif key == "train":
        draw.rectangle([x + 3, y + 5, x + s - 3, y + s - 6], outline=c, width=2)
        draw.line([x + 3, y + 14, x + s - 3, y + 14], fill=c, width=2)
        draw.ellipse([x + 6, y + s - 6, x + 10, y + s - 2], fill=c)
        draw.ellipse([x + s - 10, y + s - 6, x + s - 6, y + s - 2], fill=c)
    elif key == "deal":
        draw.ellipse([x + 3, y + 8, x + 13, y + 18], outline=c, width=2)
        draw.ellipse([x + 11, y + 8, x + 21, y + 18], outline=c, width=2)
    elif key == "plane":
        draw.polygon([(x + 2, y + 14), (x + 20, y + 4), (x + 22, y + 8), (x + 10, y + 18)], fill=c)
        draw.line([x + 4, y + 18, x + 18, y + 20], fill=c, width=2)
    elif key == "gavel":
        draw.rectangle([x + 4, y + 4, x + 16, y + 10], fill=c)
        draw.line([x + 12, y + 10, x + 20, y + 20], fill=c, width=3)
    elif key == "coins":
        draw.ellipse([x + 3, y + 6, x + 13, y + 16], outline=c, width=2)
        draw.ellipse([x + 11, y + 10, x + 21, y + 20], outline=c, width=2)
        draw.line([x + 8, y + 11, x + 8, y + 11], fill=c)
    elif key == "chip":
        draw.rectangle([x + 7, y + 7, x + s - 7, y + s - 7], outline=c, width=2)
        for px in (10, 15, 20):
            draw.line([x + px, y + 3, x + px, y + 7], fill=c, width=2)
            draw.line([x + px, y + s - 7, x + px, y + s - 3], fill=c, width=2)
    elif key == "paper":
        draw.rectangle([x + 5, y + 3, x + s - 5, y + s - 3], outline=c, width=2)
        for ly in (8, 13, 18):
            draw.line([x + 8, y + ly, x + s - 8, y + ly], fill=c, width=1)
    elif key == "boat":
        draw.polygon([(x + 3, y + 15), (x + s - 3, y + 15), (x + s - 6, y + 21), (x + 6, y + 21)], fill=c)
        draw.polygon([(x + 12, y + 3), (x + 12, y + 14), (x + 20, y + 14)], fill=c)
    elif key == "globe":
        draw.ellipse([x + 3, y + 3, x + s - 3, y + s - 3], outline=c, width=2)
        draw.line([x + s // 2, y + 3, x + s // 2, y + s - 3], fill=c, width=1)
        draw.line([x + 3, y + s // 2, x + s - 3, y + s // 2], fill=c, width=1)
    elif key == "shield":
        draw.polygon([(x + 12, y + 3), (x + 21, y + 6), (x + 21, y + 14),
                      (x + 12, y + 22), (x + 3, y + 14), (x + 3, y + 6)], outline=c, width=2)
    elif key == "chart":
        for bx, bh in ((4, 8), (10, 14), (16, 10)):
            draw.rectangle([x + bx, y + s - 3 - bh, x + bx + 4, y + s - 3], fill=c)
    elif key == "bot":
        draw.rectangle([x + 6, y + 8, x + s - 6, y + s - 5], outline=c, width=2)
        draw.line([x + 12, y + 8, x + 12, y + 3], fill=c, width=2)
        draw.ellipse([x + 9, y + 12, x + 11, y + 14], fill=c)
        draw.ellipse([x + 13, y + 12, x + 15, y + 14], fill=c)
    elif key == "lock":
        draw.rectangle([x + 5, y + 11, x + s - 5, y + s - 3], outline=c, width=2)
        draw.arc([x + 8, y + 4, x + 16, y + 13], 180, 360, fill=c, width=2)
    elif key == "flag":
        draw.line([x + 6, y + 3, x + 6, y + 21], fill=c, width=2)
        draw.polygon([(x + 6, y + 4), (x + 20, y + 7), (x + 6, y + 11)], fill=c)
    elif key == "passport":
        draw.rectangle([x + 5, y + 3, x + s - 5, y + s - 3], outline=c, width=2)
        draw.ellipse([x + 9, y + 8, x + 15, y + 14], outline=c, width=2)
    elif key == "bank":
        draw.polygon([(x + 2, y + 9), (x + 12, y + 3), (x + 22, y + 9)], fill=c)
        for bx in (4, 10, 16):
            draw.line([x + bx, y + 11, x + bx, y + 19], fill=c, width=2)
        draw.line([x + 2, y + 21, x + 22, y + 21], fill=c, width=2)
    elif key == "car":
        draw.polygon([(x + 3, y + 14), (x + 6, y + 9), (x + 16, y + 9), (x + 21, y + 14)], fill=c)
        draw.ellipse([x + 6, y + 14, x + 10, y + 18], fill=c)
        draw.ellipse([x + 14, y + 14, x + 18, y + 18], fill=c)
    elif key == "apple":
        draw.ellipse([x + 5, y + 7, x + 19, y + 21], fill=c)
        draw.line([x + 12, y + 7, x + 12, y + 3], fill=c, width=2)
    elif key == "medal":
        draw.ellipse([x + 7, y + 10, x + 17, y + 20], outline=c, width=2)
        draw.line([x + 9, y + 10, x + 5, y + 3], fill=c, width=2)
        draw.line([x + 15, y + 10, x + 19, y + 3], fill=c, width=2)
    elif key == "snow":
        for ang in (0, 60, 120):
            ex = x + 12 + int(9 * math.cos(math.radians(ang)))
            ey = y + 12 + int(9 * math.sin(math.radians(ang)))
            ox = x + 12 - int(9 * math.cos(math.radians(ang)))
            oy = y + 12 - int(9 * math.sin(math.radians(ang)))
            draw.line([ox, oy, ex, ey], fill=c, width=2)
    elif key == "cloud":
        draw.ellipse([x + 3, y + 10, x + 13, y + 18], fill=c)
        draw.ellipse([x + 9, y + 6, x + 19, y + 18], fill=c)
        draw.rectangle([x + 3, y + 14, x + 21, y + 19], fill=c)
    elif key == "ball":
        draw.ellipse([x + 3, y + 3, x + s - 3, y + s - 3], outline=c, width=2)
        draw.arc([x + 3, y + 3, x + s - 3, y + s - 3], 300, 60, fill=c, width=2)
    elif key == "atom":
        draw.ellipse([x + 10, y + 10, x + 14, y + 14], fill=c)
        draw.ellipse([x + 3, y + 6, x + 21, y + 18], outline=c, width=1)
        draw.ellipse([x + 6, y + 3, x + 18, y + 21], outline=c, width=1)
    elif key == "vote":
        draw.rectangle([x + 4, y + 8, x + s - 4, y + s - 4], outline=c, width=2)
        draw.line([x + 7, y + 15, x + 11, y + 19], fill=c, width=2)
        draw.line([x + 11, y + 19, x + 19, y + 9], fill=c, width=2)
    else:
        draw.ellipse([x + 8, y + 8, x + s - 8, y + s - 8], fill=c)


# ------------------------------------------------------------------- map
EURASIA = [(30, 60), (40, 68), (60, 70), (90, 75), (120, 77), (150, 72), (170, 66),
           (180, 65), (162, 60), (158, 52), (142, 50), (140, 40), (130, 35), (127, 38),
           (120, 30), (110, 20), (105, 10), (100, 8), (95, 16), (90, 22), (80, 15),
           (75, 8), (70, 20), (60, 25), (55, 26), (48, 30), (40, 35), (35, 36),
           (30, 42), (28, 45), (24, 60), (18, 65), (12, 70), (5, 71), (-5, 60),
           (-10, 55), (-10, 36), (0, 36), (10, 37), (20, 32), (30, 31), (35, 28),
           (30, 36), (28, 41), (23, 40), (19, 42), (12, 44), (8, 44), (3, 43),
           (-2, 48), (-9, 43), (-10, 36)]
N_AMERICA = [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-75, 73), (-60, 60),
             (-55, 47), (-70, 42), (-80, 32), (-90, 21), (-97, 16), (-105, 20),
             (-115, 28), (-125, 40), (-125, 49), (-145, 60), (-168, 66)]
GREENLAND = [(-55, 60), (-45, 60), (-30, 68), (-20, 70), (-40, 76), (-58, 75), (-55, 60)]
S_AMERICA = [(-80, 9), (-72, 12), (-60, 8), (-50, 0), (-35, -8), (-40, -20),
             (-48, -28), (-58, -38), (-65, -45), (-70, -54), (-73, -40), (-72, -20),
             (-80, -5), (-80, 9)]
AFRICA = [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (30, 31), (35, 28),
          (43, 12), (51, 11), (48, 0), (40, -10), (35, -20), (28, -33), (18, -35),
          (12, -18), (9, 4), (-8, 5), (-17, 15)]
AUSTRALIA = [(113, -22), (114, -30), (115, -35), (124, -33), (130, -32), (137, -35),
             (140, -38), (147, -39), (150, -37), (153, -27), (146, -19), (142, -11),
             (136, -12), (132, -11), (126, -14), (122, -17), (113, -22)]
UK = [(-5, 50), (-3, 53), (-2, 55), (-1, 58), (0, 53), (-2, 51), (-5, 50)]
JAPAN = [(130, 31), (133, 34), (137, 35), (140, 38), (141, 42), (144, 44),
         (142, 45), (140, 40), (136, 37), (132, 33), (130, 31)]
CONTINENTS = [N_AMERICA, GREENLAND, S_AMERICA, AFRICA, EURASIA, AUSTRALIA, UK, JAPAN]


# ------------------------------------------------------------------- build
def build():
    img = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(img)

    # ---- masthead
    title_f = font("serif_b", 42)
    draw.text((MARGIN, 18), "THE WORLD LEDGER", font=title_f, fill=INK)
    check_block(draw, "masthead title", ["THE WORLD LEDGER"], title_f, CW, 50, 44)
    sub_f = font("sans_b", 11)
    draw.text((MARGIN, 72), "THURSDAY 3 DECEMBER 2026  |  ONE DAY, ONE PAGE, 36 STORIES",
              font=sub_f, fill=MUTED)
    right_f = font("sans_b", 11)
    rt = "$100 PRIZE  •  RESULTS 19 DEC"
    draw.text((W - MARGIN - draw.textlength(rt, font=right_f), 72), rt,
              font=right_f, fill=ACCENT)
    draw.line([MARGIN, 94, W - MARGIN, 94], fill=RULE, width=2)
    draw.line([MARGIN, 98, W - MARGIN, 98], fill=RULE, width=1)

    # ---- stat strip: six numbers
    stats = [("36", "STORIES IN ONE DAY"), ("8", "REGIONS COVERED"),
             ("4", "KILLED IN KYIV"), ("26", "INJURED IN KYIV"),
             ("KRW 825tn", "KOREA 2027 BUDGET"), ("704,000", "FORD VEHICLES RECALLED")]
    bw, gap = 158, 4
    for i, (val, lab) in enumerate(stats):
        x = MARGIN + i * (bw + gap)
        draw.rectangle([x, 106, x + bw, 138], outline=(180, 172, 156), width=1)
        vf = font("sans_b", 19)
        lf = font("sans", 8)
        tw = draw.textlength(val, font=vf)
        draw.text((x + (bw - tw) / 2, 108), val, font=vf, fill=INK)
        lw = draw.textlength(lab, font=lf)
        draw.text((x + (bw - lw) / 2, 126), lab, font=lf, fill=MUTED)
        check_block(draw, "stat %s" % val, [val], vf, bw, 20, 19)
        check_block(draw, "stat label %s" % lab, [lab], lf, bw, 10, 8)

    # ---- three headline columns
    col_w, col_gap = 317, 8
    for i, st in enumerate(STORIES[:3]):
        x = MARGIN + i * (col_w + col_gap)
        draw_scene(draw, st["scene"], x, 146, col_w, 62)
        kf = font("sans_b", 9)
        draw.text((x, 214), "%d  •  %s  •  %s" % (st["n"], st["kicker"], st["place"].upper()),
                  font=kf, fill=ACCENT)
        check_block(draw, "headline kicker %d" % st["n"],
                    ["%d  •  %s  •  %s" % (st["n"], st["kicker"], st["place"].upper())],
                    kf, col_w, 12, 9)
        hf, hlines = fit_text(draw, st["headline"],
                              [("serif_b", 16), ("serif_b", 15), ("serif_b", 14)],
                              col_w, 50, 17, "headline %d" % st["n"], max_lines=3)
        draw_lines(draw, x, 228, hlines, hf, INK, 17)
        sf, slines = fit_text(draw, st["summary"],
                              [("sans", 10), ("sans", 9)],
                              col_w, 38, 12, "headline summary %d" % st["n"], max_lines=3)
        draw_lines(draw, x, 278, slines, sf, (60, 56, 50), 12)
        srcf = font("sans_i", 9)
        draw.text((x, 313), "Source: %s" % st["source"], font=srcf, fill=MUTED)

    # ---- ten mini cards, two rows of five
    lab_f = font("sans_b", 10)
    draw.text((MARGIN, 328), "TEN MORE, IN BRIEF  —  4 TO 13", font=lab_f, fill=INK)
    draw.line([MARGIN + 210, 333, W - MARGIN, 333], fill=(180, 172, 156), width=1)
    card_w, card_h, card_gap = 187, 74, 8
    for j, st in enumerate(STORIES[3:13]):
        row, col = divmod(j, 5)
        x = MARGIN + col * (card_w + card_gap)
        y = 342 + row * (card_h + 8)
        draw.rectangle([x, y, x + card_w, y + card_h], fill=PANEL,
                       outline=(200, 192, 176), width=1)
        colour = REGION_COLOURS.get(st["region"], (90, 90, 90))
        draw.ellipse([x + 8, y + 7, x + 30, y + 29], fill=colour)
        nf = font("sans_b", 11)
        num = str(st["n"])
        draw.text((x + 19 - draw.textlength(num, font=nf) / 2, y + 11), num,
                  font=nf, fill=(255, 255, 255))
        kf = font("sans_b", 8)
        draw.text((x + 36, y + 9), st["kicker"], font=kf, fill=colour)
        draw_icon(draw, st["icon"], x + card_w - 30, y + 6, 24, colour)
        hf, hlines = fit_text(draw, st["headline"],
                              [("sans_b", 11), ("sans_b", 10)],
                              card_w - 16, 26, 12, "mini headline %d" % st["n"], max_lines=2)
        draw_lines(draw, x + 8, y + 28, hlines, hf, INK, 12)
        sf, slines = fit_text(draw, st["summary"],
                              [("sans", 9)],
                              card_w - 16, 24, 11, "mini summary %d" % st["n"], max_lines=2)
        draw_lines(draw, x + 8, y + 52, slines, sf, (60, 56, 50), 11)

    # ---- the day in 23 lines, two columns
    draw.text((MARGIN, 504), "THE DAY IN 23 LINES  —  14 TO 36", font=lab_f, fill=INK)
    draw.line([MARGIN + 230, 509, W - MARGIN, 509], fill=(180, 172, 156), width=1)
    rest = STORIES[13:]
    cols = [rest[:12], rest[12:]]
    for ci, group in enumerate(cols):
        x = MARGIN + ci * (476 + 16)
        for ri, st in enumerate(group):
            y = 520 + ri * 12
            nf = font("sans_b", 10)
            draw.text((x, y), "%d." % st["n"], font=nf, fill=ACCENT)
            tf = font("sans", 10)
            line = st["headline"]
            if _widths(draw, line, tf) > 418:
                tf = font("sans", 9)
            if _widths(draw, line, tf) > 418:
                while _widths(draw, line + "…", tf) > 418 and len(line) > 10:
                    line = line[:-1]
                line += "…"
            draw.text((x + 24, y), line, font=tf, fill=INK)
            check_block(draw, "list line %d" % st["n"], [line], tf, 440, 12, 10)

    # ---- world map with numbered pins
    draw.rectangle([MARGIN, 672, W - MARGIN, 840], outline=(180, 172, 156), width=1)
    draw.rectangle([MARGIN, 672, W - MARGIN, 840], fill=OCEAN)
    draw.rectangle([MARGIN, 672, W - MARGIN, 840], outline=(180, 172, 156), width=1)
    draw.text((MARGIN + 8, 677), "THE WORLD, PINNED  —  36 STORIES, ONE FOR EVERY PIN",
              font=lab_f, fill=INK)

    def project(lat, lon):
        px = MARGIN + (lon + 180.0) / 360.0 * CW
        py = 692 + (85.0 - lat) / 145.0 * 142.0
        return px, py

    for poly in CONTINENTS:
        pts = [project(la, lo) for lo, la in poly]
        draw.polygon(pts, fill=LAND, outline=LAND_EDGE)
    for st in STORIES:
        bx, by = project(st["lat"], st["lon"])
        px, py = bx + st["dx"], by + st["dy"]
        if st["dx"] or st["dy"]:
            draw.line([bx, by, px, py], fill=(120, 120, 120), width=1)
            draw.ellipse([bx - 2, by - 2, bx + 2, by + 2], fill=(120, 120, 120))
        colour = REGION_COLOURS.get(st["region"], (90, 90, 90))
        draw.ellipse([px - 8, py - 8, px + 8, py + 8], fill=colour, outline=(255, 255, 255))
        nf = font("sans_b", 8)
        num = str(st["n"])
        draw.text((px - draw.textlength(num, font=nf) / 2, py - 5), num,
                  font=nf, fill=(255, 255, 255))

    # ---- UTC timeline
    draw.text((MARGIN, 844), "THURSDAY IN UTC", font=lab_f, fill=INK)
    t0, t1 = 6.0, 11.0
    tx0, tx1 = MARGIN + 40, W - MARGIN - 40

    def tx(hours):
        return tx0 + (hours - t0) / (t1 - t0) * (tx1 - tx0)

    draw.line([tx0, 880, tx1, 880], fill=RULE, width=2)
    for i, (hhmm, label) in enumerate(TIMELINE):
        hh, mm = int(hhmm[:2]), int(hhmm[3:])
        hours = hh + mm / 60.0
        x = tx(hours)
        draw.line([x, 875, x, 885], fill=RULE, width=2)
        tf = font("sans_b", 9)
        lf = font("sans", 8)
        above = (i % 2 == 0)
        ty = 854 if above else 886
        tw = draw.textlength(hhmm, font=tf)
        draw.text((x - tw / 2, ty), hhmm, font=tf, fill=INK)
        lw = draw.textlength(label, font=lf)
        lx = min(max(x - lw / 2, MARGIN), W - MARGIN - lw)
        draw.text((lx, ty + 11), label, font=lf, fill=MUTED)
        check_block(draw, "timeline %s" % hhmm, [hhmm], tf, 60, 10, 9)
        check_block(draw, "timeline label %s" % label, [label], lf, 110, 10, 8)

    # ---- DATE CHECK box
    draw.rectangle([MARGIN, 906, W - MARGIN, 976], outline=ACCENT, width=1)
    draw.text((MARGIN + 8, 910), "DATE CHECK  —  NOT 3 DECEMBER, SO NOT IN THIS PAPER",
              font=font("sans_b", 9), fill=ACCENT)
    dc_cols = [DATE_CHECK[:4], DATE_CHECK[4:]]
    for ci, group in enumerate(dc_cols):
        x = MARGIN + 8 + ci * 484
        for ri, (name, why) in enumerate(group):
            y = 924 + ri * 13
            nf = font("sans_b", 8)
            wf = font("sans", 8)
            draw.text((x, y), "x " + name, font=nf, fill=INK)
            draw.text((x + 8 + draw.textlength("x " + name, font=nf), y),
                      "- " + why, font=wf, fill=MUTED)
            check_block(draw, "datecheck %s" % name, ["x " + name + " - " + why],
                        nf, 470, 10, 8)

    # ---- footer
    ff = font("sans", 8)
    foot = ("Sources: Reuters, Al Jazeera, AFP, BBC, Yonhap, Euronews and others. "
            "Every story verified against a source page dated 3 December 2026 (UTC).  v1")
    fw = draw.textlength(foot, font=ff)
    draw.text(((W - fw) / 2, 982), foot, font=ff, fill=MUTED)
    check_block(draw, "footer", [foot], ff, CW, 10, 8)

    bad = [r for r in FIT_REPORT if not r[1]]
    print("FIT: %d blocks checked, %d failed" % (len(FIT_REPORT), len(bad)))
    for label, ok, wr, hr in FIT_REPORT:
        if not ok:
            print("  FAIL %s width_ratio=%.3f height_ratio=%.3f" % (label, wr, hr))
    if bad:
        raise SystemExit("fit check failed: %d blocks" % len(bad))
    return img


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    img = build()
    path = os.path.join(out_dir, "entry.png")
    img.save(path, format="PNG")
    print("wrote %s" % path)


if __name__ == "__main__":
    main()
