"""Website-launch teaser: cinematic "something is coming" Reel.

python teaser/make_teaser.py
Makes teaser/website-teaser.mp4 (voice + SFX + tension score) and
teaser/website-teaser-NO-MUSIC.mp4 (voice + SFX only, add your own song in Instagram).
"""
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "pipeline"))
from avatar import make_sprites  # noqa: E402
import sfx  # noqa: E402

W, H, FPS = 1080, 1920, 30
OFF = 0.8                      # voice starts after a short dark intro
VOICE = HERE / "assets/voice.mp3"
VEND = 23.95
TOTAL = OFF + VEND + 3.0
BOLD = str(ROOT / "assets/fonts/Poppins-ExtraBold.ttf")
SEMI = str(ROOT / "assets/fonts/Poppins-SemiBold.ttf")
YEL, RED, WHITE, INK = (255, 225, 77), (255, 59, 59), (255, 255, 255), (12, 12, 20)
WORK = HERE / ".work"
WORK.mkdir(exist_ok=True)

# word timings from ElevenLabs (voice time) with Manglish subtitles
WORDS = [(0.16, "Entho"), (0.56, "valuthu"), (0.96, "varunnundu..."), (3.24, "Oro"), (3.31, "divasavum"),
         (3.52, "AI"), (3.68, "prompts"), (4.77, "thappi"), (4.99, "nadannu"), (5.17, "maduttho?"),
         (6.32, "Ini"), (6.48, "venda."), (7.18, "Orotta"), (7.31, "website."), (7.49, "Prompt"),
         (7.84, "Maker."), (8.99, "Prompt"), (9.58, "Library."), (10.34, "Free"), (10.68, "AI"),
         (11.03, "Tools."), (11.63, "Daily"), (12.22, "Tips."), (13.12, "Ellaam"), (13.36, "Malayalathil..."),
         (14.32, "ellaam"), (14.75, "free."), (16.39, "AI"), (16.71, "Cowboy"), (17.18, "website..."),
         (18.0, "Udan"), (18.24, "varunnu."), (18.88, "Ready"), (19.12, "aano?"), (19.73, "Comment"),
         (20.0, "cheyyu..."), (20.4, "WEBSITE."), (21.58, "Follow"), (22.08, "cheyyu,"), (22.56, "AI"),
         (22.94, "Cowboy"), (23.35, "Malayalam.")]

# scenes in voice time: (start, name, mood, show_subtitle)
SCENES = [(-OFF, "intro", None, False), (0.0, "hook", None, False), (3.0, "pain", "tense", True),
          (5.6, "stop", "shocked", False), (7.45, "feat0", "confident", False), (8.95, "feat1", "confident", False),
          (10.3, "feat2", "confident", False), (11.6, "feat3", "happy", False), (13.0, "free", "happy", False),
          (15.4, "reveal", "serious", True), (18.8, "cta", "confident", True), (21.5, "end", "happy", True)]

FEATURES = [("PROMPT MAKER", "w-maker.png", "10 second-il perfect prompt"),
            ("PROMPT LIBRARY", "w-prompts.png", "Copy-ready, tested prompts"),
            ("FREE AI TOOLS", "w-tools.png", "Free plan ulla best tools"),
            ("DAILY TIPS", "w-tips.png", "Ella video tips, step by step")]


# ---------------- helpers ----------------
_fonts = {}


def F(size, path=BOLD):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]


def clamp(x):
    return max(0.0, min(1.0, x))


def ease_out_cubic(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_out_back(x, s=1.9):
    x = clamp(x)
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


_tcache = {}


def text_img(text, size, fill=WHITE, glow=None, stroke=0, path=BOLD, track=0):
    key = (text, size, fill, glow, stroke, path, track)
    if key in _tcache:
        return _tcache[key]
    f = F(size, path)
    pad = 60
    widths = [f.getlength(c) + track for c in text]
    tw = int(sum(widths)) + 2 * pad
    asc, desc = f.getmetrics()
    th = asc + desc + 2 * pad
    im = Image.new("RGBA", (tw, th))
    d = ImageDraw.Draw(im)
    x = pad
    for c, w in zip(text, widths):
        d.text((x, pad), c, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0))
        x += w
    if glow:
        g = Image.new("RGBA", im.size, glow + (0,))
        g.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(22)))
        g2 = Image.alpha_composite(g, g)
        g2.alpha_composite(im)
        im = g2
    im = im.crop(im.getbbox())
    _tcache[key] = im
    return im


def fit_size(text, start, max_w, track=0):
    s = start
    while s > 30 and F(s).getlength(text) + track * len(text) > max_w:
        s -= 4
    return s


def put(frame, img, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    if abs(scale - 1) > 0.005:
        img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.BILINEAR)
    if alpha < 0.99:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda a: int(a * alpha)))
    x, y = int(cx - img.width / 2), int(cy - img.height / 2)
    frame.alpha_composite(img, (max(0, x), max(0, y)),
                          (max(0, -x), max(0, -y)))


