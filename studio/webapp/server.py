"""Local AI Studio - desktop app server.

A small web server that runs ONLY on this laptop (127.0.0.1). It serves the app
window and calls the existing studio engine (Ollama/ComfyUI/voice). No framework,
no external dependencies - just Python's standard library, so it always works.
"""
import json
import mimetypes
import os
import re
import sys
import threading
import time
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
sys.path.insert(0, str(STUDIO))

import common as c          # noqa: E402
import providers            # noqa: E402

STATIC = HERE / "static"
HOST = "127.0.0.1"

# background jobs: id -> {status, progress, result, error}
JOBS = {}
LAST_PING = [time.time()]


def job_new():
    jid = uuid.uuid4().hex[:12]
    JOBS[jid] = {"status": "running", "progress": "", "result": None, "error": None, "started": time.time()}
    return jid


def run_bg(fn):
    jid = job_new()

    def worker():
        try:
            JOBS[jid]["result"] = fn(lambda msg: JOBS[jid].update(progress=msg))
            JOBS[jid]["status"] = "done"
        except Exception as e:
            JOBS[jid]["error"] = str(e)
            JOBS[jid]["status"] = "error"
            traceback.print_exc()
    threading.Thread(target=worker, daemon=True).start()
    return jid


# ------------------------------------------------------------------ engine helpers
def do_status():
    s = c.settings()
    try:
        eng = providers.current()
        engine = {"name": eng["label"], "running": providers.alive(eng)}
    except Exception as e:
        engine = {"name": "?", "running": False, "error": str(e)}
    try:
        import sysinfo
        sp = sysinfo.specs()
        tier = sysinfo.tier(sp)[0]
        hw = {"cpu": sp["cpu"], "ram_gb": sp["ram_gb"], "gpu": sp["gpu"], "vram_gb": sp["vram_gb"], "tier": tier}
    except Exception:
        hw = {}
    model = s.get("chat_model") if s.get("engine", "ollama") == "ollama" else s.get("engine_model", "auto")
    return {"engine": engine, "model": model, "comfy": c.Comfy().alive(),
            "offline": False, "outputs": str(c.OUTPUTS), "hardware": hw}


def do_models():
    try:
        return {"models": [m for m in providers.models() if not c.is_cloud_model(m)]}
    except Exception as e:
        return {"models": [], "error": str(e)}


def do_chat(body):
    messages = body.get("messages", [])
    model = body.get("model") or None
    # non-streaming for simplicity and reliability
    reply = providers.chat(messages, model=model, stream=False)
    return {"reply": reply}


def do_improve(body):
    text = (body.get("prompt") or "").strip()
    if not text:
        return {"prompt": ""}
    kind = body.get("kind", "image")
    if not c.ollama_ok():
        return {"prompt": text, "note": "Start Ollama to improve prompts."}
    if kind == "video":
        ask = ("Rewrite this into one vivid VIDEO prompt: subject, natural motion, camera move, lighting, "
               "cinematic quality words; keep hands and limbs natural. Reply with the prompt only.\nShot: " + text)
    else:
        ask = ("Rewrite this into one detailed IMAGE prompt: subject, setting, lighting, camera/lens, style, "
               "quality words. Reply with the prompt only, no quotes.\nIdea: " + text)
    try:
        out = c.llm(ask, stream=False).strip().strip('"')
        return {"prompt": out or text}
    except Exception as e:
        return {"prompt": text, "note": str(e)}


def _serve_path(p):
    """Turn an output file path into a URL the app can load."""
    p = Path(p)
    try:
        rel = p.relative_to(c.OUTPUTS)
        return "/outputs/" + str(rel).replace("\\", "/")
    except ValueError:
        return None


IMG_STEPS = {"draft": 18, "standard": 30, "best": 42}


