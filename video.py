"""Stickman animatsiyasi: Pillow bilan chizadi, ffmpeg bilan videoga yig'adi."""
import math
import os
import random
import subprocess

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 24
SS = 2                       # personaj silliq chiqishi uchun 2x chiziladi
REGION_Y, REGION_H = 600, 900
GROUND = 800                 # personaj maydoni ichidagi yer chizig'i

FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]

THEMES = [
    {"top": (24, 28, 56), "bottom": (48, 56, 108), "ink": (255, 255, 255), "accent": (255, 196, 57)},
    {"top": (255, 245, 225), "bottom": (255, 222, 175), "ink": (38, 36, 48), "accent": (222, 84, 0)},
    {"top": (5, 66, 74), "bottom": (10, 126, 126), "ink": (255, 255, 255), "accent": (255, 221, 87)},
    {"top": (62, 18, 66), "bottom": (138, 40, 98), "ink": (255, 255, 255), "accent": (126, 232, 194)},
    {"top": (230, 242, 255), "bottom": (188, 214, 250), "ink": (24, 38, 74), "accent": (214, 44, 76)},
]

POSES = ["talk", "walk", "run", "think", "happy", "sad", "phone",
         "read", "sleep", "pushup", "pullup", "climb"]


def font(size):
    for path in FONTS:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    raise RuntimeError("Shrift topilmadi (Linux: sudo apt install fonts-dejavu-core)")


# ---------- pozalar ----------

def base():
    return dict(head=(0, -505), neck=(0, -430), hip=(0, -245),
                le=(-75, -340), lh=(-105, -245), re=(75, -340), rh=(105, -245),
                lk=(-45, -125), lf=(-72, 0), rk=(45, -125), rf=(72, 0), face="smile")


def shift(p, dx=0, dy=0):
    for k, v in p.items():
        if k != "face":
            p[k] = (v[0] + dx, v[1] + dy)
    return p


def pose(name, t):
    p = base()
    bob = math.sin(t * 3) * 5
    for k in ("head", "neck"):
        p[k] = (p[k][0], p[k][1] + bob)

    if name == "talk":
        p["re"] = (110, -350)
        p["rh"] = (165 + 22 * math.sin(t * 6), -420 + 40 * math.sin(t * 5))
        p["face"] = "open" if int(t * 7) % 2 else "smile"
    elif name in ("walk", "run", "climb"):
        speed, amp = (11, 125) if name == "run" else (7, 85)
        ph = t * speed
        lean = 40 if name == "run" else 0
        for side, leg, arm, ph_ in (("l", "l", "r", ph), ("r", "r", "l", ph + math.pi)):
            fx = amp * math.sin(ph_)
            lift = max(0, math.cos(ph_)) * amp * 0.6
            p[leg + "f"] = (fx, -lift)
            p[leg + "k"] = (fx * 0.5 + 25, -122 - lift * 0.5)
            p[arm + "e"] = (fx * 0.6 + lean * 0.5, -335)
            p[arm + "h"] = (fx * 1.1 + lean, -265 - max(0, fx) * 0.5)
        p["neck"] = (lean, p["neck"][1])
        p["head"] = (lean * 1.4, p["head"][1])
    elif name == "think":
        p.update(re=(105, -325), rh=(34, -425), le=(-55, -320), lh=(60, -315), face="flat")
    elif name == "happy":
        p.update(le=(-105, -455), lh=(-160, -565), re=(105, -455), rh=(160, -565), face="open")
        shift(p, dy=-abs(math.sin(t * 5)) * 85)
    elif name == "sad":
        p.update(head=(22, -455 + bob), neck=(0, -405), le=(-48, -305), lh=(-42, -200),
                 re=(52, -305), rh=(58, -200), face="sad")
    elif name in ("phone", "read"):
        p.update(head=(0, -495 + bob), le=(-95, -320), lh=(-42, -332),
                 re=(95, -320), rh=(42, -332), face="flat" if name == "phone" else "smile")
    elif name == "sleep":
        b = math.sin(t * 2) * 5
        p.update(head=(-255, -205 + b), neck=(-175, -170), hip=(20, -160),
                 le=(-110, -135), lh=(-40, -130), re=(-95, -185 + b), rh=(-20, -165),
                 lk=(130, -185), lf=(250, -150), rk=(145, -150), rf=(285, -145), face="sleep")
    elif name == "pushup":
        d = (math.sin(t * 4) + 1) / 2
        sy, hy = -100 - 100 * d, -72 - 62 * d
        p.update(head=(-245, sy - 42), neck=(-165, sy), hip=(35, hy),
                 lh=(-170, 0), rh=(-135, 0), le=(-115, sy * 0.45), re=(-90, sy * 0.45),
                 lk=(140, hy * 0.55), lf=(250, 0), rk=(155, hy * 0.5), rf=(275, 0), face="open")
    elif name == "pullup":
        d = (math.sin(t * 3) + 1) / 2
        ny = -425 - 200 * d
        p.update(head=(0, ny - 75), neck=(0, ny), hip=(0, ny + 185),
                 lh=(-135, -620), rh=(135, -620),
                 le=(-150 - 15 * d, (ny - 620) / 2 + 45 * d),
                 re=(150 + 15 * d, (ny - 620) / 2 + 45 * d),
                 lk=(-40 - 25 * d, ny + 300), lf=(-45, ny + 408),
                 rk=(40 + 25 * d, ny + 300), rf=(45, ny + 408),
                 face="open" if d > 0.5 else "flat")
    return p