def pop_in(t, t0, dur=0.28, big=1.6):
    """scale & alpha for a word slamming in at t0."""
    p = (t - t0) / dur
    if p < 0:
        return 0, 0
    return big - (big - 1) * ease_out_cubic(p), clamp(p * 2)


def rounded(size, r, fill, outline=None, width=0):
    im = Image.new("RGBA", size)
    ImageDraw.Draw(im).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), r, fill=fill, outline=outline,
                                         width=width)
    return im


def glow_blob(color, radius):
    im = Image.new("RGBA", (radius * 2, radius * 2))
    ImageDraw.Draw(im).ellipse((radius * 0.35, radius * 0.35, radius * 1.65, radius * 1.65), fill=color + (255,))
    return im.filter(ImageFilter.GaussianBlur(radius * 0.32))


# ---------------- prebuilt pieces ----------------
def build_assets():
    A = {}
    A["bg"] = Image.new("RGBA", (W, H), (7, 8, 15, 255))
    X, Y = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
    A["vig"] = np.clip(1.15 - 0.55 * (X ** 2 * 0.8 + Y ** 2 * 0.6), 0.35, 1)[..., None].astype(np.float32)
    rng = np.random.default_rng(3)
    A["grain"] = [rng.normal(0, 9, (H // 2, W // 2, 1)).repeat(2, 0).repeat(2, 1).astype(np.float32)
                  for _ in range(5)]
    A["glow"] = {c: glow_blob(col, 620) for c, col in
                 {"red": (200, 20, 30), "orange": (230, 110, 20), "purple": (110, 60, 255),
                  "yellow": (240, 190, 40), "pink": (230, 40, 140)}.items()}
    rng = np.random.default_rng(11)
    A["dust"] = rng.uniform(0, 1, (70, 4))  # x, y, speed, size

    moods = ("confident", "happy", "tense", "shocked", "serious")
    A["boy"] = make_sprites(430, moods)
    A["boy_big"] = make_sprites(700, ("happy", "confident"))
    sil = make_sprites(820, ("serious",))[("serious", "closed", False)]
    a = sil.getchannel("A")
    rim = Image.new("RGBA", sil.size, (255, 40, 40, 0))
    rim.putalpha(a.filter(ImageFilter.GaussianBlur(10)))
    dark = Image.new("RGBA", sil.size, (4, 4, 8, 0))
    dark.putalpha(a)
    s2 = Image.new("RGBA", (sil.width + 40, sil.height + 40))
    s2.alpha_composite(rim, (14, 26))
    s2.alpha_composite(rim, (26, 26))
    s2.alpha_composite(dark, (20, 30))
    A["sil"] = s2

    # phones
    A["phones"] = []
    for _, shot, _ in FEATURES + [("", "w-hero.png", "")]:
        sc = Image.open(HERE / "assets" / shot).convert("RGBA")
        sw = 600
        sc = sc.resize((sw, int(sc.height * sw / sc.width)), Image.LANCZOS)
        A["phones"].append(sc)
    body = rounded((648, 1148), 78, (18, 18, 24, 255), outline=(70, 70, 86, 255), width=4)
    A["phone_body"] = body
    A["screen_mask"] = rounded((600, 1100), 58, (255, 255, 255, 255)).getchannel("A")
    A["phone_glow"] = {c: rounded((700, 1200), 90, col + (255,)).filter(ImageFilter.GaussianBlur(40))
                       for c, col in {"y": (240, 190, 40), "p": (124, 92, 255)}.items()}

    # chaos search bars for the pain scene
    queries = ["best AI prompt ??", "resume prompt chatgpt", "free AI tools list", "prompt idea pls",
               "AI malayalam help?", "why AI answer bad", "chatgpt tips 2026", "which AI is free?"]
    bars = []
    for q in queries:
        f = F(40, SEMI)
        w = int(f.getlength(q)) + 150
        b = rounded((w, 96), 48, (240, 240, 245, 255))
        d = ImageDraw.Draw(b)
        d.ellipse((30, 28, 66, 64), outline=(120, 120, 130), width=6)
        d.line((60, 60, 76, 76), fill=(120, 120, 130), width=7)
        d.text((96, 22), q, font=f, fill=(40, 40, 50))
        bars.append(b)
    A["bars"] = bars
    A["qmark"] = text_img("?", 260, RED, glow=(200, 0, 0))

    # dictionary card (style nod to the reference)
    card = rounded((900, 470), 34, (246, 243, 236, 255))
    d = ImageDraw.Draw(card)
    d.text((56, 40), "AI Cowboy", font=F(82), fill=(15, 15, 20))
    d.text((60, 150), "/ey-ai  kau·boi/   website", font=F(38, SEMI), fill=(120, 110, 100))
    d.line((56, 222, 844, 222), fill=(200, 190, 175), width=3)
    d.text((56, 250), "1.  Free AI help, Malayalathil.", font=F(42, SEMI), fill=(25, 25, 30))
    d.text((56, 320), "2.  Prompt maker, prompt library,", font=F(38, SEMI), fill=(25, 25, 30))
    d.text((100, 372), "free AI tools, daily tips.", font=F(38, SEMI), fill=(25, 25, 30))
    A["card"] = card

    # FREE stamp
    st = Image.new("RGBA", (560, 260))
    d = ImageDraw.Draw(st)
    d.rounded_rectangle((8, 8, 552, 252), 26, outline=RED, width=16)
    f = F(170)
    d.text((280, 132), "FREE", font=f, fill=RED, anchor="mm")
    A["stamp"] = st.rotate(-9, expand=True, resample=Image.BICUBIC)

    # comment row
    row = rounded((940, 220), 40, (24, 24, 32, 255), outline=(60, 60, 75, 255), width=3)
    ic = Image.open(ROOT / "instagram/profile-picture.png").convert("RGBA").resize((120, 120), Image.LANCZOS)
    m = Image.new("L", (120, 120))
    ImageDraw.Draw(m).ellipse((0, 0, 119, 119), fill=255)
    ic.putalpha(m)
    row.alpha_composite(ic, (40, 50))
    ImageDraw.Draw(row).text((190, 46), "you  ·  now", font=F(34, SEMI), fill=(160, 160, 175))
    A["row"] = row
    A["heart"] = heart_img(80)

    A["logo"] = Image.open(ROOT / "instagram/logo-horizontal-transparent.png").convert("RGBA")
    A["logo"] = A["logo"].resize((900, int(A["logo"].height * 900 / A["logo"].width)), Image.LANCZOS)
    A["ig"] = ig_glyph(340)
    A["follow"] = follow_btn()
    return A


def heart_img(s):
    im = Image.new("RGBA", (s * 2, s * 2))
    d = ImageDraw.Draw(im)
    r = s * 0.5
    d.ellipse((s * 0.2, s * 0.3, s * 0.2 + 2 * r, s * 0.3 + 2 * r), fill=RED)
    d.ellipse((s * 0.8, s * 0.3, s * 0.8 + 2 * r, s * 0.3 + 2 * r), fill=RED)
    d.polygon([(s * 0.24, s * 0.95), (s * 1.76, s * 0.95), (s, s * 1.8)], fill=RED)
    return im.resize((s, s), Image.LANCZOS)


def ig_glyph(s):
    """Simple camera glyph on a warm gradient (Instagram-style follow badge)."""
    g = np.zeros((s, s, 3), np.float32)
    X, Y = np.meshgrid(np.linspace(0, 1, s), np.linspace(0, 1, s))
    t = np.clip((X * 0.45 + (1 - Y) * 0.55), 0, 1)[..., None]
    c0, c1, c2 = np.array([254, 218, 117]), np.array([250, 60, 110]), np.array([110, 60, 230])
    g = np.where(t < 0.5, c0 * (1 - t * 2) + c1 * t * 2, c1 * (2 - t * 2) + c2 * (t * 2 - 1))
    im = Image.fromarray(g.astype(np.uint8)).convert("RGBA")
    m = Image.new("L", (s, s))
    ImageDraw.Draw(m).rounded_rectangle((0, 0, s - 1, s - 1), int(s * 0.26), fill=255)
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    w = int(s * 0.075)
    d.rounded_rectangle((s * 0.2, s * 0.2, s * 0.8, s * 0.8), int(s * 0.17), outline=WHITE, width=w)
    d.ellipse((s * 0.355, s * 0.355, s * 0.645, s * 0.645), outline=WHITE, width=w)
    d.ellipse((s * 0.655, s * 0.29, s * 0.715, s * 0.35), fill=WHITE)
    return im


def follow_btn():
    f = F(58)
    txt = "FOLLOW"
    w = int(f.getlength(txt)) + 140
    b = rounded((w, 120), 60, (0, 149, 246, 255))
    ImageDraw.Draw(b).text((w / 2, 60), txt, font=f, fill=WHITE, anchor="mm")
    return b


# ---------------- frame drawing ----------------
def scene_at(v):
    cur = SCENES[0]
    for s in SCENES:
        if v >= s[0]:
            cur = s
    return cur


def word_at(v):
    cur = None
    for t0, w in WORDS:
        if v >= t0 - 0.02:
            cur = (t0, w)
    return cur


IMPACTS = [6.32, 7.49, 8.99, 10.34, 11.63, 14.75, 16.39, 18.0, 20.4, 21.58]
CUTS = [s[0] for s in SCENES[1:]]


def draw_frame(i, A, loud):
    t = i / FPS
    v = t - OFF
    start, name, mood, show_sub = scene_at(v)
    ls = v - start
    fr = A["bg"].copy()
    beat = 0.5 + 0.5 * math.sin(v * 2 * math.pi * 100 / 60)

    # background glow per scene
    gcol = {"intro": "red", "hook": "red", "pain": "red", "stop": "red", "feat0": "purple", "feat1": "yellow",
            "feat2": "purple", "feat3": "yellow", "free": "orange", "reveal": "orange", "cta": "purple",
            "end": "pink"}[name]
    ga = 0.55 + 0.25 * beat if name != "intro" else 0.25 * (0.5 + 0.5 * math.sin(t * 9)) * clamp(t * 2)
    if name == "hook":
        ga = 0.35 + 0.35 * clamp(v / 3)
    put(fr, A["glow"][gcol], W / 2, 760 + 60 * math.sin(v * 0.7), 1.0, ga)

    # floating dust
    d = ImageDraw.Draw(fr)
    for x, y, sp, sz in A["dust"]:
        yy = (y * H - v * (40 + 90 * sp)) % H
        r = 1.5 + 3 * sz
        c = int(120 + 120 * sz)
        d.ellipse((x * W - r, yy - r, x * W + r, yy + r), fill=(c, int(c * 0.8), int(c * 0.6), 255))

    vt = v  # voice time helpers
    talking = loud
    mouth = "open" if talking > 0.55 else "half" if talking > 0.22 else "closed"
    blink = (int(t * FPS) % 96) < 4

    def boy(cx, bottom, mood_, sp=None, scale=1.0, alpha=1.0, enter=None):
        sp = sp or A["boy"]
        im = sp[(mood_, mouth, blink)]
        bob = 8 * math.sin(t * 4.2) + 14 * talking
        y = bottom - im.height * scale / 2 + bob
        if enter is not None:
            e = ease_out_back(enter)
            y += (1 - e) * 600
        put(fr, im, cx, y, scale, alpha)

    # ---------------- scenes ----------------
    if name == "intro":
        pass
    elif name == "hook":
        put(fr, A["sil"], W / 2, 1500 + 330 * (1 - ease_out_cubic((v - 1.2) / 1.6)) - 20, 1.0,
            clamp((v - 1.2) / 0.8))
        lines = [(0.16, "ENTHO", 210, WHITE), (0.56, "VALUTHU", 190, WHITE), (0.96, "VARUNNUNDU...", 0, RED)]
        for k, (t0, txt, size, col) in enumerate(lines):
            size = size or fit_size(txt, 150, 980)
            sc, al = pop_in(v, t0, 0.35, 2.0)
            push = 1 + 0.03 * max(0, v - t0)
            img = text_img(txt, size, col, glow=(180, 0, 0) if col == RED else (90, 90, 110))
            put(fr, img, W / 2, 470 + k * 230, sc * push, al)
    elif name == "pain":
        for k, b in enumerate(A["bars"]):
            t0 = 0.12 + k * 0.28
            p = ease_out_back((ls - t0) / 0.3)
            if ls < t0:
                continue
            x = 540 + ((k * 397) % 560 - 280) + 14 * math.sin(t * 3 + k)
            y = 250 + k * 112 + 10 * math.cos(t * 2.4 + k)
            put(fr, b, x, y, 0.4 + 0.6 * p, clamp((ls - t0) * 5))
        for k, (x, y, t0) in enumerate([(170, 640, 1.2), (900, 470, 1.6), (975, 1000, 2.0)]):
            sc, al = pop_in(ls, t0, 0.25, 0.3)
            put(fr, A["qmark"], x, y + 12 * math.sin(t * 5 + k), sc, al)
        sc, al = pop_in(v, 3.52, 0.3)
        put(fr, text_img("AI PROMPTS", 150, YEL, glow=(150, 110, 0)), W / 2, 1180, sc, al)
        sc, al = pop_in(v, 4.77, 0.3)
        put(fr, text_img("THAPPI MADUTTHO?", fit_size("THAPPI MADUTTHO?", 110, 980), WHITE,
                         glow=(160, 0, 0)), W / 2, 1330, sc, al)
        boy(860, 1930, "tense")
    elif name == "stop":
        if v < 6.32:
            # held breath: chaos fades, darkness
            for k, b in enumerate(A["bars"]):
                put(fr, b, 540 + ((k * 397) % 560 - 280), 330 + k * 128, 1.0, clamp(1 - ls * 1.6) * 0.8)
        sc, al = pop_in(v, 6.32, 0.22, 2.4)
        put(fr, text_img("INI VENDA.", 190, RED, glow=(200, 0, 0)), W / 2, 640, sc, al)
        sc, al = pop_in(v, 7.18, 0.2, 1.8)
        put(fr, text_img("ORU WEBSITE.", 140, YEL, glow=(160, 120, 0)), W / 2, 900, sc, al)
        if v >= 6.32:
            boy(W / 2, 1930, "shocked", enter=(v - 6.32) / 0.4)
    elif name.startswith("feat"):
        k = int(name[4])
        title, _, sub = FEATURES[k]
        dur = [1.5, 1.35, 1.3, 1.4][k]
        tag = text_img(f"0{k + 1} / 04   NEW", 40, INK)
        pill = rounded((tag.width + 70, 74), 37, YEL + (255,))
        pill.alpha_composite(tag, (35, (74 - tag.height) // 2))
        put(fr, pill, W / 2, 190, ease_out_back(ls / 0.25), clamp(ls * 6))
        sc, al = pop_in(ls, 0.04, 0.25, 1.8)
        put(fr, text_img(title, fit_size(title, 130, 1000), WHITE, glow=(110, 80, 255)), W / 2, 320, sc, al)
        put(fr, text_img(sub, 44, (205, 205, 225), path=SEMI), W / 2, 430, 1, clamp((ls - 0.25) * 4))
        # phone slides up
        e = ease_out_back(ls / 0.45, 1.4)
        py = 1080 + (1 - e) * 900
        pz = 0.97 + 0.04 * ls / dur
        put(fr, A["phone_glow"]["p" if k % 2 == 0 else "y"], W / 2, py, pz, 0.55)
        ph = A["phone_body"].copy()
        sc_img = A["phones"][k]
        scroll = int(min(max(0, sc_img.height - 1100), 140) * clamp(ls / dur))
        screen = sc_img.crop((0, scroll, 600, scroll + 1100))
        screen.putalpha(A["screen_mask"])
        ph.alpha_composite(screen, (24, 24))
        put(fr, ph, W / 2, py, pz * 0.98)
        boy(900, 1935, "happy" if k == 3 else "confident", scale=0.85)
    elif name == "free":
        sc, al = pop_in(v, 13.12, 0.28)
        put(fr, text_img("ELLAAM", 120, WHITE), W / 2, 300, sc, al)
        sc, al = pop_in(v, 13.36, 0.28)
        put(fr, text_img("MALAYALATHIL", fit_size("MALAYALATHIL", 150, 990), YEL, glow=(170, 120, 0)),
            W / 2, 450, sc, al)
        sc, al = pop_in(v, 14.32, 0.25)
        put(fr, text_img("ELLAAM", 120, WHITE), W / 2, 640, sc, al)
        p = (v - 14.75) / 0.22
        if p >= 0:
            put(fr, A["stamp"], W / 2, 900, 2.6 - 1.6 * ease_out_cubic(p), clamp(p * 3))
        boy(W / 2, 1945, "happy", sp=A["boy_big"], enter=(v - 13.05) / 0.5)
    elif name == "reveal":
        # rays of light behind the logo
        rays = Image.new("RGBA", (W, H))
        rd = ImageDraw.Draw(rays)
        cx, cy = W / 2, 560
        rot = v * 12
        for k in range(14):
            a0 = math.radians(rot + k * 360 / 14)
            a1 = a0 + math.radians(7)
            rd.polygon([(cx, cy), (cx + 1600 * math.cos(a0), cy + 1600 * math.sin(a0)),
                        (cx + 1600 * math.cos(a1), cy + 1600 * math.sin(a1))], fill=(255, 190, 80, 26))
        fr.alpha_composite(rays)
        la = clamp((v - 16.39) / 0.5)
        put(fr, A["logo"], W / 2, 520, 0.85 + 0.15 * ease_out_back((v - 16.39) / 0.5), la)
        e = ease_out_back((v - 16.9) / 0.5, 1.3)
        if v > 16.9:
            put(fr, A["card"], W / 2, 920 + (1 - e) * 1200, 1.0, 1.0)
        sc, al = pop_in(v, 18.0, 0.25, 2.2)
        put(fr, text_img("UDAN VARUNNU", 120, YEL, glow=(170, 110, 0)), W / 2, 1290, sc, al)
        sc, al = pop_in(v, 18.24, 0.3, 1.5)
        put(fr, text_img("COMING SOON", 56, WHITE, track=18), W / 2, 1410, sc, al)
        if v < 16.39:
            # pre-reveal: build-up text flicker
            fl = 0.5 + 0.5 * math.sin(v * 40)
            put(fr, text_img("...", 200, WHITE), W / 2, 560, 1, 0.3 + 0.5 * fl * clamp((v - 15.4) * 2))
        boy(170, 1935, "serious", scale=0.9)
    elif name == "cta":
        sc, al = pop_in(v, 18.88, 0.3)
        put(fr, text_img("READY AANO?", 140, WHITE, glow=(110, 80, 255)), W / 2, 330, sc, al)
        sc, al = pop_in(v, 19.73, 0.25)
        put(fr, text_img("COMMENT", 96, (205, 205, 225)), W / 2, 560, sc, al)
        e = ease_out_back((v - 19.8) / 0.4)
        if v > 19.8:
            row = A["row"].copy()
            n = int(clamp((v - 20.4) / 0.6) * 7)
            word = "WEBSITE"[:n]
            if word:
                ti = text_img(word, 78, YEL)
                row.alpha_composite(ti, (190, 98))
            if (v - 20.4) % 0.5 < 0.25 and n < 7:
                ImageDraw.Draw(row).rectangle((196 + (F(78).getlength(word) if word else 0), 110, 204 +
                                               (F(78).getlength(word) if word else 0), 180), fill=WHITE)
            put(fr, row, W / 2, 800 + (1 - e) * 900, 1.0)
            hp = (v - 21.05) / 0.25
            if hp > 0:
                put(fr, A["heart"], W / 2 + 380, 800, 1.6 - 0.6 * ease_out_back(hp), clamp(hp * 4))
        boy(W / 2, 1945, "confident", sp=A["boy_big"], enter=(v - 18.85) / 0.5)
    elif name == "end":
        pulse = 1 + 0.04 * math.sin(v * 8)
        for r in range(3):  # ripples
            ph = ((v * 0.9 + r / 3) % 1)
            ring = Image.new("RGBA", (800, 800))
            rr = 170 + 220 * ph
            ImageDraw.Draw(ring).ellipse((400 - rr, 400 - rr, 400 + rr, 400 + rr), outline=(250, 80, 140, 255),
                                         width=6)
            put(fr, ring, W / 2, 620, 1, (1 - ph) * 0.7 * clamp((v - 21.5) * 3))
        put(fr, A["ig"], W / 2, 620, ease_out_back((v - 21.5) / 0.4) * pulse, clamp((v - 21.5) * 5))
        put(fr, text_img("@aicowboy.malayalam", 66, WHITE), W / 2, 920, 1, clamp((v - 21.8) * 4))
        sc, al = pop_in(v, 22.56, 0.3)
        put(fr, text_img("AI COWBOY MALAYALAM", fit_size("AI COWBOY MALAYALAM", 90, 980), YEL,
                         glow=(170, 110, 0)), W / 2, 1050, sc, al)
        put(fr, A["follow"], W / 2, 1210, ease_out_back((v - 21.6) / 0.35) * (1 + 0.05 * beat),
            clamp((v - 21.6) * 5))
        boy(W / 2, 1945, "happy", enter=(v - 21.5) / 0.5)

    # subtitle (reference style: one small word, low centre)
    if show_sub and 0 <= v <= VEND:
        w = word_at(v)
        if w:
            ti = text_img(w[1], 58, WHITE, stroke=5, path=SEMI)
            sc = 1 + 0.12 * (1 - ease_out_cubic((v - w[0]) / 0.12))
            put(fr, ti, W / 2, {"pain": 1500, "reveal": 1560, "cta": 1010, "end": 1370}.get(name, 1600), sc)

    # ---------------- camera + grade ----------------
    arr = np.asarray(fr.convert("RGB")).astype(np.float32)
    shake = 0
    flash = 0.0
    for it in IMPACTS:
        dt = v - it
        if 0 <= dt < 0.35:
            shake = max(shake, 22 * (1 - dt / 0.35))
        if 0 <= dt < 0.18:
            flash = max(flash, 0.55 * (1 - dt / 0.18))
    zoom = 1.0
    for it in IMPACTS:
        dt = v - it
        if 0 <= dt < 0.4:
            zoom = max(zoom, 1 + 0.06 * (1 - ease_out_cubic(dt / 0.4)))
    if shake or zoom > 1.001:
        img = Image.fromarray(arr.astype(np.uint8))
        rng = np.random.default_rng(i)
        dx, dy = rng.uniform(-shake, shake, 2) if shake else (0, 0)
        zoom = max(zoom, 1 + 2.2 * shake / W)   # keep the shaken crop inside the frame
        cw, ch = W / zoom, H / zoom
        x0 = min(max(0, (W - cw) / 2 + dx), W - cw)
        y0 = min(max(0, (H - ch) / 2 + dy), H - ch)
        img = img.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
        arr = np.asarray(img).astype(np.float32)
    # glitch on cuts
    for c in CUTS + [6.32, 16.39]:
        dt = v - c
        if 0 <= dt < 0.1:
            sh = int(26 * (1 - dt / 0.1))
            arr[..., 0] = np.roll(arr[..., 0], sh, axis=1)
            arr[..., 2] = np.roll(arr[..., 2], -sh, axis=1)
            rng = np.random.default_rng(i + 99)
            for _ in range(6):
                y0 = int(rng.uniform(0, H - 80))
                hh = int(rng.uniform(10, 70))
                arr[y0:y0 + hh] = np.roll(arr[y0:y0 + hh], int(rng.uniform(-80, 80)), axis=1)
    # warm cinematic grade + vignette + grain
    arr = arr * A["vig"]
    arr[..., 0] *= 1.04
    arr[..., 2] *= 0.96
    arr += A["grain"][i % 5]
    if flash:
        arr = arr + (255 - arr) * flash
    # fade in / out
    fade = clamp(t / 0.4) * clamp((TOTAL - t) / 0.8)
    arr *= fade
    return np.clip(arr, 0, 255).astype(np.uint8)


# ---------------- audio ----------------
SR = sfx.SR
rng = np.random.default_rng(5)


def boom(dur=1.6):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = 30 + 70 * np.exp(-tt * 5)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-tt * 2.6) * np.clip(tt / 0.005, 0, 1)) * 0.9


def heartbeat():
    a = boom(0.35) * 0.9
    out = np.zeros(int(0.7 * SR))
    out[:len(a)] += a
    j = int(0.22 * SR)
    out[j:j + len(a)] += a * 0.7
    return out


def riser(dur):
    n = int(dur * SR)
    tt = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    hp = np.diff(noise, prepend=0)
    ph = 2 * np.pi * np.cumsum(200 + 1600 * tt ** 2) / SR
    tone = np.sin(ph) + 0.5 * np.sin(ph * 1.5)
    x = (0.5 * hp * tt ** 2 + 0.35 * tone * tt ** 3)
    return x / (np.abs(x).max() + 1e-9) * 0.8 * np.clip((1 - tt) * 40, 0, 1)


def braam(dur=2.6):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    x = np.zeros(n)
    for f in (55, 55.4, 82.4, 110.3, 54.6):
        x += 2 * ((tt * f) % 1) - 1
    x = np.tanh(x * 0.9)
    k = np.ones(40) / 40
    x = np.convolve(x, k, mode="same")
    env = np.clip(tt / 0.04, 0, 1) * np.exp(-tt * 1.1)
    return x * env * 0.6


def glitch():
    n = int(0.25 * SR)
    x = rng.standard_normal(n)
    x = np.repeat(x[::24], 24)[:n]
    gate = (np.sin(np.arange(n) / SR * 2 * np.pi * 28) > 0).astype(float)
    return x * gate * 0.35 * np.exp(-np.arange(n) / SR * 6)


EXTRA = {"boom": boom, "heart": heartbeat, "braam": braam, "glitch": glitch}


def make_sfx(path):
    out = np.zeros(int((TOTAL + 2) * SR))

    def add(t, snd, lvl):
        i = max(0, int(t * SR))
        j = min(len(out), i + len(snd))
        out[i:j] += snd[:j - i] * lvl

    cache = {}

    def S(name):
        if name not in cache:
            cache[name] = EXTRA[name]() if name in EXTRA else sfx.SOUNDS[name]()
        return cache[name]

    T = lambda vt: vt + OFF  # noqa: E731
    for tt in (0.05, 1.0 + OFF, 2.1 + OFF):
        add(tt, S("heart"), 0.8)
    for vt in (0.16, 0.56):
        add(T(vt), S("boom"), 0.55)
    add(T(0.96), S("boom"), 0.8)
    add(T(0.96), S("whoosh"), 0.4)
    add(T(3.0), S("glitch"), 0.8)
    for k in range(8):
        add(T(3.0 + 0.12 + k * 0.28), S("pop"), 0.35)
    for k, t0 in enumerate((1.2, 1.6, 2.0)):
        add(T(3.0 + t0), S("tick"), 1.2)
    add(T(3.52), S("impact"), 0.5)
    r = riser(1.6)
    add(T(6.32) - 1.6, r, 0.55)
    add(T(6.32), S("impact"), 1.0)
    add(T(6.32), S("boom"), 1.0)
    add(T(6.32), S("glitch"), 0.6)
    add(T(7.1), S("whoosh"), 0.7)
    for c in (7.45, 8.95, 10.3, 11.6):
        add(T(c) - 0.2, S("whoosh"), 0.8)
        add(T(c + 0.04), S("impact"), 0.5)
        add(T(c + 0.04), S("boom"), 0.35)
    add(T(12.95) - 0.2, S("whoosh"), 0.7)
    add(T(13.12), S("pop"), 0.6)
    add(T(13.36), S("pop"), 0.6)
    add(T(14.32), S("pop"), 0.6)
    add(T(14.75), S("impact"), 1.0)
    add(T(14.8), S("ding"), 0.8)
    r2 = riser(1.9)
    add(T(16.39) - 1.9, r2, 0.7)
    add(T(16.39), S("braam"), 0.9)
    add(T(16.39), S("boom"), 0.9)
    add(T(16.9), S("whoosh"), 0.6)
    add(T(18.0), S("impact"), 0.8)
    add(T(18.0), S("boom"), 0.6)
    add(T(18.8) - 0.2, S("whoosh"), 0.7)
    add(T(19.73), S("pop"), 0.6)
    for k in range(7):
        add(T(20.4 + k * 0.6 / 7), S("tick"), 1.4)
    add(T(21.05), S("pop"), 0.8)
    add(T(21.1), S("ding"), 0.6)
    add(T(21.5) - 0.2, S("whoosh"), 0.8)
    add(T(21.58), S("impact"), 0.9)
    add(T(21.58), S("braam"), 0.5)
    add(T(22.56), S("pop"), 0.5)
    add(T(VEND + 0.3), S("boom"), 0.8)
    sfx._write(out * 0.9, path)


def make_score(path):
    """Dark pulse score: sub drone, heartbeat kick, ticking hats; drops out before 'Ini venda'."""
    n = int((TOTAL + 1) * SR)
    tt = np.arange(n) / SR
    v = tt - OFF
    drone = (np.sin(2 * np.pi * 55 * tt) + 0.5 * np.sin(2 * np.pi * 82.4 * tt) +
             0.25 * np.sin(2 * np.pi * 110 * tt + np.sin(tt * 0.8))) * (0.6 + 0.4 * np.sin(tt * 1.3))
    bpm = 100
    beat = 60 / bpm
    kick = np.zeros(n)
    k1 = boom(0.4) * 0.8
    hat = np.diff(rng.standard_normal(int(0.04 * SR)), prepend=0) * np.exp(-np.arange(int(0.04 * SR)) / SR * 90)
    hats = np.zeros(n)
    b = 3.0 + OFF
    while b < TOTAL - 2.5:
        vb = b - OFF
        if not (5.9 < vb < 6.32) and not (15.2 < vb < 16.39):
            i = int(b * SR)
            kick[i:i + len(k1)] += k1[:n - i]
            for h in (0.5,) if vb < 7.4 else (0.25, 0.5, 0.75):
                j = int((b + h * beat) * SR)
                if j + len(hat) < n:
                    hats[j:j + len(hat)] += hat * 0.35
        b += beat
    x = drone * 0.22 * np.clip(tt / 1.0, 0, 1) + kick * 0.55 + hats
    gap = ((v > 5.95) & (v < 6.32)) | ((v > 15.5) & (v < 16.39))
    x[gap] *= 0.15
    lift = np.where(v > 7.4, 1.15, 1.0) * np.where(v > 16.39, 1.2, 1.0)
    x *= lift * np.clip((TOTAL - tt) / 1.5, 0, 1)
    sfx._write(x * 0.5, path)


def loudness(n_frames):
    raw = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", str(VOICE), "-ac", "1", "-ar", "16000",
                                   "-f", "s16le", "-"])
    x = np.frombuffer(raw, np.int16).astype(np.float32)
    x = np.concatenate([np.zeros(int(OFF * 16000)), x])
    hop = 16000 / FPS
    x = np.pad(x, (0, int(n_frames * hop) + 2000))
    lv = np.array([np.sqrt(np.mean(x[int(i * hop):int((i + 1) * hop)] ** 2) + 1e-9) for i in range(n_frames)])
    return np.clip(lv / (np.percentile(lv, 90) or 1), 0, 1.5)


