"""Step 4: premium edit, in a trending Shorts style.

Every frame is drawn with Pillow and streamed into ffmpeg:
  * word-by-word captions (active word highlighted, key word in green, pop-in animation)
  * scene picture card that springs in, floats and slowly zooms (Ken Burns)
  * headline that slides in, emoji sticker that pops and wobbles
  * punch-zoom + flash transitions, floating particles, progress bar
  * cartoon host with facial expressions per scene, lip-sync, blinks, hops
  * generated sound effects + lo-fi beat that ducks under the voice
"""
import math
import random
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import sfx
from avatar import MOODS, make_sprites

ROOT = Path(__file__).resolve().parent.parent
FONT_BOLD = str(ROOT / "assets/fonts/Poppins-ExtraBold.ttf")
FONT_SEMI = str(ROOT / "assets/fonts/Poppins-SemiBold.ttf")
EMOJI_FONTS = [str(ROOT / "assets/fonts/NotoColorEmoji.ttf"), "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"]

W, H = 1080, 1920
GAP = 0.15                       # pause between scenes (seconds)
FPS = 30
AVATAR_W = 640
CARD = (90, 400, 990, 910)       # picture area (x0, y0, x1, y1)
CAP_Y = 1065                     # caption centre line
ZOOM = 0.12
GREEN = (57, 255, 136)
INK = (20, 18, 45)


# ---------- helpers ----------
def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def font(path, size):
    return ImageFont.truetype(path, size)


def clamp(x):
    return max(0.0, min(1.0, x))


def ease_out_back(x, s=1.9):
    x = clamp(x) - 1
    return x * x * ((s + 1) * x + s) + 1


def ease_out_cubic(x):
    return 1 - (1 - clamp(x)) ** 3


def wrap(draw, text, fnt, max_w):
    lines, cur = [], ""
    for w in text.split():
        test = f"{cur} {w}".strip()
        if draw.textlength(test, font=fnt) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text, path, start, min_size, max_w, max_lines):
    size = start
    while size > min_size:
        f = font(path, size)
        lines = wrap(draw, text, f, max_w)
        if len(lines) <= max_lines and all(draw.textlength(l, font=f) <= max_w for l in lines):
            return f, lines
        size -= 4
    f = font(path, min_size)
    return f, wrap(draw, text, f, max_w)


def norm_word(w):
    return re.sub(r"[^\w]", "", w.lower())


# ---------- static pieces ----------
def background(style, scene_idx, seed):
    top, bottom, accent = hex2rgb(style["bg_top"]), hex2rgb(style["bg_bottom"]), hex2rgb(style["accent"])
    img = Image.new("RGB", (W, H))
    px = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        px.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
    rnd = random.Random(seed * 100 + scene_idx)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    for _ in range(2):
        cx, cy, r = rnd.randint(0, W), rnd.randint(200, H - 200), rnd.randint(320, 520)
        g.ellipse([cx - r, cy - r, cx + r, cy + r], fill=accent)
    glow = glow.filter(ImageFilter.GaussianBlur(180))
    img = Image.blend(img, Image.composite(glow, img, glow.convert("L")), 0.55)
    d = ImageDraw.Draw(img)
    for y in range(0, H, 54):
        for x in range(0, W, 54):
            d.point((x, y), fill=(90, 90, 140))
    spot = Image.new("L", (W, H), 0)
    ImageDraw.Draw(spot).ellipse([140, 1180, 940, 2000], fill=90)
    img.paste(Image.new("RGB", (W, H), accent), (0, 0), spot.filter(ImageFilter.GaussianBlur(90)))
    return img.convert("RGBA")


def channel_pill(cfg):
    ch = cfg["channel"]
    label = f"{ch['name']}  •  {ch['handle']}"
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    size = 40
    while size > 24 and probe.textlength(label, font=font(FONT_SEMI, size)) > W - 200:
        size -= 2
    f = font(FONT_SEMI, size)
    tw = int(probe.textlength(label, font=f))
    img = Image.new("RGBA", (tw + 68, 72), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, tw + 67, 71], 36, fill=(255, 255, 255, 30))
    d.text(((tw + 68) / 2, 36), label, font=f, fill=(235, 235, 255), anchor="mm")
    return img


