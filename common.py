import json, os, pathlib, requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATE = ROOT / "state.json"
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def load_state():
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"history": [], "last_published": "", "script_pos": 0, "replied_comments": [], "replied_dms": []}


def save_state(s):
    s["replied_comments"] = s.get("replied_comments", [])[-500:]
    s["replied_dms"] = s.get("replied_dms", [])[-500:]
    s["history"] = s.get("history", [])[-60:]
    STATE.write_text(json.dumps(s, ensure_ascii=False, indent=1))


def gemini(prompt, system=None, max_tokens=300):
    """Bepul Gemini API. Xato bo'lsa None qaytaradi (agent to'xtab qolmasligi uchun)."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        return None
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": max_tokens}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    try:
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
            params={"key": key}, json=body, timeout=60)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print("Gemini xatosi:", e)
        return None


def tg(method, **kw):
    token = os.environ["TG_BOT_TOKEN"]
    files = kw.pop("files", None)
    r = requests.post(f"https://api.telegram.org/bot{token}/{method}", data=kw, files=files, timeout=300)
    if not r.ok:
        print("Telegram xatosi:", r.text[:300])
    return r


def notify_owner(text):
    if os.environ.get("TG_BOT_TOKEN") and os.environ.get("TG_OWNER_ID"):
        tg("sendMessage", chat_id=os.environ["TG_OWNER_ID"], text=text[:3500])
