# Installation & Configuration Plan

## Before you start
- Windows 10/1809+ or 11, internet on for the one-time download.
- Fast SSD with ~300 GB free (internal) as the AI drive; external SSD for backups/archive.
- Optional: install Blender (free) for the 3D features later.

## Steps (the setup wizard does these, asking Y/N)
1. Run **START HERE - Setup Local AI.bat** (or LocalAIStudio-Setup.exe).
2. **Choose the AI drive/folder** — point to a ~300 GB location on the internal SSD.
3. Hardware check — detects CPU, 32 GB RAM, RTX 2060 6 GB; recommends models.
4. Installs winget apps: Ollama, Python 3.12, VS Code, Git, FFmpeg, Audacity, Shotcut, Krita, GIMP.
5. Downloads chat model + code model, tests them.
6. Creates the Python workspace and desktop shortcuts.
7. Optional packs: Voice, Image editing, Voice cloning, Music & SFX, Coding agent.
8. ComfyUI + image model (SDXL/SD 1.5) + upscaler + a video model (LTX-Video recommended for 6 GB).
9. Optional Open WebUI (browser chat).
10. Downloads helper models for offline use.
11. Privacy: telemetry off, laptop-only servers, cloud AI refused unless instructed.

## After install
- Open **Local AI Studio → My laptop, benchmark & AI catalog → Run benchmark**; send results to review.
- Keep ~100 GB free on the AI drive; use **Manage → Cleanup** regularly.
- Go online (~monthly) for **Manage → Update everything**, then carry on.

## If something fails
Restart the laptop and run setup again — it skips finished steps and resumes downloads. Send the error
or `setup-log.txt` from the LocalAI folder.
