"""Har kuni ishga tushadi: video yasaydi, (yoqilgan bo'lsa) hamma joyga joylaydi."""
import datetime, os, sys, traceback
from common import load_state, save_state, gemini, notify_owner, tg
import make_video, publish

PUBLISH = os.environ.get("PUBLISH", "0") == "1"
FORCE = os.environ.get("FORCE", "0") == "1"


def make_caption(meta):
    if meta["kind"] == "script":              # ssenariy fayldagi izoh va hashtaglar
        return meta["caption"]
    a, b = meta["data"]["a"], meta["data"]["b"]
    txt = gemini(
        f"Instagram Reels uchun o'zbek tilida qisqa izoh yoz (2-3 jumla, samimiy, savol bilan tugasin). "
        f"Mavzu: {a['name']} ({a['kcal']} kcal) va {b['name']} ({b['kcal']} kcal) taqqoslanmoqda, raqamlar taxminiy. "
        f"Oxirida: ovqat rasmini @KcalUzbot ga yuborib kaloriyasini bilish mumkinligini ayt. "
        f"Faqat izoh matnini qaytar, hashtag yozma.")
    base = txt or (f"{a['name']} yoki {b['name']}? Qaysi birida kaloriya ko'p? "
                   f"Ovqat rasmini @KcalUzbot ga yuboring, kaloriyasini bot hisoblaydi.")
    return f"{base}\n\n#kaloriya #sogliqniasrash #ovqat #uzbekistan #diet #kcaluzbot"


def main():
    today = datetime.date.today().isoformat()
    state = load_state()
    if PUBLISH and state.get("last_published") == today and not FORCE:
        print("Bugun allaqachon joylangan.")
        return
    meta, video = make_video.make(today)
    caption = make_caption(meta)
    print(caption)

    if not PUBLISH:
        if os.environ.get("TG_BOT_TOKEN") and os.environ.get("TG_OWNER_ID"):
            with open(video, "rb") as f:
                tg("sendVideo", chat_id=os.environ["TG_OWNER_ID"], supports_streaming="true",
                   caption=("TEKSHIRUV (joylanmadi)\n\n" + caption)[:1000], files={"video": f})
        print("Tekshiruv rejimi: faqat sizga yuborildi.")
        return

    url = publish.cloudinary_upload(str(video), f"kcal_{today}")
    results = []
    try:
        results.append("Reels: " + publish.ig_publish(url, caption))
    except Exception as e:
        results.append(f"Reels XATO: {e}")
    try:
        results.append("Story: " + publish.ig_publish(url, story=True))
    except Exception as e:
        results.append(f"Story XATO: {e}")
    try:
        r = publish.telegram_channel(str(video), caption)
        results.append("Telegram: " + ("ok" if r.ok else "XATO"))
    except Exception as e:
        results.append(f"Telegram XATO: {e}")

    if any("XATO" not in x for x in results):
        state["last_published"] = today
        if meta["kind"] == "script":
            state["script_pos"] = state.get("script_pos", 0) + 1       # keyingi kuni keyingi ssenariy
        else:
            state["history"].append([meta["a"], meta["b"]])
        save_state(state)
    notify_owner(f"{meta['title']}\n" + "\n".join(results))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        err = traceback.format_exc()
        print(err)
        notify_owner("Agent xatosi:\n" + err[-1500:])
        sys.exit(1)
