"""Topishmoqni o'zi topadi: mavzuni o'ylaydi, rasmni saytlardan oladi, yashirin narsaning joyini biladi.

Turlari (har safar almashadi):
  jonli   - saytdagi haqiqiy foto: tabiatda yashiringan hayvon (joyini Gemini tekshirib topadi)
  manzara - saytdagi manzara fotosi (tog', o'rmon, bozor...), ichiga agent bitta narsa yashiradi
  belgi   - bir xil harf, raqam yoki emojilar orasida bittasi boshqacha (B lar orasida 8)
  rasm    - agent chizgan uylar, toshlar, barglar (hidden.py); hammasi ishlamasa ham shu qoladi

Rasmlar faqat erkin litsenziyali (CC0, public domain, CC BY): Openverse va Wikimedia Commons.
"""
import base64
import html
import io
import json
import math
import os
import re
import time

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

from brain import MODELS
from video import font

W, H = 1080, 1125                      # rasm o'lchami (hidden.py bilan bir xil)
UA = {"User-Agent": "optik-illuziya-agent/1.0 (https://github.com/jorabekumidjonov81-byte/ai-agent)"}
FREE = ("cc0", "pdm", "pd", "by", "cc-by")
CHOICES = ["jonli", "manzara", "belgi", "rasm"]


# ---------- Gemini ----------

_down = []


def ask(prompt, image=None):
    """Gemini'dan JSON javob oladi (bepul tarif). Javob bo'lmasa None."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key or _down:
        return None
    parts = [{"text": prompt}]
    if image is not None:
        small = image.copy()
        small.thumbnail((1280, 1280))
        buf = io.BytesIO()
        small.save(buf, "JPEG", quality=88)
        parts.insert(0, {"inline_data": {"mime_type": "image/jpeg",
                                         "data": base64.b64encode(buf.getvalue()).decode()}})
    body = {"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json"}}
    error = ""
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for attempt in range(2):
            try:
                r = requests.post(url, headers={"x-goog-api-key": key}, json=body, timeout=120)
                if r.status_code == 200:
                    got = r.json()["candidates"][0]["content"]["parts"]
                    return json.loads("".join(p.get("text", "") for p in got if not p.get("thought")))
                error = f"{model}: HTTP {r.status_code}"
                if r.status_code not in (429, 500, 503):
                    break
            except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
                error = f"{model}: {type(e).__name__}"
            time.sleep(8 * (attempt + 1))
    print("Gemini javob bermadi:", error, flush=True)
    _down.append(error)                # shu ishga tushishda qayta kutib o'tirmaymiz
    return None


# ---------- mavzular ----------

COMMON = """You invent ideas for a popular Uzbek "can you find the hidden thing?" puzzle video.
Return only a JSON list of 6 varied, surprising ideas. {topic}
Avoid these recent ones: {used}
All *_uz values: short, correct, lowercase Uzbek in Latin script (o', g' with a plain apostrophe).
"""

ASK = {
    "jonli": COMMON + """Each idea is a REAL animal that is naturally camouflaged in a nature photo.
Fields: "query_en" (2-4 word photo search, e.g. "camouflaged owl tree"), "thing_en" ("owl"),
"thing_uz" (singular, "boyo'g'li"), "place_uz" (PLURAL noun that fits before the word "orasida":
"daraxtlar", "toshlar", "barglar", "o'tlar"). Vary animals: birds, insects, reptiles, fish, mammals.""",
    "manzara": COMMON + """Each idea is a busy, detailed landscape or scene photo in which I will hide one small emoji.
Fields: "query_en" (2-4 word photo search, no people, e.g. "rocky mountain forest", "autumn leaves ground",
"vegetable market stall"), "place_uz" (PLURAL noun that fits before "orasida": "tog'lar", "gullar"),
"emoji" (ONE single-codepoint emoji of an animal or object), "thing_uz" (its singular name, "tulki").""",
    "belgi": COMMON + """Each idea is a grid of one repeated symbol with exactly ONE different, similar-looking symbol.
