"""Step 6: add today's tip to the website (docs/tips.json, served by GitHub Pages)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIPS = ROOT / "docs" / "tips.json"


def add_tip(script, date):
    tips = json.loads(TIPS.read_text(encoding="utf-8")) if TIPS.exists() else []
    topic = script.get("topic", script["title"])
    tips = [t for t in tips if t.get("topic") != topic]          # no duplicates
    tips.insert(0, {
        "date": date,
        "title": script["title"],
        "topic": topic,
        "steps": [{"h": s["headline"], "text": s["caption"]} for s in script["scenes"]],
        "tags": script.get("hashtags", [])[:6],
    })
    TIPS.parent.mkdir(exist_ok=True)
    TIPS.write_text(json.dumps(tips, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    import sys
    add_tip(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2])