def do_image(body, progress):
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        raise RuntimeError("Please describe the picture.")
    count = max(1, min(8, int(body.get("count", 1))))
    aspect = body.get("aspect", "square")
    improve = body.get("improve", True)
    steps = IMG_STEPS.get(body.get("quality", "standard"), 30)
    comfy = c.Comfy()
    progress("Starting image engine (first time can take a minute)...")
    if not comfy.ensure():
        raise RuntimeError("ComfyUI did not start. Check LocalAI\\comfyui-log.txt")
    if improve and c.ollama_ok():
        progress("Improving your prompt...")
        import image_tools
        try:
            prompt = image_tools.improve_prompt(prompt)
        except Exception:
            pass
    ckpts = comfy.checkpoints()
    if not ckpts:
        raise RuntimeError("No image model installed. Use the menu > AI Catalog to add SDXL or SD 1.5.")
    ckpt = ckpts[0]
    w, h = c.image_size(ckpt, aspect)
    d = c.new_output_dir("images", prompt)
    (d / "prompt.txt").write_text(prompt, encoding="utf-8")
    urls = []
    for i in range(count):
        progress(f"Making picture {i + 1} of {count} (quality: {body.get('quality','standard')})...")
        files = comfy.run(c.image_workflow(ckpt, prompt, width=w, height=h, steps=steps), d)
        for f in files:
            u = _serve_path(f)
            if u:
                urls.append(u)
    return {"images": urls, "prompt": prompt, "folder": str(d)}


def _decode_dataurl(dataurl, dest):
    import base64
    m = re.match(r"data:image/[^;]+;base64,(.*)", dataurl or "", re.S)
    if not m:
        raise RuntimeError("No picture provided.")
    dest.write_bytes(base64.b64decode(m.group(1)))
    return dest


def do_upscale(body, progress):
    d = c.new_output_dir("images", "upscaled")
    src = _decode_dataurl(body.get("image"), d / "input.png")
    progress("AI upscaling 4x (sharper)...")
    out_dir = c.ai_upscale_files([src], d / "out")
    files = sorted(out_dir.glob("*.png"))
    return {"images": [_serve_path(f) for f in files if _serve_path(f)]}


def do_edit(body, progress):
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        raise RuntimeError("Describe how the result should look.")
    strength = max(0.1, min(0.9, float(body.get("strength", 0.5))))
    comfy = c.Comfy()
    progress("Starting image engine...")
    if not comfy.ensure():
        raise RuntimeError("ComfyUI did not start.")
    ckpts = comfy.checkpoints()
    if not ckpts:
        raise RuntimeError("No image model installed.")
    ckpt = ckpts[0]
    d = c.new_output_dir("images", "edit")
    src = _decode_dataurl(body.get("image"), d / "input.png")
    from PIL import Image
    with Image.open(src) as im:
        aspect = "square" if abs(im.width - im.height) < 0.15 * im.width else ("wide" if im.width > im.height else "tall")
    w, h = c.image_size(ckpt, aspect)
    name = comfy.upload(src)
    progress("Re-drawing the picture...")
    files = comfy.run(c.image_workflow(ckpt, prompt, width=w, height=h, denoise=strength, input_image=name, steps=30), d)
    return {"images": [_serve_path(f) for f in files if _serve_path(f)]}


def do_removebg(body, progress):
    try:
        from rembg import remove
    except ImportError:
        raise RuntimeError("Background remover not installed. Menu > AI Catalog > Image editing pack.")
    from PIL import Image
    d = c.new_output_dir("images", "nobg")
    src = _decode_dataurl(body.get("image"), d / "input.png")
    progress("Removing background...")
    out = d / "nobg.png"
    with Image.open(src) as im:
        remove(im).save(out)
    return {"images": [_serve_path(out)]}


def do_tts(body, progress):
    text = (body.get("text") or "").strip()
    if not text:
        raise RuntimeError("Type some text to speak.")
    voice = body.get("voice") or None
    speed = float(body.get("speed", 1.0))
    progress("Generating voice...")
    d = c.new_output_dir("voice", text[:30])
    wav = d / "speech.wav"
    c.tts(text, wav, voice, speed)
    out = wav
    try:
        mp3 = d / "speech.mp3"
        c.ffmpeg(["-i", wav, "-c:a", "libmp3lame", "-q:a", "2", mp3])
        out = mp3
    except Exception:
        pass
    return {"audio": _serve_path(out), "folder": str(d)}


VID_STEPS = {"fast": 16, "standard": 24, "best": 30}