Fields: "base" (one capital Latin letter, digit, or single-codepoint emoji), "odd" (same kind of symbol, looks
similar but is clearly a different character, e.g. B/8, O/0, M/N, or two emojis of almost the same color and shape),
"base_uz" (only for emoji: PLURAL name, "olmalar"), "odd_uz" (only for emoji: singular name, "pomidor").
At least 3 letter/digit ideas and 2 emoji ideas.""",
}

SPARE = {
    "jonli": [
        ("camouflaged owl tree", "owl", "boyo'g'li", "daraxtlar"), ("camouflage gecko bark", "gecko", "gekkon", "daraxtlar"),
        ("camouflaged frog leaves", "frog", "baqa", "barglar"), ("camouflage moth bark", "moth", "kapalak", "daraxtlar"),
        ("camouflage grasshopper", "grasshopper", "chigirtka", "o'tlar"), ("ptarmigan rocks", "ptarmigan", "kaklik", "toshlar"),
        ("camouflage lizard rocks", "lizard", "kaltakesak", "toshlar"), ("flounder camouflage", "flatfish", "baliq", "toshlar"),
        ("nightjar camouflage", "nightjar", "qush", "barglar"), ("deer hidden forest", "deer", "kiyik", "daraxtlar"),
        ("camouflaged snake leaves", "snake", "ilon", "barglar"), ("hare hiding grass", "hare", "quyon", "o'tlar"),
    ],
    "manzara": [
        ("rocky mountain forest", "tog'lar", "🦊", "tulki"), ("autumn forest trees", "daraxtlar", "🦉", "boyo'g'li"),
        ("autumn leaves ground", "barglar", "🦔", "tipratikan"), ("pebbles beach stones", "toshlar", "🐢", "toshbaqa"),
        ("flower meadow", "gullar", "🐝", "ari"), ("vegetable market stall", "sabzavotlar", "🐭", "sichqon"),
        ("old town roofs", "tomlar", "🐱", "mushuk"), ("coral reef", "marjonlar", "🐙", "sakkizoyoq"),
        ("jungle vegetation", "o'simliklar", "🐸", "baqa"), ("snowy pine forest", "archalar", "🐺", "bo'ri"),
        ("cactus garden", "kaktuslar", "🦎", "kaltakesak"), ("bookshelf old books", "kitoblar", "🔑", "kalit"),
        ("canyon rocks", "qoyalar", "🐻", "ayiq"), ("tulip field", "lolalar", "🦋", "kapalak"),
    ],
    "belgi": [
        ("B", "8", "", ""), ("O", "0", "", ""), ("O", "Q", "", ""), ("M", "N", "", ""), ("E", "F", "", ""), ("5", "S", "", ""),
        ("6", "9", "", ""), ("C", "G", "", ""), ("2", "Z", "", ""), ("P", "R", "", ""), ("V", "Y", "", ""), ("X", "K", "", ""),
        ("8", "3", "", ""), ("1", "7", "", ""), ("H", "N", "", ""), ("D", "O", "", ""),
        ("🍎", "🍅", "olmalar", "pomidor"), ("🍊", "🍎", "apelsinlar", "olma"), ("🐆", "🐅", "qoplonlar", "yo'lbars"),
        ("🐑", "🐏", "qo'ylar", "qo'chqor"), ("🐁", "🐀", "sichqonlar", "kalamush"), ("🔒", "🔓", "yopiq qulflar", "ochiq qulf"),
        ("🐪", "🐫", "bir o'rkachli tuyalar", "ikki o'rkachli tuya"), ("📕", "📙", "qizil kitoblar", "sariq kitob"),
    ],
}
KEYS = {"jonli": ("query_en", "thing_en", "thing_uz", "place_uz"),
        "manzara": ("query_en", "place_uz", "emoji", "thing_uz"),
        "belgi": ("base", "odd", "base_uz", "odd_uz")}
UZ = re.compile(r"[a-z' -]{2,24}")


def tidy(row):
    return {k: re.sub(r"[‘’ʻʼ`]", "'", str(v)).strip() for k, v in row.items() if isinstance(v, (str, int))}


def single(ch):
    return len(ch) == 1


def valid(mode, idea):
    if any(k not in idea for k in KEYS[mode]):
        return False
    if mode == "belgi":
        a, b = idea["base"], idea["odd"]
        if not (single(a) and single(b)) or a == b:
            return False
        if a in SAY and b in SAY:
            return True
        return a not in SAY and b not in SAY and all(UZ.fullmatch(idea[k].lower()) for k in ("base_uz", "odd_uz"))
    if not all(UZ.fullmatch(idea[k].lower()) for k in ("place_uz", "thing_uz")):
        return False
    return mode != "manzara" or single(idea["emoji"])


def ideas(rnd, mode, used, topic):
    """Avval Gemini o'ylagan yangi mavzular, keyin zaxira ro'yxat."""
    got = ask(ASK[mode].format(topic=f"All ideas must be about: {topic}." if topic else "",
                               used=json.dumps(used[-25:], ensure_ascii=False)))
    if isinstance(got, dict):
        got = next((v for v in got.values() if isinstance(v, list)), [])
    fresh = []
    for row in got or []:
        if isinstance(row, dict):
            row = {k: v.replace("\ufe0f", "") for k, v in tidy(row).items()}
            for k in ("base_uz", "odd_uz"):
                row.setdefault(k, "")
            if valid(mode, row):
                fresh.append(row)
    spare = [dict(zip(KEYS[mode], row)) for row in SPARE[mode]]
    rnd.shuffle(fresh)
    rnd.shuffle(spare)
    rows = fresh if topic and fresh else fresh + spare
    return [r for r in rows if label(mode, r) not in used] or rows


def label(mode, idea):
    return f"{idea['base']}/{idea['odd']}" if mode == "belgi" else f"{idea['place_uz']}/{idea['thing_uz']}".lower()


# ---------- saytlardan rasm qidirish ----------

def text_only(value, limit=60):
    value = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"[\s#@]+", " ", value).strip()[:limit]


def openverse(query):
    r = requests.get("https://api.openverse.org/v1/images/", headers=UA, timeout=40,
                     params={"q": query, "license": "cc0,pdm,by", "page_size": 20})
    r.raise_for_status()
    for x in r.json().get("results", []):
        lic = str(x.get("license", "")).lower()
        yield {"url": x.get("url"), "w": x.get("width") or 0, "h": x.get("height") or 0, "license": lic,
               "by": text_only(x.get("creator")), "page": x.get("foreign_landing_url") or "",
               "version": str(x.get("license_version") or "")}


def commons(query):
    r = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=40, params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 30,
        "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1920, "iiextmetadatafilter": "License|Artist"})
    r.raise_for_status()
    pages = r.json().get("query", {}).get("pages", {}).values()
    for p in sorted(pages, key=lambda p: p.get("index", 0)):
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        lic = str(meta.get("License", {}).get("value", "")).lower()
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        yield {"url": info.get("thumburl") or info.get("url"), "w": info.get("width") or 0, "h": info.get("height") or 0,
               "license": lic, "by": text_only(meta.get("Artist", {}).get("value")),
               "page": info.get("descriptionshorturl") or info.get("descriptionurl") or "",
               "version": lic.rsplit("-", 1)[-1] if lic.startswith("cc-by-") else ""}


def free(photo):
    """Faqat reklama/ijtimoiy tarmoqda ham ishlatsa va kessa bo'ladigan litsenziyalar."""
    lic = photo["license"]
    return lic in FREE or lic.startswith("pd-") or re.fullmatch(r"cc-by-[\d.]+", lic) is not None


