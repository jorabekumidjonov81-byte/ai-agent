"""Yashirin narsani toping: "Bu rasmdagi uylar orasida bitta kichkina mushuk yashiringan!"

Mavzu va rasmni topqich.py topadi (saytlardagi foto, harflar, emojilar). Topilmasa yoki navbati
kelsa, sahnani shu fayl o'zi chizadi: uylar, toshlar, barglar.
Video tuzilishi: sarlavha -> 10 soniyalik sanoq -> "TOPDIM deb yozing".
O'zingizning rasmlaringiz bo'lsa: puzzles/puzzles.json ga qarang (QOLLANMA).
"""
import json
import math
import os
import random
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageStat

import topqich
import voice
from video import H, W, font, wrap

ROOT = os.path.dirname(os.path.abspath(__file__))
FPS = 30
IMG_W, IMG_H, IMG_Y = W, 1125, 150     # rasm joyi (video ichida)
CAP_Y = 1450                           # yozuv markazi
SS = 2                                 # 2x chiziladi, keyin kichraytiriladi
INK = (26, 24, 40)
YELLOW = (255, 204, 0)
TAU = math.tau

# Post matni: har safar boshqacha chiqadi. {p} = "tog'lar", {t} = "tulki"
TITLES = [
    "{P} orasida yashiringan {t}ni topa olasizmi? 👀",
    "{P} orasida bitta {t} bor. 10 soniyada topasizmi? ⏱️",
    "Ko'zingiz o'tkirmi? {P} orasidan {t}ni toping! 🔍",
    "Diqqat testi: {p} orasidagi {t} qayerda? 🧐",
    "Sizga 10 soniya: {p} orasidan {t}ni toping! ⏳",
]
CALLS = [
    "Topgan bo'lsangiz, izohlarda «TOPDIM» deb yozing! Do'stlaringizni ham sinab ko'ring.",
    "Necha soniyada topdingiz? Izohda yozing! Topolmagan do'stingizga ham yuboring.",
    "Topdingizmi? «TOPDIM» deb yozing va do'stingizni belgilang: u ham topa oladimi?",
    "Topgan bo'lsangiz «TOPDIM» deb yozing. Har kuni yangi topishmoq uchun obuna bo'ling!",
]
TAGS = ["#optikilluziya", "#koztesti"]     # doim turadi, qolgan 3 tasi mavzuga qarab (Instagram: ko'pi 5 ta)
MORE_TAGS = ["#topishmoq", "#miyatesti", "#diqqat", "#mantiq", "#uzbekistan", "#uzreels", "#topchi"]


def post_text(rnd, p):
    """Sarlavha, matn va hashtaglar."""
    words = {"p": p["place"], "P": p["place"][:1].upper() + p["place"][1:], "t": p["thing"]}
    about = []
    for word in (p["thing"], p["place"]):
        tag = "".join(c for c in word.lower() if c.isalnum())
        if tag.isalpha() and " " not in word and len(tag) > 2:
            about.append("#" + tag)
    extra = [t for t in MORE_TAGS if t not in about]
    tags = TAGS + about[:1] + rnd.sample(extra, 3 - len(about[:1]))
    text = rnd.choice(CALLS)
    if p.get("credit"):
        text += "\n\n" + p["credit"]
    return {"title": rnd.choice(TITLES).format(**words), "description": text, "hashtags": tags}


# ---------- chizish yordamchilari ----------

def P(pts):
    return [(x * SS, y * SS) for x, y in pts]


def poly(d, pts, fill, line=INK, w=2.2):
    d.polygon(P(pts), fill=fill, outline=line, width=max(1, round(w * SS)) if line else 0)


def seg(d, a, b, col, w=1.5):
    d.line(P([a, b]), fill=col, width=max(1, round(w * SS)))


def disc(d, cx, cy, r, fill, line=None, w=1.5, ry=None):
    ry = r if ry is None else ry
    box = [(cx - r) * SS, (cy - ry) * SS, (cx + r) * SS, (cy + ry) * SS]
    if line:
        d.ellipse(box, fill=fill, outline=line, width=max(1, round(w * SS)))
    else:
        d.ellipse(box, fill=fill)


