"""Joylash: Cloudinary (vaqtincha havola) -> Instagram Reels + Story -> Telegram kanal."""
import hashlib, os, time, requests
from common import tg

IG = "https://graph.instagram.com/v21.0"


def cloudinary_upload(path, public_id):
    cloud, key, secret = os.environ["CLD_CLOUD"], os.environ["CLD_KEY"], os.environ["CLD_SECRET"]
    ts = str(int(time.time()))
    sig = hashlib.sha1(f"public_id={public_id}&timestamp={ts}{secret}".encode()).hexdigest()
    with open(path, "rb") as f:
        r = requests.post(f"https://api.cloudinary.com/v1_1/{cloud}/video/upload",
                          data={"api_key": key, "timestamp": ts, "public_id": public_id, "signature": sig},
                          files={"file": f}, timeout=600)
    r.raise_for_status()
    return r.json()["secure_url"]


def _ig(method, path, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    r = requests.request(method, f"{IG}/{path}", params=params if method == "GET" else None,
                         data=params if method != "GET" else None, timeout=120)
    if not r.ok:
        raise RuntimeError(f"Instagram xatosi {r.status_code}: {r.text[:400]}")
    return r.json()


def ig_publish(video_url, caption=None, story=False):
    uid = os.environ["IG_USER_ID"]
    if story:
        c = _ig("POST", f"{uid}/media", media_type="STORIES", video_url=video_url)
    else:
        c = _ig("POST", f"{uid}/media", media_type="REELS", video_url=video_url, caption=caption or "", share_to_feed="true")
    cid = c["id"]
    for _ in range(40):                      # video qayta ishlanishini kutamiz (~5 daqiqagacha)
        st = _ig("GET", cid, fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram video xatosi: {st}")
        time.sleep(8)
    else:
        raise RuntimeError("Instagram video vaqtida tayyor bo'lmadi")
    return _ig("POST", f"{uid}/media_publish", creation_id=cid)["id"]


def telegram_channel(video_path, caption):
    with open(video_path, "rb") as f:
        return tg("sendVideo", chat_id=os.environ["TG_CHANNEL_ID"], caption=caption[:1000],
                  supports_streaming="true", files={"video": f})
