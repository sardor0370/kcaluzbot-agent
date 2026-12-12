#!/usr/bin/env python3
"""
render_video.py - HTML animatsiyani deterministik (kadrma-kadr) render qilib MP4 yasaydi.

Ishlash tamoni:
  1. HTML fayl lokal HTTP serverda ochiladi (ES modullar va lokal assetlar ishlashi uchun).
  2. Sahifa ikkita narsani e'lon qilishi shart:
        window.__DURATION   (soniya)      window.__FPS (ixtiyoriy, default 30)
        window.__renderFrame(t)           t soniyadagi kadrni chizadi (sof funksiya)
        window.__ready = true             shrift/model/texture yuklangach
  3. Har bir kadr uchun t = i / fps beriladi, screenshot olinadi va ffmpeg stdin ga yuboriladi.
     Real vaqt ishlatilmagani uchun kadr tushib qolmaydi, video har doim silliq chiqadi.

Misollar:
  python render_video.py scene.html out.mp4
  python render_video.py scene.html out.mp4 --width 3840 --height 2160 --fps 60
  python render_video.py scene.html out.mp4 --audio music.mp3
  python render_video.py scene.html part1.mp4 --start 0 --end 5        # bo'lak (keyin ffmpeg concat)
  python render_video.py scene.html previews/ --stills 0,1.5,3,6      # tekshirish uchun PNG kadrlar
"""
import argparse
import functools
import http.server
import json
import shutil
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit("Playwright topilmadi: pip install playwright && playwright install chromium")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def start_server(root: Path):
    handler = functools.partial(QuietHandler, directory=str(root))
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def build_ffmpeg_cmd(a, fps, out):
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
           "-f", "image2pipe", "-framerate", str(fps), "-i", "-"]
    if a.audio:
        cmd += ["-i", a.audio]
    vf = []
    if a.scale != 1:  # supersampling: katta o'lchamda chizib, lanczos bilan kichraytiramiz
        vf.append(f"scale={a.width}:{a.height}:flags=lanczos")
    vf.append("format=yuv420p")
    cmd += ["-vf", ",".join(vf), "-r", str(fps),
            "-c:v", "libx264", "-preset", a.preset, "-crf", str(a.crf),
            "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart"]
    if a.audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd.append(str(out))
    return cmd


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("html", help="Animatsiya HTML fayli")
    p.add_argument("out", help="Chiqish .mp4 fayli (yoki --stills bo'lsa papka)")
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--fps", type=float, default=None, help="Default: sahifadagi __FPS yoki 30")
    p.add_argument("--duration", type=float, default=None, help="Default: sahifadagi __DURATION")
    p.add_argument("--scale", type=float, default=1, help="Supersampling (2 = 2x o'lchamda chizib kichraytirish; eng toza chekka, sekinroq)")
    p.add_argument("--crf", type=int, default=16, help="Sifat: 14 (a'lo) .. 23 (kichik fayl). Default 16")
    p.add_argument("--preset", default="slow", help="x264 preset: ultrafast..veryslow. Default slow")
    p.add_argument("--start", type=float, default=0, help="Bo'lak boshlanishi (s). Uzun videoni qismlarga bo'lib render qilish uchun")
    p.add_argument("--end", type=float, default=None, help="Bo'lak oxiri (s). Default: video oxiri")
    p.add_argument("--audio", default=None, help="Musiqa/ovoz fayli (ixtiyoriy)")
    p.add_argument("--format", choices=["png", "jpeg"], default="png", help="Kadr formati (jpeg tezroq, png aniqroq)")
    p.add_argument("--stills", default=None, help="Vergul bilan vaqtlar (soniya): faqat shu kadrlarni PNG qilib saqlaydi")
    p.add_argument("--no-gpu-flags", action="store_true", help="Software WebGL flaglarini o'chirish")
    p.add_argument("--timeout", type=float, default=90, help="__ready kutish vaqti (s)")
    a = p.parse_args()

    html = Path(a.html).resolve()
    if not html.exists():
        sys.exit(f"Topilmadi: {html}")
    if not a.stills and not shutil.which("ffmpeg"):
        sys.exit("ffmpeg topilmadi. O'rnating: https://ffmpeg.org/download.html")

    httpd = start_server(html.parent)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/{html.name}?render=1"

    chrome_args = ["--hide-scrollbars", "--force-color-profile=srgb", "--font-render-hinting=none",
                   "--disable-lcd-text", "--autoplay-policy=no-user-gesture-required"]
    if not a.no_gpu_flags:
        # Serverda GPU bo'lmasa ham WebGL ishlashi uchun (SwiftShader)
        chrome_args += ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                        "--ignore-gpu-blocklist", "--enable-webgl"]

    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=chrome_args)
        ctx = browser.new_context(viewport={"width": a.width, "height": a.height},
                                  device_scale_factor=a.scale)
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(f"JS xato: {e}"))
        page.on("console", lambda m: print(f"  [console.{m.type}] {m.text}") if m.type in ("error", "warning") else None)
        page.on("requestfailed", lambda r: print(f"  [request failed] {r.url}"))
        page.goto(url, wait_until="load")
        try:
            page.wait_for_function("window.__ready === true", timeout=a.timeout * 1000)
        except Exception:
            browser.close()
            sys.exit("Xato: sahifa window.__ready = true qilmadi (yuklanish xatosi bo'lishi mumkin).\n" + "\n".join(errors))
        if not page.evaluate("typeof window.__renderFrame === 'function'"):
            browser.close()
            sys.exit("Xato: window.__renderFrame(t) funksiyasi e'lon qilinmagan.")

        fps = a.fps or page.evaluate("window.__FPS") or 30
        duration = a.duration or page.evaluate("window.__DURATION")
        if not duration:
            browser.close()
            sys.exit("Xato: window.__DURATION yo'q va --duration berilmagan.")

        def grab(t, fmt=None):
            fmt = fmt or a.format
            page.evaluate("t => window.__renderFrame(t)", t)
            # brauzer kadrni haqiqatan bo'yab bo'lishini kutamiz
            page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            kw = {"type": fmt}
            if fmt == "jpeg":
                kw["quality"] = 97
            return page.screenshot(**kw)

        # ---- Faqat tekshiruv kadrlari ----
        if a.stills:
            outdir = Path(a.out)
            outdir.mkdir(parents=True, exist_ok=True)
            for tok in a.stills.split(","):
                t = float(tok)
                (outdir / f"still_{t:07.3f}.png").write_bytes(grab(t, "png"))
                print(f"saqlandi: still_{t:07.3f}.png")
            browser.close()
            if errors:
                print("\n".join(errors))
            return

        # ---- To'liq video ----
        first = int(round(a.start * fps))
        last = int(round((a.end if a.end is not None else duration) * fps))
        total = last - first
        if total <= 0:
            browser.close()
            sys.exit("Xato: --start/--end oralig'i bo'sh.")
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        print(f"Render: {a.width}x{a.height} @ {fps}fps, [{first / fps:.2f}s..{last / fps:.2f}s] = {total} kadr, crf={a.crf}, preset={a.preset}")
        ff = subprocess.Popen(build_ffmpeg_cmd(a, fps, out), stdin=subprocess.PIPE)
        t0 = time.time()
        try:
            for i in range(total):
                ff.stdin.write(grab((first + i) / fps))
                if i % max(1, int(fps)) == 0 or i == total - 1:
                    el = time.time() - t0
                    eta = el / (i + 1) * (total - i - 1)
                    print(f"  kadr {i + 1}/{total}  ({(i + 1) / total * 100:5.1f}%)  qolgan ~{eta:5.0f}s", flush=True)
            ff.stdin.close()
            rc = ff.wait()
        except BrokenPipeError:
            rc = ff.wait()
        browser.close()

    if rc != 0:
        sys.exit("ffmpeg xato bilan tugadi.")
    if errors:
        print("Ogohlantirish (render paytida JS xatolar):\n" + "\n".join(errors))

    if shutil.which("ffprobe"):
        info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                               "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_frames,duration",
                               "-of", "json", str(out)], capture_output=True, text=True)
        try:
            s = json.loads(info.stdout)["streams"][0]
            print(f"\nTayyor: {out}  [{s['codec_name']} {s['width']}x{s['height']} {s['r_frame_rate']} "
                  f"{s.get('nb_frames', '?')} kadr {float(s['duration']):.2f}s, {out.stat().st_size / 1e6:.1f} MB]")
        except Exception:
            print(f"\nTayyor: {out}")
    else:
        print(f"\nTayyor: {out}")


if __name__ == "__main__":
    main()