# ---------- chizish ----------

class Pen:
    def __init__(self, draw):
        self.d = draw

    def pt(self, p):
        return ((W / 2 + p[0]) * SS, (GROUND + p[1]) * SS)

    def line(self, a, b, color, width=24):
        a, b = self.pt(a), self.pt(b)
        w = width * SS
        self.d.line([a, b], fill=color, width=int(w))
        for x, y in (a, b):
            self.d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=color)

    def circle(self, c, r, fill=None, outline=None, width=10):
        x, y = self.pt(c)
        r *= SS
        self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=outline, width=width * SS)

    def rect(self, x0, y0, x1, y1, fill, radius=14):
        self.d.rounded_rectangle([*self.pt((x0, y0)), *self.pt((x1, y1))], radius=radius * SS, fill=fill)

    def text(self, p, s, size, color):
        self.d.text(self.pt(p), s, font=font(size * SS), fill=color, anchor="mm")


def draw_figure(name, t, theme):
    img = Image.new("RGBA", (W * SS, REGION_H * SS), (0, 0, 0, 0))
    pen = Pen(ImageDraw.Draw(img))
    ink, accent, dark = theme["ink"], theme["accent"], theme["top"]
    p = pose(name, t)

    pen.line((-440, 16), (440, 16), accent, 10)

    # orqa fondagi buyumlar
    if name == "pullup":
        for x in (-265, 265):
            pen.line((x, -620), (x, 8), accent, 20)
        pen.line((-290, -620), (290, -620), accent, 22)
    elif name == "sleep":
        pen.rect(-350, -135, 350, -80, accent)
        pen.rect(-345, -175, -175, -130, accent)
        for x in (-320, 320):
            pen.line((x, -90), (x, 5), accent, 20)
    elif name == "climb":
        for i in range(4):
            pen.rect(60 + i * 100, -55 * (i + 1), 165 + i * 100, 10, accent, 6)
        step = (t * 0.45) % 1
        p = shift(p, dx=-280 + step * 540, dy=-max(0, step * 540 - 290) * 0.55)

    for a, b in (("hip", "lk"), ("lk", "lf"), ("hip", "rk"), ("rk", "rf"),
                 ("neck", "le"), ("le", "lh"), ("neck", "hip"), ("neck", "re"), ("re", "rh")):
        pen.line(p[a], p[b], ink)

    hx, hy = p["head"]
    pen.circle((hx, hy), 74, fill=ink)
    face = p["face"]
    for dx in (-27, 27):
        if face == "sleep":
            pen.line((hx + dx - 12, hy - 12), (hx + dx + 12, hy - 12), dark, 7)
        else:
            pen.circle((hx + dx, hy - 14), 9, fill=dark)
    if face == "open":
        pen.circle((hx, hy + 28), 17, fill=dark)
    elif face == "smile":
        pen.line((hx - 24, hy + 22), (hx, hy + 36), dark, 8)
        pen.line((hx, hy + 36), (hx + 24, hy + 22), dark, 8)
    elif face == "sad":
        pen.line((hx - 24, hy + 36), (hx, hy + 22), dark, 8)
        pen.line((hx, hy + 22), (hx + 24, hy + 36), dark, 8)
    else:
        pen.line((hx - 18, hy + 30), (hx + 18, hy + 30), dark, 8)

    # oldingi buyumlar
    if name == "phone":
        pen.rect(-34, -395, 34, -275, accent, 12)
    elif name == "read":
        pen.rect(-105, -385, -5, -295, accent, 8)
        pen.rect(5, -385, 105, -295, accent, 8)
    elif name == "think":
        for i, x in enumerate((150, 225, 300)):
            pen.text((x, -590 - i * 45 + 12 * math.sin(t * 4 + i)), "?", 60 + i * 18, accent)
    elif name == "sleep":
        for i in range(3):
            k = (t * 0.5 + i / 3) % 1
            pen.text((-160 + k * 200, -290 - k * 250), "Z", int(45 + k * 55), accent)
    elif name == "happy":
        rnd = random.Random(7)
        for _ in range(26):
            x, y0 = rnd.randint(-420, 420), rnd.randint(0, 700)
            y = -750 + (y0 + t * 260) % 700
            pen.circle((x, y), rnd.randint(7, 14), fill=accent)
    elif name in ("run", "walk"):
        for i in range(3):
            x = -200 - ((t * 500 + i * 90) % 250)
            pen.line((x, -150 - i * 130), (x - 80, -150 - i * 130), accent, 10)

    return img.reduce(SS)