def shade(col, k):
    return tuple(max(0, min(255, int(c * k))) for c in col)


class Item:
    """Sahnadagi bitta narsa: chuqurligi (pastdagi narsa oldinda), chizish va siluet."""
    def __init__(self, depth, draw, shapes):
        self.depth, self.draw, self.shapes = depth, draw, shapes
        xs = [x for s in shapes for x, _ in s]
        ys = [y for s in shapes for _, y in s]
        self.box = (min(xs), min(ys), max(xs), max(ys))


# ---------- uylar ----------

ROOF_SETS = [
    [(238, 104, 38), (250, 130, 48), (226, 90, 34), (244, 116, 44), (255, 146, 60)],      # to'q sariq
    [(196, 70, 58), (214, 88, 66), (176, 58, 52), (224, 104, 78), (188, 80, 70)],         # g'isht qizil
    [(46, 150, 150), (64, 172, 166), (36, 128, 138), (86, 188, 176), (52, 140, 160)],     # firuza
]
WALLS = [(252, 252, 255), (252, 252, 255), (246, 246, 250), (182, 190, 228), (198, 204, 236)]
WINDOW = (52, 62, 108)


def house(rnd, bx, by, roofs):
    w, h, gh = rnd.uniform(68, 118), rnd.uniform(40, 70), rnd.uniform(28, 52)
    depth, rise = rnd.uniform(.55, .95) * w, rnd.uniform(.25, .45) * w
    sgn = -1 if rnd.random() < .5 else 1
    roof, wall = rnd.choice(roofs), rnd.choice(WALLS)
    x0, x1, yt = bx - w / 2, bx + w / 2, by - h
    peak = (bx, yt - gh)
    ex = x1 if sgn > 0 else x0
    a, b = peak, (ex, yt)
    c, e = (ex + sgn * depth, yt - rise), (bx + sgn * depth, yt - gh - rise)
    body, gable, slab = [(x0, yt), (x1, yt), (x1, by), (x0, by)], [(x0, yt), (x1, yt), peak], [a, b, c, e]
    windows = rnd.choice([1, 2, 2, 3])
    attic = rnd.random() < .6

    def draw(d):
        poly(d, body, wall)
        poly(d, gable, wall)
        poly(d, slab, roof)
        rows = max(3, int(math.dist(a, b) / 7))
        for i in range(1, rows):
            t = i / rows
            seg(d, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t),
                (e[0] + (c[0] - e[0]) * t, e[1] + (c[1] - e[1]) * t), shade(roof, .74), 1.3)
        other = (x0 if sgn > 0 else x1, yt)
        seg(d, peak, other, roof, 6)
        seg(d, peak, other, INK, 1.6)
        for i in range(windows):
            wx = x0 + w * (i + 1) / (windows + 1)
            poly(d, [(wx - 5, by - h * .72), (wx + 5, by - h * .72), (wx + 5, by - h * .25),
                     (wx - 5, by - h * .25)], WINDOW, INK, 1.4)
        if attic:
            disc(d, bx, yt - gh * .32, 5.5, WINDOW, INK, 1.4)

    return Item(by, draw, [body, gable, slab])


def houses(rnd):
    roofs = rnd.choice(ROOF_SETS)
    items, y = [], -10.0
    while y < IMG_H + 90:
        x = -rnd.uniform(0, 80)
        while x < IMG_W + 90:
            items.append(house(rnd, x + rnd.uniform(-10, 10), y + rnd.uniform(-12, 12), roofs))
            x += rnd.uniform(62, 94)
        y += rnd.uniform(46, 62)
    return items, (74, 40, 32)


# ---------- toshlar ----------

ROCKS = [(122, 120, 126), (150, 146, 142), (108, 104, 112), (168, 150, 128), (138, 122, 108), (96, 98, 108)]


