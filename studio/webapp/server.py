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
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

# On Windows, this app runs under pythonw (no console). Any child process that is a
# console program (ffmpeg, nvidia-smi, ComfyUI, pip, git, a worker...) would otherwise
# pop a blank terminal window. Patch subprocess.Popen once so EVERY child this process
# spawns gets CREATE_NO_WINDOW - no stray terminals, from any module, ever.
if sys.platform.startswith("win"):
    import subprocess as _subprocess
    _CREATE_NO_WINDOW = 0x08000000
    _OrigPopen = _subprocess.Popen

    class _NoWindowPopen(_OrigPopen):
        def __init__(self, *args, **kwargs):
            flags = kwargs.get("creationflags", 0)
            # don't add it when a new console was explicitly requested
            if not (flags & 0x00000010):  # CREATE_NEW_CONSOLE
                kwargs["creationflags"] = flags | _CREATE_NO_WINDOW
            super().__init__(*args, **kwargs)

    _subprocess.Popen = _NoWindowPopen  # subprocess.run/call/check_output all go through this

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
sys.path.insert(0, str(STUDIO))

import common as c
import modules_fw          # noqa: E402
import module_apps         # noqa: E402
import movie as mv          # noqa: E402
import providers            # noqa: E402

STATIC = HERE / "static"
HOST = "127.0.0.1"

# background jobs: id -> {status, progress, result, error}
JOBS = {}
LAST_PING = [None]  # set on first /api/ping; watchdog won't quit until the page has pinged once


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
    # mode: normal / fast (LCM) / detail (hi-res fix). All run locally.
    mode = body.get("mode", "normal")
    img_lora = None; img_sampler = "dpmpp_2m"; img_sched = "karras"; img_cfg = 7.0; img_hires = 0.0
    seed = body.get("seed")
    seed = int(seed) if str(seed).strip() not in ("", "None", "null") else None
    # character / style consistency: prepend saved description and lock its seed
    ch = None
    if body.get("character"):
        ch = next((x for x in _load_chars() if x["id"] == body["character"]), None)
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
    good, bad = c.valid_checkpoints(comfy)
    if not good:
        if bad:
            raise RuntimeError("Your image model looks incomplete (a download didn't finish): " + ", ".join(bad)
                               + ". Re-run setup to finish it, or add SD 1.5 from AI Catalog.")
        raise RuntimeError("No image model installed. Use AI Catalog to add SDXL or SD 1.5.")
    # prefer SD 1.5 for reliability on low VRAM; otherwise the first good one
    ckpt = next((c0 for c0 in good if "v1-5" in c0.lower() or "sd15" in c0.lower()), good[0])
    w, h = c.image_size(ckpt, aspect)
    img_vae = c.find_vae()  # use a dedicated VAE if installed (better colours)
    easyneg = c.find_embedding("EasyNegative") or c.find_embedding("badhand") or c.find_embedding("bad-hands")
    if mode == "fast":
        lcm = c.find_lora("lcm")
        if lcm:
            img_lora, img_sampler, img_sched, img_cfg = lcm, "lcm", "sgm_uniform", 1.8
            steps = min(steps, 8)
        else:
            progress("Fast mode needs the LCM pack (AI Catalog). Using normal mode.")
    elif mode == "detail":
        img_hires = 1.5
    if ch and ch.get("description"):
        prompt = ch["description"] + ", " + prompt
        if seed is None:
            seed = ch.get("seed")
    prompt += c.cinematic_suffix(body)  # shot/camera/lens/light/mood presets
    d = c.new_output_dir("images", prompt)
    (d / "prompt.txt").write_text(prompt, encoding="utf-8")
    # Reference images (img2img starting points to keep the subject/look). You can pass
    # several in 'ref_images' to run the SAME generation on each one at once (batch by reference).
    strength = float(body.get("ref_strength", 0.65))
    ref_denoise = max(0.2, min(0.95, strength))
    refs = []  # list of (label, comfy_name)
    ref_sources = body.get("ref_images") if isinstance(body.get("ref_images"), list) else None
    if ref_sources:
        for ri, src in enumerate(ref_sources, 1):
            try:
                rp = _decode_dataurl(src, d / f"reference{ri}.png")
                refs.append((f"ref{ri}", comfy.upload(rp)))
            except Exception as e:
                progress(f"Reference {ri} skipped: {str(e)[:50]}")
    else:
        ref_src = body.get("ref_image")
        if not ref_src and ch and ch.get("ref_file") and Path(ch["ref_file"]).exists():
            ref_src = "file:" + ch["ref_file"]
        if ref_src:
            try:
                rp = Path(ref_src[5:]) if ref_src.startswith("file:") else _decode_dataurl(ref_src, d / "reference.png")
                refs.append(("ref", comfy.upload(rp)))
            except Exception as e:
                progress("Reference image skipped: " + str(e)[:60])
    if not refs:
        refs = [(None, None)]  # plain text-to-image

    urls = []
    total = len(refs) * count
    n = 0
    for label, ref_name in refs:
        for i in range(count):
            n += 1
            progress(f"Making picture {n} of {total}" + (f" (from {label})" if label else "") + "...")
            this_seed = (seed + i) if seed is not None else None
            neg = c.NEGATIVE + ((", " + body["negative"]) if body.get("negative") else "")
            if easyneg:
                neg = f"embedding:{easyneg}, " + neg
            wf = c.image_workflow(ckpt, prompt, negative=neg, width=w, height=h, steps=steps,
                                  seed=this_seed, input_image=ref_name, denoise=(ref_denoise if ref_name else 1.0),
                                  sampler=img_sampler, scheduler=img_sched, cfg=img_cfg,
                                  lora=img_lora, hires=img_hires, vae=img_vae)
            for f in comfy.run(wf, d):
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
    good, bad = c.valid_checkpoints(comfy)
    if not good:
        raise RuntimeError("No usable image model installed" + ((" (incomplete: " + ", ".join(bad) + ")") if bad else "")
                           + ". Add SD 1.5 from AI Catalog or re-run setup.")
    ckpt = next((c0 for c0 in good if "v1-5" in c0.lower() or "sd15" in c0.lower()), good[0])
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


