"""AI Cowboy Studio: run everything on your own computer.

    python app.py          -> opens http://localhost:8000 in your browser

  /studio   control panel: make a video, watch/download videos, copy captions, settings
  /site/    your website (the same one GitHub Pages can host)
While this window is open, the Studio also makes the daily video automatically at the time in config.yaml.
"""
import datetime as dt
import json
import mimetypes
import os
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import yaml

for _ext, _type in ((".woff2", "font/woff2"), (".webp", "image/webp"), (".webmanifest", "application/manifest+json"),
                    (".mp4", "video/mp4"), (".json", "application/json"), (".js", "text/javascript")):
    mimetypes.add_type(_type, _ext)   # Windows registry can miss or mislabel these


ROOT = Path(__file__).resolve().parent
OUTPUT, DOCS, STUDIO = ROOT / "output", ROOT / "docs", ROOT / "studio"
SECRETS = ROOT / "secrets.local.json"
LOG = ROOT / ".studio.log"
PORT = int(os.environ.get("PORT", 8000))
KEYS = ["GITHUB_TOKEN", "GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]

job = {"proc": None, "started": None, "test": False}
lock = threading.Lock()


def cfg():
    return yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


def secrets():
    try:
        return json.loads(SECRETS.read_text(encoding="utf-8"))
    except Exception:
        return {}


def running():
    p = job["proc"]
    return p is not None and p.poll() is None


def start_run(test=False):
    with lock:
        if running():
            return False
        LOG.write_text("", encoding="utf-8")
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        cmd = [sys.executable, str(ROOT / "run.py")] + (["--dry-run"] if test else [])
        fh = open(LOG, "a", encoding="utf-8")
        job.update(proc=subprocess.Popen(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, env=env),
                   started=time.time(), test=test)
        return True


def videos():
    out = []
    if OUTPUT.exists():
        for d in sorted((p for p in OUTPUT.iterdir() if (p / "video.mp4").exists()), reverse=True):
            try:
                script = json.loads((d / "script.json").read_text(encoding="utf-8"))
            except Exception:
                script = {}
            post = (d / "post.txt").read_text(encoding="utf-8") if (d / "post.txt").exists() else ""
            test = (d / "TEST.txt").exists()
            title = script.get("title", d.name)
            out.append({"id": d.name, "title": ("Test video: " + title) if test else title, "post": post, "test": test,
                        "video": f"/output/{d.name}/video.mp4",
                        "cover": f"/output/{d.name}/cover.png" if (d / "cover.png").exists() else None,
                        "made": dt.datetime.fromtimestamp((d / "video.mp4").stat().st_mtime).strftime("%d %b %Y, %I:%M %p")})
    return out


def state():
    c, s = cfg(), secrets()
    log = LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-80:] if LOG.exists() else []
    p = job["proc"]
    return {
        "running": running(),
        "test": job["test"],
        "exit": None if p is None or p.poll() is None else p.returncode,
        "log": log,
        "videos": videos(),
        "queue": len(list((ROOT / "queue").glob("*.json"))),
        "keys": {k: bool(s.get(k) or os.environ.get(k)) for k in KEYS},
        "auto": c.get("studio", {}).get("auto_daily", True),
        "time": c.get("studio", {}).get("daily_time", "06:00"),
        "channel": c["channel"],
    }


