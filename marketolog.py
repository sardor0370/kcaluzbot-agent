"""
Marketolog agent for FitMe (bot + Telegram channel + Instagram).

Usage:
    python marketolog.py daily    # yangi senariy (3 ta hook, A/B test bilan)
    python marketolog.py weekly   # haftalik hisobot + strategiya

Install:  pip install anthropic requests
Env vars: ANTHROPIC_API_KEY, TG_BOT_TOKEN, TG_ADMIN_CHAT_ID
"""
import json, os, random, sqlite3, sys, datetime as dt
import requests
from anthropic import Anthropic

MODEL = "claude-sonnet-4-6"
DB_PATH = os.getenv("FITME_DB", "fitme.db")
STATE = os.getenv("MARKETOLOG_STATE", "marketolog_state.json")
EXPLORE = 0.3          # 30% hollarda yangi/kam sinalgan hook uslubi sinab ko'riladi
HOOK_STYLES = ["savol", "shok", "raqam"]
client = Anthropic()

FORMATS = [
    "Bu ovqatda necha kaloriya? (taxmin o'yini)",
    "Mif va haqiqat",
    "Ozishdagi 3 ta xato",
    "Oldin/keyin yoki 7 kunlik challenge",
    "Savol-javob (obunachi savoliga javob)",
    "Rasm tashla - bot kaloriyani aytadi (demo)",
]

SYSTEM = (
    "Sen FitMe botining marketologisan. FitMe: foydalanuvchi ovqat rasmini yuboradi, "
    "bot kaloriya, uglevod va oqsilni hisoblab beradi. Maqsad: Instagram va Telegramdan "
    "botga ko'proq odam olib kelish. Faqat o'zbek tilida yoz. Byudjet yo'q, faqat tekin usullar."
)


def load_state():
    s = {"history": [], "format_views": {}, "hook_stats": {}}
    if os.path.exists(STATE):
        s.update(json.load(open(STATE, encoding="utf-8")))
    for st in HOOK_STYLES:
        s["hook_stats"].setdefault(st, {"views": 0, "n": 0})
    return s


def save_state(s):
    json.dump(s, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def avg_views(stat):
    return stat["views"] / stat["n"] if stat["n"] else 0


def pick_hook_style(s):
    """Epsilon-greedy: ko'pincha eng yaxshi uslub, ba'zan boshqasi (o'rganish uchun)."""
    stats = s["hook_stats"]
    untested = [k for k, v in stats.items() if v["n"] == 0]
    if untested:
        return random.choice(untested)          # avval hammasini bir marta sinab ko'radi
    if random.random() < EXPLORE:
        return random.choice(HOOK_STYLES)
    return max(stats, key=lambda k: avg_views(stats[k]))


def bot_stats():
    """Jadval: users(id, created_at, source). O'zingizga moslang."""
    try:
        db = sqlite3.connect(DB_PATH)
        total = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        week = db.execute(
            "SELECT COUNT(*) FROM users WHERE created_at >= date('now','-7 day')"
        ).fetchone()[0]
        return {"jami_foydalanuvchi": total, "oxirgi_7_kunda_yangi": week}
    except Exception as e:
        return {"xato": str(e)}


def ask_claude(prompt, system):
    r = client.messages.create(
        model=MODEL, max_tokens=1800, system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(b.text for b in r.content if b.type == "text")


def daily():
    s = load_state()
    recent = [h["format"] for h in s["history"][-4:]]
    prompt = f"""Bugun uchun 1 ta Instagram Reel senariysi yarat.
Formatlar: {FORMATS}
So'nggi ishlatilgan formatlar (takrorlama): {recent}
Format bo'yicha ko'rishlar (yaxshisini ko'proq ishlat): {s['format_views']}

Hook uchun 3 ta variant yoz, har biri boshqa uslubda (birinchi 2 soniyada aytiladigan gap):
- savol: savol bilan boshlanadi
- shok: kutilmagan/qarama-qarshi da'vo
- raqam: aniq raqam bilan ("3 ta xato", "200 kaloriya")

Faqat JSON qaytar, boshqa matn yo'q:
{{"format": "...",
 "hooklar": [{{"stil": "savol", "matn": "..."}}, {{"stil": "shok", "matn": "..."}}, {{"stil": "raqam", "matn": "..."}}],
 "sahnalar": ["..."], "matn_ovoz": "...", "caption": "...", "hashtaglar": ["..."],
 "cta": "botga chaqiruv", "telegram_post": "kanal uchun qisqa post"}}"""
    raw = ask_claude(prompt, SYSTEM).replace("```json", "").replace("```", "").strip()
    script = json.loads(raw)

    style = pick_hook_style(s)
    chosen = next((h for h in script["hooklar"] if h["stil"] == style), script["hooklar"][0])
    script["hook"] = chosen["matn"]          # video agent shuni o'qiydi
    script["hook_style"] = chosen["stil"]

    os.makedirs("scripts", exist_ok=True)
    json.dump(script, open(f"scripts/{dt.date.today()}.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    s["history"].append({"date": str(dt.date.today()), "format": script["format"],
                         "hook_style": script["hook_style"]})
    save_state(s)
    send_tg(f"Bugungi senariy ({script['format']})\nHook [{script['hook_style']}]: "
            f"{script['hook']}\nCTA: {script['cta']}")
    return script


def weekly():
    s = load_state()
    hook_table = {k: {"o'rtacha_ko'rish": round(avg_views(v)), "videolar": v["n"]}
                  for k, v in s["hook_stats"].items()}
    prompt = f"""Haftalik hisobot yoz.
Bot statistikasi: {bot_stats()}
Format statistikasi: {s['format_views']}
Hook uslublari natijasi (A/B test): {hook_table}
Oxirgi 7 kun: {s['history'][-7:]}

Bo'limlar: 1) nima ishladi/ishlamadi 2) qaysi hook uslubi yutdi va nega
3) keyingi hafta strategiyasi 4) yangi mijoz kampaniyasi g'oyasi 5) 3 ta aniq vazifa."""
    report = ask_claude(prompt, SYSTEM)
    send_tg(report)
    return report


def send_tg(text):
    token, chat = os.getenv("TG_BOT_TOKEN"), os.getenv("TG_ADMIN_CHAT_ID")
    if not (token and chat):
        print(text)
        return
    requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                  json={"chat_id": chat, "text": text[:4000]}, timeout=30)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "daily"
    print(daily() if cmd == "daily" else weekly())