def search(query, used):
    """Ikki saytdan navbatma-navbat; bitta sayt ishlamasa, ikkinchisi yetadi."""
    lists = []
    for site in (openverse, commons):
        try:
            lists.append([p for p in site(query) if p["url"] and free(p) and min(p["w"], p["h"]) >= 680])
        except (requests.RequestException, ValueError, AttributeError, TypeError) as e:
            print(f"{site.__name__}: rasm kelmadi ({type(e).__name__})", flush=True)
    mixed = [p for i in range(max(map(len, lists), default=0)) for site in lists for p in site[i:i + 1]]
    return [p for p in mixed if (p["page"] or p["url"]) not in used]


def download(photo):
    try:
        r = requests.get(photo["url"], headers=UA, timeout=60)
        r.raise_for_status()
        if len(r.content) > 40_000_000:
            return None
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(r.content))).convert("RGB")
        img.thumbnail((2600, 2600), Image.LANCZOS)
        return img if min(img.size) >= 640 else None
    except (requests.RequestException, OSError, ValueError, Image.DecompressionBombError) as e:
        print("Rasm yuklanmadi:", type(e).__name__, flush=True)
        return None


def credit(photo):
    lic = photo["license"]
    name = "CC0" if lic == "cc0" else f"CC BY {photo['version']}".strip() if "by" in lic else "Public domain"
    return f"Foto: {photo['by'] or 'muallif noma' + chr(39) + 'lum'} / {name} (o'zgartirilgan). {photo['page']}".strip()