def scheduler():
    """Makes the day's video at the set time, once a day, while the Studio is open."""
    while True:
        try:
            c = cfg().get("studio", {})
            if c.get("auto_daily", True):
                now = dt.datetime.now()
                hh, mm = map(int, str(c.get("daily_time", "06:00")).split(":"))
                today = now.date().isoformat()
                made = any(v["id"].startswith(today) and not v["test"] for v in videos())
                marker = ROOT / ".studio.lastauto"
                last = marker.read_text().strip() if marker.exists() else ""
                if (now.hour, now.minute) >= (hh, mm) and not made and last != today and not running():
                    marker.write_text(today)
                    print(f"[{now:%H:%M}] Making today's video automatically...")
                    start_run()
        except Exception as e:
            print("scheduler:", e)
        time.sleep(60)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def file(self, base, rel):
        path = (base / unquote(rel)).resolve()
        if base.resolve() not in path.parents and path != base.resolve():
            return self.send(403, "forbidden", "text/plain")
        if path.is_dir():
            path = path / "index.html"
        if not path.is_file():
            return self.send(404, "not found", "text/plain")
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        size = path.stat().st_size
        rng = self.headers.get("Range")                    # lets the video player seek
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a or 0)
            end = min(int(b) if b else size - 1, size - 1)
            with open(path, "rb") as fh:
                fh.seek(start)
                data = fh.read(end - start + 1)
            self.send_response(206)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        extra = {"Accept-Ranges": "bytes"}
        if "download" in (urlparse(self.path).query or ""):
            extra["Content-Disposition"] = f'attachment; filename="{path.parent.name}-{path.name}"'
        self.send(200, path.read_bytes(), ctype, extra)

    def do_GET(self):
        u = urlparse(self.path).path
        if u in ("/", ""):
            self.send_response(302)
            self.send_header("Location", "/studio")
            self.end_headers()
        elif u == "/studio":
            self.file(STUDIO, "index.html")
        elif u.startswith("/studio/"):
            self.file(STUDIO, u[len("/studio/"):])
        elif u == "/site":
            self.send_response(302)
            self.send_header("Location", "/site/")
            self.end_headers()
        elif u.startswith("/site/"):
            self.file(DOCS, u[len("/site/"):])
        elif u.startswith("/output/"):
            self.file(OUTPUT, u[len("/output/"):])
        elif u == "/api/state":
            self.send(200, json.dumps(state(), ensure_ascii=False))
        else:
            self.send(404, "not found", "text/plain")

    def do_POST(self):
        u = urlparse(self.path).path
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            body = {}
        if u == "/api/run":
            ok = start_run(test=bool(body.get("test")))
            self.send(200, json.dumps({"started": ok}))
        elif u == "/api/stop":
            if running():
                job["proc"].terminate()
            self.send(200, json.dumps({"stopped": True}))
        elif u == "/api/keys":
            s = secrets()
            for k in KEYS:
                v = str(body.get(k, "")).strip()
                if v == "-":
                    s.pop(k, None)                         # "-" removes a saved key
                elif v:
                    s[k] = v
            SECRETS.write_text(json.dumps(s, indent=1), encoding="utf-8")
            self.send(200, json.dumps({"saved": True}))
        elif u == "/api/schedule":
            text = (ROOT / "config.yaml").read_text(encoding="utf-8")
            c = yaml.safe_load(text)
            t = str(body.get("time", "06:00"))[:5]
            auto = bool(body.get("auto", True))
            lines, out, inside = text.splitlines(), [], False
            for line in lines:                              # edit in place, keeping your comments
                if line.startswith("studio:"):
                    inside = True
                elif inside and line.strip().startswith("auto_daily:"):
                    line = f"  auto_daily: {'true' if auto else 'false'}"
                elif inside and line.strip().startswith("daily_time:"):
                    line = f'  daily_time: "{t}"'
                elif line and not line.startswith(" "):
                    inside = False
                out.append(line)
            if "studio" not in c:
                out += ["", "studio:", f"  auto_daily: {'true' if auto else 'false'}", f'  daily_time: "{t}"']
            (ROOT / "config.yaml").write_text("\n".join(out) + "\n", encoding="utf-8")
            self.send(200, json.dumps({"saved": True}))
        else:
            self.send(404, "{}")


def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    threading.Thread(target=scheduler, daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://localhost:{PORT}/studio"
    print(f"\n  AI Cowboy Studio is running:  {url}\n  Your website:                 http://localhost:{PORT}/site/\n"
          "  Keep this window open. Close it (or press Ctrl+C) to stop.\n")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