def headline_img(text, accent, big):
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    hf, lines = fit_text(probe, text.upper(), FONT_BOLD, 92 if big else 76, 44, 880, 2 if big else 1)
    lh = hf.size * 1.18
    tw = max(probe.textlength(l, font=hf) for l in lines)
    bw, bh = int(tw + 100), int(lh * len(lines) + 56)
    img = Image.new("RGBA", (bw + 16, bh + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8, 14, bw + 8, bh + 14], 34, fill=(0, 0, 0, 90))          # drop shadow
    d.rounded_rectangle([4, 4, bw + 4, bh + 4], 34, fill=accent + (255,))
    for i, l in enumerate(lines):
        d.text((bw / 2 + 4, 32 + lh * (i + 0.5)), l, font=hf, fill="white", anchor="mm")
    return img


def emoji_img(ch, size):
    for path in EMOJI_FONTS:
        if not Path(path).exists():
            continue
        try:
            f = ImageFont.truetype(path, 109)
            img = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            ImageDraw.Draw(img).text((100, 100), ch, font=f, embedded_color=True, anchor="mm")
            box = img.getbbox()
            if not box:
                return None
            img = img.crop(box)
            k = size / max(img.size)
            return img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
        except Exception:
            continue
    return None


def follow_button(handle):
    f = font(FONT_BOLD, 54)
    label = f"FOLLOW  {handle}"
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    tw = int(probe.textlength(label, font=f))
    img = Image.new("RGBA", (tw + 120, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 14, tw + 116, 116], 50, fill=(0, 0, 0, 100))
    d.rounded_rectangle([0, 4, tw + 112, 104], 50, fill=(255, 48, 84))
    d.text(((tw + 112) / 2, 54), label, font=f, fill="white", anchor="mm")
    return img


# ---------- captions ----------
def caption_groups(caption, s0, slen, voice_starts=None, max_words=3, max_chars=18):
    """Word-by-word timing. Uses the voice's real word timings when available."""
    words = caption.split()
    nc = len(words)
    speech_end = slen - GAP
    if voice_starts:
        v = [t for t in voice_starts if t < speech_end] or [0.0]
        v = v + [speech_end]
        nv = len(v) - 1
        starts = []
        for j in range(nc):
            pos = j * nv / nc
            k = int(pos)
            starts.append(v[k] + (pos - k) * (v[k + 1] - v[k]))
    else:
        lens = [len(w) + 2 for w in words]
        tot, acc, starts = sum(lens), 0, []
        for L in lens:
            starts.append(speech_end * acc / tot)
            acc += L
    groups, cur = [], []
    for j, w in enumerate(words):
        if cur and (len(cur) >= max_words or len(" ".join([x[0] for x in cur] + [w])) > max_chars):
            groups.append(cur)
            cur = []
        cur.append((w, s0 + starts[j]))
        if re.search(r"[.?!:,]$", w):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        end = groups[i + 1][0][1] if i + 1 < len(groups) else s0 + slen
        out.append({"words": g, "start": g[0][1], "end": end})
    return out


