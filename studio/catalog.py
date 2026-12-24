"""AI Catalog: every model, engine and tool - what it needs, what your laptop has, and one-click install.
Requirements: ram/vram in GB (min = runs, rec = runs well). disk = download size in GB (approx.)."""
import re
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

import common as c


def item(name, cat, what, ram=(8, 16), vram=(0, 0), disk=1.0, nvidia=False, install=None, basic="",
         licence="", note=""):
    return {"name": name, "cat": cat, "what": what, "ram_min": ram[0], "ram_rec": ram[1], "vram_min": vram[0],
            "vram_rec": vram[1], "disk": disk, "nvidia": nvidia, "install": install or ("builtin",),
            "basic": basic, "licence": licence, "note": note}


HF = "https://huggingface.co"
W22 = f"{HF}/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files"

CATALOG = [
    # ---------------- text models (Ollama)
    item("qwen3.5:4b", "Text models", "Small all-rounder: chat + understands pictures", (8, 12), (0, 8), 4,
         install=("ollama", "qwen3.5:4b"), licence="Apache 2.0"),
    item("qwen3.5:9b", "Text models", "Everyday chat, writing, picture questions", (12, 16), (0, 12), 7.6,
         install=("ollama", "qwen3.5:9b"), licence="Apache 2.0"),
    item("gemma4:12b", "Text models", "Strong chat, reasoning and vision", (16, 24), (0, 16), 8,
         install=("ollama", "gemma4:12b"), licence="Apache 2.0"),
    item("qwen3.5:27b", "Text models", "Smartest local writer/analyst (slow without a big GPU)", (32, 48), (0, 24), 20,
         install=("ollama", "qwen3.5:27b"), licence="Apache 2.0", basic="qwen3.5:9b"),
    item("gpt-oss:20b", "Text models", "Step-by-step reasoning (maths, planning, logic)", (16, 24), (0, 16), 13,
         install=("ollama", "gpt-oss:20b"), licence="Apache 2.0"),
    item("llama3.2:3b", "Text models", "Older small chat model (fast)", (8, 8), (0, 4), 2,
         install=("ollama", "llama3.2:3b"), licence="Llama licence"),
    item("gemma3:1b", "Tiny & fast", "Instant answers for quick jobs / auto-picker", (4, 4), (0, 0), 0.8,
         install=("ollama", "gemma3:1b"), licence="Gemma licence"),
    item("gemma3:270m", "Tiny & fast", "Ultra-tiny helper for simple tasks", (2, 4), (0, 0), 0.3,
         install=("ollama", "gemma3:270m"), licence="Gemma licence"),
    item("gemma3:4b", "Vision", "Smallest reliable picture-understanding model", (8, 12), (0, 6), 3.3,
         install=("ollama", "gemma3:4b"), licence="Gemma licence"),
    # ---------------- coding
    item("qwen3-coder:30b", "Coding models", "Best local coding agent model (works like Claude Code)", (32, 48), (0, 24), 19,
         install=("ollama", "qwen3-coder:30b"), licence="Apache 2.0", basic="qwen2.5-coder:14b",
         note="Only ~3B of its 30B work at a time, so it runs faster on CPU than its size suggests."),
    item("devstral", "Coding models", "Agent coding across many files", (32, 32), (0, 16), 14,
         install=("ollama", "devstral"), licence="Apache 2.0", basic="qwen2.5-coder:14b"),
    item("qwen2.5-coder:14b", "Coding models", "Good coder for 16 GB laptops", (16, 24), (0, 12), 9,
         install=("ollama", "qwen2.5-coder:14b"), licence="Apache 2.0"),
    item("qwen2.5-coder:7b", "Coding models", "Light coder for 8-16 GB laptops", (8, 16), (0, 8), 4.7,
         install=("ollama", "qwen2.5-coder:7b"), licence="Apache 2.0"),
    item("qwen2.5-coder:1.5b", "Coding models", "Instant code autocomplete in VS Code", (4, 8), (0, 0), 1,
         install=("ollama", "qwen2.5-coder:1.5b"), licence="Apache 2.0"),
    item("embeddinggemma:300m", "Embeddings", "Project search inside folders you open in VS Code", (4, 8), (0, 0), 0.6,
         install=("ollama", "embeddinggemma:300m"), licence="Gemma licence"),
    item("nomic-embed-text", "Embeddings", "Project search (current default)", (4, 8), (0, 0), 0.3,
         install=("ollama", "nomic-embed-text"), licence="Apache 2.0"),
    # ---------------- text engines (choose in Settings > Text AI engine)
    item("Ollama", "Text engines", "Default engine - simple, reliable", (8, 16), install=("app", "Ollama.Ollama", "https://ollama.com/download")),
    item("LM Studio", "Text engines", "Polished app, model browser, runs several models at once", (8, 16),
         install=("app", "ElementLabs.LMStudio", "https://lmstudio.ai"), note="Use its local server only - not the cloud 'Bionic' app."),
    item("Jan", "Text engines", "Open-source, privacy-focused app", (8, 16), install=("app", "Jan.Jan", "https://jan.ai")),
    item("llama.cpp", "Text engines", "Fastest engine, full control, widest hardware support", (8, 16),
         install=("app", "ggml.llamacpp", "https://github.com/ggml-org/llama.cpp/releases")),
    item("Microsoft Foundry Local", "Text engines", "Microsoft's engine, tuned for laptop NPU/GPU/CPU", (8, 16),
         install=("app", "Microsoft.FoundryLocal", "https://github.com/microsoft/Foundry-Local")),
    item("LocalAI", "Text engines", "One local server for text, images and voice", (8, 16),
         install=("app", None, "https://localai.io")),
    item("KoboldCpp", "Text engines", "Great for long stories and role-play", (8, 16),
         install=("app", None, "https://github.com/LostRuins/koboldcpp/releases")),
    item("Lemonade (AMD)", "Text engines", "Best engine for AMD Ryzen AI laptops", (8, 16),
         install=("app", None, "https://lemonade-server.ai")),
    item("GPT4All", "Text engines", "Simple install-and-forget app", (8, 16), install=("app", "Nomic.GPT4All", "https://www.nomic.ai/gpt4all")),
    # ---------------- speed boosters
    item("OpenVINO (Intel)", "Speed boosters", "Big speed-up on Intel CPUs, iGPUs and NPUs", (8, 16),
         install=("pip", "venv", ["openvino", "openvino-genai"])),
    item("ONNX Runtime DirectML", "Speed boosters", "Uses almost any Windows graphics card", (8, 16),
         install=("pip", "venv", ["onnxruntime-directml"])),
    item("NVIDIA TensorRT", "Speed boosters", "Faster images/video on NVIDIA RTX", (16, 16), (8, 12), 3, nvidia=True,
         install=("app", None, "https://developer.nvidia.com/tensorrt")),
    # ---------------- image
    item("ComfyUI", "Image & video engines", "Engine for images, video and upscaling (built in)", (16, 32), (4, 8), 5,
         install=("setup", "Image & Video AI step")),
    item("InvokeAI", "Image & video engines", "Beautiful canvas: paint, erase objects, extend pictures", (16, 32), (4, 8), 10,
         install=("app", None, "https://github.com/invoke-ai/InvokeAI/releases")),
    item("Stable Diffusion WebUI Forge", "Image & video engines", "Fast images on low graphics memory", (16, 16), (4, 6), 8,
         install=("app", None, "https://github.com/lllyasviel/stable-diffusion-webui-forge")),
    item("SD.Next", "Image & video engines", "Advanced image tool, many models, Intel/AMD support", (16, 16), (4, 8), 8,
         install=("app", None, "https://github.com/vladmandic/sdnext")),
    item("Fooocus", "Image & video engines", "Very simple, high-quality images", (16, 16), (4, 8), 10, nvidia=True,
         install=("app", None, "https://github.com/lllyasviel/Fooocus")),
    item("SDXL", "Image models", "High-quality pictures", (16, 32), (6, 8), 7, basic="SD 1.5",
         install=("comfy", f"{HF}/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors",
                  "checkpoints", "sd_xl_base_1.0.safetensors"), licence="OpenRAIL++ (commercial OK)"),
    item("SD 1.5", "Image models", "Lighter pictures, works on CPU", (8, 16), (0, 4), 4,
         install=("comfy", f"{HF}/stable-diffusion-v1-5/stable-diffusion-v1-5/resolve/main/v1-5-pruned-emaonly.safetensors",
                  "checkpoints", "v1-5-pruned-emaonly.safetensors"), licence="OpenRAIL"),
    item("Real-ESRGAN 4x", "Image models", "AI upscaling for sharp 1080p/4K", (8, 16), (0, 4), 0.07,
         install=("comfy", f"{HF}/lllyasviel/Annotators/resolve/main/RealESRGAN_x4plus.pth", "upscale_models",
                  "RealESRGAN_x4plus.pth"), licence="BSD"),
    item("LCM speed LoRA (SD 1.5)", "Image models", "Near-instant images - turns on Fast mode", (8, 16), (0, 6), 0.14,
         install=("comfy", f"{HF}/latent-consistency/lcm-lora-sdv1-5/resolve/main/pytorch_lora_weights.safetensors",
                  "loras", "lcm-lora-sdv1-5.safetensors"), licence="OpenRAIL++ (commercial OK, no cap)",
         note="Local only. After installing, choose 'Fast' in Image Studio."),
    item("Better colours VAE (ft-mse)", "Image models", "Fixes washed-out / grey colours in SD 1.5 pictures", (8, 16), (0, 4), 0.34,
         install=("comfy", f"{HF}/stabilityai/sd-vae-ft-mse-original/resolve/main/vae-ft-mse-840000-ema-pruned.safetensors",
                  "vae", "vae-ft-mse-840000.safetensors"), licence="MIT",
         note="Local only. Used automatically once installed - richer, cleaner colours."),
    item("EasyNegative (quality fix)", "Image models", "One word that removes many common flaws (bad hands, blur, artifacts)", (8, 16), (0, 4), 0.01,
         install=("comfy", f"{HF}/gsdf/EasyNegative/resolve/main/EasyNegative.safetensors",
                  "embeddings", "EasyNegative.safetensors"), licence="CreativeML OpenRAIL-M",
         note="Local only. Added to the negative prompt automatically once installed."),
    item("LTX-Video 2B Distilled", "Video models", "Fast, light video on 6 GB (quick drafts, 5 s clips)", (16, 32), (6, 8), 6,
         nvidia=True, basic="Pictures with camera motion (Story > video, fast mode)",
         install=("comfy", "https://huggingface.co/Lightricks/LTX-Video/resolve/main/ltxv-2b-0.9.6-distilled.safetensors",
                  "checkpoints", "ltxv-2b-0.9.6-distilled.safetensors"), licence="Apache 2.0 (commercial OK)",
         note="Best video option for your RTX 2060 - much faster than Wan 2.2, lower quality."),
    item("AnimateDiff motion (SD 1.5)", "Video models", "Light video that fits 6 GB (animates your SD 1.5)", (16, 32), (0, 6), 1.8,
         nvidia=True, basic="LTX-Video 2B",
         install=("comfy", f"{HF}/guoyww/animatediff/resolve/main/mm_sd_v15_v2.ckpt",
                  "animatediff_models", "mm_sd_v15_v2.ckpt"), licence="Apache 2.0 (commercial OK)",
         note="Local only. Needs the AnimateDiff-Evolved node (added in the laptop step); Wan stays available."),
    item("WanGP (low-VRAM Wan)", "Video models", "Wan tuned for small GPUs (middle option)", (16, 32), (6, 8), 10,
         nvidia=True, basic="LTX-Video 2B", install=("app", None, "https://github.com/deepbeepmeep/Wan2GP"),
         licence="Apache 2.0", note="Install as a separate app; good when Wan 2.2 is too heavy."),
    item("Wan 2.2 video (5B)", "Video models", "Text/picture-to-video, 1080p, 5-10 s clips, long videos", (32, 32), (6, 12), 17,
         nvidia=True, basic="Pictures with camera motion (Story > video, fast mode)",
         note="6-8 GB cards: works using RAM as overflow (needs 32 GB RAM) - expect long waits per 5 s part; test short clips first.",
         install=("comfyset", [(f"{W22}/diffusion_models/wan2.2_ti2v_5B_fp16.safetensors", "diffusion_models", "wan2.2_ti2v_5B_fp16.safetensors"),
                               (f"{HF}/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", "text_encoders", "umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
                               (f"{W22}/vae/wan2.2_vae.safetensors", "vae", "wan2.2_vae.safetensors")]),
         licence="Apache 2.0 (commercial OK)"),
    # ---------------- voice & audio
    item("Kokoro voices", "Voice", "Natural AI voices (runs on CPU)", (8, 8), disk=1,
         install=("pip", "venv", ["kokoro", "soundfile", "misaki[en]"]), licence="Apache 2.0"),
    item("Whisper (faster-whisper)", "Voice", "Speech-to-text and captions", (8, 16), disk=1,
         install=("pip", "venv", ["faster-whisper"]), licence="MIT"),
    item("whisper.cpp", "Voice", "Very fast speech-to-text on CPU", (4, 8), disk=0.5,
         install=("pip", "venv", ["pywhispercpp"]), licence="MIT"),
    item("Piper voices", "Voice", "Tiny instant voices for any laptop", (4, 4), disk=0.1,
         install=("pip", "venv", ["piper-tts"]), licence="MIT"),
    item("sherpa-onnx", "Voice", "Offline speech in/out, many languages", (4, 8), disk=0.5,
         install=("pip", "venv", ["sherpa-onnx"]), licence="Apache 2.0"),
    item("Chatterbox voice cloning", "Voice", "Speak in your own voice", (16, 16), (0, 6), 4,
         basic="Kokoro voices", install=("setup", "Voice cloning pack"), licence="MIT"),
    item("MusicGen", "Music & sound", "Background music generator", (16, 16), (0, 8), 3,
         basic="Your own royalty-free music + auto-loop", install=("setup", "Music & sound effects pack"),
         licence="NON-COMMERCIAL"),
    item("AudioLDM", "Music & sound", "Sound effects generator", (16, 16), (0, 6), 3,
         install=("setup", "Music & sound effects pack"), licence="NON-COMMERCIAL"),
    # ---------------- apps
    item("Aider coding agent", "Coding tools", "Builds and edits apps like Claude Code", (16, 32),
         install=("setup", "Coding agent pack"), licence="Apache 2.0"),
    item("VS Code + Continue", "Coding tools", "AI agent inside VS Code", (8, 16),
         install=("app", "Microsoft.VisualStudioCode", "https://code.visualstudio.com")),
    item("Audacity", "Editing apps", "Voice/audio editor", (4, 8), install=("app", "Audacity.Audacity", "https://www.audacityteam.org")),
    item("Shotcut", "Editing apps", "Video editor", (8, 16), install=("app", "Meltytech.Shotcut", "https://shotcut.org")),
    item("Krita", "Editing apps", "Painting and image editing (sketch to picture)", (8, 16), install=("app", "KDE.Krita", "https://krita.org")),
    item("GIMP", "Editing apps", "Photo editor", (8, 16), install=("app", "GIMP.GIMP.3", "https://www.gimp.org")),
]


# ------------------------------------------------------------------ checking
def verdict(it, sp):
    """('full'|'slow'|'basic'|'no', text)"""
    ram, vram = sp["ram_gb"], sp["vram_gb"]
    if it["nvidia"] and not sp["nvidia"]:
        if it["basic"]:
            return "basic", f"needs an NVIDIA card - Basic version: {it['basic']}"
        return "no", "needs an NVIDIA graphics card"
    # small text models (<= ~5 GB) run fine on the processor when there is plenty of RAM
    cpu_ok = it["cat"] in ("Text models", "Coding models", "Vision", "Tiny & fast", "Embeddings") and \
        it["disk"] <= 5 and ram >= it["ram_rec"]
    full = ram >= it["ram_rec"] and (it["vram_rec"] == 0 or vram >= it["vram_rec"] or cpu_ok)
    if full:
        return "full", "runs well"
    gpu_ok = it["vram_min"] == 0 or vram >= it["vram_min"]
    if ram >= it["ram_min"] and gpu_ok:
        return "slow", "works, but slower than ideal"
    if it["basic"]:
        return "basic", f"too heavy for now - Basic version: {it['basic']}"
    return "no", "too heavy for this laptop for now"


ICON = {"full": "[FULL] ", "slow": "[SLOW] ", "basic": "[BASIC]", "no": "[NO]   "}


def installed(it, ollama_models=None):
    kind = it["install"][0]
    if kind == "ollama":
        tag = it["install"][1]
        return any(m == tag or m == tag + ":latest" for m in (ollama_models or []))
    if kind == "comfy":
        return (c.ROOT / "ComfyUI" / "models" / it["install"][2] / it["install"][3]).exists()
    if kind == "comfyset":
        return all((c.ROOT / "ComfyUI" / "models" / f / n).exists() for _, f, n in it["install"][1])
    if kind == "pip":
        mod = {"misaki[en]": None}.get(it["install"][2][0], it["install"][2][0])
        mod = (mod or "").replace("-", "_").split("[")[0]
        mod = {"faster_whisper": "faster_whisper", "piper_tts": "piper", "onnxruntime_directml": "onnxruntime",
               "openvino": "openvino", "pywhispercpp": "pywhispercpp", "sherpa_onnx": "sherpa_onnx",
               "kokoro": "kokoro"}.get(mod, mod)
        try:
            __import__(mod)
            return True
        except Exception:
            return False
    if kind == "app" and it["install"][1]:
        exe = {"Ollama.Ollama": "ollama", "Microsoft.VisualStudioCode": "code"}.get(it["install"][1])
        return bool(exe and shutil.which(exe))
    return False


def requirements_line(it):
    gpu = f"{it['vram_min']}-{it['vram_rec']} GB video memory" if it["vram_rec"] else "no graphics card needed"
    if it["nvidia"]:
        gpu += " (NVIDIA)"
    return f"needs {it['ram_min']} GB RAM (best {it['ram_rec']} GB), {gpu}, ~{it['disk']} GB disk"


# ------------------------------------------------------------------ installing
def install(it):
    kind = it["install"][0]
    if kind == "builtin":
        print("  Already built into Local AI Studio.")
    elif kind == "ollama":
        if c.is_cloud_model(it["install"][1]):
            print("  [X] Cloud models are not allowed.")
            return
        import ollama
        print(f"  Downloading {it['name']} (~{it['disk']} GB)...")
        for p in ollama.pull(it["install"][1], stream=True):
            st = p.get("status", "") if isinstance(p, dict) else getattr(p, "status", "")
            done = (p.get("completed") if isinstance(p, dict) else getattr(p, "completed", None)) or 0
            tot = (p.get("total") if isinstance(p, dict) else getattr(p, "total", None)) or 0
            print(f"\r  {st[:45]:45} {str(done * 100 // tot) + '%' if tot else '':>5}", end="", flush=True)
        print("\n  [OK] Installed.")
    elif kind in ("comfy", "comfyset"):
        files = [it["install"][1:]] if kind == "comfy" else it["install"][1]
        for url, folder, name in files:
            dest = c.ROOT / "ComfyUI" / "models" / folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            print(f"  Downloading {name}...")
            res = subprocess.run(["curl.exe" if sys.platform.startswith("win") else "curl", "-L", "-C", "-",
                                  "--fail", "-o", str(dest), url])
            print("  [OK]" if res.returncode == 0 else "  [X] Download failed - try again to resume.")
    elif kind == "pip":
        venv, pkgs = it["install"][1], it["install"][2]
        py = c.worker_python(venv) or Path(sys.executable)
        print(f"  Installing {', '.join(pkgs)}...")
        res = subprocess.run([str(py), "-m", "pip", "install", *pkgs])
        print("  [OK] Installed. Restart Local AI Studio to use it." if res.returncode == 0 else "  [X] Install failed.")
    elif kind == "app":
        wid, url = it["install"][1], it["install"][2]
        if wid and shutil.which("winget"):
            print(f"  Installing {it['name']} with winget...")
            res = subprocess.run(["winget", "install", "--id", wid, "-e", "--accept-package-agreements",
                                  "--accept-source-agreements"])
            if res.returncode == 0:
                print("  [OK] Installed.")
                return
            print("  winget could not install it - opening the official website instead.")
        print(f"  Official page: {url}")
        webbrowser.open(url)
    elif kind == "setup":
        print(f"  This one is installed by the setup wizard: run it again and choose '{it['install'][1]}'.")


# ------------------------------------------------------------------ menus
def browse():
    import sysinfo
    sp = sysinfo.specs()
    t, _ = sysinfo.tier(sp)
    om = []
    try:
        om = c.list_models() if c.ollama_ok() else []
    except Exception:
        pass
    cats = list(dict.fromkeys(i["cat"] for i in CATALOG))
    while True:
        c.header(f"AI CATALOG   (your laptop: {sp['ram_gb']} GB RAM, {sp['gpu']} {sp['vram_gb']} GB, tier {t})")
        print("  [FULL] runs well  [SLOW] works but slower  [BASIC] lighter version now, full later  [NO] not yet")
        k = c.choose("Category", cats + ["Recommended for my laptop", "Back"], 1)
        if k == len(cats) + 1:
            return
        items = [i for i in CATALOG if i["cat"] == cats[k]] if k < len(cats) else \
            [i for i in CATALOG if verdict(i, sp)[0] == "full" and not installed(i, om)]
        if not items:
            print("  Nothing here.")
            c.pause()
            continue
        print()
        for n, it in enumerate(items, 1):
            v, why = verdict(it, sp)
            inst = "  (installed)" if installed(it, om) else ""
            print(f"  {n:2}) {ICON[v]} {it['name']:30} {it['what']}{inst}")
            print(f"        {requirements_line(it)}  -> {why}"
                  + (f"  | licence: {it['licence']}" if it["licence"] else ""))
            if it["note"]:
                print(f"        note: {it['note']}")
        pick = c.ask("Number to install / open (Enter = back)")
        if pick.isdigit() and 1 <= int(pick) <= len(items):
            it = items[int(pick) - 1]
            v, why = verdict(it, sp)
            if v in ("no", "basic") and not c.yes(f"{it['name']}: {why}. Install anyway?", "n"):
                continue
            if it["disk"] > sp["disk_free_gb"]:
                print(f"  [!] Needs ~{it['disk']} GB but only {sp['disk_free_gb']} GB is free.")
                continue
            install(it)
            c.pause()


def roadmap():
    """All planned feature ideas from docs/MASTER_PLAN.md - pick the ones you want built next."""
    plan = c.STUDIO_DIR.parent / "docs" / "MASTER_PLAN.md"
    if not plan.exists():
        plan = Path(c.settings().get("repo_dir", "")) / "docs" / "MASTER_PLAN.md"
    if not plan.exists():
        print("  MASTER_PLAN.md not found.")
        return
    text = plan.read_text(encoding="utf-8")
    ideas = {}
    for m in re.finditer(r"(?:·|:\*\*)\s*(\d{1,4}) ([^·\n]+)", text.split("## 4.")[-1].split("## 5.")[0]):
        ideas[int(m.group(1))] = m.group(2).strip()
    wish = set(c.settings().get("wishlist", []))
    c.header(f"FEATURE ROADMAP ({len(ideas)} ideas)")
    prio = [n for n in sorted(ideas) if ideas[n].startswith("★")]
    if prio:
        print("  ---- PRIORITY (must-have / high impact) ----")
        for n in prio:
            print(f"  {'[*]' if n in wish else '[ ]'} {n:4} {ideas[n]}")
        print("  ---- ALL OTHER IDEAS ----")
    for n in sorted(ideas):
        if n not in prio:
            print(f"  {'[*]' if n in wish else '[ ]'} {n:4} {ideas[n]}")
    print("\n  [*] = on your 'build next' list. ★ = priority. (B: ...) = Basic version when hardware is too weak.")
    raw = c.ask("Type numbers to add/remove from 'build next' (e.g. 7 6 16), Enter = done")
    for tok in raw.replace(",", " ").split():
        if tok.isdigit() and int(tok) in ideas:
            wish ^= {int(tok)}
    c.save_setting("wishlist", sorted(wish))
    if wish:
        print(f"  Build next: {', '.join(str(n) for n in sorted(wish))}  (give this list to a build session)")
