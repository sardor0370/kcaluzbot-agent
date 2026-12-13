"""Kunlik video: juftlik tanlash -> 3D sahna -> render -> ovoz -> MP4."""
import asyncio, datetime, itertools, json, pathlib, random, re, subprocess, sys
from common import ROOT, load_state

AG = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "out"
VOICE = "uz-UZ-MadinaNeural"
COLORS = ("#ff8a3d", "#b8ff3d")

# Rang palitralari: har kuni boshqasi (ketma-ket ikki kun bir xil chiqmaydi)
PALETTES = [
    {"a": "#b8ff3d", "b": "#ff8a3d", "bg0": "#060a10", "bg1": "#10202a"},   # lime (asosiy)
    {"a": "#3dd8ff", "b": "#ff5fa2", "bg0": "#050912", "bg1": "#0e1e33"},   # havorang
    {"a": "#c084ff", "b": "#ffd23d", "bg0": "#0a0614", "bg1": "#1d1236"},   # binafsha
    {"a": "#ff6a4d", "b": "#ffd23d", "bg0": "#120707", "bg1": "#2a1010"},   # qizil-marjon
    {"a": "#ffc83d", "b": "#3dffb0", "bg0": "#0d0a04", "bg1": "#2a2009"},   # oltin
]


def pick_palette(day):
    return PALETTES[(datetime.date.fromisoformat(day).toordinal() * 3) % len(PALETTES)]


def _rgb(h):
    return ",".join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5))


def apply_palette(html, pal):
    base = PALETTES[0]
    if pal is base:
        return html
    for old, new in (("#b8ff3d", pal["a"]), ("#ff8a3d", pal["b"]), ("#060a10", pal["bg0"]), ("#10202a", pal["bg1"])):
        html = html.replace(old, new)
    for old, new in (("184,255,61", _rgb(pal["a"])), ("255,138,61", _rgb(pal["b"])), ("6,10,16", _rgb(pal["bg0"]))):
        html = html.replace(old, new)
    return html


def pick_pair(day):
    foods = json.loads((AG / "foods.json").read_text())
    recent = {tuple(sorted(p)) for p in load_state().get("history", [])[-14:]}
    pairs = [(a, b) for a, b in itertools.combinations(foods, 2)
             if abs(a["kcal"] - b["kcal"]) >= 60 and tuple(sorted((a["name"], b["name"]))) not in recent]
    rnd = random.Random(day)               # bir kunda har doim bir xil juftlik
    a, b = rnd.choice(pairs)
    return (a, b) if rnd.random() < .5 else (b, a)


def build_data(a, b):
    w, l = (a, b) if a["kcal"] >= b["kcal"] else (b, a)
    diff = w["kcal"] - l["kcal"]
    hook = f"{a['name']} yoki *{b['name']}?*"
    cap = [
        (0.6, 3.0, f"{a['name']} yoki {b['name']}?"),
        (3.0, 5.8, f"{a['name']}: taxminan {a['kcal']} kcal"),
        (5.8, 8.8, f"{b['name']}: taxminan {b['kcal']} kcal"),
        (9.0, 12.0, f"{w['name']} {diff} kcal ko'proq!"),
        (12.2, 13.4, "Porsiya hajmi muhim"),
    ]
    return {
        "hook": hook, "hookSize": 112 if len(hook) <= 18 else 92,
        "sub": f"{a['name']} {a['portion']} · {b['name']} {b['portion']}",
        "a": {"name": a["name"], "kcal": a["kcal"], "color": COLORS[0]},
        "b": {"name": b["name"], "kcal": b["kcal"], "color": COLORS[1]},
        "chip": f"Farq: {diff} kcal",
        "ctaTitle": "Ovqatingni *rasmga ol*", "ctaSub": "Kaloriyasini bot o'zi hisoblaydi", "ctaPill": "@KcalUzbot",
        "duration": 16,
        "captions": [{"t0": x, "t1": y, "text": t} for x, y, t in cap],
        "voice": [(t0, t) for t0, _, t in cap] + [(13.6, "Ovqatingni rasmga ol, kaloriyasini bot hisoblaydi")],
    }


def run(cmd):
    print("$", " ".join(map(str, cmd)))
    subprocess.run(cmd, check=True)


def render(scene, dest, stills=None):
    cmd = [sys.executable, str(AG / "render_video.py"), str(scene), str(dest), "--width", "1080", "--height", "1920"]
    if stills:
        cmd += ["--stills", stills]
    run(cmd)


def clean(t):
    return t.replace("\u2018", "'").replace("\u2019", "'").replace("\u02bb", "'").replace("\u02bc", "'")


async def _tts(texts):
    import edge_tts
    files = []
    for i, text in enumerate(texts):
        f = OUT / f"v{i}.mp3"
        await edge_tts.Communicate(clean(text), VOICE, rate="+8%").save(str(f))
        files.append(f)
    return files


def synth(texts):
    """Har bir gap uchun ovoz fayli. Ovoz xizmati ishlamasa None (video ovozsiz chiqadi)."""
    OUT.mkdir(exist_ok=True)
    try:
        return asyncio.run(_tts(texts))
    except Exception as e:
        print("Ovoz yasalmadi (video ovozsiz chiqadi):", e)
        return None


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


