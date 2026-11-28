import http.server
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

STUDIO = Path(__file__).resolve().parent
REPO_ROOT = STUDIO.parent
QR_JS = REPO_ROOT / "webapp" / "qr.js"
AUDIO = STUDIO / "master_audio.wav"
OUT_MP4 = STUDIO / "last-look-e84-short.mp4"
QA_SHEET = STUDIO / "qa_contact_sheet.png"

for extra in (STUDIO / ".tools", REPO_ROOT / ".build" / "web-tests"):
    if extra.exists() and str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import imageio_ffmpeg
from PIL import Image
from playwright.sync_api import sync_playwright

FPS = 30


def render_video():
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    timeline = json.loads((STUDIO / "voice_timeline.json").read_text(encoding="utf-8"))
    total_dur = float(timeline["total_duration"])
    expected_frames = int(total_dur * FPS) + (1 if (total_dur * FPS) % 1 > 0 else 0)
    print(f"Rendering {total_dur:.2f}s @ {FPS}fps ({expected_frames} frames)")

    ff_cmd = [
        ffmpeg_exe,
        "-y",
        "-loglevel", "warning",
        "-f", "image2pipe",
        "-vcodec", "png",
        "-framerate", str(FPS),
        "-i", "-",
        "-i", str(AUDIO),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "17",
        "-preset", "medium",
        "-profile:v", "high",
        "-level", "4.2",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
        "-ac", "2",
        "-shortest",
        "-movflags", "+faststart",
        str(OUT_MP4),
    ]
    ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    write_lock = threading.Lock()
    done_event = threading.Event()
    state = {"frames": 0, "bytes": 0, "error": None}
    t_start = time.time()

    static_files = {
        "/": (STUDIO / "studio.html", "text/html; charset=utf-8"),
        "/studio.html": (STUDIO / "studio.html", "text/html; charset=utf-8"),
        "/voice_timeline.json": (STUDIO / "voice_timeline.json", "application/json"),
        "/e84_board_cutout.png": (STUDIO / "e84_board_cutout.png", "image/png"),
        "/qr.js": (QR_JS, "application/javascript; charset=utf-8"),
    }

    class StudioHandler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            path = urlparse(self.path).path
            entry = static_files.get(path)
            if not entry or not entry[0].exists():
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            data = entry[0].read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", entry[1])
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            path = urlparse(self.path).path
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length > 0 else b""
            if path == "/frame":
                try:
                    with write_lock:
                        ff.stdin.write(body)
                        state["frames"] += 1
                        state["bytes"] += len(body)
                        n = state["frames"]
                    if n % 120 == 0 or n == expected_frames:
                        el = time.time() - t_start
                        rate = n / max(0.01, el)
                        print(f"  [{n}/{expected_frames}] {n / expected_frames * 100:5.1f}%  ({rate:.1f} fps, {el:.1f}s)", flush=True)
                    self.send_response(200)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                except Exception as exc:
                    state["error"] = str(exc)
                    self.send_response(500)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
            elif path == "/done":
                done_event.set()
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), StudioHandler)
    port = server.server_address[1]
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    try:
        with sync_playwright() as pw:
            launch_kwargs = {
                "headless": False if sys.platform == "win32" else True,
                "args": [
                    "--window-size=420,520",
                    "--window-position=40,40",
                    "--disable-background-timer-throttling",
                    "--disable-renderer-backgrounding",
                ],
            }
            if sys.platform == "win32":
                launch_kwargs["channel"] = "msedge"
            browser = pw.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 380, "height": 440})
            page.on("pageerror", lambda e: print("PAGE ERROR:", e, flush=True))
            page.goto(f"http://127.0.0.1:{port}/?render=1&fps={FPS}", wait_until="domcontentloaded")
            deadline = time.time() + 480
            while not done_event.is_set():
                if time.time() > deadline:
                    raise TimeoutError("Timed out waiting for studio render to finish")
                err = page.evaluate("window.__RENDER_ERROR || null")
                if err:
                    raise RuntimeError(f"Browser render error: {err}")
                time.sleep(0.25)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    ff.stdin.close()
    stderr_out = ff.stderr.read().decode("utf-8", errors="replace")
    ret = ff.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg failed ({ret}): {stderr_out}")
    if stderr_out.strip():
        print("ffmpeg warnings:", stderr_out.strip())

    el = time.time() - t_start
    sz_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"DONE -> {OUT_MP4} ({sz_mb:.2f} MB, {state['frames']} frames in {el:.1f}s)")


def build_qa_contact_sheet():
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    stamps = [
        ("01_hook_privacy",   4.72),
        ("02_problem_cards",  10.15),
        ("03_silicon_5pct",   17.10),
        ("04_qr_touchscreen", 22.85),
        ("05_capsense_ok",    25.15),
        ("06_desk_8x8_alert", 33.90),
        ("07_pcb_traces",     38.90),
        ("08_outro_lockup",   41.60),
    ]
    tmp_dir = STUDIO / "_qa_frames"
    tmp_dir.mkdir(exist_ok=True)
    thumbs = []
    tw, th = 360, 640
    try:
        for name, sec in stamps:
            out_png = tmp_dir / f"{name}.png"
            subprocess.run(
                [
                    ffmpeg_exe, "-y", "-loglevel", "error",
                    "-ss", f"{sec:.2f}", "-i", str(OUT_MP4),
                    "-frames:v", "1", str(out_png),
                ],
                check=True,
            )
            with Image.open(out_png) as im:
                thumbs.append(im.resize((tw, th), Image.Resampling.LANCZOS).copy())

        cols, rows = 4, 2
        pad = 12
        sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (16, 20, 28))
        for idx, im in enumerate(thumbs):
            r, c = divmod(idx, cols)
            sheet.paste(im, (pad + c * (tw + pad), pad + r * (th + pad)))
        sheet.save(QA_SHEET)
        print(f"Saved 8-frame QA contact sheet -> {QA_SHEET} ({sheet.size[0]}x{sheet.size[1]})")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    if "--qa-only" not in sys.argv:
        render_video()
    build_qa_contact_sheet()
