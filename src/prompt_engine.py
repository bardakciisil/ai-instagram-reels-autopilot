"""Faz 1 + caption: picks a fresh topic combination and asks Claude for a Veo prompt and a Turkish caption."""
import json
import random
import re
from datetime import datetime

import anthropic
import yaml

from . import config

SYSTEM = """You write prompts for Google Veo (text-to-video) for the Instagram account @pinkworldturkey, \
and the Turkish Instagram caption that goes with each video.

THE ACCOUNT'S SIGNATURE STYLE (study the reference prompts below):
- Opening: "A vertically oriented, ultra-high-resolution, award-winning fine-art ... magazine cover ... \
Pinterest-worthy luxury editorial aesthetic".
- Core: an extreme macro close-up of a PINK object at the exact moment it fractures, is bitten, snaps, tears or \
crumbles (satisfying / ASMR feeling).
- Particles suspended mid-air (dust, crumbs, shards, glitter, droplets).
- Locked palette of pink tones (rose-pink, blush, bubblegum, ruby) plus warm natural tones.
- 85mm macro lens, shallow depth of field, creamy bokeh, soft natural diffused daylight.
- Softly blurred pastel-pink studio / atelier background.

BECAUSE THIS IS A VIDEO (not a photo), ALWAYS ALSO:
- Use a 9:16 vertical frame (never 3:4) and do not mention any "header" or text overlay.
- Describe motion: slow motion, a gentle slow camera push-in, the moment of breaking unfolding over ~8 seconds.
- Describe sound: crisp, close-mic ASMR sounds of the break (crunch, snap, tear), soft ambience, no music, no speech.
- No text, logos, brands, watermarks, real or famous people, and NO children or babies. If lips or hands appear, \
they belong to an adult and the face is never shown.
- Write the prompt in English, 120-200 words, one paragraph.

CAPTION (Turkish):
- 1-3 short, aesthetic, warm sentences in natural Turkish, with 2-4 fitting emojis (e.g. 🩷🎀✨🌸).
- End with a short question or call to action that invites comments.
- Hashtags: 12-18 total, mixing Turkish and English. Always include #pinkworldturkey #pembe #pinkaesthetic \
#asmr #satisfying, plus topic-specific ones. Lowercase, no spaces.

Reply with ONLY a JSON object, no markdown fences:
{"prompt": "...", "title": "short english title", "caption": "turkish caption without hashtags", \
"hashtags": ["#...", "..."]}

REFERENCE PROMPTS (the style to match, but never copy their subjects):
"""


def _load_topics() -> dict:
    with open(config.TOPICS_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f)


def pick_combo(recent: list[dict], exclude: set[str] | None = None) -> dict:
    topics = _load_topics()
    used = {r.get("combo_key") for r in recent if r.get("combo_key")} | (exclude or set())
    used_objects = {r.get("combo", {}).get("object") for r in recent[:10]}
    for _ in range(200):
        obj = random.choice(topics["objects"])
        act = random.choice(topics["actions"])
        key = f"{obj}|{act}"
        if key not in used and obj not in used_objects:
            break
    subject = random.choice(topics["subjects"])
    month = datetime.now(config.TZ).strftime("%m")
    return {
        "object": obj,
        "action": act,
        "subject": subject,
        "season": topics.get("seasonal", {}).get(month, ""),
        "key": key,
    }


def generate(combo: dict, recent: list[dict]) -> dict:
    style_refs = config.STYLE_FILE.read_text(encoding="utf-8")
    recent_titles = [r.get("title") for r in recent if r.get("title")]
    user = (
        f"Today's combination:\n- subject: {combo['subject']}\n- action: {combo['action']}\n"
        f"- pink object: {combo['object']}\n- seasonal mood (subtle, optional): {combo['season']}\n\n"
        f"Recent videos (do not repeat these ideas): {json.dumps(recent_titles, ensure_ascii=False)}\n\n"
        "Write today's prompt and caption."
    )
    client = anthropic.Anthropic(api_key=config.env("ANTHROPIC_API_KEY"))
    msg = client.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=2000,
        system=SYSTEM + style_refs,
        messages=[{"role": "user", "content": user}],
    )
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    data = json.loads(text)
    for k in ("prompt", "title", "caption", "hashtags"):
        if not data.get(k):
            raise ValueError(f"Claude response missing '{k}'")
    data["full_caption"] = data["caption"].strip() + "\n.\n.\n" + " ".join(data["hashtags"])[:2000]
    return data
