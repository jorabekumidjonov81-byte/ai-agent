"""Instagram Reels joylash (Instagram Graph API, resumable upload)."""
import os
import time

import requests

API = "https://graph.facebook.com/v26.0"


def configured():
    return bool(os.environ.get("IG_USER_ID") and os.environ.get("IG_ACCESS_TOKEN"))


def check(r):
    if not r.ok:
        raise RuntimeError(f"Instagram xatosi {r.status_code}: {r.text[:500]}")
    return r.json()


def publish(path, caption):
    user, token = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    auth = {"Authorization": f"Bearer {token}"}
    box = check(requests.post(f"{API}/{user}/media", headers=auth, data={
        "media_type": "REELS", "upload_type": "resumable",
        "caption": caption[:2200]}, timeout=60))

    with open(path, "rb") as f:
        check(requests.post(box["uri"], data=f, headers={
            "Authorization": f"OAuth {token}", "offset": "0",
            "file_size": str(os.path.getsize(path))}, timeout=600))

    for _ in range(40):
        state = check(requests.get(f"{API}/{box['id']}", headers=auth,
                                   params={"fields": "status_code,status"}, timeout=60))
        if state.get("status_code") == "FINISHED":
            break
        if state.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram videoni qabul qilmadi: {state}")
        time.sleep(10)
    else:
        raise RuntimeError("Instagram videoni uzoq qayta ishladi")

    return check(requests.post(f"{API}/{user}/media_publish", headers=auth,
                               data={"creation_id": box["id"]}, timeout=60))["id"]