def _friendly_gpu_error(e, quality="720p"):
    """Turn a raw GPU/ComfyUI error into plain guidance for a 6 GB card."""
    msg = str(e)
    low = msg.lower()
    if "out of memory" in low or "cuda" in low or "alloc" in low:
        tip = "" if quality == "480p" else " Try 480p and a 5-second clip - that is the lightest setting."
        return ("Your graphics card ran out of memory while making the video." + tip
                + " Any parts that finished were saved in the video's 'parts' folder.")
    if "didn't download fully" in low or "incomplete" in low or "extends past" in low:
        return msg  # already a clear 'finish the download' message
    return msg


def do_video(body, progress):
    prompt = (body.get("prompt") or "").strip()
    if not prompt:
        raise RuntimeError("Describe the shot.")
    prompt += c.cinematic_suffix(body)  # shot/camera/lens/light/mood presets
    seconds = int(body.get("seconds", 5))
    quality = body.get("quality", "1080p")
    aspect = body.get("aspect", "wide")
    level = body.get("level", "standard")
    preset = c.video_preset({"fast": "fast", "standard": "balanced", "best": "accurate"}.get(level, "balanced"))
    steps = int(body.get("steps") or preset["steps"])
    shift = float(body["shift"]) if body.get("shift") else c.video_shift_for(steps)
    sampler = body.get("sampler") or preset["sampler"]
    scheduler = body.get("scheduler") or preset["scheduler"]
    smooth = bool(body.get("smooth", False))
    cfg = {"subtle": 4.0, "normal": 5.0, "strong": 6.0}.get(body.get("motion", "normal"), preset["cfg"])
    neg = c.VIDEO_NEGATIVE + ((", " + body["negative"]) if body.get("negative") else "")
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
    try:
        out = c.make_continuous_video(shots, d / "clip.mp4", quality, aspect, start_image=start_img,
                                      max_seconds=seconds, work_dir=d / "parts", steps=steps, smooth=smooth,
                                      cfg=cfg, negative=neg, shift=shift, sampler=sampler, scheduler=scheduler)
    except Exception as e:
        raise RuntimeError(_friendly_gpu_error(e, quality))
    import pathlib
    part_clips = sorted((d / "parts").glob("clip_part*.mp4"))
    return {"video": _serve_path(out), "folder": str(d),
            "parts": [_serve_path(p) for p in part_clips]}


def do_video_extend(body, progress):
    """Extend: continue an existing clip. Reads the last frame, generates a continuation that
    starts from it, then joins the two into one longer video. Idea from LTX Desktop (Apache-2.0)."""
    quality = body.get("quality", "1080p")
    aspect = body.get("aspect", "wide")
    seconds = max(5, min(30, int(body.get("seconds", 5))))
    steps = VID_STEPS.get(body.get("level", "standard"), 24)
    cfg = {"subtle": 4.0, "normal": 5.0, "strong": 6.0}.get(body.get("motion", "normal"), 5.0)
    neg = c.VIDEO_NEGATIVE + ((", " + body["negative"]) if body.get("negative") else "")
    prompt = (body.get("prompt") or "the motion continues smoothly").strip()
    d = c.new_output_dir("videos", "extend " + prompt)
    src = _decode_media(body.get("video"), d / "original.mp4")
    progress("Reading the end of your clip...")
    last = d / "last_frame.png"
    try:
        c.ffmpeg(["-sseof", "-1", "-i", src, "-frames:v", "1", "-q:v", "2", last])
    except Exception:
        pass
    if not last.exists():
        c.ffmpeg(["-i", src, "-frames:v", "1", "-q:v", "2", last])  # fallback: first frame
    import math
    parts = max(1, math.ceil(seconds / 5))
    shots = [prompt] + [f"{prompt}. The motion continues smoothly from the previous moment." for _ in range(parts - 1)]
    progress("Generating the continuation (each 5s part can take several minutes)...")
    new_clip = c.make_continuous_video(shots, d / "continuation.mp4", quality, aspect, start_image=last,
                                       max_seconds=seconds, work_dir=d / "ext_parts", steps=steps,
                                       cfg=cfg, negative=neg)
    progress("Joining the original and the continuation...")
    out = d / "extended.mp4"
    # Hard cut (the continuation already starts from the original's last frame, so the
    # motion flows on); join_scenes normalizes both clips and deflickers the seam so
    # there is no brightness jump between the two independently-generated segments.
    mv.join_scenes([src, new_clip], out, transition="cut")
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


GPU_HASH = {  # rough reference: GPU name fragment -> (approx MH/s on a common algo, approx power W)
    "2060": (28, 130), "2070": (37, 160), "2080": (42, 190),
    "3060": (48, 170), "3070": (60, 200), "3080": (95, 280), "3090": (120, 320),
    "4060": (46, 130), "4070": (62, 180), "4080": (100, 280), "4090": (130, 330),
    "1660": (24, 110), "1650": (13, 75),
}


def do_crypto_info():
    import sysinfo
    sp = sysinfo.specs()
    gpu = (sp.get("gpu") or "")
    mh, watt = 0, 0
    for frag, (m, w) in GPU_HASH.items():
        if frag in gpu:
            mh, watt = m, w
            break
    return {"gpu": gpu or "No dedicated GPU detected", "mh": mh, "watt": watt,
            "known": mh > 0}


def do_get_settings():
    s = c.settings()
    try:
        models = [m for m in providers.models() if not c.is_cloud_model(m)]
    except Exception:
        models = []
    return {"chat_model": s.get("chat_model"), "engine": s.get("engine", "ollama"),
            "voice": s.get("voice"), "voice_speed": s.get("voice_speed", 1.0), "models": models,
            "voices": do_voices()["voices"],
            "crypto_wallet": s.get("crypto_wallet", ""), "crypto_enabled": bool(s.get("crypto_enabled")),
            "vram_mode": c.vram_mode_of(s.get("comfy_flags", "")),
            "vram_modes": [{"id": m, "label": lbl} for m, lbl, _f in c.VRAM_MODES]}