# ---------- 1) haqiqiy foto, haqiqiy hayvon ----------

LOOK = """Is this a real photograph suitable for a family-friendly "find the hidden animal" puzzle about: {thing}?
Return only JSON: {{"ok": true/false, "box_2d": [ymin, xmin, ymax, xmax], "difficulty": 1-5}}
ok is true only if: it is a real photo; EXACTLY ONE {thing} is really visible in it; it blends into its surroundings;
no people, text, watermark, collage, blood or dead animals. box_2d is a tight box around the animal, scaled 0-1000.
difficulty: 1 = seen at once, 5 = very hard to notice."""


def frame_for(rnd, size, box):
    """Hayvon kadrda bo'ladigan, lekin markazda turmaydigan kesim. Hayvon juda katta chiqsa None."""
    iw, ih = size
    x0, y0, x1, y1 = box
    side = max(x1 - x0, y1 - y0)
    most = min(iw, ih * W / H)
    cw = min(most, max(640, side / .13))
    ch = cw * H / W
    if side > .34 * cw:
        return None
    cx, cy, pad = (x0 + x1) / 2, (y0 + y1) / 2, .05 * cw + side / 2
    best = None
    for _ in range(40):
        left, top = rnd.uniform(0, iw - cw), rnd.uniform(0, ih - ch)
        px, py = cx - left, cy - top
        inside = min(px, cw - px, py, ch - py) - pad
        score = min(inside, 0) * 10 + math.hypot(px - cw / 2, py - ch / 2)
        if best is None or score > best[0]:
            best = (score, left, top, inside)
    left, top = best[1], best[2]
    if best[3] < 0:                    # hayvon rasm chetida: kesimni unga yaqinlashtiramiz
        left = min(max(cx - cw / 2, 0), iw - cw)
        top = min(max(cy - ch / 2, 0), ih - ch)
    return left, top, cw, ch