def do_video(body, progress):
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        raise RuntimeError("Describe the shot.")
    seconds = int(body.get("seconds", 5))
    quality = body.get("quality", "1080p")
    aspect = body.get("aspect", "wide")
    steps = VID_STEPS.get(body.get("level", "standard"), 24)
    smooth = bool(body.get("smooth", False))
    # auto-enhance the prompt for clearer motion and quality
    if body.get("enhance", True) and c.ollama_ok():
        progress("Improving the shot description...")
        try:
            prompt = c.llm(
                "Rewrite this as one vivid video-generation prompt with clear subject, smooth natural motion, "
                "camera move, lighting and cinematic quality words. Keep hands and limbs natural. "
                "Reply with the prompt only.\nShot: " + prompt, stream=False).strip().strip('"') or prompt
        except Exception:
            pass
    import math
    parts = max(1, math.ceil(seconds / 5))
    shots = [prompt] + [f"{prompt}. The motion continues smoothly from the previous moment." for _ in range(parts - 1)]
    d = c.new_output_dir("videos", prompt)
    start_img = None
    if body.get("image"):
        start_img = _decode_dataurl(body["image"], d / "start.png")
    progress("Starting video engine - each 5s part can take several minutes...")
    out = c.make_continuous_video(shots, d / "clip.mp4", quality, aspect, start_image=start_img,
                                  max_seconds=seconds, work_dir=d / "parts", steps=steps, smooth=smooth)
    return {"video": _serve_path(out), "folder": str(d)}


def _decode_media(dataurl, dest):
    import base64
    m = re.match(r"data:[^;]+;base64,(.*)", dataurl or "", re.S)
    if not m:
        raise RuntimeError("No file provided.")
    dest.write_bytes(base64.b64decode(m.group(1)))
    return dest


def do_videoedit(body, progress):
    action = body.get("action")
    d = c.new_output_dir("edits", action or "edit")
    src = _decode_media(body.get("video"), d / "input.mp4")
    out = d / f"{action}.mp4"
    if action == "trim":
        a = float(body.get("start", 0)); b = float(body.get("end", 5))
        progress("Trimming...")
        c.ffmpeg(["-ss", a, "-to", b, "-i", src, "-c:v", "libx264", "-crf", "18", "-c:a", "aac", out])
    elif action == "speed":
        sp = max(0.25, min(4.0, float(body.get("speed", 2))))
        progress("Changing speed...")
        af = ["-af", f"atempo={min(2.0,max(0.5,sp))}"] if c.has_audio(src) else ["-an"]
        c.ffmpeg(["-i", src, "-vf", f"setpts=PTS/{sp}"] + af + ["-c:v", "libx264", "-crf", "18", out])
    elif action == "upscale":
        progress("Upscaling to 1080p...")
        tall = bool(body.get("tall"))
        w, h = (1080, 1920) if tall else (1920, 1080)
        c.ffmpeg(["-i", src, "-vf", f"scale={w}:{h}:flags=lanczos:force_original_aspect_ratio=decrease,"
                  f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,unsharp=5:5:0.6", "-c:v", "libx264", "-crf", "18",
                  "-c:a", "copy", out])
    elif action == "music":
        music = _decode_media(body.get("audio"), d / "music_in")
        vol = float(body.get("volume", 0.2))
        progress("Adding music...")
        keep = c.has_audio(src)
        if keep:
            fc = f"[1:a]volume={vol},aloop=loop=-1:size=2e9[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]"
        else:
            fc = f"[1:a]volume={vol},aloop=loop=-1:size=2e9,apad[a]"
        c.ffmpeg(["-i", src, "-i", music, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                  "-c:v", "copy", "-c:a", "aac", "-shortest", out])
    elif action == "captions":
        if not c.whisper_installed():
            raise RuntimeError("Captions need the Voice pack (speech-to-text). Menu > AI Catalog.")
        import captions
        progress("Listening and writing captions...")
        import re as _re
        import subprocess
        res = subprocess.run([c.ffmpeg_exe(), "-hide_banner", "-i", str(src)], capture_output=True, text=True)
        mm = _re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", res.stderr)
        w, h = (int(mm.group(1)), int(mm.group(2))) if mm else (1920, 1080)
        words = captions.words_from_audio(src)
        ass = captions.write_ass(words, d / "captions.ass", w, h)
        c.burn_subtitles(src, ass, out)
    else:
        raise RuntimeError("Unknown edit action.")
    return {"video": _serve_path(out), "folder": str(d)}