def do_set_settings(body):
    for k in ("chat_model", "voice"):
        if body.get(k):
            c.save_setting(k, body[k])
    if "voice_speed" in body:
        c.save_setting("voice_speed", float(body["voice_speed"]))
    if "crypto_wallet" in body:
        w = (body.get("crypto_wallet") or "").strip()
        if w and (len(w) < 20 or len(w) > 120 or any(ch.isspace() for ch in w)):
            raise RuntimeError("That does not look like a wallet address.")
        c.save_setting("crypto_wallet", w)
    if "crypto_enabled" in body:
        c.save_setting("crypto_enabled", bool(body["crypto_enabled"]))
    if body.get("vram_mode"):
        c.save_setting("comfy_flags", c.vram_flags_for(body["vram_mode"]))
        try:
            c.stop_comfy()  # restart with the new flags on the next image/video job
        except Exception:
            pass
    if body.get("engine"):
        name = body["engine"]
        if name not in providers.ENGINES:
            raise RuntimeError("Unknown engine.")
        url = (body.get("engine_url") or providers.ENGINES[name]["url"]).strip()
        if not providers.is_local_url(url):
            raise RuntimeError("Only addresses on this laptop are allowed (127.0.0.1 / localhost).")
        c.save_setting("engine", name)
        c.save_setting("engine_url", "" if url == providers.ENGINES[name]["url"] else url)
    return {"ok": True}


def do_engines():
    cur = c.settings().get("engine", "ollama")
    out = []
    for name, e in providers.ENGINES.items():
        eng = dict(e, name=name)
        try:
            running = providers.alive(eng)
        except Exception:
            running = False
        out.append({"name": name, "label": e["label"], "url": e["url"],
                    "running": running, "start": e.get("start", ""), "current": name == cur})
    return {"engines": out, "current": cur}


def do_sfx(body, progress):
    prompt = (body.get("prompt") or "heavy rain on a tin roof with distant thunder").strip()
    seconds = max(1, min(30, int(body.get("seconds", 5))))
    count = max(1, min(6, int(body.get("count", 2))))
    d = c.new_output_dir("sfx", prompt)
    progress(f"Generating {count} sound(s) (first use loads the model)...")
    ok = c.run_worker("audio-venv", "sfx_worker.py",
                      {"prompt": prompt, "seconds": seconds, "count": count, "out_dir": str(d)})
    if not ok:
        raise RuntimeError("Sound-effects pack not installed. AI Catalog > AudioLDM (Music & sound).")
    import pathlib
    files = sorted(pathlib.Path(d).glob("*.wav"))
    return {"audio": [_serve_path(f) for f in files], "folder": str(d)}


def do_narrate(body, progress):
    text = (body.get("text") or "").strip()
    if not text:
        raise RuntimeError("Write or load a story first.")
    voice = body.get("voice") or None
    progress("Narrating the story...")
    d = c.new_output_dir("narration", text[:30])
    wav = d / "narration.wav"
    c.tts(text, wav, voice, float(body.get("speed", 1.0)))
    out = wav
    try:
        mp3 = d / "narration.mp3"
        c.ffmpeg(["-i", wav, "-c:a", "libmp3lame", "-q:a", "2", mp3]); out = mp3
    except Exception:
        pass
    return {"audio": _serve_path(out), "folder": str(d)}


STORY_WRITER = ("You are a skilled creative writer. Write vivid, original stories with a strong opening, "
                "clear structure, natural dialogue and a satisfying ending. Put a title on the first line.")


def generate_keyframe(comfy, prompt, aspect, seed, out_dir, style=""):
    """Generate ONE starting reference image for a scene and return its file path.
    A fixed seed makes it reproducible, so a previewed frame matches the final one."""
    good, bad = c.valid_checkpoints(comfy)
    if not good:
        raise RuntimeError("No image model installed - add SDXL or SD 1.5 in AI Catalog.")
    ckpt = next((x for x in good if "v1-5" in x.lower() or "sd15" in x.lower()), good[0])
    w, h = c.image_size(ckpt, aspect)
    vae = c.find_vae()
    easyneg = c.find_embedding("EasyNegative") or c.find_embedding("badhand") or c.find_embedding("bad-hands")
    neg = c.NEGATIVE
    if easyneg:
        neg = f"embedding:{easyneg}, " + neg
    full = (style.strip() + ", " + prompt) if style and style.strip() else prompt
    wf = c.image_workflow(ckpt, full, negative=neg, width=w, height=h, steps=30, seed=seed,
                          sampler="dpmpp_2m", scheduler="karras", cfg=7.0, vae=vae)
    for f in comfy.run(wf, out_dir):
        return Path(f)
    raise RuntimeError("Keyframe generation produced no image.")


def _movie_aspect_for_image(aspect):
    # video 'wide'/'tall' -> image aspect names used by image_size
    return {"wide": "landscape", "tall": "portrait"}.get(aspect, "landscape")


def _scene_start_image(scene, idx, prev_clip, base_seed, comfy, d, video_aspect, style, progress):
    """Resolve a scene's starting reference frame -> a PNG path (or None for pure
    text-to-video). Sources: an uploaded first frame, the previous scene's last
    frame ('continue'), or an auto-generated keyframe from the scene description."""
    frame = scene.get("frame") or {}
    mode = frame.get("mode", "auto")
    img = frame.get("image")
    # an uploaded/kept image (data URL) always wins
    if img and str(img).startswith("data:"):
        try:
            return _decode_dataurl(img, d / f"scene{idx:02}_frame.png")
        except Exception as e:
            progress(f"Scene {idx} frame skipped: {str(e)[:50]}")
    if mode == "continue" and prev_clip and Path(prev_clip).exists():
        last = d / f"scene{idx:02}_fromprev.png"
        try:
            c.ffmpeg(["-sseof", "-1", "-i", str(prev_clip), "-frames:v", "1", "-q:v", "2", str(last)])
            if last.exists():
                return last
        except Exception:
            pass
    if mode == "none":
        return None
    # default: auto keyframe from the scene description (reproducible via seed)
    if comfy is not None:
        progress(f"Scene {idx}: preparing the starting frame...")
        seed = (base_seed + idx) if base_seed is not None else None
        try:
            return generate_keyframe(comfy, scene["prompt"].strip(),
                                     _movie_aspect_for_image(video_aspect), seed,
                                     d / f"scene{idx:02}_key", style)
        except Exception as e:
            progress(f"Scene {idx}: keyframe skipped ({str(e)[:50]}); animating from text.")
    return None


