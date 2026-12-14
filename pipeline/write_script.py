"""Step 1+2: pick a fresh idea and write the script with a free AI model."""
import json
import os
import re

import requests

SCHEMA = """Return ONLY valid JSON, no markdown, in exactly this shape:
{
  "topic": "short English description of the idea",
  "title": "catchy Manglish title for Instagram Reels, max 70 characters, 1 emoji",
  "scenes": [
    {
      "headline": "2-4 WORD ENGLISH LABEL SHOWN ON SCREEN",
      "voice": "what the narrator says, in MALAYALAM SCRIPT, keeping English tech words (AI, ChatGPT, prompt, app, settings...) in English letters",
      "caption": "the exact same sentence written in Manglish (Malayalam words in English letters)",
      "mood": "the host's face for this scene: one of confident, happy, tense, shocked, thinking, serious",
      "emoji": "ONE emoji that fits this scene (shown as a sticker)",
      "highlight_word": "the single most important word from caption, copied exactly (shown in green)",
      "image_type": "real" if the picture should show a specific real app/logo/product/company, else "illustration",
      "image_query": "2-4 English words to search a photo/logo, e.g. 'ChatGPT logo' or 'smartphone settings'",
      "image_prompt": "one English sentence describing an eye-catching picture for this scene (for an AI image generator)"
    }
  ],
  "description": "2-3 line Manglish description for the post",
  "hashtags": ["#shorts", "...", "..."]
}"""


def build_prompt(cfg, used_topics, headlines):
    c = cfg["content"]
    words = int(c["target_seconds"] * 2.6)
    used = "\n".join(f"- {t}" for t in used_topics[-60:]) or "- (none yet)"
    news = ""
    if headlines:
        news = ("\nToday's tech headlines (use one ONLY if it gives a practical, useful tip; otherwise ignore):\n"
                + "\n".join(f"- {h}" for h in headlines) + "\n")
    return f"""You write viral Instagram Reels scripts for a faceless Malayalam channel.
Niche: {c['niche']}
Audience: {c['audience']}
Language: Manglish style. Narration in Malayalam with natural English tech words, like a friendly Kerala tech creator.

Write ONE short video about a single, specific, practical tip people can use TODAY
(a free AI tool, a hidden phone/PC feature, a prompt trick, a productivity hack, a safety tip, etc.).

Rules:
- Total narration about {words} words (~{c['target_seconds']} seconds), split into 6-8 scenes of 1-2 short sentences.
- Scene 1 is a scroll-stopping HOOK (question or bold claim). No greetings, no "hello friends".
- Middle scenes give concrete steps or the exact thing to type/tap. Be accurate; never invent features or tools that don't exist.
- Last scene: quick payoff + "follow for daily AI tips" style call to action.
- Keep sentences short and spoken, not written.
- Every scene needs a picture idea that matches what is being said.
- Vary the host's mood with the story: e.g. shocked or tense for the problem, thinking for the explanation, happy for the payoff.
- Do NOT repeat any of these past topics:
{used}
{news}
{SCHEMA}"""


def _extract_json(text):
    text = text.strip()
    text = re.sub(r"^```(json)?|```$", "", text, flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


def call_github_models(prompt, model):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN missing (it is provided automatically inside GitHub Actions)")
    r = requests.post(
        "https://models.github.ai/inference/chat/completions",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"model": model, "temperature": 0.9,
              "messages": [{"role": "user", "content": prompt}]},
        timeout=180,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def call_gemini(prompt, model):
    key = os.environ["GEMINI_API_KEY"]
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        headers={"x-goog-api-key": key},
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"}},
        timeout=180,
    )
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def trending_headlines(limit=12):
    """Free: Hacker News top stories, filtered for AI/tech-tip-friendly ones."""
    try:
        ids = requests.get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=15).json()[:60]
        keys = re.compile(r"\b(AI|GPT|LLM|Claude|Gemini|OpenAI|Google|Apple|Android|iPhone|WhatsApp|"
                          r"Windows|Chrome|app|tool|free|open.source|privacy|scam|security)\b", re.I)
        out = []
        for i in ids:
            item = requests.get(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", timeout=10).json() or {}
            title = item.get("title", "")
            if keys.search(title):
                out.append(title)
            if len(out) >= limit:
                break
        return out
    except Exception as e:  # never fail the run because of news
        print("  (trending headlines skipped:", e, ")")
        return []


def validate(script):
    assert script.get("title") and script.get("scenes"), "script missing title/scenes"
    for s in script["scenes"]:
        for k in ("headline", "voice", "caption"):
            assert s.get(k), f"scene missing {k}"
    script.setdefault("hashtags", ["#shorts"])
    script.setdefault("description", script["title"])
    return script


def write_script(cfg, used_topics):
    headlines = trending_headlines() if cfg["content"].get("use_trending") else []
    prompt = build_prompt(cfg, used_topics, headlines)
    w = cfg["writer"]
    provider = "gemini" if (w["provider"] == "gemini" or os.environ.get("GEMINI_API_KEY")) else "github"
    last_err = None
    for attempt in range(3):
        try:
            if provider == "gemini":
                raw = call_gemini(prompt, w["gemini_model"])
            else:
                raw = call_github_models(prompt, w["github_model"])
            return validate(_extract_json(raw))
        except Exception as e:
            last_err = e
            print(f"  writer attempt {attempt + 1} failed: {e}")
    raise RuntimeError(f"Could not write a script: {last_err}")