def rock(rnd, cx, cy, r):
    n, phase = 14, rnd.random() * TAU
    pts = [(cx + math.cos(phase + TAU * i / n) * r * rnd.uniform(.84, 1.12) * 1.2,
            cy + math.sin(phase + TAU * i / n) * r * rnd.uniform(.84, 1.1) * .85) for i in range(n)]
    col = rnd.choice(ROCKS)
    cracks = [(rnd.uniform(-.5, .5), rnd.uniform(-.4, .3), rnd.uniform(-.3, .3), rnd.uniform(.1, .4))
              for _ in range(rnd.randint(1, 3))]

    def draw(d):
        poly(d, pts, shade(col, .7), INK, 2.2)
        inner = [(cx + (x - cx) * .88 - r * .05, cy + (y - cy) * .88 - r * .08) for x, y in pts]
        poly(d, inner, col, None)
        hi = [(cx + (x - cx) * .5 - r * .2, cy + (y - cy) * .42 - r * .22) for x, y in pts]
        poly(d, hi, shade(col, 1.16), None)
        for ax, ay, bx_, by_ in cracks:
            seg(d, (cx + ax * r, cy + ay * r), (cx + (ax + bx_) * r, cy + (ay + by_) * r), shade(col, .55), 1.4)

    return Item(cy + r * .6, draw, [pts])


def rocks(rnd):
    items, y = [], -10.0
    while y < IMG_H + 90:
        x = -rnd.uniform(0, 90)
        while x < IMG_W + 90:
            items.append(rock(rnd, x + rnd.uniform(-14, 14), y + rnd.uniform(-10, 10), rnd.uniform(46, 78)))
            x += rnd.uniform(84, 118)
        y += rnd.uniform(40, 56)
    return items, (44, 42, 50)


# ---------- barglar ----------

GREENS = [(36, 120, 52), (58, 150, 64), (84, 170, 70), (28, 100, 60), (110, 186, 84), (44, 136, 88)]


def leaf(rnd, cx, cy, length, ang):
    n = 12
    profile = [math.sin(math.pi * i / n) ** .8 * length * .27 for i in range(n + 1)]
    local = [(i / n * length - length / 2, -wv) for i, wv in enumerate(profile)]
    local += [(i / n * length - length / 2, wv) for i, wv in reversed(list(enumerate(profile)))]
    ca, sa = math.cos(ang), math.sin(ang)

    def tf(x, y):
        return cx + x * ca - y * sa, cy + x * sa + y * ca

    pts = [tf(x, y) for x, y in local]
    col = rnd.choice(GREENS)
    veins = rnd.randint(3, 5)

    def draw(d):
        poly(d, pts, col, shade(col, .45), 2)
        seg(d, tf(-length / 2, 0), tf(length / 2, 0), shade(col, .62), 1.8)
        for i in range(1, veins + 1):
            t = -.5 + i / (veins + 1)
            wv = math.sin(math.pi * (t + .5)) ** .8 * length * .2
            seg(d, tf(t * length, 0), tf(t * length + length * .12, -wv), shade(col, .75), 1.2)
            seg(d, tf(t * length, 0), tf(t * length + length * .12, wv), shade(col, .75), 1.2)

    return Item(cy, draw, [pts])


def leaves(rnd):
    items = [leaf(rnd, rnd.uniform(-40, IMG_W + 40), rnd.uniform(-40, IMG_H + 40),
                  rnd.uniform(96, 168), rnd.uniform(0, TAU)) for _ in range(640)]
    return items, (18, 62, 36)


# ---------- yashirin hayvonlar (boshi) ----------