def do_movie_frames(body, progress):
    """Prepare the starting reference image for each scene (without making video yet),
    so they can be reviewed/replaced first. Uploaded frames are returned as-is."""
    scenes = [s for s in (body.get("scenes") or []) if (s.get("prompt") or "").strip()]
    if not scenes:
        raise RuntimeError("Add at least one scene first.")
    aspect = body.get("aspect", "wide")
    style = body.get("characters", "")
    seed = body.get("seed")
    seed = int(seed) if str(seed).strip() not in ("", "None", "null") else None
    d = c.new_output_dir("movies", "frames " + scenes[0]["prompt"])
    comfy = c.Comfy()
    progress("Starting image engine...")
    if not comfy.ensure():
        raise RuntimeError("ComfyUI did not start. Check LocalAI\\comfyui-log.txt")
    frames = []
    for idx, sc in enumerate(scenes, 1):
        fr = sc.get("frame") or {}
        if fr.get("image", "").startswith("data:"):
            p = _decode_dataurl(fr["image"], d / f"scene{idx:02}_frame.png")
            frames.append({"scene": idx, "url": _serve_path(p), "source": "yours"})
            continue
        if fr.get("mode") == "continue":
            frames.append({"scene": idx, "url": None, "source": "from previous scene"})
            continue
        if fr.get("mode") == "none":
            frames.append({"scene": idx, "url": None, "source": "no start frame (text only)"})
            continue
        progress(f"Scene {idx}/{len(scenes)}: making the starting frame...")
        try:
            kp = generate_keyframe(comfy, sc["prompt"].strip(),
                                   _movie_aspect_for_image(aspect),
                                   (seed + idx) if seed is not None else None,
                                   d / f"scene{idx:02}_key", style)
            frames.append({"scene": idx, "url": _serve_path(kp), "source": "auto"})
        except Exception as e:
            frames.append({"scene": idx, "url": None, "source": "failed: " + str(e)[:60]})
    return {"frames": frames, "folder": str(d)}


def do_movie(body, progress):
    """Short movie: generate each scene, then assemble with transitions + title/end
    graphics. Scenes = [{prompt, seconds, caption?}, ...]."""
    scenes = [s for s in (body.get("scenes") or []) if (s.get("prompt") or "").strip()]
    if not scenes:
        raise RuntimeError("Add at least one scene (a short description).")
    if len(scenes) > 12:
        raise RuntimeError("Up to 12 scenes at a time.")
    quality = body.get("quality", "720p")
    aspect = body.get("aspect", "wide")
    level = body.get("level", "standard")
    preset = c.video_preset({"fast": "fast", "standard": "balanced", "best": "accurate"}.get(level, "balanced"))
    steps = int(body.get("steps") or preset["steps"])
    cfg = {"subtle": 4.0, "normal": 5.0, "strong": 6.0}.get(body.get("motion", "normal"), preset["cfg"])
    transition = body.get("transition", "crossfade")
    import math
    style = body.get("characters", "")
    seed = body.get("seed")
    seed = int(seed) if str(seed).strip() not in ("", "None", "null") else None
    d = c.new_output_dir("movies", scenes[0].get("prompt", "movie"))
    comfy = c.Comfy()
    progress("Starting engine...")
    comfy.ensure()
    scene_clips = []
    prev_clip = None
    for idx, sc in enumerate(scenes, 1):
        base = sc["prompt"].strip()
        prompt = (style.strip() + ", " + base) if style and style.strip() else base
        prompt += c.cinematic_suffix(body)  # movie-wide shot/camera/lens/light/mood
        secs = max(2, int(sc.get("seconds", 5)))
        # resolve this scene's starting reference frame (uploaded / from previous / auto keyframe)
        start_img = _scene_start_image(sc, idx, prev_clip, seed, comfy, d, aspect, style, progress)
        progress(f"Scene {idx}/{len(scenes)}: generating ~{secs}s (this is the slow part)...")
        parts = max(1, math.ceil(secs / 5))
        shots = [prompt] + [f"{prompt}. The motion continues smoothly from the previous moment."
                            for _ in range(parts - 1)]
        sp = d / f"scene{idx:02}.mp4"
        c.make_continuous_video(shots, sp, quality, aspect, start_image=start_img, steps=steps, cfg=cfg,
                                negative=c.VIDEO_NEGATIVE, work_dir=d / f"scene{idx:02}_parts")
        prev_clip = sp
        if sc.get("caption"):
            cap = d / f"scene{idx:02}_cap.mp4"
            try:
                mv.overlay_text(sp, cap, sc["caption"], where="bottom")
                sp = cap
            except Exception:
                pass
        scene_clips.append(sp)
    progress("Assembling the movie (transitions, titles)...")
    out = d / "movie.mp4"
    mv.assemble_movie(scene_clips, out, transition=transition,
                      title=(body.get("title") or None), subtitle=(body.get("subtitle") or None),
                      end_text=(body.get("end_text") or None), work_dir=d / "_assemble")
    return {"video": _serve_path(out), "folder": str(d),
            "scenes": [_serve_path(s) for s in scene_clips]}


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


