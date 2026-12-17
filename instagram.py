"""Instagram Reels joylash. Facebook Page kerak emas.

Odatda bitta secret yetadi: IG_ACCESS_TOKEN. Ikkala Meta usulining tokeni ishlaydi
(Instagram login: "IG..." va Unified login: "EAA..."). Akkaunt topilmasa, IG_USER_ID qo'shiladi.
Instagram videoni ochiq havoladan oladi, shuning uchun video shu repo'ning `media`
shoxiga qo'yiladi (har safar eskisi o'rniga). Repo Public bo'lishi kerak.
"""
import os
import subprocess
import time

import requests

IG_API = "https://graph.instagram.com/v26.0"
FB_API = "https://graph.facebook.com/v26.0"
ROOT = os.path.dirname(os.path.abspath(__file__))


class VideoRejected(RuntimeError):
    """Instagram videoni olmadi yoki qabul qilmadi (hali hech narsa joylanmagan)."""


def configured():
    return bool(os.environ.get("IG_ACCESS_TOKEN", "").strip())


def check(r, error=RuntimeError):
    if r.ok:
        return r.json()
    try:
        code = r.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        code = None
    if code == 190:
        raise RuntimeError("Instagram tokeni noto'g'ri yoki muddati tugagan. Yangi token oling va "
                           "GitHub'dagi IG_ACCESS_TOKEN secret'ini yangilang. " + r.text[:500])
    raise error(f"Instagram xatosi {r.status_code}: {r.text[:500]}")


def git(*args, stdin=None):
    who = {"GIT_AUTHOR_NAME": "ai-agent", "GIT_AUTHOR_EMAIL": "ai-agent@users.noreply.github.com",
           "GIT_COMMITTER_NAME": "ai-agent", "GIT_COMMITTER_EMAIL": "ai-agent@users.noreply.github.com"}
    r = subprocess.run(["git", "-C", ROOT, *args], input=stdin, capture_output=True,
                       text=True, env={**os.environ, **who}, timeout=300)
    if r.returncode:
        raise RuntimeError(f"git {args[0]} xatosi: {r.stderr[-500:]}")
    return r.stdout.strip()


def host(path):
    """Videoni `media` shoxiga qo'yadi va uning ochiq havolalarini qaytaradi."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        raise RuntimeError("Instagramga joylash faqat GitHub Actions ichida ishlaydi")
    blob = git("hash-object", "-w", os.path.abspath(path))
    tree = git("mktree", stdin=f"100644 blob {blob}\tvideo.mp4\n")
    commit = git("commit-tree", tree, "-m", "instagram uchun vaqtinchalik video")
    git("push", "--force", "origin", f"{commit}:refs/heads/media")
    return [f"https://cdn.jsdelivr.net/gh/{repo}@{commit}/video.mp4",
            f"https://raw.githubusercontent.com/{repo}/{commit}/video.mp4"]


def get(url, auth, **params):
    return check(requests.get(url, headers=auth, params=params, timeout=60))


def find_user(auth, token):
    """Unified login tokeniga ulangan Instagram akkaunt ID sini topadi."""
    if os.environ.get("IG_USER_ID", "").strip():
        return os.environ["IG_USER_ID"].strip()
    get(f"{FB_API}/me", auth, fields="id")  # token eskirgan bo'lsa, shu yerda aytiladi
    ids = set()
    try:
        info = get(f"{FB_API}/debug_token", auth, input_token=token)
        for s in info["data"].get("granular_scopes", []):
            if s.get("scope") == "instagram_content_publish":
                ids.update(s.get("target_ids", []))
    except (RuntimeError, KeyError, TypeError):
        pass
    if not ids:
        try:
            for page in get(f"{FB_API}/me/accounts", auth,
                            fields="instagram_business_account").get("data", []):
                if "instagram_business_account" in page:
                    ids.add(page["instagram_business_account"]["id"])
        except (RuntimeError, KeyError, TypeError):
            pass
    if len(ids) != 1:
        raise RuntimeError(f"Instagram akkaunt ID sini o'zim aniqlay olmadim (topildi: {len(ids)} ta). "
                           "GitHub Secrets'ga IG_USER_ID nomi bilan akkaunt ID raqamini qo'shing.")
    return ids.pop()


def connect(token):
    auth = {"Authorization": f"Bearer {token}"}
    if token.startswith("IG"):
        me = get(f"{IG_API}/me", auth, fields="user_id,username")
        return IG_API, auth, me["user_id"], me.get("username")
    user = find_user(auth, token)
    return FB_API, auth, user, get(f"{FB_API}/{user}", auth, fields="username").get("username")


def prepare(api, user, auth, url, caption):
    """Reels konteynerini ochadi va Instagram uni tayyor qilguncha kutadi."""
    box = check(requests.post(f"{api}/{user}/media", headers=auth, data={
        "media_type": "REELS", "video_url": url, "caption": caption[:2200],
        "is_ai_generated": "true"}, timeout=120), VideoRejected)["id"]
    for _ in range(40):
        state = check(requests.get(f"{api}/{box}", headers=auth,
                                   params={"fields": "status_code,status"}, timeout=60))
        if state.get("status_code") == "FINISHED":
            return box
        if state.get("status_code") in ("ERROR", "EXPIRED"):
            raise VideoRejected(f"Instagram videoni qabul qilmadi: {state}")
        time.sleep(15)
    raise RuntimeError("Instagram videoni uzoq qayta ishladi")


def publish(path, caption):
    api, auth, user, username = connect(os.environ["IG_ACCESS_TOKEN"].strip())
    print(f"Instagram akkaunt: @{username}", flush=True)

    error = None
    for url in host(path):
        print("Instagram videoni shu havoladan oladi:", url, flush=True)
        try:
            box = prepare(api, user, auth, url, caption)
            break
        except VideoRejected as e:
            error = e
            print(e, flush=True)
    else:
        raise RuntimeError(f"Instagram videoni ikkala havoladan ham olmadi. Oxirgi xato: {error}")

    return check(requests.post(f"{api}/{user}/media_publish", headers=auth,
                               data={"creation_id": box}, timeout=60))["id"]