def real_animal(rnd, idea, used):
    looked = 0
    for photo in search(idea["query_en"], used):
        if looked == 7:
            break
        img = download(photo)
        if img is None:
            continue
        looked += 1
        seen = ask(LOOK.format(thing=idea["thing_en"]), img)
        try:
            if seen is None:
                return None            # Gemini ishlamayapti: tekshirilmagan fotoni ishlatmaymiz
            ok = seen["ok"] is True and int(seen["difficulty"]) >= 2
            y0, x0, y1, x1 = (float(v) / 1000 for v in seen["box_2d"]) if ok else (0, 0, 0, 0)
        except (KeyError, TypeError, ValueError):
            continue
        if not ok or not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            continue
        box = (x0 * img.width, y0 * img.height, x1 * img.width, y1 * img.height)
        cut = frame_for(rnd, img.size, box)
        if not cut:
            continue
        left, top, cw, ch = cut
        k = W / cw
        out = img.resize((W, H), Image.LANCZOS, box=(left, top, left + cw, top + ch))
        at = ((box[0] + box[2]) / 2 - left) * k, ((box[1] + box[3]) / 2 - top) * k, \
            max(box[2] - box[0], box[3] - box[1]) / 2 * k
        return out, at, photo
    return None


# ---------- 2) saytdagi manzara + yashirilgan narsa ----------

EMOJI_FONTS = ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
               os.path.join(os.path.dirname(os.path.abspath(__file__)), "NotoColorEmoji.ttf")]
EMOJI_URL = "https://raw.githubusercontent.com/googlefonts/noto-emoji/v2.047/fonts/NotoColorEmoji.ttf"
_emoji = {}


def emoji_font():
    if "font" not in _emoji:
        _emoji["font"] = None
        for path in EMOJI_FONTS:
            try:
                if not os.path.exists(path) and path == EMOJI_FONTS[-1]:
                    r = requests.get(EMOJI_URL, headers=UA, timeout=90)
                    r.raise_for_status()
                    with open(path, "wb") as f:
                        f.write(r.content)
                _emoji["font"] = ImageFont.truetype(path, 109)
                break
            except (OSError, requests.RequestException) as e:
                print("Emoji shrifti:", type(e).__name__, flush=True)
    return _emoji["font"]


def sprite(ch, height):
    """Emojini shaffof rasm qilib beradi (chetlari kesilgan). Shriftda bo'lmasa None."""
    f = emoji_font()
    if f is None:
        return None
    img = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((20, 20), ch, font=f, embedded_color=True)
    box = img.getchannel("A").getbbox()
    if not box or len(set(img.crop(box).convert("RGB").resize((12, 12)).getdata())) < 4:
        return None
    img = img.crop(box)
    k = height / max(img.size)
    return img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)


def solid_mean(img, mask=None):
    return ImageStat.Stat(img.convert("RGB"), mask).mean


def lum(c):
    return .3 * c[0] + .59 * c[1] + .11 * c[2]


def hide(rnd, img, ch):
    """Narsani rasmning eng gavjum, rangi yaqin joyiga soyasi va to'siqlari bilan joylaydi."""
    s = sprite(ch, rnd.randint(62, 76))
    if s is None:
        return None
    sw, sh = s.size
    col = solid_mean(s, s.getchannel("A"))
    gray = img.convert("L")
    spots = []
    for _ in range(420):
        x, y = rnd.randint(60, W - 60 - sw), rnd.randint(110, H - 80 - sh)
        if abs(x + sw / 2 - W / 2) < 130 and abs(y + sh / 2 - H / 2) < 130:
            continue
        around = (x - 14, y - 14, x + sw + 14, y + sh + 14)
        busy = ImageStat.Stat(gray.crop(around)).stddev[0]
        here = solid_mean(img.crop(around))
        spots.append((min(busy, 62) - .24 * math.dist(here, col) - (40 if busy < 20 else 0), busy, x, y, here))
    spots.sort(reverse=True)
    _, busy, x, y, here = rnd.choice(spots[:6])
    if busy < 20:
        return None                    # rasm juda silliq: hech narsa yashirib bo'lmaydi
    rgb = ImageEnhance.Color(s.convert("RGB")).enhance(.68)
    rgb = ImageEnhance.Brightness(rgb).enhance(min(1.1, max(.42, (lum(here) / max(lum(col), 1)) ** .75)))
    rgb = Image.blend(rgb, Image.new("RGB", s.size, tuple(int(v) for v in here)), .32)
    rgb = rgb.filter(ImageFilter.GaussianBlur(.7))
    # oldindagi shox/barglar: fonning eng qorong'i (yoki eng yorug') bo'laklari narsaning ustida qoladi
    patch = gray.crop((x, y, x + sw, y + sh)).filter(ImageFilter.GaussianBlur(1.2))
    order = sorted(patch.getdata())
    if rnd.random() < .5:
        cut = order[int(.26 * len(order))]
        front = patch.point(lambda v: 0 if v <= cut else 255)
    else:
        cut = order[int(.74 * len(order))]
        front = patch.point(lambda v: 0 if v >= cut else 255)
    front = front.filter(ImageFilter.MedianFilter(5)).filter(ImageFilter.GaussianBlur(.8))
    alpha = Image.composite(s.getchannel("A"), Image.new("L", s.size, 0), front)
    out = img.copy()
    out.paste(rgb, (x, y), alpha)
    return out, (x + sw / 2, y + sh / 2, max(sw, sh) / 2)