# ---- My Laptop / Benchmark / Manage ----
def do_specs():
    import sysinfo
    sp = sysinfo.specs()
    sp["tier"] = sysinfo.tier(sp)[0]
    return sp


def do_benchmark(progress):
    import sysinfo
    res = {}
    progress("Testing processor...")
    res["cpu_gflops"] = sysinfo.bench_cpu()
    progress("Testing drive speed...")
    w, r = sysinfo.bench_disk(256)
    res["disk_write"] = w; res["disk_read"] = r
    if c.ollama_ok():
        try:
            model = c.settings().get("chat_model")
            if model:
                progress(f"Testing text speed ({model})...")
                gen, rd, load = sysinfo.bench_text(model)
                res["text_model"] = model; res["text_tok_s"] = gen
        except Exception:
            pass
    if c.Comfy().alive():
        try:
            progress("Testing image speed...")
            r2 = sysinfo.bench_image()
            if r2:
                res["image_model"] = r2[0]; res["image_seconds"] = r2[1]
        except Exception:
            pass
    try:
        sysinfo.load_history()
        hist = sysinfo.load_history(); hist.append({"date": time.strftime("%Y-%m-%d %H:%M"), **res})
        sysinfo.HISTORY.parent.mkdir(parents=True, exist_ok=True)
        sysinfo.HISTORY.write_text(json.dumps(hist[-50:], indent=2), encoding="utf-8")
    except Exception:
        pass
    return res


def do_manage_models():
    try:
        import manage_tools
        items = manage_tools.ollama_models()
        return {"models": [{"name": n, "size": c.human(s)} for n, s in items]}
    except Exception as e:
        return {"models": [], "error": str(e)}


def do_delete_model(body):
    name = body.get("name")
    if not name:
        return {"error": "no model"}
    import ollama
    ollama.delete(name)
    return {"ok": True}


def do_disk():
    rows = []
    if c.ROOT.exists():
        for p in sorted(c.ROOT.iterdir()):
            if p.is_dir():
                rows.append({"name": p.name, "size": c.human(c.folder_size(p))})
    import shutil
    try:
        total, used, free = shutil.disk_usage(c.ROOT)
        free_s = c.human(free); total_s = c.human(total)
    except Exception:
        free_s = total_s = "?"
    return {"folders": rows, "free": free_s, "total": total_s}


def do_cleanup(progress):
    import shutil
    freed = 0
    progress("Cleaning working files...")
    for name in ("output", "temp", "input"):
        d = c.ROOT / "ComfyUI" / name
        if d.exists():
            for ch in d.iterdir():
                try:
                    freed += c.folder_size(ch)
                    shutil.rmtree(ch, ignore_errors=True) if ch.is_dir() else ch.unlink()
                except Exception:
                    pass
    if c.OUTPUTS.exists():
        for junk in c.OUTPUTS.rglob("*"):
            if junk.is_dir() and junk.name in ("parts", "frames", "frames_up", "_bg", "_tmp", "out"):
                freed += c.folder_size(junk); shutil.rmtree(junk, ignore_errors=True)
    pc = c.ROOT / "pip-cache"
    if pc.exists():
        freed += c.folder_size(pc); shutil.rmtree(pc, ignore_errors=True)
    return {"freed": c.human(freed)}


# ---- Coding ----
def do_code(body):
    kind = body.get("kind", "write")
    task = (body.get("task") or "").strip()
    code = body.get("code", "")
    model = c.settings().get("coder_model") or c.settings().get("chat_model")
    system = "You are an expert programmer. Be precise and practical; explain simply for a non-coder."
    if kind == "explain":
        prompt = f"Explain what this code does, step by step, simply:\n\n{code[:16000]}"
    elif kind == "fix":
        prompt = f"Find bugs and problems in this code and give the corrected version with a short note:\n\n{code[:16000]}"
    elif kind == "error":
        prompt = f"Explain this error simply and how to fix it:\n\n{task}"
    else:
        prompt = f"Write complete, working code for: {task}. Give the full code in one block, then short run steps."
    reply = c.llm(prompt, system=system, model=model, stream=False)
    return {"reply": reply, "model": model}


def do_open_agent():
    import subprocess
    bat = c.ROOT / "Coding Agent.bat"
    if not bat.exists():
        return {"error": "Coding agent not installed. Menu > AI Catalog > Coding agent pack."}
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(bat))  # noqa
        else:
            subprocess.Popen(["bash", str(bat)])
        return {"ok": True}
    except Exception as e:
        return {"error": str(e)}


# ---- Characters & Styles (basic consistency: saved description + seed) ----
CHARS_FILE = c.ROOT / "characters.json"


