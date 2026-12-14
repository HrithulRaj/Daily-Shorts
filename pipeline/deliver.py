"""Step 5: deliver the finished video to your phone via a free Telegram bot (optional)."""
import os

import requests


def send_telegram(video_path, cover_path, post_text):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat):
        print("  Telegram not set up, skipping (video is still saved in GitHub).")
        return False
    api = f"https://api.telegram.org/bot{token}"
    with open(video_path, "rb") as v, open(cover_path, "rb") as c:
        r = requests.post(f"{api}/sendVideo", data={"chat_id": chat, "supports_streaming": "true",
                                                   "caption": "🎬 Today's Short is ready! Caption below 👇"},
                          files={"video": v, "thumbnail": c}, timeout=300)
    r.raise_for_status()
    requests.post(f"{api}/sendMessage", data={"chat_id": chat, "text": post_text}, timeout=60).raise_for_status()
    print("  Sent to Telegram ✅")
    return True