def main():
    nf = int(TOTAL * FPS)
    A = build_assets()
    loud = loudness(nf)
    if "--still" in sys.argv:
        for vt in [float(a) for a in sys.argv[2:]]:
            i = int((vt + OFF) * FPS)
            Image.fromarray(draw_frame(i, A, loud[i])).save(WORK / f"still_{vt:05.2f}.png")
        return
    silent = WORK / "video.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
                          f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf",
                          "25", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    for i in range(nf):
        p.stdin.write(draw_frame(i, A, loud[i]).tobytes())
        if i % 150 == 0:
            print(f"frame {i}/{nf}", flush=True)
    p.stdin.close()
    p.wait()
    make_sfx(WORK / "sfx.wav")
    make_score(WORK / "score.wav")
    ms = int(OFF * 1000)
    voice_chain = (f"[1:a]aresample=48000,adelay={ms}|{ms},highpass=f=70,"
                   "acompressor=threshold=-20dB:ratio=3:attack=5:release=120,volume=1.6,asplit=2[vo][sc];")
    for out, with_music in (("website-teaser.mp4", True), ("website-teaser-NO-MUSIC.mp4", False)):
        if with_music:
            fc = (voice_chain + "[3:a]volume=0.9[mu];[mu][sc]sidechaincompress=threshold=0.05:ratio=6:"
                  "attack=10:release=300[duck];[vo][2:a][duck]amix=inputs=3:normalize=0,"
                  "loudnorm=I=-14:TP=-1.2:LRA=11[a]")
        else:
            fc = voice_chain + "[sc]anullsink;[vo][2:a]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.2:LRA=11[a]"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(VOICE), "-i",
                        str(WORK / "sfx.wav"), "-i", str(WORK / "score.wav"), "-filter_complex", fc, "-map",
                        "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-t", f"{TOTAL:.2f}", "-movflags", "+faststart", str(HERE / out)], check=True)
        print("made", HERE / out)


if __name__ == "__main__":
    main()
