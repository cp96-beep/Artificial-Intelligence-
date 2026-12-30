"""Shared helpers for Local AI Studio: settings, prompts, Ollama, ComfyUI, voice, FFmpeg."""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

# Home folder (e.g. Z:\LocalAI). Prefer LOCALAI_HOME, but if it's unset (e.g. the
# app was launched without it) derive it from this file's location: common.py always
# lives at <ROOT>/studio/common.py, so <ROOT> is two folders up. This makes the app
# find its models/outputs regardless of how it was launched.
ROOT = Path(os.environ.get("LOCALAI_HOME") or Path(__file__).resolve().parent.parent)
OUTPUTS = ROOT / "outputs"
SETTINGS_FILE = ROOT / "settings.json"

DEFAULTS = {
    "chat_model": "llama3.2:3b",
    "comfy_url": "http://127.0.0.1:8188",
    "comfy_flags": "",
    "voice": "af_heart",
    "voice_speed": 1.0,
}

STUDIO_DIR = Path(__file__).resolve().parent

# VRAM modes for the image/video engine (ComfyUI). The flag strings are real,
# conservative ComfyUI options; "low" is exactly what setup picks for a 6-8 GB
# card. The selector lets the owner retune on their laptop without editing files.
VRAM_MODES = [
    ("normal",  "Normal (12 GB+ GPU)",                       ""),
    ("low",     "Low VRAM (6-8 GB) - recommended for 6 GB",  "--lowvram"),
    ("verylow", "Very low (<=6 GB, slower, most stable)",     "--lowvram --reserve-vram 1.0"),
    ("cpu",     "CPU only (no NVIDIA GPU)",                   "--cpu"),
]


def vram_flags_for(mode):
    for mid, _lbl, flags in VRAM_MODES:
        if mid == mode:
            return flags
    raise ValueError(f"Unknown VRAM mode: {mode}")


def vram_mode_of(flags):
    f = flags or ""
    if "--cpu" in f:
        return "cpu"
    if "--reserve-vram" in f:
        return "verylow"
    if "--lowvram" in f or "--novram" in f:
        return "low"
    return "normal"

NEGATIVE = ("worst quality, low quality, lowres, blurry, jpeg artifacts, deformed, disfigured, "
            "bad anatomy, bad proportions, extra limbs, missing limbs, extra fingers, missing fingers, "
            "fused fingers, mutated hands, poorly drawn hands, malformed hands, poorly drawn face, "
            "mutation, ugly, long neck, duplicate, cloned face, cropped, out of frame, "
            "watermark, text, signature, username, oversaturated, washed out")


# ------------------------------------------------------------------ settings
def settings():
    data = dict(DEFAULTS)
    try:
        data.update(json.loads(SETTINGS_FILE.read_text(encoding="utf-8-sig")))
    except Exception:
        pass
    return data


