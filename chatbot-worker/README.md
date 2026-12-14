# Turn on real-AI mode for the chat (free, optional)

The chat already works **without this**: it answers everything about your website (prompts, tools, tips, how-to). Other questions get one-tap buttons to ChatGPT, Perplexity or Gemini.

This step lets the cowboy answer **any** question itself (biryani recipes, coding, career advice…) using Google Gemini. Your website's knowledge is sent with each question.

**Cost:** ₹0.
- Gemini's free tier and Cloudflare Workers' free plan (100,000 requests a day) cover a small channel.
- If the free Gemini limit runs out for the day, the chat automatically falls back to the ChatGPT, Perplexity and Gemini buttons.

**Time:** about 15 minutes.

---

## Step 1: Get a free Gemini API key

1. Go to **aistudio.google.com** and log in with your Google account.
2. Click **Get API key → Create API key**.
3. Copy the key (it starts with `AIza…`). **Keep it secret**: never put it in the website files or post it anywhere.

## Step 2: Create the worker on Cloudflare

1. Go to **dash.cloudflare.com** and sign up free.
2. Click **Workers & Pages → Create → Create Worker**.
3. Name it `ai-cowboy-chat` → **Deploy**.
4. Click **Edit code**. Delete everything in the editor, paste in the whole of **`worker.js`** (from this folder), then click **Deploy**.
5. Copy your worker address. It looks like `https://ai-cowboy-chat.YOUR-NAME.workers.dev`.

## Step 3: Add the settings

Go to your worker → **Settings → Variables and Secrets → Add**:

| Type | Name | Value |
|---|---|---|
| **Secret** | `GEMINI_API_KEY` | your key from Step 1 |
| Text | `ALLOWED_ORIGINS` | your website address, e.g. `https://aicowboy-malayalam.netlify.app` |

Click **Deploy** again so the settings take effect.

`ALLOWED_ORIGINS` makes sure only **your** website can use the chat, so other sites can't use up your free limit. For several addresses, separate them with commas. Your own computer (the Studio on localhost) is always allowed.

## Step 4: Connect the website

1. Open `website/index.html` (or `docs/index.html` in the project) in any text editor (Notepad is fine).
2. Find this line near the top:
   ```
   window.AICB_CHAT_API = "";
   ```
3. Put your worker address between the quotes:
   ```
   window.AICB_CHAT_API = "https://ai-cowboy-chat.YOUR-NAME.workers.dev";
   ```
4. Save, then upload the website again (see HOW-TO-HOST.md).

## Step 5: Test

- Open your worker address in the browser. You should see `{"status":"AI Cowboy chat is running 🤠"}`.
- Open your website → chat. The header now says **"Online · AI assistant"**.
- Ask "how to make biryani". The cowboy should answer itself.

## If something goes wrong

| What you see | Fix |
|---|---|
| Chat says "AI connection busy" every time | Check the address in `index.html` (must start with `https://`, no spaces). Then check `GEMINI_API_KEY` is set as a **Secret**, and click Deploy. |
| Works on your PC but not on the live site | Add the live site's exact address to `ALLOWED_ORIGINS` (no `/` at the end). |
| "Free AI limit reached" | The Gemini free daily limit is used up. It resets the next day; the chat shows the ChatGPT, Perplexity and Gemini buttons meanwhile. |

**Your key is safe:** it lives only inside Cloudflare. Visitors' browsers only see the worker address, never the key.
