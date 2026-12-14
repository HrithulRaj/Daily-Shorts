"""Daily Shorts: idea -> script -> voice -> edited video -> ready-to-post package.

Usage:
  python run.py              # full daily run
  python run.py --dry-run    # silent voice, for testing the editing without internet
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
for _s in (sys.stdout, sys.stderr):              # Malayalam + emoji safe on Windows consoles
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
sys.path.insert(0, str(ROOT / "pipeline"))

from deliver import send_telegram          # noqa: E402
from images import find_images             # noqa: E402
from render import render_video            # noqa: E402
from website import add_tip                # noqa: E402
from voice import make_voice               # noqa: E402
from write_script import validate, write_script  # noqa: E402


def load_local_keys():
    """On your own computer, keys live in secrets.local.json (filled in from the Studio's Settings)."""
    p = ROOT / "secrets.local.json"
    if p.exists():
        for k, v in json.loads(p.read_text(encoding="utf-8")).items():
            if v and not os.environ.get(k):
                os.environ[k] = v


def load_history():
    p = ROOT / "history.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def next_queued_script():
    """Scripts you (or Claude) put in queue/ are used first, oldest first."""
    for p in sorted((ROOT / "queue").glob("*.json")):
        return p, validate(json.loads(p.read_text(encoding="utf-8")))
    return None, None


def post_text(script):
    tags = " ".join(script.get("hashtags", []))
    return f"{script['title']}\n\n{script['description']}\n\n{tags}"


def test_images(n):
    """Offline stand-in pictures for --dry-run."""
    from PIL import Image, ImageDraw
    out = []
    for i in range(n):
        im = Image.new("RGB", (1280, 800), (40 + i * 25, 90, 160 - i * 10))
        d = ImageDraw.Draw(im)
        for k in range(0, 1280, 80):
            d.line([(k, 0), (k + 400, 800)], fill=(255, 255, 255), width=6)
        d.ellipse([500, 260, 780, 540], fill=(255, 225, 77))
        out.append(None if i == n - 1 else im)       # last scene tests the "no picture" fallback
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    load_local_keys()
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    today = dt.date.today().isoformat()
    out_dir = ROOT / "output" / today
    n = 2
    while (out_dir / "video.mp4").exists():          # several videos on the same day
        out_dir = ROOT / "output" / f"{today}-{n}"
        n += 1
    out_dir.mkdir(parents=True, exist_ok=True)
    work = ROOT / ".work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()

    history = load_history()

    print("1/4  Idea + script")
    qpath, script = next_queued_script()
    if script:
        print(f"  using queued script {qpath.name}")
    else:
        script = write_script(cfg, [h["topic"] for h in history])
    print(f"  {script['title']}")
    if args.dry_run:
        (out_dir / "TEST.txt").write_text("Quick test video (silent test voice, sample pictures).", encoding="utf-8")
    (out_dir / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    print("2/4  Voiceover")
    durations, word_times = make_voice(script["scenes"], cfg, work, dry_run=args.dry_run)

    print("3/4  Pictures + editing")
    seed = int(today.replace("-", ""))
    if args.dry_run:
        images, credits = test_images(len(script["scenes"])), []
    else:
        images, credits = find_images(script["scenes"], seed)
    total = render_video(script, durations, cfg, work, out_dir / "video.mp4", seed=seed, images=images,
                         word_times=word_times)
    print(f"  {total:.1f}s video -> {out_dir / 'video.mp4'}")

    text = post_text(script)
    if credits:
        text += "\n\nImage credits:\n" + "\n".join(f"- {c}" for c in credits)
    (out_dir / "post.txt").write_text(text, encoding="utf-8")

    print("4/4  Delivery")
    if not args.dry_run:
        send_telegram(out_dir / "video.mp4", out_dir / "cover.png", text)
        add_tip(script, today)
        history.append({"date": today, "topic": script.get("topic", script["title"]), "title": script["title"]})
        (ROOT / "history.json").write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
        if qpath:
            qpath.unlink()
    shutil.rmtree(work, ignore_errors=True)
    print("Done ✅")


if __name__ == "__main__":
    main()