def cat(d, cx, cy, r, rnd):
    fur = rnd.choice([(158, 140, 122), (176, 150, 118), (124, 116, 112)])
    dark = shade(fur, .55)
    for s in (-1, 1):
        poly(d, [(cx + s * .92 * r, cy - .1 * r), (cx + s * .78 * r, cy - 1.32 * r), (cx + s * .16 * r, cy - .8 * r)], fur, INK, 1.6)
        poly(d, [(cx + s * .74 * r, cy - .28 * r), (cx + s * .68 * r, cy - 1.0 * r), (cx + s * .32 * r, cy - .7 * r)], (226, 150, 160), None)
    disc(d, cx, cy, 1.04 * r, fur, INK, 1.8, ry=.92 * r)
    for dx in (-.3, 0, .3):
        seg(d, (cx + dx * r, cy - .86 * r), (cx + dx * .8 * r, cy - .5 * r), dark, 1.5)
    for s in (-1, 1):
        disc(d, cx + s * .42 * r, cy - .04 * r, .21 * r, (196, 218, 72), INK, 1.2, ry=.25 * r)
        disc(d, cx + s * .42 * r, cy - .04 * r, .07 * r, INK, ry=.21 * r)
        for k in (-1, 0, 1):
            seg(d, (cx + s * .55 * r, cy + .32 * r + k * .07 * r), (cx + s * 1.3 * r, cy + .24 * r + k * .16 * r), (236, 232, 228), .9)
    poly(d, [(cx - .11 * r, cy + .2 * r), (cx + .11 * r, cy + .2 * r), (cx, cy + .34 * r)], (226, 140, 150), INK, 1)
    seg(d, (cx, cy + .34 * r), (cx - .14 * r, cy + .46 * r), INK, 1)
    seg(d, (cx, cy + .34 * r), (cx + .14 * r, cy + .46 * r), INK, 1)


def dog(d, cx, cy, r, rnd):
    fur = rnd.choice([(168, 112, 64), (196, 150, 100), (120, 84, 56)])
    for s in (-1, 1):
        disc(d, cx + s * .98 * r, cy - .02 * r, .4 * r, shade(fur, .68), INK, 1.6, ry=.66 * r)
    disc(d, cx, cy, 1.0 * r, fur, INK, 1.8, ry=.95 * r)
    disc(d, cx, cy + .4 * r, .52 * r, (226, 190, 144), None, ry=.4 * r)
    disc(d, cx, cy + .2 * r, .2 * r, INK, ry=.13 * r)
    seg(d, (cx, cy + .3 * r), (cx, cy + .55 * r), INK, 1)
    disc(d, cx, cy + .66 * r, .12 * r, (226, 110, 130), ry=.1 * r)
    for s in (-1, 1):
        disc(d, cx + s * .4 * r, cy - .2 * r, .13 * r, INK)
        disc(d, cx + s * .4 * r + .04 * r, cy - .24 * r, .04 * r, (255, 255, 255))


def mouse(d, cx, cy, r, rnd):
    fur = rnd.choice([(176, 176, 190), (150, 142, 138), (204, 196, 186)])
    for s in (-1, 1):
        disc(d, cx + s * .74 * r, cy - .72 * r, .56 * r, fur, INK, 1.6)
        disc(d, cx + s * .74 * r, cy - .72 * r, .34 * r, (232, 160, 170))
    disc(d, cx, cy, .96 * r, fur, INK, 1.8, ry=.88 * r)
    disc(d, cx, cy + .28 * r, .1 * r, (230, 130, 150))
    for s in (-1, 1):
        disc(d, cx + s * .36 * r, cy - .08 * r, .1 * r, INK)
        for k in (-1, 1):
            seg(d, (cx + s * .3 * r, cy + .34 * r), (cx + s * 1.2 * r, cy + .3 * r + k * .16 * r), (96, 90, 96), .8)


def frog(d, cx, cy, r, rnd):
    skin = rnd.choice([(86, 168, 72), (110, 184, 80), (70, 150, 84)])
    disc(d, cx, cy + .12 * r, 1.14 * r, skin, INK, 1.8, ry=.82 * r)
    for dx, dy, rr in ((-.5, .0, .16), (.45, .1, .13), (.1, .5, .12)):
        disc(d, cx + dx * r, cy + dy * r, rr * r, shade(skin, .72))
    for s in (-1, 1):
        disc(d, cx + s * .56 * r, cy - .56 * r, .4 * r, skin, INK, 1.6)
        disc(d, cx + s * .56 * r, cy - .56 * r, .27 * r, (244, 240, 214), INK, 1)
        disc(d, cx + s * .56 * r, cy - .54 * r, .13 * r, INK)
    (ax, ay), (bx, by) = P([(cx - .72 * r, cy - .1 * r), (cx + .72 * r, cy + .62 * r)])
    d.arc([ax, ay, bx, by], 15, 165, fill=INK, width=max(1, round(1.4 * SS)))