def background(theme, seed):
    col = Image.new("RGB", (1, H))
    for y in range(H):
        k = y / (H - 1)
        col.putpixel((0, y), tuple(int(a + (b - a) * k) for a, b in zip(theme["top"], theme["bottom"])))
    img = col.resize((W, H))
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    rnd = random.Random(seed)
    for _ in range(9):
        x, y, r = rnd.randint(0, W), rnd.randint(0, H), rnd.randint(60, 230)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(*theme["ink"], 14))
    return Image.alpha_composite(img.convert("RGBA"), overlay)


def wrap(text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        test = f"{cur} {word}".strip()
        if f.getlength(test) <= max_w or not cur:
            cur = test
        else:
            head, _, last = cur.rpartition(" ")
            if head and last.isdigit():          # son keyingi so'z bilan birga qolsin
                cur, word = head, f"{last} {word}"
            lines.append(cur)
            cur = word
    return lines + [cur]


def caption_layer(text, theme):
    size = 92
    while True:
        f = font(size)
        lines = wrap(text, f, 880)
        fits = len(lines) <= 4 and all(f.getlength(l) <= 940 for l in lines)
        if fits or size <= 44:
            break
        size -= 6
    lh = int(size * 1.28)
    img = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        color = theme["accent"] if i == len(lines) - 1 and len(lines) > 1 else theme["ink"]
        d.text((W / 2, 20 + lh * i + lh / 2), line, font=f, fill=color, anchor="mm",
               stroke_width=6, stroke_fill=theme["top"])
    return img


def render(scenes, durations, out_path, seed=None):
    """scenes: [{caption, pose}], durations: soniyalarda."""
    rnd = random.Random(seed)
    themes = rnd.sample(THEMES, len(THEMES))
    counts = [max(1, round(d * FPS)) for d in durations]
    total, done = sum(counts), 0
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out_path],
        stdin=subprocess.PIPE)
    for i, (scene, n) in enumerate(zip(scenes, counts)):
        theme = themes[i % len(themes)]
        bg = background(theme, rnd.random())
        cap = caption_layer(scene["caption"], theme)
        for k in range(n):
            frame = bg.copy()
            frame.alpha_composite(draw_figure(scene["pose"], k / FPS, theme), (0, REGION_Y))
            pop = min(1.0, (k + 1) / 6)
            scale = 0.75 + 0.25 * pop + 0.06 * math.sin(pop * math.pi)
            c = cap if pop == 1 else cap.resize((int(cap.width * scale), int(cap.height * scale)))
            frame.alpha_composite(c, ((W - c.width) // 2, max(0, 370 - c.height // 2)))
            done += 1
            ImageDraw.Draw(frame).rectangle([0, 0, W * done / total, 14], fill=theme["accent"])
            proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg video yig'a olmadi")
    return [n / FPS for n in counts]
