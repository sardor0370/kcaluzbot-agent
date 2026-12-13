"""Joylash: GitHub Pages (video havolasi) -> Instagram Reels + Story -> Telegram kanal."""
import os, shutil, subprocess, time, requests
from common import tg, ROOT


def _token():
    return os.environ["IG_TOKEN"].strip().strip('"').strip("'").strip()


def _base():
    # IGAA... = Instagram login tokeni, EAA... = Facebook login tokeni
    if _token().startswith("IG"):
        return "https://graph.instagram.com/v21.0"
    return "https://graph.facebook.com/v21.0"


def cloudinary_upload(path, public_id):
    """Nomi eski, lekin endi video GitHub Pages orqali ochiq havolaga chiqadi."""
    owner, name = os.environ["GITHUB_REPOSITORY"].split("/")
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    fn = f"{public_id}.mp4"
    shutil.copy(path, docs / fn)
    for f in sorted(docs.glob("kcal_*.mp4"))[:-3]:
        f.unlink()
    (docs / ".nojekyll").write_text("")

    def git(*a, check=True):
        return subprocess.run(["git", *a], check=check, cwd=ROOT)

    git("config", "user.name", "kcaluzbot-agent")
    git("config", "user.email", "agent@users.noreply.github.com")
    git("add", "-A", "docs")
    if git("diff", "--cached", "--quiet", check=False).returncode != 0:
        git("commit", "-m", f"video {public_id}")
        git("pull", "--rebase")
        git("push")
    url = f"https://{owner}.github.io/{name}/{fn}"
    for _ in range(45):
        try:
            r = requests.head(url, timeout=20, allow_redirects=True)
            if r.status_code == 200 and "video" in r.headers.get("content-type", ""):
                return url
        except Exception:
            pass
        time.sleep(10)
    raise RuntimeError(f"Video havolasi ochilmadi: {url} (Settings -> Pages yoqilganmi?)")


def _ig(method, path, **params):
    token = _token()
    print("IG token uzunligi:", len(token), "boshi:", token[:3])
    params["access_token"] = token
    r = requests.request(
        method,
        f"{_base()}/{path}",
        params=params if method == "GET" else None,
        data=params if method != "GET" else None,
        timeout=120,
    )
    if not r.ok:
        raise RuntimeError(f"Instagram xatosi {r.status_code}: {r.text[:400]}")
    return r.json()


def ig_publish(video_url, caption=None, story=False):
    uid = os.environ["IG_USER_ID"].strip()
    if story:
        c = _ig("POST", f"{uid}/media", media_type="STORIES", video_url=video_url)
    else:
        c = _ig("POST", f"{uid}/media", media_type="REELS", video_url=video_url,
                caption=caption or "", share_to_feed="true")
    cid = c["id"]
    for _ in range(40):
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
