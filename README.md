# Local AI Studio

A private AI studio that runs **completely on your own Windows laptop**. No accounts, no subscriptions,
and nothing you make is uploaded anywhere.

| Area | What it does |
|---|---|
| **Chat & analysis** | Chat with a local AI. Ask questions about PDFs, Word, Excel and CSV files, and make charts |
| **Coding agent** | Works like Claude Code: builds new apps from a description, edits your projects, runs and fixes code (Aider + VS Code Continue agent) |
| **Stories & automation** | Story writer, audiobooks, and **idea → script → pictures/AI clips → narration → captions → finished video** |
| **Image AI & editing** | Text-to-image (SDXL / SD 1.5), AI restyle, background remover, **AI upscaling (Real-ESRGAN)**, thumbnail maker, quick adjustments |
| **Video AI & editing** | Wan 2.2 text/picture-to-video, **1080p**, **5 s or 10 s clips**, **long continuous videos made of small parts**, 60 fps smoothing, AI upscale to 1080p/4K, trim, join, crossfades, music, speed, reframe for Shorts |
| **Voice AI** | Natural AI voices (Kokoro), **voice cloning** (Chatterbox), speech-to-text, **word-highlight captions**, voice effects and clean-up |
| **Music & sound effects** | MusicGen background music (looped to any length) and AudioLDM sound effects |
| **My laptop & AI catalog** | Your specs, a benchmark with saved history, and a catalog of every model, engine and tool showing what it needs vs your laptop (FULL / SLOW / BASIC), with one-click install. Lets you switch the text engine (Ollama, LM Studio, Jan, llama.cpp, Foundry Local and others, local only) and pick roadmap features |
| **Manage** | Model manager, disk usage, cleanup, **privacy check and live connection monitor**, one-click update |

## Install

1. Get the files: download **LocalAIStudio-Setup.exe** or the ZIP from this repo's *Releases* or *Actions*
   page, or clone the repo with Git (cloning lets you use one-click updates).
2. Run **START HERE - Setup Local AI.bat**, or the installer, which starts it for you.
3. **Choose the drive** to keep the AI on (it needs about 60 GB for everything). Then answer Y/N to each step.
   The wizard checks your hardware and recommends models that fit it.

Desktop shortcuts: **Local AI Studio**, **Chat with Local AI**, **Local Coding Agent**,
**Image and Video AI (ComfyUI)** and **Local AI (Browser)**.

## Privacy: nothing leaves your laptop

The internet stays on, so the studio can download models and updates. Nothing about you or your work is ever sent out.

- **Local processing:** all AI runs on your laptop. Prompts, files, pictures, videos and voices are processed only there.
- **No telemetry or analytics:** switched off in Hugging Face libraries, Aider, VS Code, Continue and Open WebUI.
- **No cloud AI:** Ollama "cloud" models are refused, so your text never goes to an AI provider.
- **Laptop-only servers:** the AI servers listen on `127.0.0.1` only, so other devices can't reach them.
- **No upload, share or sync features.** Your creations stay in `<your drive>\LocalAI\outputs`.
- **Privacy monitor:** open *Manage → Privacy check & monitor* to see every internet connection the AI programs
  make while you use them. You should only see downloads from huggingface.co, ollama.com, github.com or pypi.org.

## Hardware guide

| Feature | Minimum | Good |
|---|---|---|
| Chat, analysis, stories | 8 GB RAM | 16 GB+ RAM |
| Coding agent | 16 GB RAM | 32 GB RAM or a 16 GB GPU |
| Images | 4 GB NVIDIA GPU or CPU (slow) | 8 GB+ NVIDIA |
| Video (Wan 2.2) | 8 GB NVIDIA + 16 GB RAM | 12-16 GB+ NVIDIA |
| Voice cloning, music | CPU (slow) | NVIDIA GPU |

## Licences to know (if you earn money from your creations)

- **Fine for commercial use:** Wan 2.2 video (Apache 2.0), SDXL (OpenRAIL++), Kokoro voices (Apache 2.0)
  and Chatterbox voice cloning (MIT).
- **Non-commercial only:** MusicGen and AudioLDM. Use royalty-free music in monetized videos.
- **Voice cloning:** only clone your own voice, or a voice you have permission to use.

## Building

GitHub Actions checks every push: Python compiles, the PowerShell syntax is valid, and a smoke test passes.
It then builds `LocalAIStudio-Setup.exe` and a ZIP (see *Actions* → latest run → *Artifacts*).
Push a tag such as `v1.0.0` to publish a Release.

See **docs/TIPS.md** for how to get the best results.

See also **docs/ARCHITECTURE.md** (how the parts connect), **docs/HARDWARE_MATRIX.md** (what runs on your laptop), **docs/INSTALL_PLAN.md** (install steps) and **docs/MASTER_PLAN.md** (full roadmap).