ANIMALS = {"mushuk": cat, "kuchuk": dog, "sichqon": mouse, "baqa": frog}
THEMES = {
    "uylar": (houses, ["mushuk", "kuchuk", "sichqon"]),
    "toshlar": (rocks, ["kuchuk", "mushuk", "sichqon"]),
    "barglar": (leaves, ["baqa"]),
}


def visible_share(items, cx, cy, r, depth):
    """Hayvon boshining qancha qismi boshqa narsalar orqasida qolmay ko'rinadi (0..1)."""
    box = 2.4 * r
    x0, y0, size = cx - box, cy - box, int(2 * box)
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    for x, y, rad in ((cx, cy, 1.08 * r), (cx - .75 * r, cy - .8 * r, .5 * r), (cx + .75 * r, cy - .8 * r, .5 * r)):
        d.ellipse([x - x0 - rad, y - y0 - rad, x - x0 + rad, y - y0 + rad], fill=255)
    total = ImageStat.Stat(mask).sum[0]
    for it in items:
        bx0, by0, bx1, by1 = it.box
        if it.depth > depth and bx1 > x0 and bx0 < x0 + size and by1 > y0 and by0 < y0 + size:
            for shape in it.shapes:
                d.polygon([(x - x0, y - y0) for x, y in shape], fill=0)
    return ImageStat.Stat(mask).sum[0] / total


def paint(rnd, theme, animal):
    """Sahnani chizadi. (rasm, (x, y, r)) qaytaradi."""
    items, bg = THEMES[theme][0](rnd)
    r = rnd.uniform(20, 23)
    best = None
    for _ in range(500):
        cx, cy = rnd.uniform(110, IMG_W - 110), rnd.uniform(140, IMG_H - 90)
        share = visible_share(items, cx, cy, r, cy + .5 * r)
        if best is None or abs(share - .8) < abs(best[0] - .8):
            best = (share, cx, cy)
        if .7 <= share <= .9:
            break
    _, cx, cy = best
    seed = rnd.random()
    target = Item(cy + .5 * r, lambda d: ANIMALS[animal](d, cx, cy, r, random.Random(seed)),
                  [[(cx - r, cy - r), (cx + r, cy + r)]])
    canvas = Image.new("RGB", (IMG_W * SS, IMG_H * SS), bg)
    d = ImageDraw.Draw(canvas)
    for it in sorted(items + [target], key=lambda i: i.depth):
        it.draw(d)
    return canvas.resize((IMG_W, IMG_H), Image.LANCZOS), (cx, cy, r)


def where(cx, cy):
    v = "yuqori" if cy < IMG_H / 3 else "pastki" if cy > 2 * IMG_H / 3 else "o'rta"
    h = "chap" if cx < IMG_W / 3 else "o'ng" if cx > 2 * IMG_W / 3 else "o'rta"
    return "rasmning o'rtasi" if v == h == "o'rta" else f"{v} {h} qism"


# ---------- o'zingizning rasmlaringiz (ixtiyoriy) ----------

def bank():
    path = os.path.join(ROOT, "puzzles", "puzzles.json")
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            rows = json.load(f)
    except ValueError as e:
        print("puzzles/puzzles.json o'qilmadi:", e, flush=True)
        return []
    good = []
    for row in rows:
        file = os.path.join(ROOT, "puzzles", str(row.get("file", "")))
        if os.path.isfile(file) and row.get("things") and row.get("animal"):
            good.append({**row, "path": file})
    return good


def fit(img):
    s = max(IMG_W / img.width, IMG_H / img.height)
    img = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)), Image.LANCZOS)
    x, y = (img.width - IMG_W) // 2, (img.height - IMG_H) // 2
    return img.crop((x, y, x + IMG_W, y + IMG_H))