CHECK = """Is this image usable as the background of a family-friendly "find the hidden object" puzzle described as "{query}"?
Return only JSON: {{"ok": true/false}}. ok is true only if it is a real color photo that matches the description, is full of
small detail over most of the picture, and has no people, readable text, watermark, border, collage, violence or nudity."""


def scene(rnd, idea, used):
    if sprite(idea["emoji"], 80) is None:
        return None
    looked = 0
    for photo in search(idea["query_en"], used):
        if looked == 5:
            break
        img = download(photo)
        if img is None:
            continue
        looked += 1
        img = ImageOps.fit(img, (W, H), Image.LANCZOS, centering=(rnd.uniform(.25, .75), .6))
        seen = ask(CHECK.format(query=idea["query_en"]), img)
        if seen is None:
            return None
        if not (isinstance(seen, dict) and seen.get("ok") is True):
            continue
        done = hide(rnd, img, idea["emoji"])
        if done:
            return done[0], done[1], photo
    return None


# ---------- 3) bir xil belgilar orasida bittasi boshqacha ----------

SAY = dict(zip("0123456789", "nol bir ikki uch to'rt besh olti yetti sakkiz to'qqiz".split()))
SAY.update(zip("ABCDEFGHIJKLMNOPQRSTUVXYZ",
               "a be se de e ef ge ha i je ka el em en o pe qu er es te u ve iks ye ze".split()))
SAY["W"] = "dabl ve"
INKS = [((250, 246, 235), (38, 42, 66)), ((255, 214, 72), (40, 34, 24)), ((24, 32, 58), (244, 240, 226)),
        ((214, 240, 226), (18, 84, 66)), ((255, 226, 222), (150, 34, 52)), ((44, 26, 62), (255, 196, 92)),
        ((216, 232, 252), (24, 60, 128))]


def differ(a, b):
    """Ikki emoji qanchalik farq qiladi (0 = bir xil)."""
    flat = []
    for s in (a, b):
        im = Image.new("RGB", (24, 24), (250, 246, 235))
        t = s.resize((24, 24), Image.LANCZOS)
        im.paste(t, (0, 0), t)
        flat.append(list(im.getdata()))
    return sum(math.dist(p, q) for p, q in zip(*flat)) / len(flat[0])


