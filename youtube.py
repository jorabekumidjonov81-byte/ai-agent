"""YouTube'ga yuklash (Data API v3, resumable upload)."""
import os

import requests

KEYS = ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")


def configured():
    return all(os.environ.get(k) for k in KEYS)


def check(r):
    if not r.ok:
        raise RuntimeError(f"YouTube xatosi {r.status_code}: {r.text[:500]}")
    return r


def upload(path, title, description, tags, privacy):
    token = check(requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": os.environ["YT_CLIENT_ID"],
        "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"],
        "grant_type": "refresh_token"}, timeout=60)).json()["access_token"]

    meta = {"snippet": {"title": title, "description": description[:4900],
                        "tags": tags, "categoryId": "27"},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    size = os.path.getsize(path)
    start = check(requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={"Authorization": f"Bearer {token}",
                 "X-Upload-Content-Type": "video/mp4",
                 "X-Upload-Content-Length": str(size)},
        json=meta, timeout=60))
    with open(path, "rb") as f:
        done = check(requests.put(start.headers["Location"], data=f, headers={
            "Authorization": f"Bearer {token}", "Content-Type": "video/mp4"}, timeout=600))
    return done.json()["id"]
