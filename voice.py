"""Ovoz: edge-tts (bepul, kalitsiz) va audio yig'ish."""
import asyncio
import os
import subprocess
import time


def speak(text, voice, path):
    import edge_tts

    error = None
    for attempt in range(4):
        try:
            asyncio.run(edge_tts.Communicate(text, voice, rate="+5%").save(path))
            if os.path.getsize(path) > 0:
                return
        except Exception as e:  # tarmoq xatolari har xil bo'ladi
            error = e
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Ovoz yaratilmadi: {error}")


def duration(path):
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path])
    return float(out)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def build_track(files, durations, out_path, workdir):
    """Har sahna ovozini video uzunligiga moslab, bitta trekka ulaydi."""
    listing = os.path.join(workdir, "audio.txt")
    with open(listing, "w", encoding="utf-8") as lst:
        for i, (src, dur) in enumerate(zip(files, durations)):
            part = f"part{i:02d}.wav"
            source = ["-i", src] if src else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
            ffmpeg(*source, "-af", "apad", "-t", f"{dur:.4f}", "-ar", "44100", "-ac", "2",
                   os.path.join(workdir, part))
            lst.write(f"file '{part}'\n")
    ffmpeg("-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", out_path)


def mux(video_path, audio_path, out_path):
    ffmpeg("-i", video_path, "-i", audio_path, "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
           "-shortest", "-movflags", "+faststart", "-use_editlist", "0", out_path)