def _load_chars():
    try:
        return json.loads(CHARS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def do_panic():
    """Stop every running job immediately. Deletes nothing, sends nothing."""
    n = c.stop_all()
    for j in JOBS.values():
        if j["status"] == "running":
            j["status"] = "error"
            j["error"] = "Stopped by you (kill switch)."
    return {"ok": True, "stopped": n}


def do_golden():
    return c.golden_info()


def do_golden_make(progress):
    progress("Saving a safe copy of the app and your settings...")
    return c.golden_make()


def do_golden_restore():
    c.golden_restore_settings()
    return {"ok": True, "note": "Settings restored. To restore app code, unzip golden/app.zip over the studio folder."}


def do_suggest_improvement(body, progress):
    """Self-Improve, review-only. The AI suggests ONE small, safe improvement in writing.
    It never edits its own code - the owner reads the idea and decides."""
    area = (body.get("area") or "the app in general").strip()
    progress("Thinking of one safe improvement...")
    sys_p = ("You are helping improve a private, offline AI studio app. Suggest ONE small, concrete, SAFE "
             "improvement. Never suggest anything that sends data out, weakens privacy, or removes safety limits. "
             "Answer in plain language: what to change, why it helps, and roughly how. Keep it short.")
    text = c.llm(f"Area to improve: {area}", sys_p, stream=False)
    d = c.new_output_dir("improvements", area)
    (d / "suggestion.md").write_text(text, encoding="utf-8")
    return {"text": text, "folder": str(d)}


def do_catalog():
    import catalog, sysinfo
    sp = sysinfo.specs()
    om = []
    try:
        om = c.list_models() if c.ollama_ok() else []
    except Exception:
        pass
    out = []
    for it in catalog.CATALOG:
        v, why = catalog.verdict(it, sp)
        out.append({"name": it["name"], "cat": it["cat"], "what": it["what"], "verdict": v, "why": why,
                    "installed": catalog.installed(it, om), "licence": it.get("licence", ""),
                    "req": catalog.requirements_line(it)})
    return {"items": out, "tier": sysinfo.tier(sp)[0]}


def do_install(body, progress):
    import catalog
    it = next((x for x in catalog.CATALOG if x["name"] == body.get("name")), None)
    if not it:
        raise RuntimeError("Not found.")
    progress(f"Installing {it['name']}...")
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        catalog.install(it)
    return {"ok": True, "log": buf.getvalue()[-400:]}


def _char_public(x):
    return {"id": x["id"], "name": x["name"], "kind": x.get("kind", "character"),
            "description": x.get("description", ""), "seed": x.get("seed"),
            "has_ref": bool(x.get("ref_file"))}


def do_characters():
    return {"characters": [_char_public(x) for x in _load_chars()]}


def do_save_character(body):
    chars = _load_chars()
    name = (body.get("name") or "").strip()
    if not name:
        return {"error": "Name required."}
    import random
    ref_file = ""
    if body.get("ref_image"):
        try:
            rd = c.ROOT / "characters_ref"
            rd.mkdir(parents=True, exist_ok=True)
            dest = rd / (uuid.uuid4().hex[:8] + ".png")
            _decode_dataurl(body["ref_image"], dest)
            ref_file = str(dest)
        except Exception:
            ref_file = ""
    item = {"id": uuid.uuid4().hex[:8], "name": name, "kind": body.get("kind", "character"),
            "description": (body.get("description") or "").strip(),
            "ref_file": ref_file,
            "seed": int(body.get("seed") or random.randint(1, 2**31))}
    chars = [x for x in chars if x["name"] != name] + [item]
    CHARS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CHARS_FILE.write_text(json.dumps(chars, indent=2), encoding="utf-8")
    return {"ok": True, "characters": [_char_public(x) for x in chars]}


def do_delete_character(body):
    chars = [x for x in _load_chars() if x["id"] != body.get("id")]
    CHARS_FILE.write_text(json.dumps(chars, indent=2), encoding="utf-8")
    _pub = [_char_public(x) for x in chars]
    return {"ok": True, "characters": _pub}


def _run_recipe(rid, idea, progress):
    """Turn one idea into several outputs by chaining the studio's own tools.
    Each step is independent - if a model is missing, that step is skipped and the rest still run."""
    res = {"idea": idea, "recipe": rid, "steps": [], "text": None, "images": [], "audio": [], "folder": None}

    def step(label, fn):
        progress(label + "...")
        try:
            out = fn()
            res["steps"].append({"label": label, "ok": True})
            return out
        except Exception as e:
            res["steps"].append({"label": label, "ok": False, "why": str(e)[:120]})
            return None

    if rid == "illustrated-story":
        st = step("Writing the story", lambda: do_story({"idea": idea, "length": "short"}, progress))
        if st:
            res["text"] = st["text"]
            res["folder"] = st["folder"]
        img = step("Painting a cover picture",
                   lambda: do_image({"prompt": idea + ", book cover illustration, detailed", "count": 1, "quality": "standard"}, progress))
        if img:
            res["images"] += img.get("images", [])
        if res.get("text"):
            nar = step("Narrating the story", lambda: do_narrate({"text": res["text"]}, progress))
            if nar:
                res["audio"].append(nar["audio"])
    elif rid == "social-pack":
        cap = step("Writing a caption + hashtags",
                   lambda: {"text": c.llm("Write a short, catchy social-media caption and 10 relevant hashtags for: " + idea, stream=False)})
        if cap:
            res["text"] = cap["text"]
        img = step("Making the image",
                   lambda: do_image({"prompt": idea + ", vibrant, eye-catching, social media", "count": 1, "quality": "standard"}, progress))
        if img:
            res["images"] += img.get("images", [])
    elif rid == "song-starter":
        ly = step("Writing song lyrics",
                  lambda: {"text": c.llm("Write short original song lyrics (one verse and a chorus) about: " + idea, stream=False)})
        if ly:
            res["text"] = ly["text"]
        mu = step("Composing a short backing track",
                  lambda: do_music({"prompt": idea + ", cinematic", "seconds": 15}, progress))
        if mu:
            res["audio"].append(mu["audio"])
    else:
        raise RuntimeError("Unknown recipe.")
    return res


def do_recipe(body, progress):
    idea = (body.get("idea") or "").strip()
    if not idea:
        raise RuntimeError("Describe your idea first.")
    return _run_recipe(body.get("recipe"), idea, progress)


def do_recipe_batch(body, progress):
    rid = body.get("recipe")
    ideas = [x.strip() for x in (body.get("ideas") or []) if x.strip()]
    ideas = ideas[:20]
    if not ideas:
        raise RuntimeError("Add at least one idea (one per line).")
    runs = []
    for i, idea in enumerate(ideas):
        progress(f"Idea {i + 1} of {len(ideas)}: {idea[:40]}")
        try:
            runs.append(_run_recipe(rid, idea, progress))
        except Exception as e:
            runs.append({"idea": idea, "recipe": rid, "error": str(e)[:120], "steps": [], "images": [], "audio": []})
    return {"recipe": rid, "count": len(runs), "runs": runs}


# ------------------------------------------------------------------ Scheduler
SCHED = []
SCHED_STARTED = [False]


def _sched_tick():
    while True:
        now = time.time()
        for t in list(SCHED):
            if t["status"] == "pending" and t["run_at"] <= now:
                t["status"] = "running"
                t["started"] = now
                try:
                    done = 0
                    for idea in t["ideas"]:
                        t["note"] = f"{done + 1}/{len(t['ideas'])}: {idea[:30]}"
                        try:
                            _run_recipe(t["recipe"], idea, lambda m: t.update(note=m))
                            done += 1
                        except Exception as e:
                            t["note"] = "skip: " + str(e)[:60]
                    t["done_count"] = done
                    t["status"] = "done"
                except Exception as e:
                    t["status"] = "error"
                    t["note"] = str(e)[:120]
                t["finished"] = time.time()
        time.sleep(2)


def _ensure_scheduler():
    if not SCHED_STARTED[0]:
        SCHED_STARTED[0] = True
        threading.Thread(target=_sched_tick, daemon=True).start()


def _next_time(at_hhmm):
    import datetime
    now = datetime.datetime.now()
    hh, mm = [int(x) for x in at_hhmm.split(":")]
    t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if t <= now:
        t += datetime.timedelta(days=1)
    return t.timestamp(), t.strftime("%a %H:%M")


def do_schedule_add(body):
    _ensure_scheduler()
    rid = body.get("recipe")
    ideas = [x.strip() for x in (body.get("ideas") or []) if x.strip()][:20]
    if not ideas:
        raise RuntimeError("Add at least one idea.")
    if body.get("minutes") is not None:
        mins = max(0, int(body["minutes"]))
        run_at = time.time() + mins * 60
        import datetime
        when = datetime.datetime.fromtimestamp(run_at).strftime("%a %H:%M")
    elif body.get("at"):
        run_at, when = _next_time(body["at"])
    else:
        raise RuntimeError("Choose a time.")
    t = {"id": uuid.uuid4().hex[:8], "recipe": rid, "ideas": ideas, "run_at": run_at,
         "when": when, "status": "pending", "note": "", "done_count": 0}
    SCHED.append(t)
    return {"ok": True, "task": {k: t[k] for k in ("id", "recipe", "when", "status", "note", "done_count")},
            "count": len(ideas)}


def do_schedule_list():
    return {"tasks": [{"id": t["id"], "recipe": t["recipe"], "when": t["when"], "status": t["status"],
                       "note": t.get("note", ""), "count": len(t["ideas"]), "done_count": t.get("done_count", 0)}
                      for t in sorted(SCHED, key=lambda x: x["run_at"])]}


def do_schedule_cancel(body):
    for t in SCHED:
        if t["id"] == body.get("id") and t["status"] == "pending":
            t["status"] = "cancelled"
            return {"ok": True}
    return {"ok": False, "error": "Not found or already running."}


def do_modules():
    return modules_fw.modules_overview()


def do_permissions():
    return {"permissions": modules_fw.permission_list()}


def do_set_permission(body):
    return modules_fw.set_permission(body.get("key"), bool(body.get("granted")))


def do_module_backup(body):
    return modules_fw.backup_module(body.get("id"))


def do_module_backups(body):
    return {"backups": modules_fw.list_backups(body.get("id"))}


def do_module_restore(body):
    return modules_fw.restore_module(body.get("id"), body.get("file"))


# ------------------------------------------------------------------ Guest Mode
OWNER_ONLY = {
    "/api/settings", "/api/delete-model", "/api/install", "/api/cleanup",
    "/api/golden-make", "/api/golden-restore", "/api/suggest-improvement",
    "/api/open-agent", "/api/save-character", "/api/delete-character", "/api/guest-setpin",
    "/api/permission", "/api/module-restore",
}


def _pin_hash(pin):
    return hashlib.sha256(("localai-guest:" + (pin or "")).encode("utf-8")).hexdigest()


def do_guest():
    s = c.settings()
    return {"on": bool(s.get("guest_mode")), "has_pin": bool(s.get("guest_pin"))}


def do_guest_on():
    c.save_setting("guest_mode", True)
    return {"ok": True, "on": True}


def do_guest_off(body):
    s = c.settings()
    stored = s.get("guest_pin")
    if stored and _pin_hash(body.get("pin", "")) != stored:
        return {"ok": False, "error": "Wrong PIN."}
    c.save_setting("guest_mode", False)
    return {"ok": True, "on": False}


def do_guest_setpin(body):
    pin = (body.get("pin") or "").strip()
    if pin and (len(pin) < 4 or not pin.isdigit()):
        raise RuntimeError("PIN must be at least 4 digits.")
    c.save_setting("guest_pin", _pin_hash(pin) if pin else "")
    return {"ok": True, "has_pin": bool(pin)}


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
            if c.settings().get("guest_mode") and path in OWNER_ONLY:
                return self._send(200, {"error": "Guest Mode is on. Ask the owner to exit it first."})
            if path == "/api/guest-on":
                return self._send(200, do_guest_on())
            if path == "/api/guest-off":
                return self._send(200, do_guest_off(body))
            if path == "/api/guest-setpin":
                return self._send(200, do_guest_setpin(body))
            if path == "/api/permission":
                return self._send(200, do_set_permission(body))
            if path == "/api/module-backup":
                return self._send(200, do_module_backup(body))
            if path == "/api/module-backups":
                return self._send(200, do_module_backups(body))
            if path == "/api/module-restore":
                return self._send(200, do_module_restore(body))
            if path == "/api/mod":
                return self._send(200, module_apps.handle(body))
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
            if path == "/api/video-extend":
                return self._send(200, {"job": run_bg(lambda prog: do_video_extend(body, prog))})
            if path == "/api/movie-frames":
                return self._send(200, {"job": run_bg(lambda prog: do_movie_frames(body, prog))})
            if path == "/api/movie":
                return self._send(200, {"job": run_bg(lambda prog: do_movie(body, prog))})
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
            if path == "/api/recipe":
                return self._send(200, {"job": run_bg(lambda prog: do_recipe(body, prog))})
            if path == "/api/recipe-batch":
                return self._send(200, {"job": run_bg(lambda prog: do_recipe_batch(body, prog))})
            if path == "/api/schedule-add":
                return self._send(200, do_schedule_add(body))
            if path == "/api/schedule-cancel":
                return self._send(200, do_schedule_cancel(body))
            if path == "/api/sfx":
                return self._send(200, {"job": run_bg(lambda prog: do_sfx(body, prog))})
            if path == "/api/narrate":
                return self._send(200, {"job": run_bg(lambda prog: do_narrate(body, prog))})
            if path == "/api/panic":
                return self._send(200, do_panic())
            if path == "/api/golden-make":
                return self._send(200, {"job": run_bg(lambda prog: do_golden_make(prog))})
            if path == "/api/golden-restore":
                return self._send(200, do_golden_restore())
            if path == "/api/suggest-improvement":
                return self._send(200, {"job": run_bg(lambda prog: do_suggest_improvement(body, prog))})
            if path == "/api/benchmark":
                return self._send(200, {"job": run_bg(lambda prog: do_benchmark(prog))})
            if path == "/api/delete-model":
                return self._send(200, do_delete_model(body))
            if path == "/api/cleanup":
                return self._send(200, {"job": run_bg(lambda prog: do_cleanup(prog))})
            if path == "/api/code":
                return self._send(200, do_code(body))
            if path == "/api/open-agent":
                return self._send(200, do_open_agent())
            if path == "/api/save-character":
                return self._send(200, do_save_character(body))
            if path == "/api/delete-character":
                return self._send(200, do_delete_character(body))
            if path == "/api/install":
                return self._send(200, {"job": run_bg(lambda prog: do_install(body, prog))})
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
        if path == "/api/specs":
            return self._send(200, do_specs())
        if path == "/api/manage-models":
            return self._send(200, do_manage_models())
        if path == "/api/disk":
            return self._send(200, do_disk())
        if path == "/api/characters":
            return self._send(200, do_characters())
        if path == "/api/catalog":
            return self._send(200, do_catalog())
        if path == "/api/engines":
            return self._send(200, do_engines())
        if path == "/api/golden":
            return self._send(200, do_golden())
        if path == "/api/guest":
            return self._send(200, do_guest())
        if path == "/api/modules":
            return self._send(200, do_modules())
        if path == "/api/permissions":
            return self._send(200, do_permissions())
        if path == "/api/schedule":
            return self._send(200, do_schedule_list())
        if path == "/api/crypto":
            return self._send(200, do_crypto_info())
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


PREFERRED_PORT = 8808


def _log(msg):
    """Write a dated line to app-log.txt so we can see what happened in app mode (no console)."""
    try:
        c.ROOT.mkdir(parents=True, exist_ok=True)
        with open(c.ROOT / "app-log.txt", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg) + "\n")
    except Exception:
        pass