def save_setting(key, value):
    data = settings()
    data[key] = value
    ROOT.mkdir(parents=True, exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ------------------------------------------------------------------ privacy
def apply_privacy_env():
    """Internet stays available (for downloading models), but nothing about you or your work is ever sent:
    every telemetry / analytics / usage-report switch of the AI libraries is turned off."""
    os.environ.setdefault("HF_HOME", str(ROOT / "hf-cache"))
    os.environ.setdefault("U2NET_HOME", str(ROOT / "u2net"))
    for k in ("DO_NOT_TRACK", "HF_HUB_DISABLE_TELEMETRY", "SCARF_NO_ANALYTICS", "DISABLE_TELEMETRY"):
        os.environ[k] = "1"
    os.environ["ANONYMIZED_TELEMETRY"] = "False"
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    os.environ["AIDER_ANALYTICS"] = "false"
    # use already-downloaded models without asking the internet each time (faster; downloads still work)
    os.environ.setdefault("HF_HUB_DISABLE_IMPLICIT_TOKEN", "1")


def is_cloud_model(name):
    """Ollama 'cloud' models run on Ollama's servers - your text would leave the laptop."""
    return "cloud" in (name or "").lower()


def check_local_model(name):
    if is_cloud_model(name):
        raise RuntimeError(f"'{name}' is an online cloud model - it sends your text to the internet. "
                           "Pick a local model in Settings.")


apply_privacy_env()


def new_output_dir(kind, name=""):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    safe = re.sub(r"[^A-Za-z0-9 _-]", "", name)[:40].strip().replace(" ", "_")
    path = OUTPUTS / kind / (f"{stamp}_{safe}" if safe else stamp)
    path.mkdir(parents=True, exist_ok=True)
    return path


# ------------------------------------------------------------------ console input
def header(text):
    print("\n" + "=" * 60)
    print("  " + text)
    print("=" * 60)


def ask(prompt, default=None):
    hint = f" [{default}]" if default not in (None, "") else ""
    value = input(f"  > {prompt}{hint}: ").strip()
    return value if value else ("" if default is None else str(default))


def ask_int(prompt, default, lo=1, hi=10000):
    while True:
        value = ask(prompt, default)
        try:
            n = int(value)
            if lo <= n <= hi:
                return n
        except ValueError:
            pass
        print(f"    Please type a number from {lo} to {hi}.")


def ask_float(prompt, default):
    while True:
        try:
            return float(ask(prompt, default))
        except ValueError:
            print("    Please type a number, e.g. 1.5")


def yes(prompt, default="y"):
    return ask(prompt + " (y/n)", default).lower().startswith("y")


def ask_path(prompt, must_exist=True):
    """Ask for a file path. Tip for users: drag a file into the window to paste its path."""
    while True:
        raw = ask(prompt + " (drag the file here)")
        if not raw:
            return None
        path = Path(raw.strip().strip('"').strip("'"))
        if not must_exist or path.exists():
            return path
        print("    File not found, try again (or press Enter to cancel).")


def choose(title, options, default=1):
    print(f"\n  {title}")
    for i, opt in enumerate(options, 1):
        print(f"    {i}) {opt}")
    return ask_int("Pick", default, 1, len(options)) - 1


def open_file(path):
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


def pause():
    input("\n  Press Enter to continue...")


# ------------------------------------------------------------------ Ollama (text AI)
def ollama_ok():
    """True when the chosen text engine is running (Ollama by default)."""
    try:
        import providers
        return providers.alive()
    except Exception:
        return False


def list_models():
    import ollama
    res = ollama.list()
    items = res.get("models", []) if isinstance(res, dict) else getattr(res, "models", [])
    names = []
    for m in items:
        name = m.get("model") or m.get("name") if isinstance(m, dict) else (getattr(m, "model", None) or getattr(m, "name", None))
        if name:
            names.append(name)
    return names


def llm(prompt, system=None, model=None, stream=True, history=None):
    """Ask the local AI (the engine chosen in Settings). Prints live when stream=True; returns the text."""
    import providers
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": prompt})
    return providers.chat(messages, model=model, stream=stream)


def llm_json(prompt, system="You reply with valid JSON only.", tries=3):
    """Ask the AI for JSON and parse it, retrying if the model makes a mistake."""
    import providers
    last = ""
    for _ in range(tries):
        last = providers.chat([{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                              stream=False, json_mode=True)
        try:
            return json.loads(last)
        except Exception:
            m = re.search(r"[\[{].*[\]}]", last, re.S)
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    pass
    raise RuntimeError("The AI did not return valid JSON. Try again or use a bigger model.\n" + last[:500])


# ------------------------------------------------------------------ FFmpeg
def ffmpeg_exe():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        raise RuntimeError("FFmpeg not found. Run the setup again and install FFmpeg.")


def ffmpeg(args, cwd=None):
    cmd = [ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", *[str(a) for a in args]]
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError("FFmpeg error:\n" + res.stderr[-1500:])


def media_duration(path):
    res = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        return 0.0
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def has_audio(path):
    res = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    return "Audio:" in res.stderr


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def write_srt(entries, path):
    """entries: list of (start, end, text)"""
    lines = []
    for i, (a, b, t) in enumerate(entries, 1):
        lines += [str(i), f"{srt_time(a)} --> {srt_time(b)}", t.strip(), ""]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def burn_subtitles(video, srt, out, extra_audio_args=None):
    """Burn .srt or .ass subtitles. Runs inside the subtitle folder so Windows paths don't break the filter."""
    folder = Path(srt).parent
    if Path(srt).suffix.lower() == ".ass":
        vf = f"ass={Path(srt).name}"
    else:
        vf = f"subtitles={Path(srt).name}:force_style='FontSize=16,Outline=2,Shadow=1,MarginV=30'"
    args = ["-i", Path(video).resolve(), "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
    args += extra_audio_args or ["-c:a", "copy"]
    args.append(Path(out).resolve())
    ffmpeg(args, cwd=folder)


# ------------------------------------------------------------------ ComfyUI (image / video AI)
COMFY_PROC = [None]


def stop_comfy():
    """Stop the image/video engine (used by the Stop button)."""
    proc = COMFY_PROC[0]
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
        except Exception:
            pass
    COMFY_PROC[0] = None


class Comfy:
    def __init__(self):
        self.url = settings()["comfy_url"].rstrip("/")

    def alive(self):
        try:
            import requests
            requests.get(self.url + "/system_stats", timeout=3)
            return True
        except Exception:
            return False

    def ensure(self):
        """Start ComfyUI in the background if it isn't running."""
        if self.alive():
            return True
        comfy_dir = ROOT / "ComfyUI"
        py = comfy_dir / "venv" / "Scripts" / "python.exe"
        if not py.exists():
            py = comfy_dir / "venv" / "bin" / "python"
        if not py.exists():
            print("  [!] ComfyUI is not installed. Run the setup and choose the image/video step.")
            return False
        print("  Starting ComfyUI (image/video engine) in the background - first start can take a minute...")
        flags = settings().get("comfy_flags", "").split()
        log = open(ROOT / "comfyui-log.txt", "a", encoding="utf-8")
        kwargs = {}
        if sys.platform.startswith("win"):
            kwargs["creationflags"] = 0x08000000  # no extra window
        COMFY_PROC[0] = subprocess.Popen([str(py), "main.py", *flags], cwd=comfy_dir, stdout=log, stderr=log, **kwargs)
        for _ in range(180):
            time.sleep(2)
            if self.alive():
                print("  [OK] ComfyUI is running.")
                return True
        print("  [X] ComfyUI did not start. See LocalAI\\comfyui-log.txt")
        return False

    def _options(self, node, field):
        import requests
        info = requests.get(f"{self.url}/object_info/{node}", timeout=20).json()
        spec = info[node]["input"]["required"][field]
        if isinstance(spec[0], list):
            return spec[0]
        if spec[0] == "COMBO":
            return spec[1].get("options", [])
        return []

    def checkpoints(self):
        return self._options("CheckpointLoaderSimple", "ckpt_name")

    def find_file(self, node, field, contains):
        for name in self._options(node, field):
            if contains.lower() in name.lower():
                return name
        return None

    def upload(self, path):
        import requests
        with open(path, "rb") as f:
            r = requests.post(f"{self.url}/upload/image",
                              files={"image": (Path(path).name, f, "image/png")},
                              data={"overwrite": "true"}, timeout=60)
        r.raise_for_status()
        return r.json()["name"]

    def run(self, workflow, dest):
        """Queue a workflow, wait for it, download every output file to dest. Returns list of paths."""
        import requests
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        r = requests.post(f"{self.url}/prompt", json={"prompt": workflow, "client_id": str(uuid.uuid4())}, timeout=60)
        if r.status_code != 200:
            raise RuntimeError("ComfyUI rejected the job:\n" + r.text[:1500])
        pid = r.json()["prompt_id"]
        start = time.time()
        while True:
            time.sleep(2)
            h = requests.get(f"{self.url}/history/{pid}", timeout=30).json()
            if pid in h:
                job = h[pid]
                status = job.get("status", {})
                if status.get("status_str") == "error":
                    raise RuntimeError("ComfyUI job failed: " + json.dumps(status.get("messages", ""))[:1500])
                break
            mins = int(time.time() - start) // 60
            secs = int(time.time() - start) % 60
            print(f"\r  Working... {mins}m {secs:02}s", end="", flush=True)
        print()
        files = []
        for node_out in job.get("outputs", {}).values():
            for value in node_out.values():
                if not isinstance(value, list):
                    continue
                for item in value:
                    if isinstance(item, dict) and "filename" in item:
                        data = requests.get(f"{self.url}/view", params={
                            "filename": item["filename"], "subfolder": item.get("subfolder", ""),
                            "type": item.get("type", "output")}, timeout=300).content
                        target = dest / item["filename"]
                        target.write_bytes(data)
                        files.append(target)
        return files


def image_workflow(ckpt, prompt, negative=NEGATIVE, width=1024, height=1024, seed=None,
                   steps=25, cfg=7.0, denoise=1.0, input_image=None, prefix="studio",
                   sampler="dpmpp_2m", scheduler="karras", lora=None, lora_strength=1.0,
                   hires=0.0, hires_denoise=0.5, vae=None):
    """Text-to-image (or image-to-image with input_image).
    lora: a LoRA file name applied to the model (used for LCM 'fast mode').
    hires>1.0: hi-res fix - render, upscale the latent by that factor, then refine (sharper detail).
    All of this runs locally in ComfyUI; nothing leaves the PC."""
    seed = seed if seed is not None else random.randint(1, 2**31)
    wf = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["1", 1]}},
    }
    model_ref = ["1", 0]
    vae_ref = ["1", 2]  # checkpoint's built-in VAE
    if vae:  # a dedicated VAE (fixes washed-out colours)
        wf["V"] = {"class_type": "VAELoader", "inputs": {"vae_name": vae}}
        vae_ref = ["V", 0]
    if lora:  # LCM (or any) LoRA on the model only
        wf["L"] = {"class_type": "LoraLoaderModelOnly",
                   "inputs": {"lora_name": lora, "strength_model": lora_strength, "model": ["1", 0]}}
        model_ref = ["L", 0]
    if input_image:
        wf["8"] = {"class_type": "LoadImage", "inputs": {"image": input_image}}
        wf["9"] = {"class_type": "ImageScale", "inputs": {"image": ["8", 0], "upscale_method": "lanczos",
                                                          "width": width, "height": height, "crop": "center"}}
        wf["4"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["9", 0], "vae": vae_ref}}
    else:
        wf["4"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
    wf["5"] = {"class_type": "KSampler", "inputs": {
        "seed": seed, "steps": steps, "cfg": cfg, "sampler_name": sampler, "scheduler": scheduler,
        "denoise": denoise, "model": model_ref, "positive": ["2", 0], "negative": ["3", 0],
        "latent_image": ["4", 0]}}
    final_latent = ["5", 0]
    if hires and hires > 1.0:
        wf["10"] = {"class_type": "LatentUpscale", "inputs": {
            "samples": ["5", 0], "upscale_method": "nearest-exact",
            "width": int(width * hires), "height": int(height * hires), "crop": "disabled"}}
        wf["11"] = {"class_type": "KSampler", "inputs": {
            "seed": seed, "steps": max(10, steps), "cfg": cfg, "sampler_name": sampler, "scheduler": scheduler,
            "denoise": hires_denoise, "model": model_ref, "positive": ["2", 0], "negative": ["3", 0],
            "latent_image": ["10", 0]}}
        final_latent = ["11", 0]
    wf["6"] = {"class_type": "VAEDecode", "inputs": {"samples": final_latent, "vae": vae_ref}}
    wf["7"] = {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": prefix}}
    return wf


VIDEO_NEGATIVE = ("blurry, low quality, static, worst quality, jpeg artifacts, deformed, disfigured, "
                  "bad anatomy, extra limbs, extra fingers, fused fingers, mutated hands, warping, morphing, "
                  "melting, flickering, ghosting, motion smear, jerky motion, duplicated limbs, "
                  "messy background, watermark, subtitles, text")

# Wan 2.2 TI2V 5B: text-to-video AND image-to-video, 24 fps. Frame count must be 4n+1.
VIDEO_FPS = 24
FRAMES_PER_PART = 121          # 121 frames = ~5 seconds per part

# generation size -> (width, height); output is then scaled to the final resolution
VIDEO_SIZES = {
    ("480p", "wide"): (832, 480), ("480p", "tall"): (480, 832),                # lightest - best for 6 GB cards
    ("720p", "wide"): (1280, 704), ("720p", "tall"): (704, 1280),
    ("1080p", "wide"): (1280, 704), ("1080p", "tall"): (704, 1280),            # made at 720p, upscaled
    ("1080p-native", "wide"): (1920, 1088), ("1080p-native", "tall"): (1088, 1920),
    ("1080p-ai", "wide"): (1280, 704), ("1080p-ai", "tall"): (704, 1280),            # made at 720p, AI upscaled
}
FINAL_SIZES = {("480p", "wide"): (832, 480), ("480p", "tall"): (480, 832),
               ("720p", "wide"): (1280, 720), ("720p", "tall"): (720, 1280),
               ("1080p", "wide"): (1920, 1080), ("1080p", "tall"): (1080, 1920),
               ("1080p-native", "wide"): (1920, 1080), ("1080p-native", "tall"): (1080, 1920),
               ("1080p-ai", "wide"): (1920, 1080), ("1080p-ai", "tall"): (1080, 1920)}


# Video quality presets, tuned for the 6 GB card. More steps + lower shift = more
# accurate and stable; fewer steps + higher shift = faster. CFG stays ~5 (higher
# introduces flicker). Shift rule of thumb: <=8 steps -> 8, >=15 steps -> 5.
# shift 8.0 is the official ComfyUI default for the single-stage TI2V-5B model we
# use (the lower-shift-at-more-steps rule is for the 14B dual-expert models, not 5B).
# So all presets keep 8.0; the owner can still override shift in the Advanced panel.
VIDEO_PRESETS = {
    "fast":     {"steps": 8,  "cfg": 5.0, "shift": 8.0, "sampler": "uni_pc", "scheduler": "simple"},
    "balanced": {"steps": 20, "cfg": 5.0, "shift": 8.0, "sampler": "uni_pc", "scheduler": "simple"},
    "accurate": {"steps": 30, "cfg": 5.0, "shift": 8.0, "sampler": "uni_pc", "scheduler": "simple"},
}
VIDEO_SAMPLERS = ["uni_pc", "euler", "dpmpp_2m", "res_multistep", "heun"]
VIDEO_SCHEDULERS = ["simple", "sgm_uniform", "beta", "normal", "karras"]


def video_shift_for(steps):
    """Flow-matching timestep shift. For the TI2V-5B model the validated default is
    8.0 at every step count; the owner can experiment (5-8) via the Advanced panel."""
    return 8.0


def video_preset(name):
    return dict(VIDEO_PRESETS.get(name) or VIDEO_PRESETS["balanced"])


# Cinematic preset vocabulary. The UI sends the chosen phrase per field; the backend
# just appends the non-empty ones to the prompt. Pure prompt-craft - works for image
# and video, no GPU cost, big quality/variety gain.
CINEMATIC = {
    "shot": ["extreme wide shot", "wide shot", "full shot", "medium shot",
             "medium close-up", "close-up", "extreme close-up", "establishing shot"],
    "angle": ["eye-level angle", "low angle looking up", "high angle looking down",
              "bird's-eye top-down view", "dutch tilt", "over-the-shoulder shot", "first-person POV"],
    "camera": ["static locked-off camera", "slow dolly push-in", "slow dolly pull-out",
               "camera pans left", "camera pans right", "camera tilts up",
               "camera orbits the subject", "tracking shot following the subject",
               "handheld camera with subtle shake", "crane shot rising up",
               "smooth zoom in", "aerial drone shot"],
    "lens": ["24mm wide lens", "35mm lens", "50mm lens",
             "85mm portrait lens, shallow depth of field", "200mm telephoto, compressed",
             "macro lens", "anamorphic lens with lens flare"],
    "light": ["golden hour warm light", "blue hour", "night, moody lighting",
              "soft studio three-point lighting", "rim backlight", "silhouette, strong backlight",
              "bright high-key lighting", "dramatic low-key lighting",
              "neon practical lights", "soft overcast light"],
    "mood": ["cinematic film still, highly detailed", "dreamy, soft, ethereal",
             "tense, dramatic", "epic, grand scale", "film noir, high contrast",
             "warm and cozy", "cold, desaturated", "vibrant, saturated colours"],
}
CINEMATIC_FIELDS = ("shot", "angle", "camera", "lens", "light", "mood")


def cinematic_suffix(opts):
    """Join the chosen cinematic phrases (shot/angle/camera/lens/light/mood) into a
    prompt suffix. Only camera-related fields make sense for a still image, but extra
    ones do no harm."""
    if not isinstance(opts, dict):
        return ""
    parts = [str(opts.get(k)).strip() for k in CINEMATIC_FIELDS
             if opts.get(k) and str(opts.get(k)).strip()]
    return (", " + ", ".join(parts)) if parts else ""


def _model_in(folder, name):
    return ROOT / "ComfyUI" / "models" / folder / name


def video_models(comfy):
    unet = comfy.find_file("UNETLoader", "unet_name", "wan2.2_ti2v")
    clip = comfy.find_file("CLIPLoader", "clip_name", "umt5")
    vae = comfy.find_file("VAELoader", "vae_name", "wan2.2_vae")
    if not (unet and clip and vae):
        raise RuntimeError("Video model files are missing. Run the setup again and download the Wan 2.2 video model.")
    # Catch an incomplete download (same failure that corrupted the SDXL model) before ComfyUI crashes.
    incomplete = []
    for folder, name in (("diffusion_models", unet), ("text_encoders", clip), ("vae", vae)):
        f = _model_in(folder, name)
        if f.exists() and str(f).lower().endswith(".safetensors") and not safetensors_complete(f):
            incomplete.append(name)
    if incomplete:
        raise RuntimeError("The video model didn't download fully: " + ", ".join(incomplete)
                           + ".\nRun the setup again to finish it (it resumes where it stopped), then try again.")
    return unet, clip, vae


def wan22_workflow(unet, clip, vae, prompt, negative=VIDEO_NEGATIVE, width=1280, height=704,
                   frames=FRAMES_PER_PART, start_image=None, seed=None, steps=20, cfg=5.0,
                   shift=None, sampler="uni_pc", scheduler="simple", prefix="video"):
    """Wan 2.2 5B. With start_image (an uploaded ComfyUI name) the clip continues from that picture.
    Saves every frame as a PNG so clips can be chained and joined exactly.
    shift/sampler/scheduler control motion coherence and accuracy; shift auto-matches steps."""
    seed = seed if seed is not None else random.randint(1, 2**31)
    if shift is None:
        shift = video_shift_for(steps)
    latent = {"vae": ["3", 0], "width": width, "height": height, "length": frames, "batch_size": 1}
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": clip, "type": "wan"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["2", 0]}},
        "6": {"class_type": "Wan22ImageToVideoLatent", "inputs": latent},
        "7": {"class_type": "ModelSamplingSD3", "inputs": {"shift": float(shift), "model": ["1", 0]}},
        "8": {"class_type": "KSampler", "inputs": {
            "seed": seed, "steps": steps, "cfg": cfg, "sampler_name": sampler, "scheduler": scheduler,
            "denoise": 1.0, "model": ["7", 0], "positive": ["4", 0], "negative": ["5", 0],
            "latent_image": ["6", 0]}},
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": prefix}},
    }
    if start_image:
        wf["11"] = {"class_type": "LoadImage", "inputs": {"image": start_image}}
        wf["12"] = {"class_type": "ImageScale", "inputs": {"image": ["11", 0], "upscale_method": "lanczos",
                                                           "width": width, "height": height, "crop": "center"}}
        latent["start_image"] = ["12", 0]
    return wf


def _encode_frames(files, out_mp4, fw, fh, fps=None, sharpen=True):
    """Encode a list of PNG frames into one mp4 at the final size. Used for each saved part."""
    files = list(files)
    if not files:
        return None
    fps = fps or VIDEO_FPS
    tmp = Path(out_mp4).parent / ("_seq_" + Path(out_mp4).stem)
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        for j, f in enumerate(files):
            shutil.copy(f, tmp / f"f{j:06}.png")
        vf = f"scale={fw}:{fh}:flags=lanczos:force_original_aspect_ratio=increase,crop={fw}:{fh}"
        if sharpen:
            vf += ",unsharp=5:5:0.4"
        ffmpeg(["-framerate", VIDEO_FPS, "-i", tmp / "f%06d.png", "-vf", vf + ",format=yuv420p",
                "-r", f"{fps}", "-c:v", "libx264", "-preset", "medium", "-crf", "18", out_mp4])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return Path(out_mp4)


def make_continuous_video(shots, out_mp4, quality="1080p", aspect="wide", start_image=None,
                          seed=None, work_dir=None, max_seconds=None, steps=24, smooth=False,
                          sharpen=True, cfg=5.0, negative=VIDEO_NEGATIVE, crossfade=0.3, deflicker=True,
                          shift=None, sampler="uni_pc", scheduler="simple"):
    """Make one smooth video from a list of shot prompts (~5 s each).
    Every part starts from the last frame of the part before, so the action flows on.
    start_image: optional picture file to begin from. Returns the mp4 path."""
    comfy = Comfy()
    if not comfy.ensure():
        raise RuntimeError("ComfyUI is not running.")
    unet, clip, vae = video_models(comfy)
    gw, gh = VIDEO_SIZES[(quality, aspect)]
    fw, fh = FINAL_SIZES[(quality, aspect)]
    work = Path(work_dir or Path(out_mp4).parent / (Path(out_mp4).stem + "_parts"))
    frames_dir = work / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    seed = seed if seed is not None else random.randint(1, 2**31)
    current = comfy.upload(start_image) if start_image else None
    count = 0
    # Each finished part is saved as its own clip next to the final video, so a part is
    # never lost if a later part fails. They are named <name>_part01.mp4, _part02.mp4, ...
    parts_out = Path(out_mp4).parent / "parts"
    parts_out.mkdir(parents=True, exist_ok=True)
    stem = Path(out_mp4).stem
    saved_parts = []
    failed_at = None
    for i, shot in enumerate(shots, 1):
        print(f"\n  Part {i}/{len(shots)}: {shot[:90]}")
        try:
            wf = wan22_workflow(unet, clip, vae, shot, negative=negative, width=gw, height=gh, start_image=current,
                                seed=seed + i, steps=steps, cfg=cfg, shift=shift, sampler=sampler,
                                scheduler=scheduler, prefix=f"studio_part{i:03}")
            part_dir = work / f"part{i:03}"
            files = sorted(f for f in comfy.run(wf, part_dir) if f.suffix.lower() == ".png")
            if not files:
                raise RuntimeError("No frames came back from ComfyUI.")
        except Exception as e:
            print(f"  [X] part {i} failed: {str(e)[:160]}")
            failed_at = i
            break
        # save THIS part as a standalone clip immediately (so it survives any later failure)
        part_clip = parts_out / f"{stem}_part{i:02}.mp4"
        try:
            _encode_frames(files, part_clip, fw, fh, fps=VIDEO_FPS, sharpen=sharpen)
            saved_parts.append(part_clip)
            print(f"  [saved] {part_clip.name}")
        except Exception as e:
            print(f"  [!] could not save part {i} clip: {str(e)[:120]}")
        # skip the first frame of later parts - it repeats the previous part's last frame
        for f in (files[1:] if (current and i > 1) else files):
            shutil.copy(f, frames_dir / f"f{count:06}.png")
            count += 1
        current = comfy.upload(files[-1])
        print(f"  [OK] part {i} done ({len(files) / VIDEO_FPS:.1f}s)")
    if count == 0:
        raise RuntimeError("The first video part failed, so there is nothing to save. "
                           "On a 6 GB card, try 480p and a shorter clip.")
    if failed_at:
        print(f"\n  [!] Stopped at part {failed_at}. Keeping the {len(saved_parts)} finished part(s) "
              f"and joining them into the video so your work isn't lost.")
    if quality == "1080p-ai":
        print("\n  AI upscaling every frame to 1080p (sharper - takes a while)...")
        up_dir = work / "frames_up"
        ai_upscale_files(sorted(frames_dir.glob("f*.png")), up_dir, fw, fh, comfy)
        frames_dir = up_dir
    vf = f"scale={fw}:{fh}:flags=lanczos:force_original_aspect_ratio=increase,crop={fw}:{fh}"
    if deflicker:
        vf += ",deflicker=mode=pm:size=10"   # evens out brightness flicker between frames/parts
    out_fps = VIDEO_FPS
    if smooth:
        out_fps = 48
        vf += f",minterpolate=fps={out_fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    if sharpen:
        vf += ",unsharp=5:5:0.4"           # gentle sharpen to recover detail
    args = ["-framerate", VIDEO_FPS, "-i", frames_dir / "f%06d.png", "-vf", vf + ",format=yuv420p",
            "-r", f"{out_fps}", "-c:v", "libx264", "-preset", "medium", "-crf", "18"]
    if max_seconds:
        args += ["-t", f"{max_seconds:.2f}"]
    ffmpeg(args + [out_mp4])
    # Smooth the seams between parts: crossfade the saved part clips so the video does not
    # jump hard from one chunk to the next. Falls back to the hard-cut version if it fails.
    if crossfade and crossfade > 0 and len(saved_parts) > 1 and quality != "1080p-ai":
        try:
            _xfade_concat(saved_parts, out_mp4, dur=crossfade, smooth=smooth, deflicker=deflicker)
            print(f"  [OK] crossfaded {len(saved_parts)} parts for smooth transitions")
        except Exception as e:
            print("  [!] crossfade skipped (kept hard-cut version): " + str(e)[:90])
    return Path(out_mp4)


def _xfade_concat(clips, out_mp4, dur=0.3, smooth=False, deflicker=True):
    """Join clips with a short crossfade at each seam (smooth transitions between parts)."""
    clips = [Path(c) for c in clips if Path(c).exists()]
    if not clips:
        raise RuntimeError("no clips to join")
    if len(clips) == 1:
        shutil.copy(clips[0], out_mp4)
        return Path(out_mp4)
    durs = [media_duration(c) for c in clips]
    inputs = []
    for c in clips:
        inputs += ["-i", str(c)]
    filt = ""
    last = "[0:v]"
    total = durs[0]
    for i in range(1, len(clips)):
        off = max(0.0, total - dur)
        out_label = "[vout]" if i == len(clips) - 1 else f"[x{i}]"
        filt += f"{last}[{i}:v]xfade=transition=fade:duration={dur}:offset={off:.3f}{out_label};"
        last = out_label
        total = total + durs[i] - dur
    mapl = "[vout]"
    post = ""
    if deflicker:
        post += "deflicker=mode=pm:size=10,"
    if smooth:
        post += "minterpolate=fps=48:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,"
    if post:
        filt += f"[vout]{post.rstrip(',')}[vfin];"
        mapl = "[vfin]"
    filt = filt.rstrip(";")
    ffmpeg(inputs + ["-filter_complex", filt, "-map", mapl,
                     "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", out_mp4])
    return Path(out_mp4)


def safetensors_complete(path):
    """True only if a .safetensors file is fully downloaded (not truncated).
    Reads the header and checks the largest tensor still fits inside the file -
    this catches the 'extends past the end of the file' crash from a failed download."""
    try:
        path = Path(path)
        size = path.stat().st_size
        if size < 16:
            return False
        with open(path, "rb") as f:
            n = int.from_bytes(f.read(8), "little")
            if n <= 0 or n > 200_000_000 or 8 + n > size:
                return False
            header = json.loads(f.read(n).decode("utf-8"))
        max_end = 0
        for name, meta in header.items():
            if name == "__metadata__" or not isinstance(meta, dict):
                continue
            off = meta.get("data_offsets")
            if isinstance(off, list) and len(off) == 2:
                max_end = max(max_end, int(off[1]))
        return size >= 8 + n + max_end
    except Exception:
        return False


def checkpoint_file(name):
    return ROOT / "ComfyUI" / "models" / "checkpoints" / name


def find_vae(fragment=""):
    """Find a dedicated VAE file (e.g. vae-ft-mse) that fixes washed-out colours, or None."""
    d = ROOT / "ComfyUI" / "models" / "vae"
    if not d.exists():
        return None
    files = sorted(list(d.glob("*.safetensors")) + list(d.glob("*.pt")) + list(d.glob("*.ckpt")))
    if not files:
        return None
    if fragment:
        for f in files:
            if fragment.lower() in f.name.lower():
                return f.name
    # prefer an ft-mse / sd vae over a video vae (wan)
    pref = [f for f in files if "wan" not in f.name.lower()]
    return (pref or files)[0].name


def find_embedding(fragment):
    d = ROOT / "ComfyUI" / "models" / "embeddings"
    if not d.exists():
        return None
    for f in sorted(list(d.glob("*.safetensors")) + list(d.glob("*.pt"))):
        if fragment.lower() in f.name.lower():
            return f.stem
    return None


def find_lora(fragment):
    """Find a LoRA file (e.g. the LCM speed LoRA) by a name fragment, or None."""
    d = ROOT / "ComfyUI" / "models" / "loras"
    if not d.exists():
        return None
    for f in sorted(d.glob("*.safetensors")):
        if fragment.lower() in f.name.lower():
            return f.name
    return None


def checkpoint_is_ok(name):
    """A checkpoint is usable unless it is a truncated .safetensors from a failed download."""
    p = checkpoint_file(name)
    if not p.exists():
        return True  # ComfyUI listed it; trust ComfyUI for non-standard locations
    if str(p).lower().endswith(".safetensors"):
        return safetensors_complete(p)
    return True


def valid_checkpoints(comfy):
    """ComfyUI's checkpoints minus any that are incomplete/corrupt."""
    all_ck = comfy.checkpoints()
    good = [c for c in all_ck if checkpoint_is_ok(c)]
    bad = [c for c in all_ck if c not in good]
    return good, bad


def pick_checkpoint(comfy):
    good, bad = valid_checkpoints(comfy)
    if not good:
        if bad:
            raise RuntimeError("Your image model looks incomplete (a download didn't finish): "
                               + ", ".join(bad) + ".\nRun the setup again to finish it, or delete it and use SD 1.5.")
        raise RuntimeError("No image model found. Run the setup again and download SDXL or SD 1.5.")
    if bad:
        print("  [!] Skipping an incomplete model: " + ", ".join(bad) + " (re-run setup to finish it).")
    if len(good) == 1:
        return good[0]
    return good[choose("Which image model?", good)]


def image_size(ckpt, aspect):
    """aspect: 'square', 'wide' (16:9) or 'tall' (9:16). SDXL gets bigger sizes than SD 1.5."""
    xl = "xl" in ckpt.lower()
    sizes = {"square": (1024, 1024) if xl else (512, 512),
             "wide": (1344, 768) if xl else (768, 432),
             "tall": (768, 1344) if xl else (432, 768)}
    return sizes[aspect]


def webp_to_mp4(webp, mp4, fps=16):
    """Convert ComfyUI's animated WEBP into an MP4 using Pillow + FFmpeg."""
    from PIL import Image, ImageSequence
    frames_dir = Path(mp4).parent / (Path(mp4).stem + "_frames")
    frames_dir.mkdir(exist_ok=True)
    with Image.open(webp) as im:
        for i, frame in enumerate(ImageSequence.Iterator(im)):
            frame.convert("RGB").save(frames_dir / f"f{i:05}.png")
    ffmpeg(["-framerate", fps, "-i", frames_dir / "f%05d.png", "-c:v", "libx264",
            "-pix_fmt", "yuv420p", "-crf", "18", mp4])
    shutil.rmtree(frames_dir, ignore_errors=True)


# ------------------------------------------------------------------ Voice (text to speech)
_kokoro = {}

KOKORO_VOICES = {
    "af_heart": "US female, warm (best)", "af_bella": "US female, bright", "af_nicole": "US female, soft",
    "am_michael": "US male, calm", "am_fenrir": "US male, deep", "am_puck": "US male, lively",
    "bf_emma": "UK female", "bm_george": "UK male, storyteller", "bm_fable": "UK male, narrator",
}


def tts(text, out_wav, voice=None, speed=None):
    """Make speech from text. Uses Kokoro AI voice if installed, else the built-in Windows voice."""
    voice = voice or settings()["voice"]
    speed = speed or float(settings().get("voice_speed", 1.0))
    out_wav = Path(out_wav)
    try:
        import numpy as np
        import soundfile as sf
        from kokoro import KPipeline
        lang = voice[0]
        if lang not in _kokoro:
            _kokoro[lang] = KPipeline(lang_code=lang)
        parts = []
        for _, _, audio in _kokoro[lang](text, voice=voice, speed=speed):
            if audio is None:
                continue
            parts.append(audio.numpy() if hasattr(audio, "numpy") else np.asarray(audio))
        if not parts:
            raise RuntimeError("no audio")
        sf.write(str(out_wav), np.concatenate(parts), 24000)
        return out_wav
    except ImportError:
        pass
    import pyttsx3
    engine = pyttsx3.init()
    engine.setProperty("rate", int(175 * speed))
    engine.save_to_file(text, str(out_wav))
    engine.runAndWait()
    return out_wav


def kokoro_installed():
    try:
        import kokoro  # noqa
        return True
    except ImportError:
        return False


# ------------------------------------------------------------------ AI upscaling (Real-ESRGAN via ComfyUI)
def upscale_model(comfy):
    for name in comfy._options("UpscaleModelLoader", "model_name"):
        return name
    return None


def upscale_workflow(image_name, model_name, width=None, height=None, prefix="upscaled"):
    wf = {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": model_name}},
        "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},
        "5": {"class_type": "SaveImage", "inputs": {"images": ["3", 0], "filename_prefix": prefix}},
    }
    if width and height:
        wf["4"] = {"class_type": "ImageScale", "inputs": {"image": ["3", 0], "upscale_method": "lanczos",
                                                          "width": width, "height": height, "crop": "center"}}
        wf["5"]["inputs"]["images"] = ["4", 0]
    return wf


def ai_upscale_files(files, out_dir, width=None, height=None, comfy=None):
    """AI-upscale a list of pictures. Output files keep the same names, in out_dir."""
    comfy = comfy or Comfy()
    if not comfy.ensure():
        raise RuntimeError("ComfyUI is not running.")
    model = upscale_model(comfy)
    if not model:
        raise RuntimeError("No AI upscaler found. Run setup again and download the upscaler (Real-ESRGAN).")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_tmp"
    for i, f in enumerate(files, 1):
        print(f"\r  Upscaling {i}/{len(files)}", end="", flush=True)
        name = comfy.upload(f)
        res = comfy.run(upscale_workflow(name, model, width, height), tmp)
        if res:
            res[0].replace(out_dir / Path(f).with_suffix(".png").name)
            for extra in res[1:]:
                extra.unlink(missing_ok=True)
    print()
    shutil.rmtree(tmp, ignore_errors=True)
    return out_dir


# ------------------------------------------------------------------ speech-to-text (shared)
_whisper = {}


def get_whisper():
    from faster_whisper import WhisperModel
    size = settings().get("whisper_model", "small")
    if size not in _whisper:
        print(f"  Loading speech-to-text ({size})...")
        _whisper[size] = WhisperModel(size, device="auto", compute_type="int8")
    return _whisper[size]


def whisper_installed():
    try:
        import faster_whisper  # noqa
        return True
    except ImportError:
        return False


# ------------------------------------------------------------------ helper programs in their own Python
def worker_python(venv):
    for p in (ROOT / venv / "Scripts" / "python.exe", ROOT / venv / "bin" / "python"):
        if p.exists():
            return p
    return None


WORKER_PROCS = []


def run_worker(venv, script, args):
    """Run studio/workers/<script> inside ROOT/<venv> (voice cloning, music, sound effects)."""
    py = worker_python(venv)
    if not py:
        print(f"  [X] This add-on is not installed ({venv}). Run the setup again and choose it.")
        return False
    job = ROOT / "outputs" / "_job.json"
    job.parent.mkdir(parents=True, exist_ok=True)
    job.write_text(json.dumps(args), encoding="utf-8")
    kwargs = {"env": os.environ.copy()}
    if sys.platform.startswith("win"):
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW - no stray black console per job
    proc = subprocess.Popen([str(py), str(STUDIO_DIR / "workers" / script), str(job)], **kwargs)
    WORKER_PROCS.append(proc)
    try:
        proc.wait()
    finally:
        try:
            WORKER_PROCS.remove(proc)
        except ValueError:
            pass
        job.unlink(missing_ok=True)
    return proc.returncode == 0


def stop_all():
    """Panic / kill switch: stop the image-video engine and every running helper at once.
    Nothing of the owner's is deleted or sent anywhere - this only halts work in progress."""
    stopped = 0
    try:
        if COMFY_PROC[0] is not None and COMFY_PROC[0].poll() is None:
            stopped += 1
    except Exception:
        pass
    stop_comfy()
    for p in list(WORKER_PROCS):
        try:
            if p.poll() is None:
                p.terminate()
                stopped += 1
        except Exception:
            pass
    return stopped


# ---------------------------------------------------------------- Golden Copy
def golden_dir():
    return ROOT / "golden"


def golden_info():
    g = golden_dir()
    zf = g / "app.zip"
    st = g / "settings.json"
    if not zf.exists():
        return {"exists": False}
    import datetime
    return {"exists": True,
            "when": datetime.datetime.fromtimestamp(zf.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            "size_mb": round(zf.stat().st_size / 1e6, 1),
            "has_settings": st.exists()}


def golden_make():
    """Save an untouched copy of the app's own code + current settings, so the owner can always get back
    to a known-good version. Does not touch or read the owner's personal files."""
    import zipfile
    g = golden_dir()
    g.mkdir(parents=True, exist_ok=True)
    # settings
    sf = SETTINGS_FILE if 'SETTINGS_FILE' in globals() else (ROOT / "settings.json")
    if Path(sf).exists():
        shutil.copy2(sf, g / "settings.json")
    # app code (the studio folder itself) - skip caches
    zf = g / "app.zip"
    base = STUDIO_DIR
    with zipfile.ZipFile(zf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in base.rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".pyc",):
                z.write(f, f.relative_to(base.parent))
    return golden_info()


def golden_restore_settings():
    """Bring back the settings from the Golden Copy (instant, safe). App code is restored manually from
    golden/app.zip so a running program is never overwritten underneath itself."""
    g = golden_dir()
    st = g / "settings.json"
    if not st.exists():
        raise RuntimeError("No Golden Copy settings saved yet.")
    sf = SETTINGS_FILE if 'SETTINGS_FILE' in globals() else (ROOT / "settings.json")
    shutil.copy2(st, sf)
    return True


def folder_size(path):
    total = 0
    for p in Path(path).rglob("*"):
        try:
            if p.is_file():
                total += p.stat().st_size
        except OSError:
            pass
    return total


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024
