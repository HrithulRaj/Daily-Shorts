"""Sound effects and a background beat, generated in code (no downloads, no copyright issues)."""
import wave

import numpy as np

SR = 48000
rng = np.random.default_rng(7)


def _env(n, attack=0.01, decay=6.0):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-decay * t)


def _lowpass(x, cutoff):
    """One-pole low-pass; cutoff may be an array (sweeping filter)."""
    cutoff = np.broadcast_to(cutoff, x.shape)
    alpha = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += alpha[i] * (x[i] - acc)
        y[i] = acc
    return y


def whoosh(dur=0.45):
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    sweep = 300 + 5000 * np.sin(np.pi * t) ** 2
    x = _lowpass(noise, sweep) - _lowpass(noise, sweep * 0.25)
    return 0.9 * x * np.sin(np.pi * t) ** 1.5 / (np.abs(x).max() + 1e-9)


def pop(dur=0.09):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 500 + 1400 * t / dur
    return 0.8 * np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.002, 45)


def tick(dur=0.03):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    x = x - _lowpass(x, 3000.0)
    return 0.5 * x * _env(n, 0.0005, 160) / (np.abs(x).max() + 1e-9)


def impact(dur=0.9):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 40 + 110 * np.exp(-t * 18)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.002, 4.5)
    hit = _lowpass(rng.standard_normal(n), 2500.0) * _env(n, 0.001, 30)
    return 0.95 * (boom + 0.6 * hit) / 1.6


def ding(dur=1.1):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((1318.5, 1), (1760, 0.6), (2637, 0.25)))
    return 0.45 * x * _env(n, 0.003, 4.0)


SOUNDS = {"whoosh": whoosh, "pop": pop, "tick": tick, "impact": impact, "ding": ding}
LEVEL = {"whoosh": 0.55, "pop": 0.5, "tick": 0.18, "impact": 0.7, "ding": 0.45}


def build_sfx_track(events, total, path, volume=1.0):
    """events: list of (time_seconds, sound_name)."""
    out = np.zeros(int((total + 1.5) * SR))
    cache = {}
    for t, name in events:
        if name not in cache:
            cache[name] = SOUNDS[name]()
        snd = cache[name] * LEVEL[name] * volume
        i = max(0, int(t * SR))
        j = min(len(out), i + len(snd))
        out[i:j] += snd[:j - i]
    _write(out, path)


def build_music_bed(total, path, bpm=92, seed=0):
    """A soft lo-fi beat: warm chord pad, gentle kick, snare and hats."""
    r = np.random.default_rng(seed)
    n = int((total + 2) * SR)
    out = np.zeros(n)
    beat = 60 / bpm
    keys = [  # Am7, Fmaj7, Cmaj7, G6 (Hz)
        [220.0, 261.6, 329.6, 392.0], [174.6, 220.0, 261.6, 329.6],
        [261.6, 329.6, 392.0, 493.9], [196.0, 246.9, 293.7, 329.6]]
    shift = r.choice([1.0, 1.0595, 0.9439])            # vary the key day to day
    bar = 4 * beat
    for b in range(int(total / bar) + 2):
        i, m = int(b * bar * SR), int(bar * SR)
        if i >= n:
            break
        t = np.arange(m) / SR
        chord = sum(np.sin(2 * np.pi * f * shift * t) + 0.3 * np.sin(4 * np.pi * f * shift * t)
                    for f in keys[b % 4])
        env = np.clip(t / 0.4, 0, 1) * np.clip((bar - t) / 0.4, 0, 1)
        seg = chord * env * 0.05
        out[i:i + m] += seg[:n - i]
    def place(snd, t0):
        i = int(t0 * SR)
        if i < n:
            out[i:i + len(snd)] += snd[:n - i]
    k = impact(0.4) * 0.5
    s = _lowpass(r.standard_normal(int(0.18 * SR)), 1800.0) * _env(int(0.18 * SR), 0.001, 25) * 0.35
    h = tick(0.04) * 0.35
    for q in range(int(total / beat) + 2):
        t0 = q * beat
        if q % 4 in (0, 2):
            place(k, t0)
        if q % 4 in (1, 3):
            place(s, t0)
        place(h, t0 + beat / 2)
    out = _lowpass(out, 5000.0)
    _write(out / (np.abs(out).max() + 1e-9) * 0.8, path)


def _write(x, path):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