def grid(rnd, idea):
    base, odd = idea["base"], idea["odd"]
    letters = base in SAY
    cols = rnd.choice([17, 18, 19]) if letters else rnd.choice([11, 12])
    rows = round(cols * H / W)
    cw, rh = W / cols, H / rows
    paper, ink = rnd.choice(INKS if letters else INKS[:1] + INKS[3:5] + INKS[6:])
    img = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(img)
    while True:
        oc, orow = rnd.randrange(1, cols - 1), rnd.randrange(1, rows - 1)
        if math.hypot(oc - (cols - 1) / 2, orow - (rows - 1) / 2) > 2.5:
            break
    f = font(int(min(cw, rh) * .86))
    pics = {} if letters else {c: sprite(c, int(min(cw, rh) * .84)) for c in (base, odd)}
    if not letters and (None in pics.values() or not 6 < differ(pics[base], pics[odd]) < 76):
        return None                    # bir xil yoki juda boshqacha: topishmoq bo'lmaydi
    for r in range(rows):
        for c in range(cols):
            ch = odd if (r, c) == (orow, oc) else base
            x, y = (c + .5) * cw, (r + .5) * rh
            if letters:
                d.text((x, y), ch, font=f, fill=ink, anchor="mm")
            else:
                p = pics[ch]
                img.paste(p, (round(x - p.width / 2), round(y - p.height / 2)), p)
    return img, ((oc + .5) * cw, (orow + .5) * rh, min(cw, rh) / 2), None


def named(ch, plural, say):
    word = SAY[ch] if say else ch
    kind = "raqam" if ch.isdigit() else "harf"
    return f"{word} {kind}{'lari' if plural else 'i'}"


# ---------- tanlash ----------

def mode_of(kind):
    head = str(kind).split("|")[0]
    return head if head in CHOICES else "rasm"


def modes(rnd, history, topic):
    """Turlar navbati: yaqinda chiqqani oxiriga tushadi."""
    if topic:
        if re.search(r"harf|raqam|belgi|emoji|son\b", topic):
            return ["belgi"]
        return ["jonli", "manzara"]
    past = [mode_of(h.get("type")) for h in history if h.get("profile") == "instagram" and h.get("type")][-6:]
    ages = {m: (past[::-1].index(m) if m in past else 9) for m in CHOICES}
    ages["rasm"] -= 2                  # chizilgan rasm kamroq chiqadi
    order = CHOICES[:]
    rnd.shuffle(order)
    return sorted(order, key=lambda m: -ages[m])


def find(rnd, history, topic=None):
    """Topishmoq lug'atini qaytaradi yoki None (unda hidden.py o'zi chizadi)."""
    kinds = [str(h.get("type", "")).split("|") for h in history if h.get("profile") == "instagram"]
    used = [k[1] for k in kinds if len(k) > 1]
    pages = {k[2] for k in kinds if len(k) > 2}
    for mode in modes(rnd, history, topic):
        if mode == "rasm":
            return None
        if mode != "belgi" and not os.environ.get("GEMINI_API_KEY"):
            continue
        if mode != "belgi" and _down:
            continue
        for idea in ideas(rnd, mode, used, topic)[:None if mode == "belgi" else 3]:
            print(f"Sinab ko'ryapman: {mode} - {label(mode, idea)}", flush=True)
            made = {"jonli": lambda: real_animal(rnd, idea, pages), "manzara": lambda: scene(rnd, idea, pages),
                    "belgi": lambda: grid(rnd, idea)}[mode]()
            if not made:
                continue
            img, at, photo = made
            kind = f"{mode}|{label(mode, idea)}" + (f"|{photo['page'] or photo['url']}" if photo else "")
            out = {"img": img, "at": at, "type": kind, "credit": credit(photo) if photo else "", "small": mode != "belgi"}
            if mode != "belgi":
                out.update(place=idea["place_uz"].lower(), thing=idea["thing_uz"].lower())
            elif idea["base"] in SAY:
                out.update(place=named(idea["base"], True, False), thing=named(idea["odd"], False, False),
                           place_say=named(idea["base"], True, True), thing_say=named(idea["odd"], False, True))
            else:
                out.update(place=idea["base_uz"].lower(), thing=idea["odd_uz"].lower())
            return out
    return None
