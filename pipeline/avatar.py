"""Original cartoon host: a short, rugged "tech cowboy" with stubble, a wide hat and a confident smirk.

Drawn entirely in code (no paid tools). Produces sprites for every mouth/eye state so the
renderer can lip-sync him to the voice.

Want your own character instead? Put two transparent PNGs of the SAME size in assets/avatar/:
  mouth_closed.png  and  mouth_open.png   (optional: mouth_half.png, blink.png)
"""
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
S = 2                      # supersampling for smooth edges
SW, SH = 800, 900          # sprite size (1x)

SKIN = (226, 170, 128)
SKIN_SHADE = (196, 134, 98)
OUTLINE = (46, 28, 20)
HAIR = (92, 60, 36)
STUBBLE = (88, 60, 40)
HAT = (58, 42, 30)
HAT_HI = (84, 62, 44)
BAND = (201, 150, 62)
JACKET = (38, 34, 33)
JACKET_HI = (62, 56, 52)
BANDANA = (196, 66, 44)
EYE = (70, 110, 120)


def p(*xy):
    return [v * S for v in xy]


def _ellipse(d, cx, cy, rx, ry, **kw):
    d.ellipse(p(cx - rx, cy - ry, cx + rx, cy + ry), **kw)


def _base_layer():
    """Everything that never changes: body, head, beard, hair, nose, brows."""
    img = Image.new("RGBA", (SW * S, SH * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ow = 6 * S

    # --- body / jacket ---
    d.rounded_rectangle(p(130, 660, 670, 980), 150 * S, fill=JACKET, outline=OUTLINE, width=ow)
    d.polygon(p(400, 700, 250, 690, 330, 860), fill=JACKET_HI, outline=OUTLINE, width=ow // 2)   # lapels
    d.polygon(p(400, 700, 550, 690, 470, 860), fill=JACKET_HI, outline=OUTLINE, width=ow // 2)
    # neck + bandana
    d.rounded_rectangle(p(345, 600, 455, 700), 30 * S, fill=SKIN_SHADE)
    d.polygon(p(300, 668, 500, 668, 400, 780), fill=BANDANA, outline=OUTLINE, width=ow // 2)
    d.ellipse(p(382, 662, 418, 690), fill=BANDANA, outline=OUTLINE, width=ow // 2)
    # glowing chip pin = "tech" cowboy
    d.rounded_rectangle(p(520, 760, 572, 812), 8 * S, fill=(30, 30, 40), outline=(124, 92, 255), width=4 * S)
    for k in range(3):
        d.line(p(532, 772 + k * 14, 560, 772 + k * 14), fill=(124, 220, 255), width=3 * S)

    # --- ears ---
    for ex in (190, 610):
        _ellipse(d, ex, 440, 34, 48, fill=SKIN, outline=OUTLINE, width=ow)

    # --- head (big chibi head, strong square-ish jaw) ---
    head = Image.new("L", img.size, 0)
    hd = ImageDraw.Draw(head)
    hd.rounded_rectangle(p(200, 250, 600, 650), 170 * S, fill=255)
    hd.rounded_rectangle(p(225, 420, 575, 660), 120 * S, fill=255)       # jaw
    skin = Image.new("RGBA", img.size, SKIN + (255,))
    img.paste(skin, (0, 0), head)
    edge = head.filter(ImageFilter.MaxFilter(ow * 2 + 1))
    outline = Image.new("RGBA", img.size, OUTLINE + (255,))
    ring = ImageChops.subtract(edge, head)
    img.paste(outline, (0, 0), ring)

    # stubble beard: shaded jaw + speckles, clipped to the head
    beard = Image.new("L", img.size, 0)
    bd = ImageDraw.Draw(beard)
    bd.ellipse(p(180, 380, 620, 700), fill=120)                          # jaw stubble
    bd.ellipse(p(250, 300, 550, 505), fill=0)                            # clear cheeks/upper face
    bd.ellipse(p(338, 492, 466, 534), fill=150)                          # moustache
    rnd = random.Random(7)
    for _ in range(1400):
        x, y = rnd.randint(205, 595), rnd.randint(470, 655)
        bd.ellipse(p(x, y, x + 2.5, y + 2.5), fill=200) if beard.getpixel((x * S, y * S)) else None
    beard = ImageChops.multiply(beard, head)
    img.paste(Image.new("RGBA", img.size, STUBBLE + (255,)), (0, 0), beard.filter(ImageFilter.GaussianBlur(1.5 * S)).point(lambda v: int(v * 0.8)))

    # sideburn hair under the hat
    for sx, flip in ((205, 1), (595, -1)):
        d.polygon(p(sx, 300, sx + 55 * flip, 300, sx + 40 * flip, 420, sx + 8 * flip, 470), fill=HAIR)

    # nose
    d.polygon(p(402, 420, 388, 476, 404, 486, 424, 478), fill=SKIN_SHADE)
    d.line(p(388, 478, 404, 487, 422, 479), fill=OUTLINE, width=5 * S, joint="curve")

    return img


MOODS = ("confident", "happy", "tense", "shocked", "thinking", "serious")
MOUTH_DARK, TEETH, TONGUE = (70, 24, 24), (240, 236, 228), (196, 90, 90)
EYES = ((320, 405), (485, 408))


def _brows(d, mood):
    w = 18 * S
    shapes = {
        "confident": [(276, 366, 318, 356, 364, 374), (442, 386, 488, 376, 532, 380)],
        "happy":     [(276, 358, 318, 346, 364, 356), (442, 358, 488, 346, 532, 358)],
        "tense":     [(276, 372, 320, 360, 366, 346), (440, 346, 486, 360, 530, 372)],   # worried: inner ends up
        "shocked":   [(276, 350, 318, 338, 364, 348), (442, 348, 488, 338, 532, 350)],
        "thinking":  [(276, 340, 318, 324, 364, 338), (442, 384, 488, 380, 532, 386)],   # one brow up
        "serious":   [(276, 360, 320, 368, 368, 384), (438, 384, 486, 368, 532, 360)],   # angry V
    }[mood]
    for pts in shapes:
        d.line(p(*pts), fill=HAIR, width=w, joint="curve")


def _eyes(d, mood, blink):
    for i, (cx, cy) in enumerate(EYES):
        if blink:
            d.line(p(cx - 34, cy, cx + 34, cy + 2), fill=OUTLINE, width=6 * S)
            continue
        if mood == "happy":                      # smiling eyes ^ ^
            d.arc(p(cx - 32, cy - 14, cx + 32, cy + 30), 200, 340, fill=OUTLINE, width=8 * S)
            continue
        if mood == "shocked":                    # wide eyes, tiny pupils
            _ellipse(d, cx, cy, 36, 34, fill="white", outline=OUTLINE, width=5 * S)
            _ellipse(d, cx, cy + 2, 9, 9, fill=(20, 20, 20))
            continue
        ry = 28 if mood == "tense" else 22
        look = {"thinking": (10, -8)}.get(mood, (4, 3))
        _ellipse(d, cx, cy, 34, ry, fill="white", outline=OUTLINE, width=4 * S)
        _ellipse(d, cx + look[0], cy + look[1], 15, 15, fill=EYE)
        _ellipse(d, cx + look[0], cy + look[1], 7, 7, fill=(20, 20, 20))
        _ellipse(d, cx + look[0] + 5, cy + look[1] - 6, 4, 4, fill="white")
        lid = {"confident": 1, "serious": 4, "thinking": -6}.get(mood)
        if lid is not None:                      # heavy upper lid = squint
            d.polygon(p(cx - 40, cy - 34, cx + 40, cy - 34, cx + 40, cy + lid, cx - 40, cy + lid - 4),
                      fill=SKIN_SHADE)
            d.line(p(cx - 36, cy + lid - 4, cx + 36, cy + lid), fill=OUTLINE, width=6 * S)


def _mouth(d, mood, state):
    if mood == "shocked":                        # round "O"
        r = {"closed": 14, "half": 20, "open": 28}[state]
        _ellipse(d, 402, 556, r, r + 6, fill=MOUTH_DARK, outline=OUTLINE, width=5 * S)
        return
    if mood == "happy":                          # big grin
        if state == "closed":
            d.chord(p(350, 520, 456, 580), 0, 180, fill=MOUTH_DARK, outline=OUTLINE, width=5 * S)
            d.chord(p(360, 522, 446, 548), 0, 180, fill=TEETH)
        else:
            h = 600 if state == "open" else 584
            d.chord(p(346, 510, 460, h + 10), 0, 180, fill=MOUTH_DARK, outline=OUTLINE, width=5 * S)
            d.chord(p(358, 514, 448, 552), 0, 180, fill=TEETH)
            _ellipse(d, 404, h - 12, 26, 9, fill=TONGUE)
        return
    if state == "closed":
        lines = {
            "confident": (350, 548, 395, 552, 445, 538, 462, 526),        # smirk
            "tense":     (356, 552, 374, 544, 392, 554, 410, 544, 428, 554, 446, 546),  # wobbly
            "thinking":  (378, 552, 420, 546, 446, 540),                   # small, to one side
            "serious":   (356, 550, 404, 552, 450, 550),                   # flat
        }[mood]
        d.line(p(*lines), fill=OUTLINE, width=7 * S, joint="curve")
    elif state == "half":
        d.chord(p(356, 532, 448, 572), 0, 180, fill=MOUTH_DARK, outline=OUTLINE, width=5 * S)
        d.line(p(362, 540, 442, 540), fill=TEETH, width=7 * S)
    else:
        d.rounded_rectangle(p(358, 526, 446, 594), 34 * S, fill=MOUTH_DARK, outline=OUTLINE, width=5 * S)
        d.line(p(368, 536, 436, 536), fill=TEETH, width=9 * S)
        _ellipse(d, 402, 580, 26, 10, fill=TONGUE)


def _extras(img, mood):
    d = ImageDraw.Draw(img, "RGBA")
    if mood == "happy":                          # rosy cheeks
        for cx in (282, 522):
            _ellipse(d, cx, 470, 34, 18, fill=(255, 120, 110, 80))
    if mood == "tense":                          # sweat drop
        d.polygon(p(585, 372, 568, 410, 602, 410), fill=(150, 210, 255))
        _ellipse(d, 585, 418, 18, 18, fill=(150, 210, 255), outline=(60, 120, 180), width=3 * S)
    if mood == "shocked":                        # shock lines
        for x0, y0, x1, y1 in ((150, 330, 120, 300), (140, 380, 100, 376), (650, 330, 680, 300), (660, 380, 700, 376)):
            d.line(p(x0, y0, x1, y1), fill=(255, 255, 255, 230), width=7 * S)
    if mood == "thinking":                       # thought dots
        for i, (x, y, r) in enumerate(((640, 300, 10), (672, 262, 14), (712, 214, 20))):
            _ellipse(d, x, y, r, r, fill=(255, 255, 255, 220))


def _hat():
    """Wide-brim hat, tilted a little for attitude."""
    hat = Image.new("RGBA", (SW * S, SH * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(hat)
    ow = 6 * S
    # crown with a pinched top
    d.rounded_rectangle(p(250, 110, 550, 300), 70 * S, fill=HAT, outline=OUTLINE, width=ow)
    d.polygon(p(330, 118, 400, 150, 470, 118), fill=HAT_HI)
    d.line(p(330, 120, 400, 152, 470, 120), fill=OUTLINE, width=4 * S)
    # band with a small star concho
    d.rectangle(p(254, 245, 546, 285), fill=BAND, outline=OUTLINE, width=4 * S)
    cx, cy = 490, 265
    k = 1.6
    pts = [(0, -18), (6, -6), (18, -6), (8, 3), (12, 16), (0, 8), (-12, 16), (-8, 3), (-18, -6), (-6, -6)]
    star = [(cx + x * k, cy + y * k) for x, y in pts]
    d.polygon([v * S for pt in star for v in pt], fill=(230, 230, 240), outline=OUTLINE)
    # wide curved brim
    d.ellipse(p(80, 255, 720, 355), fill=HAT, outline=OUTLINE, width=ow)
    d.chord(p(80, 255, 720, 345), 180, 360, fill=HAT_HI)
    d.rectangle(p(250, 270, 550, 300), fill=BAND)
    d.line(p(254, 270, 546, 270), fill=OUTLINE, width=4 * S)
    return hat.rotate(-7, resample=Image.BICUBIC, center=(400 * S, 300 * S))


def _shadow():
    sh = Image.new("RGBA", (SW * S, SH * S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(p(200, 300, 600, 400), fill=(40, 20, 10, 70))
    return sh.filter(ImageFilter.GaussianBlur(14 * S))


_cache = {}


def make_sprites(width, moods=MOODS):
    """Returns {(mood, mouth, blink): RGBA image} scaled to `width` pixels wide."""
    custom = ROOT / "assets/avatar"
    out = {}
    if (custom / "mouth_closed.png").exists() and (custom / "mouth_open.png").exists():
        def load(name, fallback):
            f = custom / name
            return Image.open(f if f.exists() else custom / fallback).convert("RGBA")
        imgs = {"closed": load("mouth_closed.png", "mouth_closed.png"),
                "half": load("mouth_half.png", "mouth_open.png"),
                "open": load("mouth_open.png", "mouth_open.png")}
        blink = load("blink.png", "mouth_closed.png")
        for mood in moods:
            for m, im in imgs.items():
                out[(mood, m, False)] = im
                out[(mood, m, True)] = blink if m == "closed" else im
    else:
        if "layers" not in _cache:
            _cache["layers"] = (_base_layer(), _hat(), _shadow())
        base, hat, shadow = _cache["layers"]
        for mood in moods:
            for m in ("closed", "half", "open"):
                for b in (False, True):
                    im = base.copy()
                    d = ImageDraw.Draw(im)
                    _brows(d, mood)
                    _eyes(d, mood, b)
                    _mouth(d, mood, m)
                    im.alpha_composite(shadow)
                    im.alpha_composite(hat)
                    _extras(im, mood)
                    out[(mood, m, b)] = im
    for k, im in out.items():
        h = int(im.height * width / im.width)
        out[k] = im.resize((width, h), Image.LANCZOS)
    return out


if __name__ == "__main__":
    sp = make_sprites(300)
    hgt = sp[("confident", "closed", False)].height
    sheet = Image.new("RGBA", (300 * len(MOODS), hgt * 2), (30, 30, 60, 255))
    for i, mood in enumerate(MOODS):
        sheet.alpha_composite(sp[(mood, "closed", False)], (i * 300, 0))
        sheet.alpha_composite(sp[(mood, "open", False)], (i * 300, hgt))
    sheet.save(ROOT / ".avatar_preview.png")