def pick(rnd, history, forced):
    """Topishmoqni tanlaydi: o'z rasmingiz -> saytlar/belgilar (topqich.py) -> chizilgan sahna."""
    recent = [h.get("type") for h in history if h.get("profile") == "instagram"]
    rows = bank()
    mine = [r for r in rows if f"bank:{r['file']}" not in recent[-len(rows):]]
    if mine and not forced:
        row = rnd.choice(mine)
        return {"img": fit(Image.open(row["path"]).convert("RGB")), "place": row["things"], "thing": row["animal"],
                "type": f"bank:{row['file']}", "at": None}
    combos = [(t, a) for t, (_, animals) in THEMES.items() for a in animals]
    words = (forced or "").split()
    wanted = [c for c in combos if words and all(w in c for w in words)]
    if not wanted:
        try:
            found = topqich.find(rnd, history, forced)
        except Exception as e:             # sayt yoki Gemini kutilmagan javob bersa ham video chiqsin
            print(f"Topqich ishlamadi: {type(e).__name__}: {e}", flush=True)
            found = None
        if found:
            return found
    fresh = [c for c in combos if f"{c[0]}-{c[1]}" not in recent[-4:]]
    theme, animal = rnd.choice(wanted or fresh or combos)
    img, at = paint(rnd, theme, animal)
    return {"img": img, "place": theme, "thing": animal, "type": f"{theme}-{animal}", "at": at}


# ---------- video ----------

def backdrop(img):
    """Rasmning xiralashtirilgan, to'ldirib qo'yilgan nusxasi (orqa fon)."""
    s = max(W / img.width, H / img.height)
    big = img.resize((math.ceil(img.width * s), math.ceil(img.height * s)))
    x, y = (big.width - W) // 2, (big.height - H) // 2
    small = big.crop((x, y, x + W, y + H)).resize((W // 4, H // 4), Image.LANCZOS)
    small = small.filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BICUBIC)
    return Image.eval(small, lambda v: int(v * .7))


def typeset(d, text, size, fill, y, stroke):
    """Yozuv: oq, qora chekka bilan. *so'z* sariq bo'ladi. Qatorlar \\n bilan ajratiladi."""
    text = text.replace("'", "‘")
    f = font(size)
    plain = text.replace("*", "")
    lines = text.split("\n") if "\n" in text else wrap(plain, f, 940)
    lh = int(size * 1.22)
    top = y - lh * (len(lines) - 1) / 2
    for i, line in enumerate(lines):
        pieces = [(p, YELLOW if k % 2 else fill) for k, p in enumerate(line.split("*")) if p]
        total = sum(d.textlength(p, font=f) for p, _ in pieces)
        x = (W - total) / 2
        for p, col in pieces:
            d.text((x, top + i * lh), p, font=f, fill=col, anchor="lm", stroke_width=stroke, stroke_fill=(0, 0, 0))
            x += d.textlength(p, font=f)


def encode(plan, out_path):
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out_path],
        stdin=subprocess.PIPE)
    for frame, count in plan:
        data = frame.tobytes()
        for _ in range(count):
            proc.stdin.write(data)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg video yig'a olmadi")