def do_voices():
    try:
        has = c.kokoro_installed()
    except Exception:
        has = False
    voices = [{"id": k, "name": v} for k, v in c.KOKORO_VOICES.items()] if has else []
    return {"voices": voices, "kokoro": has}


def do_get_settings():
    s = c.settings()
    try:
        models = [m for m in providers.models() if not c.is_cloud_model(m)]
    except Exception:
        models = []
    return {"chat_model": s.get("chat_model"), "engine": s.get("engine", "ollama"),
            "voice": s.get("voice"), "voice_speed": s.get("voice_speed", 1.0), "models": models,
            "voices": do_voices()["voices"]}


def do_set_settings(body):
    for k in ("chat_model", "voice"):
        if body.get(k):
            c.save_setting(k, body[k])
    if "voice_speed" in body:
        c.save_setting("voice_speed", float(body["voice_speed"]))
    return {"ok": True}


STORY_WRITER = ("You are a skilled creative writer. Write vivid, original stories with a strong opening, "
                "clear structure, natural dialogue and a satisfying ending. Put a title on the first line.")


def do_story(body, progress):
    idea = (body.get("idea") or "a surprising original story").strip()
    genre = (body.get("genre") or "adventure").strip()
    words = {"short": 500, "medium": 1200, "long": 2500}.get(body.get("length", "short"), 500)
    progress("Writing the story...")
    text = c.llm(f"Write a {genre} story, about {words} words. Idea: {idea}", STORY_WRITER, stream=False)
    d = c.new_output_dir("stories", idea)
    (d / "story.md").write_text(text, encoding="utf-8")
    return {"text": text, "folder": str(d)}


def do_music(body, progress):
    prompt = (body.get("prompt") or "calm cinematic piano").strip()
    seconds = max(5, min(120, int(body.get("seconds", 30))))
    d = c.new_output_dir("music", prompt)
    piece = d / "piece.wav"
    gen = min(seconds, 30)
    progress(f"Composing {gen}s of music (first use loads the model)...")
    ok = c.run_worker("audio-venv", "music_worker.py",
                      {"prompt": prompt, "seconds": gen, "size": body.get("size", "small"), "out": str(piece)})
    if not ok:
        raise RuntimeError("Music pack not installed. Menu > AI Catalog > Music & sound effects pack.")
    out = d / "music.wav"
    if seconds > gen and piece.exists():
        import audio_tools
        audio_tools._loop(piece, out, seconds)
    else:
        piece.replace(out)
    return {"audio": _serve_path(out), "folder": str(d)}