def main():
    _log("---- Local AI Studio window: starting ----")
    try:
        sys.stderr = open(c.ROOT / "app-log.txt", "a", encoding="utf-8")  # capture tracebacks too
    except Exception:
        pass
    show_browser = "--no-browser" not in sys.argv
    env_port = os.environ.get("LOCALAI_APP_PORT")

    if env_port:
        port = int(env_port)
        httpd = ThreadingHTTPServer((HOST, port), Handler)
    else:
        # Single instance: if the app is already running on the fixed port, just
        # open a window to it instead of starting a second server (this is what
        # used to let repeated clicks pile up).
        import socket
        if show_browser:
            try:
                with socket.create_connection((HOST, PREFERRED_PORT), timeout=0.6):
                    _log("already running; opening a window to the existing app")
                    _open_window(f"http://{HOST}:{PREFERRED_PORT}/")
                    return
            except OSError:
                pass
        try:
            httpd = ThreadingHTTPServer((HOST, PREFERRED_PORT), Handler)
            port = PREFERRED_PORT
        except OSError:
            port = find_port()
            httpd = ThreadingHTTPServer((HOST, port), Handler)

    url = f"http://{HOST}:{port}/"
    _log(f"serving at {url}")

    # The server keeps running quietly in the background (like Ollama/ComfyUI). It does
    # NOT auto-quit on a missing heartbeat - that caused an open/close/reopen loop when
    # the browser handed the window to an already-running Chrome. Clicking the icon again
    # just reopens the window against this same server (single-instance guard above).

    print(f"Local AI Studio app running at {url}")
    if show_browser:
        # open the window shortly AFTER serving starts, so the page is reachable immediately
        threading.Thread(target=lambda: (time.sleep(1.0), _open_window(url)), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


def _open_window(url):
    """Open the app in a clean app-style window (Edge / Chrome / Brave --app).
    Never opens a console window; falls back to the default browser."""
    import shutil
    import subprocess
    if sys.platform.startswith("win"):
        no_console = 0x08000000  # CREATE_NO_WINDOW - stops stray black windows
        local = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.join(local, r"Google\Chrome\Application\chrome.exe"),
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
            r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
            os.path.join(local, r"BraveSoftware\Brave-Browser\Application\brave.exe"),
            shutil.which("chrome"), shutil.which("msedge"), shutil.which("brave"),
        ]
        # A dedicated profile dir forces a SEPARATE browser instance, so --app reliably
        # opens its own window instead of handing the URL to an already-running Chrome
        # (which made the launched process exit and the window never connect).
        win_profile = os.path.join(local or str(Path.home()), "LocalAIStudioWindow")
        for exe in candidates:
            try:
                if exe and Path(exe).exists():
                    subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={win_profile}",
                                      "--no-first-run", "--no-default-browser-check"],
                                     creationflags=no_console)
                    _log(f"opened app window with {Path(exe).name}")
                    return
            except Exception as e:
                _log(f"could not launch {exe}: {e}")
        try:
            os.startfile(url)  # noqa - opens the default browser as a normal tab
            _log("opened the default browser (no app-mode browser found)")
        except Exception as e:
            _log(f"could not open any browser: {e}")
    else:
        import webbrowser
        webbrowser.open(url)


if __name__ == "__main__":
    main()
