"""AI agent: mavzu -> ssenariy -> ovoz -> animatsiya -> joylash.

  python agent.py --profile instagram --demo       # kalitsiz, ovozsiz sinov
  python agent.py --profile youtube                # to'liq ish
  python agent.py --profile youtube --topic "..."  # mavzuni o'zingiz berasiz
"""
import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

import brain
import hidden
import instagram
import video
import voice
import youtube

ROOT = os.path.dirname(os.path.abspath(__file__))


def load(name, default):
    path = os.path.join(ROOT, name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def make_video(script, voice_name, outdir, silent):
    with tempfile.TemporaryDirectory() as tmp:
        files, durations = [], []
        for i, scene in enumerate(script["scenes"]):
            if silent:
                files.append(None)
                durations.append(max(2.5, 0.45 * len(scene["narration"].split())))
            else:
                mp3 = os.path.join(tmp, f"voice{i:02d}.mp3")
                voice.speak(scene["narration"], voice_name, mp3)
                files.append(mp3)
                durations.append(voice.duration(mp3) + 0.25)
        raw = os.path.join(tmp, "video.mp4")
        track = os.path.join(tmp, "track.wav")
        real = video.render(script["scenes"], durations, raw)
        voice.build_track(files, real, track, tmp)
        final = os.path.join(outdir, "video.mp4")
        voice.mux(raw, track, final)
    return final


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", choices=["youtube", "instagram"], required=True)
    ap.add_argument("--topic")
    ap.add_argument("--demo", action="store_true", help="tayyor ssenariy, ovozsiz, joylamaydi")
    args = ap.parse_args()

    profile = load("config.json", {})[args.profile]
    history = load("history.json", [])

    # "hidden" kanali ssenariyni miyadan olmaydi: yashirin narsa topishmog'ini o'zi chizadi (hidden.py)
    illusions = profile.get("kind") == "hidden"
    script = None
    if illusions:
        pass
    elif args.demo:
        script = load("demo_script.json", None)
    else:
        script = brain.write_script(profile, [h["title"] for h in history], args.topic)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    outdir = os.path.join(ROOT, "out", f"{stamp}-{args.profile}")
    os.makedirs(outdir, exist_ok=True)
    if illusions:
        script, path = hidden.make(history, outdir, args.demo, profile["voice"], args.topic)
    else:
        save(os.path.join(outdir, "script.json"), script)
        print("Ssenariy:", script["title"], flush=True)
        path = make_video(script, profile["voice"], outdir, args.demo)
    if illusions:
        save(os.path.join(outdir, "script.json"), script)
        print("Ssenariy:", script["title"], flush=True)
    print("Video tayyor:", path, flush=True)
    if args.demo:
        return 0

    caption = f"{script['description']}\n\n{' '.join(script['hashtags'])}".strip()
    entry = {"date": stamp, "profile": args.profile, "title": script["title"]}
    if script.get("type"):
        entry["type"] = script["type"]

    if args.profile == "youtube":
        if youtube.configured():
            vid = youtube.upload(path, script["title"], caption,
                                 profile.get("tags", []), profile.get("privacy", "private"))
            entry["youtube_id"] = vid
            print(f"YouTube'ga yuklandi ({profile.get('privacy')}): https://youtu.be/{vid}")
        else:
            print("YouTube kalitlari yo'q - faqat video yasaldi")
    else:
        if not profile.get("publish"):
            print("Instagram: publish=false - faqat video yasaldi (config.json)")
        elif instagram.configured():
            entry["instagram_id"] = instagram.publish(path, f"{script['title']}\n\n{caption}")
            print("Instagramga joylandi")
        else:
            print("Instagram kalitlari yo'q - faqat video yasaldi")

    save(os.path.join(ROOT, "history.json"), history + [entry])
    return 0


if __name__ == "__main__":
    sys.exit(main())
