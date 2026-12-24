"""Instagram Reels joylash. Facebook Page kerak emas.

IG_ACCESS_TOKEN secret'iga ikkisidan birini qo'yish mumkin:
  - Buffer API kaliti (eng oson): video Buffer'ga yuklanadi va u Instagramga joylaydi.
  - Meta tokeni ("IG..." yoki "EAA..."): to'g'ridan-to'g'ri joylaydi. Bunda video shu repo'ning
    `media` shoxiga qo'yiladi (repo Public bo'lishi kerak).
"""
import base64
import json
import os
import re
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


# ---------- Buffer orqali ----------

BUFFER_API = "https://api.buffer.com"
BUFFER_UPLOAD = "https://uploads.buffer.com/uploads"


def buffer_query(key, query, variables=None):
    r = requests.post(BUFFER_API, headers={"Authorization": f"Bearer {key}"},
                      json={"query": query, "variables": variables or {}}, timeout=60)
    if r.status_code == 401:
        raise RuntimeError("Buffer kaliti noto'g'ri yoki muddati tugagan. Buffer'da yangi kalit olib, "
                           "GitHub'dagi IG_ACCESS_TOKEN secret'ini yangilang.")
    if not r.ok:
        raise RuntimeError(f"Buffer xatosi {r.status_code}: {r.text[:500]}")
    body = r.json()
    if body.get("errors"):
        raise RuntimeError("Buffer xatosi: " + json.dumps(body["errors"], ensure_ascii=False)[:700])
    return body["data"]


def buffer_channel(key):
    """Buffer'ga ulangan Instagram kanalini topadi: (organization id, kanal)."""
    wanted = os.environ.get("IG_USER_ID", "").strip().lstrip("@").lower()
    found = []
    orgs = buffer_query(key, "query { account { organizations { id } } }")["account"]["organizations"]
    for org in orgs:
        channels = buffer_query(
            key, "query($input: ChannelsInput!) { channels(input: $input) { id name service } }",
            {"input": {"organizationId": org["id"]}})["channels"]
        found += [(org["id"], c) for c in channels if c["service"] == "instagram"
                  and (not wanted or c["name"].lower() == wanted)]
    if not found:
        raise RuntimeError("Buffer'da Instagram akkaunt topilmadi. buffer.com ga kirib, "
                           "Connect Channel orqali Instagram'ingizni ulang.")
    if len(found) > 1:
        names = ", ".join(c["name"] for _, c in found)
        raise RuntimeError(f"Buffer'da bir nechta Instagram bor: {names}. GitHub Secrets'ga IG_USER_ID "
                           "nomi bilan keraklisining username'ini qo'shing.")
    return found[0]


def buffer_upload(key, org, path):
    """Videoni Buffer'ga yuklaydi va tayyor bo'lgach asset id sini qaytaradi."""
    def b64(text):
        return base64.b64encode(text.encode()).decode()

    with open(path, "rb") as f:
        r = requests.post(BUFFER_UPLOAD, data=f, timeout=600, headers={
            "Authorization": f"Bearer {key}", "Tus-Resumable": "1.0.0",
            "Content-Type": "application/offset+octet-stream",
            "Upload-Length": str(os.path.getsize(path)),
            "Upload-Metadata": f"filename {b64('video.mp4')},organizationId {b64(org)}"})
    if r.status_code not in (200, 201):
        raise RuntimeError(f"Buffer videoni qabul qilmadi ({r.status_code}): {r.text[:500]}")
    asset = r.json()
    wait = 5
    for _ in range(12):
        if asset["status"] == "ready":
            return asset["id"]
        if asset["status"] == "failed":
            break
        time.sleep(wait)
        wait = min(wait * 2, 60)
        edges = buffer_query(
            key, "query($input: AssetsInput!) { assets(input: $input) { edges { node { id status } } } }",
            {"input": {"organizationId": org, "ids": [asset["id"]]}})["assets"]["edges"]
        if edges:
            asset = edges[0]["node"]
    raise RuntimeError(f"Buffer videoni tayyorlay olmadi (holati: {asset['status']})")


def five_hashtags(caption):
    """Instagram bitta postda ko'pi bilan 5 ta hashtag oladi."""
    seen = []

    def keep(match):
        seen.append(1)
        return match.group(0) if len(seen) <= 5 else ""

    return re.sub(r"#[^\s#]+", keep, caption).rstrip()


def buffer_publish(key, path, caption):
    org, channel = buffer_channel(key)
    print(f"Instagram akkaunt (Buffer orqali): @{channel['name']}", flush=True)
    asset = buffer_upload(key, org, path)
    result = buffer_query(key, """
        mutation($input: CreatePostInput!) {
          createPost(input: $input) {
            __typename
            ... on PostActionSuccess { post { id } }
            ... on MutationError { message }
          }
        }""", {"input": {
            "channelId": channel["id"],
            "text": five_hashtags(caption)[:2200],
            "schedulingType": "automatic",
            "mode": "shareNow",
            "assets": [{"video": {"id": asset}}],
            "metadata": {"instagram": {"type": "reel", "shouldShareToFeed": True,
                                       "isAiGenerated": True}},
        }})["createPost"]
    if result["__typename"] != "PostActionSuccess":
        raise RuntimeError(f"Buffer postni qabul qilmadi: {result.get('message') or result['__typename']}")
    post_id = result["post"]["id"]

    for _ in range(12):
        time.sleep(30)
        try:
            post = buffer_query(
                key, "query($input: PostInput!) { post(input: $input) { status externalLink error { message } } }",
                {"input": {"id": post_id}})["post"]
        except (RuntimeError, requests.RequestException) as e:
            print("Holatini so'rab bo'lmadi, yana urinaman:", e, flush=True)
            continue
        if post["status"] == "sent":
            print("Reels:", post.get("externalLink") or "(havola hali yo'q)", flush=True)
            return post_id
        if post["status"] == "error":
            reason = (post.get("error") or {}).get("message") or "sababi aytilmadi"
            raise RuntimeError(f"Buffer videoni Instagramga joylay olmadi: {reason}")
    print("Buffer postni qabul qildi, lekin hali chiqmagan. buffer.com da tekshiring.", flush=True)
    return post_id


# ---------- umumiy kirish ----------

def publish(path, caption):
    token = os.environ["IG_ACCESS_TOKEN"].strip()
    if not token.startswith(("IG", "EAA")):
        return buffer_publish(token, path, caption)
    api, auth, user, username = connect(token)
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