def mux(video, tracks, final, total):
    """tracks = [(boshlanish_soniyasi, mp3_fayl)]. Ovoz bo'lmasa ham jim audio trek qo'shiladi (Instagram talabi)."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video)]
    if tracks:
        for _, f in tracks:
            cmd += ["-i", str(f)]
        parts = [f"[{i+1}:a]adelay={int(t0*1000)}|{int(t0*1000)}[a{i}]" for i, (t0, _) in enumerate(tracks)]
        mix = "".join(f"[a{i}]" for i in range(len(tracks)))
        fc = ";".join(parts) + f";{mix}amix=inputs={len(tracks)}:normalize=0,apad[aout]"
        cmd += ["-filter_complex", fc, "-map", "0:v", "-map", "[aout]"]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", str(total), "-movflags", "+faststart", str(final)]
    run(cmd)


# ---------- ssenariy (scripts.json) shabloni ----------
CTA_TEXT = "Ovqatingni rasmga ol, kaloriyasini bot hisoblaydi"


def pick_script(day):
    scripts = json.loads((AG / "scripts.json").read_text())
    st = load_state()
    pos = st.get("script_pos", 0) % len(scripts)
    return pos, scripts[pos]


def build_fact(script, files):
    """Vaqt jadvali ovoz uzunligidan tuziladi: gap tugamasdan keyingisi boshlanmaydi."""
    texts = [script["hook"]] + script["lines"] + [CTA_TEXT]
    if files:
        durs = [duration(f) for f in files]
    else:
        durs = [max(1.8, len(clean(t)) * 0.075 + 0.6) for t in texts]
    t, starts = 0.5, []
    for i, d in enumerate(durs):
        starts.append(t)
        t += d + (0.35 if i < len(durs) - 2 else 0.6)
    n = len(script["lines"])
    cards = [{"t0": round(starts[1 + i], 2), "t1": round(starts[1 + i] + durs[1 + i] + .3, 2), "text": clean(script["lines"][i])} for i in range(n)]
    cta_t = starts[-1]
    total = min(45, round(cta_t + durs[-1] + 1.2, 1))
    hook = clean(script["hook"])
    size = 100 if len(hook) <= 30 else 88 if len(hook) <= 45 else 78
    typ = script.get("type", "fact")
    if typ == "counter" and not script.get("big"):
        typ = "tips"
    if typ == "rank" and len(script.get("items", [])) != n:
        typ = "fact"
    data = {"layout": typ, "verdict": script.get("verdict", "mif"), "items": script.get("items", []),
            "hook": hook, "hookSize": size, "big": script["big"], "unit": script.get("unit", "kcal"), "bigLabel": "Maslahat",
            "cards": cards, "revealT": cards[0]["t0"], "ctaT": round(cta_t, 2),
            "ctaTitle": "Ovqatingni *rasmga ol*", "ctaSub": "Kaloriyasini bot o'zi hisoblaydi", "ctaPill": "@KcalUzbot",
            "duration": total}
    return data, [(round(s, 2), f) for s, f in zip(starts, files)] if files else [], total


def make_scene(data, template="compare.html", pal=None):
    html = (AG / template).read_text()
    js = "const DATA = " + json.dumps({k: v for k, v in data.items() if k != "voice"}, ensure_ascii=False) + ";"
    html = re.sub(r"/\*DATA_START\*/.*?/\*DATA_END\*/", lambda m: "/*DATA_START*/\n" + js + "\n/*DATA_END*/", html, flags=re.S)
    html = apply_palette(html, pal or PALETTES[0])
    OUT.mkdir(exist_ok=True)
    p = AG / "_scene.html"
    p.write_text(html)
    return p


def make(day=None, stills=None, kind=None):
    """Qaytaradi: (meta, video). meta = {kind, title, caption, ...}"""
    day = day or datetime.date.today().isoformat()
    ordinal = datetime.date.fromisoformat(day).toordinal()
    kind = kind or ("compare" if ordinal % 5 == 0 else "script")   # har 5-kun taqqoslash, qolgan kunlar ssenariy
    raw, final = OUT / "raw.mp4", OUT / "video.mp4"
    if kind == "script":
        pos, sc = pick_script(day)
        files = None if stills else synth([sc["hook"]] + sc["lines"] + [CTA_TEXT])
        data, tracks, total = build_fact(sc, files)
        tpl = "fact.html" if data["layout"] == "fact" else "reel.html"
        scene = make_scene(data, tpl, pick_palette(day))
        meta = {"kind": "script", "title": clean(sc["hook"]), "caption": clean(sc["caption"]) + "\n\n" + sc["tags"], "script_pos": pos}
    else:
        a, b = pick_pair(day)
        data = build_data(a, b)
        scene = make_scene(data, "compare.html", pick_palette(day))
        files = None if stills else synth([t for _, t in data["voice"]])
        tracks = [(t0, f) for (t0, _), f in zip(data["voice"], files)] if files else []
        total = 16
        meta = {"kind": "compare", "title": data["hook"].replace("*", ""), "a": a["name"], "b": b["name"], "data": data}
    if stills:
        render(scene, OUT / "stills", stills)
        return meta, None
    render(scene, raw)
    mux(raw, tracks, final, total)
    return meta, final


if __name__ == "__main__":
    kind = sys.argv[2] if len(sys.argv) > 2 else None
    meta, f = make(stills=sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None, kind=kind)
    print(meta["title"], f)
