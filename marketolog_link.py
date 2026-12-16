"""
Video agent uchun adapter. Shu faylni video agent papkasiga qo'ying.

Video agent kodida eski senariy o'rniga:

    from marketolog_link import get_today_script
    script = get_today_script()
    hook, scenes, voice = script["hook"], script["sahnalar"], script["matn_ovoz"]
    caption = script["caption"] + "\n" + " ".join(script["hashtaglar"])
"""
import json, os, datetime as dt

# Marketolog va video agent bir serverda bo'lsa, shu papka umumiy bo'ladi
SCRIPTS_DIR = os.getenv("MARKETOLOG_SCRIPTS", "scripts")

# Marketolog ishlamay qolsa, video agent to'xtab qolmasligi uchun zaxira
FALLBACK = {
    "format": "zaxira",
    "hook": "Buni yesangiz semirmaysiz!",
    "hook_style": "shok",
    "sahnalar": ["Ovqat rasmi", "Kaloriya natijasi", "Botga chaqiruv"],
    "matn_ovoz": "Ovqat rasmini tashla, kaloriyasini bil.",
    "caption": "Rasm tashla, kaloriyasini bil!",
    "hashtaglar": ["#fitme", "#kaloriya", "#ozish"],
    "cta": "Rasm tashla, botda bil",
}


def get_today_script():
    path = os.path.join(SCRIPTS_DIR, f"{dt.date.today()}.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return FALLBACK


def mark_published(script, views):
    """Video ko'rishlari ma'lum bo'lgach chaqiring (masalan, joylangandan 24 soat keyin).
    script = get_today_script() natijasi, views = reel ko'rishlari soni.
    Marketolog shu orqali qaysi format va hook uslubi yaxshi ishlashini o'rganadi."""
    state_path = os.getenv("MARKETOLOG_STATE", "marketolog_state.json")
    try:
        s = json.load(open(state_path, encoding="utf-8"))
    except FileNotFoundError:
        s = {"history": [], "format_views": {}, "hook_stats": {}}
    fmt = script.get("format", "noma'lum")
    s.setdefault("format_views", {})[fmt] = s["format_views"].get(fmt, 0) + views
    style = script.get("hook_style")
    if style:
        h = s.setdefault("hook_stats", {}).setdefault(style, {"views": 0, "n": 0})
        h["views"] += views
        h["n"] += 1
    json.dump(s, open(state_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