def render_caption(words, active, hi_word, hi_rgb):
    words = [w.upper() for w in words]
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    text = " ".join(words)
    f, lines = fit_text(probe, text, FONT_BOLD, 100, 60, 960, 2)
    space = probe.textlength(" ", font=f)
    lh = int(f.size * 1.25)
    img = Image.new("RGBA", (1040, lh * len(lines) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    wi = 0
    for li, line in enumerate(lines):
        lw = line.split()
        total = sum(probe.textlength(w, font=f) for w in lw) + space * (len(lw) - 1)
        x = (1040 - total) / 2
        cy = 20 + lh * li + lh / 2
        for w in lw:
            ww = probe.textlength(w, font=f)
            if wi == active:
                d.rounded_rectangle([x - 16, cy - f.size * 0.62, x + ww + 16, cy + f.size * 0.62], 22, fill=hi_rgb)
                d.text((x, cy), w, font=f, fill=INK, anchor="lm")
            else:
                col = GREEN if hi_word and norm_word(w) == hi_word else (255, 255, 255)
                d.text((x, cy), w, font=f, fill=col, anchor="lm", stroke_width=10, stroke_fill=(8, 8, 18))
            x += ww + space
            wi += 1
    return img


# ---------- audio ----------
def has_filter(name):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    return f" {name} " in out


def build_voice_track(n, cfg, workdir):
    """Joins the scene voices and applies light polish (and optional extra depth)."""
    pitch = float(cfg.get("avatar", {}).get("voice_pitch", 1.0))
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for i in range(n):
        cmd += ["-i", str(workdir / f"voice_{i:02d}.mp3")]
    fc = [f"[{i}:a]aresample=48000,apad=pad_dur={GAP}[a{i}]" for i in range(n)]
    chain = "".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1"
    if pitch != 1.0 and not has_filter("rubberband"):
        print("  (your ffmpeg has no rubberband filter: extra voice depth skipped)")
        pitch = 1.0
    if pitch != 1.0:
        chain += f",rubberband=pitch={pitch}:formant=preserved:pitchq=quality"
    chain += (",highpass=f=75,equalizer=f=160:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1.2:g=2"
              ",deesser=i=0.4,acompressor=threshold=-20dB:ratio=2:attack=15:release=250:makeup=1.5")
    fc.append(chain + "[out]")
    out = workdir / "voice.wav"
    cmd += ["-filter_complex", ";".join(fc), "-map", "[out]", "-ac", "1", str(out)]
    subprocess.run(cmd, check=True)
    return out


def loudness_per_frame(wav, n_frames):
    raw = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", str(wav), "-ac", "1",
                                   "-ar", "16000", "-f", "s16le", "-"])
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    hop = 16000 / FPS
    x = np.pad(x, (0, max(0, int(n_frames * hop) + 1 - len(x))))
    lv = np.array([np.sqrt(np.mean(x[int(i * hop):int((i + 1) * hop)] ** 2) + 1e-9) for i in range(n_frames)])
    ref = np.percentile(lv, 90) or 1.0
    return np.clip(lv / ref, 0, 1.5)


