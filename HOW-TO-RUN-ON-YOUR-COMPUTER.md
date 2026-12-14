# Run AI Cowboy on your own computer (localhost) 🤠

Everything runs on your laptop or PC: making the video, your website and a control panel ("Studio") in your browser. It's free.

## What you need (one time)
1. **Python 3.10 or newer:** https://www.python.org/downloads/
   On Windows, **tick "Add python.exe to PATH"** during installation.
2. **ffmpeg** (the free video tool). The start file installs it for you on Windows (and on Mac if you have Homebrew).
3. Internet while making a video (for the voice and pictures).

## Start it
- **Windows:** unzip the folder, then double-click **`START-WINDOWS.bat`**.
  If it installs ffmpeg the first time, close the window and double-click it again.
- **Mac:** double-click **`START-MAC.command`**. The first time, right-click it, choose **Open**, then **Open** again.
- **Linux:** run `bash START-MAC-LINUX.sh`.

The first start takes 1–2 minutes. Then your browser opens **http://localhost:8000/studio**.
**Keep the black window open** while you use it. Closing it stops the Studio.

## First things to do in the Studio
1. Press **Quick test (no internet)**. After about a minute a test video appears. That means everything is installed. (The test video has a beep instead of a voice and sample pictures.)
2. Press **Make a video now**. The first real video uses the script already waiting in the queue, with the deep Malayalam voice and real pictures.
3. Add a free **Gemini key** under *Free AI keys* so the Studio can write new scripts every day:
   aistudio.google.com → **Get API key** → **Create API key** → copy it → paste it in the Studio → **Save keys**.

## Every day
- Leave the Studio open (for example, start it in the morning). At **6:00** (change it under *Daily schedule*) it makes the day's video by itself.
- Or just press **Make a video now** whenever you like.
- Then: **Download**, **Copy caption**, and post it as an Instagram Reel at 7–9 PM.
- Optional: add a Telegram bot under *Telegram* to get each video on your phone automatically.

## Your website
While the Studio runs, your website is at **http://localhost:8000/site/**. It has the prompt maker, prompt library, free AI tools list and daily tips. Each new video adds its tip there automatically.
To put the website on the internet for free, see "Turn on your free website" in `README.md` (GitHub Pages).

## Where things are
| Folder / file | What it is |
|---|---|
| `output/` | Your videos, captions and scripts (one folder per day) |
| `queue/` | Ready-made scripts that are used first |
| `config.yaml` | Settings: channel name, voice, colours, schedule |
| `docs/` | Your website |
| `instagram/` | Brand kit: logos, profile picture, highlight covers, setup guide |
| `secrets.local.json` | Your keys (created by the Studio; stays on your computer) |

## If something goes wrong
- **"Python is not installed"**: install Python and tick "Add to PATH", then restart the computer.
- **The page says "Studio is not running"**: double-click the start file again.
- **Port 8000 is busy**: another program uses it. Restart the computer, or set a different port (`set PORT=8080` on Windows before starting).
- **The video failed at "Voiceover"**: check your internet connection and press *Make a video now* again.
- **"Could not write a script"**: add a Gemini key in the Studio, or put a script file in `queue/`.
