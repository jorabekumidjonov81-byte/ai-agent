"""Miya: mavzu tanlaydi va ssenariy yozadi (Gemini bepul tarifi)."""
import json
import os
import random
import time

import requests

from video import POSES

# Birinchisi ishlamasa, keyingisi sinab ko'riladi. Model eskirsa, shu yerni yangilang.
MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]

FORMATS = [
    "a short story about one person who faces a problem and changes one thing",
    "a common belief, why it is misleading, and what to do instead",
    "one method explained in 3 concrete steps",
    "a small 7-day experiment the viewer can try",
    "a typical mistake and how to fix it",
    "a 'what would you do' situation that ends with a question",
]

PROMPT = """You write scripts for a vertical stickman animation video (35-50 seconds).
Channel niche: {niche}
Write narration and captions in: {language}
Video format today: {format}
{topic}
Do not repeat or closely resemble these earlier titles: {history}

Rules:
- The first sentence must be a strong hook. No greetings.
- 6 to 8 scenes, 80-110 words of narration in total.
- Sound like a real person with a clear point of view, with concrete everyday examples.
- Never invent studies, statistics, quotes or medical claims.
- caption: at most 7 words, the key idea of the scene.
- pose: one of {poses}. Match the meaning of the scene and vary the poses.
- End by asking the viewer a specific question.

Return only JSON:
{{"title": "max 90 chars", "description": "2 sentences", "hashtags": ["#..."],
  "scenes": [{{"narration": "...", "caption": "...", "pose": "talk"}}]}}
"""


def clean(data):
    scenes = []
    for s in data.get("scenes", [])[:10]:
        narration = str(s.get("narration", "")).strip()
        if not narration:
            continue
        caption = str(s.get("caption") or narration).strip()[:70]
        scene_pose = s.get("pose") if s.get("pose") in POSES else "talk"
        scenes.append({"narration": narration, "caption": caption, "pose": scene_pose})
    if len(scenes) < 4:
        raise ValueError("Ssenariy juda qisqa keldi")
    title = str(data.get("title", "")).replace("<", "").replace(">", "").strip()[:95]
    if not title:
        raise ValueError("Sarlavha yo'q")
    return {"title": title,
            "description": str(data.get("description", "")).replace("<", "").replace(">", ""),
            "hashtags": [str(h) for h in data.get("hashtags", [])][:8],
            "scenes": scenes}


def write_script(profile, history, topic=None):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY topilmadi")
    prompt = PROMPT.format(
        niche=profile["niche"], language=profile["language"],
        format=random.choice(FORMATS),
        topic=f"Topic: {topic}" if topic else "Pick a fresh, specific topic yourself.",
        history=json.dumps(history[-60:], ensure_ascii=False),
        poses=", ".join(POSES))
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}}
    last_error = ""
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(3):
            try:
                r = requests.post(url, headers={"x-goog-api-key": key}, json=body, timeout=180)
                if r.status_code == 200:
                    parts = r.json()["candidates"][0]["content"]["parts"]
                    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                    return clean(json.loads(text))
                last_error = f"{model}: HTTP {r.status_code} {r.text[:300]}"
                if r.status_code not in (429, 500, 503):
                    break
            except (requests.RequestException, ValueError, KeyError, IndexError,
                    TypeError, AttributeError) as e:
                last_error = f"{model}: {e}"
            time.sleep(15 * (attempt + 1))
    raise RuntimeError(f"Gemini javob bermadi. Oxirgi xato: {last_error}")