def lines_for(p):
    """(ekrandagi yozuv, ovozli matn, kutish, turi). Sanoq 10 soniya, soniyasiga bittadan."""
    size = "kichkina " if p.get("small", True) else ""
    intro = [
        ("Diqqat!", "Diqqat!", .35),
        (f"Bu rasmdagi {p['place']} orasida", f"Bu rasmdagi {p.get('place_say', p['place'])} orasida", .1),
        (f"bitta {size}{p['thing']} yashiringan!", f"bitta {size}{p.get('thing_say', p['thing'])} yashiringan!", .35),
        ("Uni topa olasizmi?", "Uni topa olasizmi?", .3),
        ("Sizga atigi 10 soniya vaqt beraman!", "Sizga atigi o'n soniya vaqt beraman!", .6),
    ]
    count = [("10...", "o'n"), ("9...", "to'qqiz"), ("8...", "sakkiz"), ("7...", "yetti")]
    wait = [("Shoshilmang,", "Shoshilmang,"), ("yaxshilab qarang!", "Yaxshilab qarang!")]
    last = [("3...", "uch"), ("2...", "ikki"), ("1...", "bir")]
    outro = [
        ("Topdingizmi?", "Topdingizmi?", .25),
        ("Agar topgan bo'lsangiz, izohlarda", "Agar topgan bo'lsangiz, izohlarda", .1),
        ("«*TOPDIM*»\ndeb yozing!", "Topdim, deb yozing!", .3),
        ("Do'stlaringizni ham\nsinab ko'ring!", "Do'stlaringizni ham sinab ko'ring!", .7),
    ]
    return intro, count, wait, last, outro


def make(history, outdir, silent, voice_name, forced=None):
    """Bitta video yasaydi. (script, video yo'li) qaytaradi."""
    rnd = random.Random()
    p = pick(rnd, history, (forced or "").lower() or None)
    img, at = p["img"], p["at"]
    print(f"Rasm: {p['place']} orasida {p['thing']} [{p['type']}]" + (f", joyi: {where(at[0], at[1])}" if at else ""), flush=True)
    if at:
        mark = img.copy()
        ring = max(62, at[2] * 1.4)
        ImageDraw.Draw(mark).ellipse([at[0] - ring, at[1] - ring, at[0] + ring, at[1] + ring], outline=(230, 30, 40), width=7)
        mark.save(os.path.join(outdir, "javob.png"))

    base = backdrop(img)
    base.paste(img, (0, IMG_Y))

    def shot(text, size=76, color=(255, 255, 255), stroke=6):
        def make_frame():
            frame = base.copy()
            if text:
                typeset(ImageDraw.Draw(frame), text, size, color, CAP_Y, stroke)
            return frame
        return make_frame

    intro, count, wait, last, outro = lines_for(p)
    with tempfile.TemporaryDirectory() as tmp:
        n = [0]

        def say(text, minimum, pad):
            if silent:
                return None, max(minimum, .42 * len(text.split()) + pad)
            n[0] += 1
            mp3 = os.path.join(tmp, f"s{n[0]:02d}.mp3")
            voice.speak(text, voice_name, mp3)
            return mp3, max(minimum, voice.duration(mp3) + pad)

        files, lengths, frames = [None], [.5], [shot("")]
        for shown, spoken, pad in intro:
            audio, length = say(spoken, 1.0, pad)
            files.append(audio); lengths.append(length); frames.append(shot(shown))
        for shown, spoken in count:
            audio, _ = say(spoken, 0, 0)
            files.append(audio); lengths.append(1.0); frames.append(shot(shown, 150, YELLOW, 9))
        for shown, spoken in wait:
            audio, _ = say(spoken, 0, 0)
            files.append(audio); lengths.append(1.5); frames.append(shot(shown))
        for shown, spoken in last:
            audio, _ = say(spoken, 0, 0)
            files.append(audio); lengths.append(1.0); frames.append(shot(shown, 150, YELLOW, 9))
        files.append(None); lengths.append(.5); frames.append(shot(""))
        for shown, spoken, pad in outro:
            audio, length = say(spoken, 1.0, pad)
            files.append(audio); lengths.append(length); frames.append(shot(shown))
        files.append(None); lengths.append(.4); frames.append(shot(""))

        counts = [max(1, round(s * FPS)) for s in lengths]
        raw, track = os.path.join(tmp, "video.mp4"), os.path.join(tmp, "track.wav")
        encode(list(zip((f() for f in frames), counts)), raw)
        voice.build_track(files, [c / FPS for c in counts], track, tmp)
        final = os.path.join(outdir, "video.mp4")
        voice.mux(raw, track, final)

    script = {"type": p["type"], **post_text(rnd, p),
              "answer": where(at[0], at[1]) if at else "noma'lum (o'z rasmingiz)"}
    return script, final
