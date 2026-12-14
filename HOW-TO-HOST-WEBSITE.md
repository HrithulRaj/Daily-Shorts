# How to host the AI Cowboy website (free)

Everything you need is in the **`website`** folder. Upload only that folder: this guide is not part of the site.

Pick **one** of the three options below. All of them are free and give you an `https://` address.

---

## Option 1: Netlify Drop (easiest, about 2 minutes)

1. Open **app.netlify.com/drop** in Chrome on a computer.
2. Create a free account (Sign up with Google or email). Without an account, the site is deleted after one hour.
3. **Drag the `website` folder** onto the page.
4. You get a link like `random-name-123.netlify.app`.
5. To get a nicer name: *Site configuration → Change site name* → type `aicowboy-malayalam`. Your address becomes **aicowboy-malayalam.netlify.app**.

**To update the site later:** go to *Deploys* and drag the new `website` folder onto the box there.

## Option 2: Cloudflare Pages (fast in India)

1. Go to **dash.cloudflare.com** and create a free account.
2. Go to *Workers & Pages → Create → Pages → Upload assets*.
3. Name the project `aicowboy-malayalam`, then drag in the `website` folder → **Deploy**.
4. Your address is **aicowboy-malayalam.pages.dev**.

## Option 3: GitHub Pages (if you use the GitHub daily automation)

With this option, the **Daily tips** section updates by itself every day.

1. In your `daily-shorts` repository, the website is already in the **`docs`** folder.
2. Go to *Settings → Pages* → Source: **Deploy from a branch** → Branch **main**, folder **/docs** → **Save**.
3. After 1–2 minutes your site is at `https://YOUR-GITHUB-NAME.github.io/daily-shorts/`.

With Options 1 and 2, the Daily tips section only changes when you upload the folder again.

---

## After it's live

- **Instagram bio:** Edit profile → *Links* → *Add external link* → paste your website address.
- **Test on your phone:** open the link in Chrome on Android or Safari on iPhone. Try the Prompt maker → **Copy prompt** → paste into ChatGPT.
- **Install like an app:**
  - On Android Chrome: menu ⋮ → *Add to Home screen*.
  - On iPhone Safari: Share → *Add to Home Screen*.
  - The cowboy icon appears on the phone.
- **Auto-reply:** on launch day, put the address in your ManyChat "WEBSITE" DM (see `instagram/AUTO-REPLY-SETUP.md`).

## The chat assistant

The cowboy chat button (bottom right) works as soon as the site is live: no setup needed.

To let it answer **any** question with real AI (free), follow `chatbot-worker/README.md`.

## Own domain (optional, paid)

If you later buy a domain such as `aicowboy.in` (about ₹500–900 a year), all three hosts let you connect it for free. Look for *Domain management* (Netlify), *Custom domains* (Cloudflare) or *Custom domain* (GitHub Pages).

## What's in the `website` folder

| File | What it is |
|---|---|
| `index.html` | The whole website (design and features in one file) |
| `assets/chat.js`, `assets/chat.css` | The AI Cowboy chat assistant |
| `tips.json` | The daily tips list |
| `assets/` | Cowboy picture, app icons, share image, fonts |
| `manifest.webmanifest` | Lets phones install the site like an app |
| `404.html` | "Page not found" page |
| `robots.txt` | Lets Google find and list the site |
