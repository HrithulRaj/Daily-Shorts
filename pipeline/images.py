"""Finds a relevant picture for every scene, automatically and legally (free sources, no API keys).

Order of sources per scene:
  "real" scenes (a specific app, logo, product, company):  Wikimedia Commons -> Openverse -> AI image
  "illustration" scenes (an idea, feeling, situation):     AI image -> Openverse
Only images whose licence allows commercial use are taken. Credits are collected for the post text.
"""
import io
import time
import urllib.parse

import requests
from PIL import Image

UA = {"User-Agent": "DailyShortsBot/1.0 (automated short-video maker)"}
MIN_SIDE = 420


def _download(url):
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    img = Image.open(io.BytesIO(r.content))
    img.load()
    if min(img.size) < MIN_SIDE:
        raise ValueError("too small")
    if img.mode in ("P", "LA", "RGBA") or "transparency" in img.info:   # logos: put on white
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        bg.alpha_composite(img)
        img = bg
    return img.convert("RGB")


def wikimedia(query):
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=30, params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 8,
        "gsrsearch": f"filetype:bitmap {query}", "prop": "imageinfo",
        "iiprop": "url|size|extmetadata", "iiurlwidth": 1280})
    if not r.ok or "json" not in r.headers.get("content-type", ""):
        raise RuntimeError(f"Wikimedia busy ({r.status_code})")
    pages = sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "")
        if any(x in lic.upper() for x in ("NC", "ND", "FAIR USE")):
            continue
        try:
            img = _download(info.get("thumburl") or info["url"])
        except Exception:
            continue
        artist = meta.get("Artist", {}).get("value", "")
        artist = artist.split(">")[-2].split("<")[0] if "<" in artist else artist
        return img, f"{p['title'].replace('File:', '')} by {artist or 'unknown'} ({lic}, Wikimedia Commons)"
    return None


def openverse(query):
    r = requests.get("https://api.openverse.org/v1/images/", headers=UA, timeout=30, params={
        "q": query, "license_type": "commercial,modification", "page_size": 10, "mature": "false"})
    for res in r.json().get("results", []):
        try:
            img = _download(res["url"])
        except Exception:
            continue
        return img, f"\"{res.get('title', 'image')}\" by {res.get('creator') or 'unknown'} " \
                    f"({res.get('license', '').upper()} {res.get('license_version', '')}, via Openverse)"
    return None


def ai_image(prompt, seed):
    full = f"{prompt}, vibrant digital illustration, clean modern tech style, high detail, no text"
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(full)
           + f"?width=1280&height=800&nologo=true&seed={seed}")
    for attempt in range(3):
        try:
            img = _download(url)
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(6)
    w, h = img.size
    img = img.crop((0, 0, w, int(h * 0.93)))   # trim the small corner watermark
    return img, None                           # AI-generated: no attribution needed


def find_images(scenes, seed=0):
    """Returns (list of PIL images or None per scene, list of credit lines)."""
    images, credits = [], []
    for i, s in enumerate(scenes):
        query = s.get("image_query") or s["headline"]
        prompt = s.get("image_prompt") or query
        if s.get("image_type", "illustration") == "real":
            order = [lambda: wikimedia(query), lambda: openverse(query), lambda: ai_image(prompt, seed + i)]
        else:
            order = [lambda: ai_image(prompt, seed + i), lambda: openverse(query)]
        found = None
        for src in order:
            try:
                found = src()
            except Exception as e:
                print(f"    image source failed: {str(e)[:80]}")
                found = None
            if found:
                break
        if found:
            images.append(found[0])
            if found[1] and found[1] not in credits:
                credits.append(found[1])
            print(f"  scene {i + 1}: image ✓ ({query})")
        else:
            images.append(None)
            print(f"  scene {i + 1}: no image, using design card")
    return images, credits