# ---------- main ----------
def render_video(script, durations, cfg, workdir, out_path, seed=0, images=None, word_times=None):
    scenes = script["scenes"]
    n_sc = len(scenes)
    style = cfg["style"]
    accent, hi = hex2rgb(style["accent"]), hex2rgb(style["highlight"])
    with_avatar = cfg.get("avatar", {}).get("enabled", True)
    images = images or [None] * n_sc
    word_times = word_times or [None] * n_sc
    voice = build_voice_track(n_sc, cfg, workdir)
    total = sum(durations) + GAP * n_sc
    n_frames = int(total * FPS)

    # timeline
    starts, t = [], 0.0
    for d in durations:
        starts.append(t)
        t += d + GAP
    lens = [d + GAP for d in durations]

    # per-scene assets
    cw, ch = CARD[2] - CARD[0], CARD[3] - CARD[1]
    bgs = [background(style, i, seed) for i in range(n_sc)]
    pill = channel_pill(cfg)
    heads, pics, stickers, groups, moods = [], [], [], [], []
    for i, sc in enumerate(scenes):
        has = images[i] is not None
        heads.append(headline_img(sc["headline"], accent, big=not has))
        if has:
            im = images[i]
            bw, bh = int(cw * (1 + ZOOM)), int(ch * (1 + ZOOM))
            k = max(bw / im.width, bh / im.height)
            im = im.resize((int(im.width * k) + 1, int(im.height * k) + 1), Image.LANCZOS)
            l, tp = (im.width - bw) // 2, (im.height - bh) // 2
            pics.append(im.crop((l, tp, l + bw, tp + bh)))
        else:
            pics.append(None)
        stickers.append(emoji_img(sc["emoji"], 170 if has else 280) if sc.get("emoji") else None)
        groups.append(caption_groups(sc["caption"], starts[i], lens[i], word_times[i]))
        m = sc.get("mood", "confident")
        moods.append(m if m in MOODS else "confident")
    card_mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(card_mask).rounded_rectangle([0, 0, cw - 1, ch - 1], 36, fill=255)
    card_shadow = Image.new("RGBA", (cw + 120, ch + 120), (0, 0, 0, 0))
    ImageDraw.Draw(card_shadow).rounded_rectangle([60, 74, cw + 60, ch + 74], 40, fill=(0, 0, 0, 150))
    card_shadow = card_shadow.filter(ImageFilter.GaussianBlur(22))
    follow = follow_button(cfg["channel"]["handle"])
    hi_words = [norm_word(sc.get("highlight_word", "")) for sc in scenes]
    sprites = make_sprites(AVATAR_W, sorted(set(moods))) if with_avatar else None
    level = loudness_per_frame(voice, n_frames)
    rnd = random.Random(seed)
    particles = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(3, 9), rnd.uniform(15, 45),
                  rnd.uniform(0, 6.28)) for _ in range(28)]
    blink, f = set(), int(FPS * 1.5)
    while f < n_frames:
        blink.update(range(f, f + 4))
        f += int(FPS * rnd.uniform(2.5, 5.0))

    # sound effects timeline
    events = [(0.0, "impact")]
    for i in range(1, n_sc):
        events.append((max(0, starts[i] - 0.18), "whoosh"))
    for i in range(n_sc):
        if stickers[i] is not None:
            events.append((starts[i] + 0.3, "pop"))
        for g in groups[i][1:]:
            events.append((g["start"], "tick"))
    events.append((starts[-1] + 0.35, "ding"))
    sfx_path = workdir / "sfx.wav"
    sfx.build_sfx_track(events, total, sfx_path, volume=style.get("sfx_volume", 1.0))

    music_files = sorted((ROOT / "assets/music").glob("*.mp3"))
    if music_files:
        music = random.Random(seed).choice(music_files)
    elif style.get("auto_music", True):
        music = workdir / "beat.wav"
        sfx.build_music_bed(total, music, seed=seed)
    else:
        music = None

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(voice), "-i", str(sfx_path)]
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        fc = (f"[1:a]asplit=2[v1][v2];"
              f"[3:a]aresample=48000,volume={style['music_volume'] * 2.5},"
              f"afade=t=out:st={max(0, total - 1.5):.2f}:d=1.5[m];"
              f"[m][v1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[md];"
              f"[v2][2:a][md]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[aout]")
    else:
        fc = "[1:a][2:a]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[aout]"
    cmd += ["-filter_complex", fc, "-map", "0:v", "-map", "[aout]", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    cap_cache = {}
    si, gi = 0, 0
    for fi in range(n_frames):
        tt = fi / FPS
        while si < n_sc - 1 and tt >= starts[si + 1]:
            si += 1
            gi = 0
        ts = tt - starts[si]                     # time inside the scene
        has = pics[si] is not None
        frame = bgs[si].copy()
        d = ImageDraw.Draw(frame, "RGBA")

        # floating particles
        for (px, py, r, sp, ph) in particles:
            y = (py - tt * sp) % H
            x = px + 12 * math.sin(tt * 0.7 + ph)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 38))

        # progress bar + channel
        bx0, bx1 = 70, W - 70
        d.rounded_rectangle([bx0, 70, bx1, 82], 6, fill=(255, 255, 255, 50))
        d.rounded_rectangle([bx0, 70, bx0 + max(12, (bx1 - bx0) * tt / total), 82], 6, fill=hi)
        frame.alpha_composite(pill, ((W - pill.width) // 2, 112))

        # headline slides in
        hd = heads[si]
        p = ease_out_back(ts / 0.4)
        hx = int(-hd.width + ((W - hd.width) / 2 + hd.width) * p)
        hy = (300 if has else 420) - hd.height // 2
        frame.alpha_composite(hd, (hx, hy))

        # picture card: spring in, float, slow zoom
        if has:
            z = 1 + ZOOM * clamp(ts / lens[si])
            big = pics[si]
            pw, ph_ = big.width / z, big.height / z
            l, tp = (big.width - pw) / 2, (big.height - ph_) / 2
            pic = big.resize((cw, ch), Image.BILINEAR, box=(l, tp, l + pw, tp + ph_))
            card = Image.new("RGBA", (cw + 16, ch + 16), (0, 0, 0, 0))
            ImageDraw.Draw(card).rounded_rectangle([0, 0, cw + 15, ch + 15], 44, fill=(255, 255, 255))
            card.paste(pic, (8, 8), card_mask)
            sc_ = 0.55 + 0.45 * ease_out_back(ts / 0.45)
            fy = 6 * math.sin(tt * 1.6)
            if abs(sc_ - 1) > 0.01:
                card = card.resize((max(1, int(card.width * sc_)), max(1, int(card.height * sc_))), Image.BILINEAR)
            cx0 = int((W - card.width) / 2)
            cy0 = int(CARD[1] - 8 + (ch + 16 - card.height) / 2 + fy)
            if sc_ > 0.9:
                frame.alpha_composite(card_shadow, (CARD[0] - 60, int(CARD[1] - 60 + fy)))
            frame.alpha_composite(card, (cx0, cy0))

        # emoji sticker pops and wobbles
        st = stickers[si]
        if st is not None and ts > 0.3:
            k = ease_out_back((ts - 0.3) / 0.35)
            if k > 0.05:
                s_img = st.resize((max(1, int(st.width * k)), max(1, int(st.height * k))), Image.BILINEAR)
                s_img = s_img.rotate(10 * math.sin(tt * 4.2), resample=Image.BICUBIC, expand=True)
                cx, cy = (CARD[2] - 40, CARD[1] + 20) if has else (W // 2, 650 + int(10 * math.sin(tt * 2)))
                frame.alpha_composite(s_img, (cx - s_img.width // 2, cy - s_img.height // 2))

        # follow button on the last scene
        if si == n_sc - 1 and ts > 0.35:
            k = ease_out_back((ts - 0.35) / 0.35) * (1 + 0.05 * math.sin(tt * 9))
            fb = follow.resize((max(1, int(follow.width * k)), max(1, int(follow.height * k))), Image.BILINEAR)
            fy0 = (CARD[3] - 70) if has else 880
            frame.alpha_composite(fb, ((W - fb.width) // 2, fy0 - fb.height // 2))

        # word-by-word captions
        gl = groups[si]
        while gi < len(gl) - 1 and tt >= gl[gi + 1]["start"]:
            gi += 1
        g = gl[gi]
        if tt >= g["start"] - 0.05:
            active = 0
            for wi, (_, ws) in enumerate(g["words"]):
                if tt >= ws:
                    active = wi
            key = (si, gi, active)
            if key not in cap_cache:
                cap_cache[key] = render_caption([w for w, _ in g["words"]], active, hi_words[si], hi)
            cap = cap_cache[key]
            k = 0.7 + 0.3 * ease_out_back((tt - g["start"]) / 0.18)
            if abs(k - 1) > 0.01:
                cap = cap.resize((max(1, int(cap.width * k)), max(1, int(cap.height * k))), Image.BILINEAR)
            frame.alpha_composite(cap, ((W - cap.width) // 2, CAP_Y - cap.height // 2))

        # host
        if with_avatar:
            lv = level[fi]
            mouth = "open" if lv > 0.6 else "half" if lv > 0.22 else "closed"
            if mouth == "open" and fi % 5 == 0:
                mouth = "half"
            sp = sprites[(moods[si], mouth, fi in blink)]
            hop = 30 * math.sin(math.pi * clamp(ts / 0.3)) if ts < 0.3 else 0
            bob = 7 * math.sin(2 * math.pi * tt / 2.4) + 9 * min(lv, 1) - hop
            frame.alpha_composite(sp, ((W - AVATAR_W) // 2, int(H - sp.height + 70 + bob)))

        out = frame.convert("RGB")
        # punch-zoom + flash on every scene change
        if ts < 0.22:
            z = 1 + 0.07 * (1 - ease_out_cubic(ts / 0.22))
            cwz, chz = W / z, H / z
            out = out.resize((W, H), Image.BILINEAR, box=((W - cwz) / 2, (H - chz) / 2, (W + cwz) / 2, (H + chz) / 2))
            if si > 0 and ts < 0.1:
                out = Image.blend(out, Image.new("RGB", (W, H), (255, 255, 255)), 0.45 * (1 - ts / 0.1))
        if fi == int(0.8 * FPS):
            out.save(out_path.with_name("cover.png"))
        proc.stdin.write(out.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return total
