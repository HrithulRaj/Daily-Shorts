# AI Cowboy Malayalam 🤠: an automatic daily AI & tech tips channel (Manglish)

Every morning at **6:07 AM (India time)** this system makes one finished vertical video:

1. **Idea:** checks today's tech headlines and picks a fresh topic it hasn't used before.
2. **Script:** a free AI writes the hook, the steps and a call to action in Malayalam/Manglish.
3. **Voiceover:** a free Malayalam neural voice (Microsoft Edge TTS).
4. **Pictures:** for every scene it finds a matching picture from free, legal sources: Wikimedia Commons, then Openverse (Creative Commons images), then a free AI image generator. Credits are added to the post caption automatically when needed.
5. **Host:** an original cartoon "tech cowboy" talks in a deep voice, with lip-sync, blinks and a hop at each scene. His face changes with the story: confident, happy, tense, shocked, thinking or serious.
6. **Premium edit (trending Shorts style):** word-by-word captions with the active word highlighted and the key word in green, pictures that spring in and slowly zoom, emoji stickers, headline slide-ins, punch-zoom and flash transitions, floating particles and a progress bar. Sound effects (whoosh, pop, ticks, bass hit, ding) and a free lo-fi beat that gets quieter while he talks.
7. **Delivery:** sends the video and a ready-to-paste caption with hashtags to your **Telegram**. You open it, download it and post it to YouTube Shorts, Instagram Reels or Facebook. That takes about 1 minute.

**Two ways to run it (both free):**
- **On your own computer:** double-click `START-WINDOWS.bat` (or `START-MAC.command`). See **HOW-TO-RUN-ON-YOUR-COMPUTER.md**.
- **In the cloud with GitHub Actions:** runs even when your computer is off. See the setup below.

**Cost: ₹0.** It uses GitHub Actions (free), GitHub Models AI (free), Edge TTS (free) and a Telegram bot (free).

---

## One-time setup (about 15 minutes)

### 1. Put this folder on GitHub
1. Create a free account at github.com.
2. Click **New repository** and name it `daily-shorts`. Choose **Private** (still free; one video uses about 3 of your 2,000 free minutes a month).
3. Upload every file in this folder, including the hidden `.github` folder.

### 2. Let the robot save its work
In your repo, go to **Settings → Actions → General → Workflow permissions** and choose **Read and write permissions**, then click Save.

### 3. Get the videos on your phone (Telegram, free)
1. In Telegram, open **@BotFather**, send `/newbot` and follow the steps. Copy the **token** it gives you.
2. Open your new bot and press **Start** (send it any message).
3. Open **@userinfobot** and copy your **Id** number.
4. In your repo, go to **Settings → Secrets and variables → Actions → New repository secret** and add:
   - `TELEGRAM_BOT_TOKEN` = the token
   - `TELEGRAM_CHAT_ID` = your Id number

### 4. Personalize
Edit `config.yaml` on GitHub (click the file, then the ✏️ pencil): set your channel name and handle, colours, and a male or female voice.

### 5. Test it now
Go to the **Actions** tab, open **Daily Short**, click **Run workflow** and wait about 3 minutes. The video arrives on Telegram. It can also be downloaded from the run page under **Artifacts**.

After that it runs by itself every day.

---

### 6. Turn on your free website
In your repo, open **Settings → Pages**. Under *Build and deployment*, choose **Deploy from a branch**, branch **main**, folder **/docs**, then click Save. After about a minute your site is live at
`https://YOUR-GITHUB-NAME.github.io/daily-shorts/`. Put that link in your Instagram bio.

The site has a prompt maker, a prompt library, a list of free AI tools and an archive of every daily tip. The daily run adds each new tip to it automatically.

The site works on phones, tablets and computers, and can be installed like an app. It also has the **AI Cowboy chat assistant** (bottom-right button). The chat works without any setup. To let it answer *any* question with free real AI, follow **chatbot-worker/README.md**. To host the site somewhere other than GitHub (Netlify, Cloudflare), see **HOW-TO-HOST-WEBSITE.md**.

---

## Daily routine (about 1 minute for you)
1. Open Telegram and watch the video. Download it.
2. Post it as an Instagram Reel and paste the caption.

## Your host
- **Deeper or lighter voice:** change `voice_pitch` in `config.yaml` (0.80 is very deep, 0.86 is the default, 1.0 is normal).
- **Turn the host off:** set `avatar: enabled: false`.
- **Use your own character:** put two transparent PNG images of the same size in `assets/avatar/`, named `mouth_closed.png` and `mouth_open.png`. You can also add `mouth_half.png` and `blink.png`. Use only characters you created or have the rights to use. Characters from games or films can get your videos copyright-claimed.

## Optional upgrades
- **Background music:** put free tracks from the YouTube Audio Library (`.mp3`) into `assets/music/`. One is picked at random each day.
- **Your own scripts:** put a script `.json` file into `queue/` (same format as the files there). Queued scripts are used first, before the AI writes a new one. You can ask Claude: *"write 7 scripts for my daily-shorts queue"*.
- **Better writer:** get a free Gemini key at aistudio.google.com and add it as the secret `GEMINI_API_KEY`. The system uses Gemini automatically when the key is there.
- **Change the time:** edit the `cron` line in `.github/workflows/daily.yml` (the time is in UTC; India time = UTC + 5:30).

## What's in this folder
| Folder / file | What it is |
|---|---|
| `START-WINDOWS.bat`, `START-MAC.command` | Start the Studio (control panel) on your computer |
| `run.py`, `pipeline/`, `config.yaml` | The daily video maker |
| `queue/` | Ready scripts used before the AI writes new ones |
| `docs/` | The website (prompt maker, library, tools, tips, chat) |
| `chatbot-worker/` | Optional free real-AI mode for the website chat |
| `instagram/` | Logo, profile picture, highlight covers, setup guide, auto-reply guide |
| `teaser/` | Website launch teaser videos and the script that made them |
| `studio/`, `app.py` | The Studio control panel |
| `assets/` | Fonts and other files the videos use |

## Test on your own computer
```
pip install -r requirements.txt      # also needs ffmpeg installed
python run.py --dry-run              # silent voice, tests the editing only
```