# ------------------------------------------------------------------ HTTP
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, data, ctype="application/json"):
        if isinstance(data, (dict, list)):
            data = json.dumps(data).encode("utf-8")
        elif isinstance(data, str):
            data = data.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        if path == "/":
            path = "/index.html"
        if path.startswith("/api/"):
            return self._api_get(path)
        if path.startswith("/outputs/"):
            return self._serve_output(path[len("/outputs/"):])
        # static files
        rel = path.lstrip("/")
        f = (STATIC / rel).resolve()
        if STATIC in f.parents and f.is_file():
            ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
            return self._send(200, f.read_bytes(), ctype)
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        path = unquote(urlparse(self.path).path)
        body = self._body()
        try:
            if path == "/api/chat":
                return self._send(200, do_chat(body))
            if path == "/api/improve":
                return self._send(200, do_improve(body))
            if path == "/api/image":
                return self._send(200, {"job": run_bg(lambda prog: do_image(body, prog))})
            if path == "/api/tts":
                return self._send(200, {"job": run_bg(lambda prog: do_tts(body, prog))})
            if path == "/api/video":
                return self._send(200, {"job": run_bg(lambda prog: do_video(body, prog))})
            if path == "/api/settings":
                return self._send(200, do_set_settings(body))
            if path == "/api/upscale":
                return self._send(200, {"job": run_bg(lambda prog: do_upscale(body, prog))})
            if path == "/api/edit":
                return self._send(200, {"job": run_bg(lambda prog: do_edit(body, prog))})
            if path == "/api/removebg":
                return self._send(200, {"job": run_bg(lambda prog: do_removebg(body, prog))})
            if path == "/api/videoedit":
                return self._send(200, {"job": run_bg(lambda prog: do_videoedit(body, prog))})
            if path == "/api/story":
                return self._send(200, {"job": run_bg(lambda prog: do_story(body, prog))})
            if path == "/api/music":
                return self._send(200, {"job": run_bg(lambda prog: do_music(body, prog))})
            return self._send(404, {"error": "unknown endpoint"})
        except Exception as e:
            return self._send(200, {"error": str(e)})

    def _api_get(self, path):
        if path == "/api/ping":
            LAST_PING[0] = time.time()
            return self._send(200, {"ok": True})
        if path == "/api/status":
            return self._send(200, do_status())
        if path == "/api/stop":
            try:
                c.stop_comfy()
            except Exception:
                pass
            for j in JOBS.values():
                if j["status"] == "running":
                    j["status"] = "error"; j["error"] = "Stopped by you."
            return self._send(200, {"ok": True})
        if path == "/api/open-outputs":
            try:
                c.OUTPUTS.mkdir(parents=True, exist_ok=True)
                if sys.platform.startswith("win"):
                    os.startfile(str(c.OUTPUTS))  # noqa
                return self._send(200, {"ok": True})
            except Exception as e:
                return self._send(200, {"error": str(e)})
        if path == "/api/models":
            return self._send(200, do_models())
        if path == "/api/voices":
            return self._send(200, do_voices())
        if path == "/api/settings":
            return self._send(200, do_get_settings())
        m = re.match(r"/api/job/([a-f0-9]+)$", path)
        if m:
            j = JOBS.get(m.group(1))
            if not j:
                return self._send(404, {"error": "no such job"})
            return self._send(200, {"status": j["status"], "progress": j["progress"],
                                    "result": j["result"], "error": j["error"]})
        return self._send(404, {"error": "unknown endpoint"})

    def _serve_output(self, rel):
        f = (c.OUTPUTS / unquote(rel)).resolve()
        if c.OUTPUTS in f.parents and f.is_file():
            ctype = mimetypes.guess_type(str(f))[0] or "application/octet-stream"
            return self._send(200, f.read_bytes(), ctype)
        return self._send(404, {"error": "not found"})


def find_port(start=8777):
    import socket
    for port in range(start, start + 40):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((HOST, port)) != 0:
                return port
    return start


def main():
    # log uncaught errors to a file (there is no console in app mode)
    try:
        logf = open(c.ROOT / "app-log.txt", "a", encoding="utf-8")
        sys.stderr = logf
    except Exception:
        pass
    port = int(os.environ.get("LOCALAI_APP_PORT") or find_port())
    httpd = ThreadingHTTPServer((HOST, port), Handler)
    # quit automatically when the window is closed (no more pings)
    def watchdog():
        time.sleep(20)  # grace for first load
        while True:
            time.sleep(5)
            if "--no-browser" not in sys.argv and time.time() - LAST_PING[0] > 30:
                os._exit(0)
    threading.Thread(target=watchdog, daemon=True).start()
    url = f"http://{HOST}:{port}/"
    print(f"Local AI Studio app running at {url}")
    print("Keep this window open while using the app. Close it to quit.")
    if "--no-browser" not in sys.argv:
        _open_window(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


def _open_window(url):
    """Open in an app-style window (Edge/Chrome --app), else the default browser."""
    import shutil
    import subprocess
    if sys.platform.startswith("win"):
        for exe in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                    shutil.which("chrome"), shutil.which("msedge")):
            if exe and Path(exe).exists():
                try:
                    subprocess.Popen([exe, f"--app={url}", "--new-window"])
                    return
                except Exception:
                    pass
        os.startfile(url)  # noqa
    else:
        import webbrowser
        webbrowser.open(url)


if __name__ == "__main__":
    main()
