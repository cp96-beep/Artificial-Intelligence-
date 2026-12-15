# Local AI Studio — Master Plan (v1.0 target)

This is the agreed specification. Every build session must follow it.
Status key: **[done]** in v0.1.0 · **[todo]** planned.

---

## 0. Non-negotiable rules
1. **Local only.** All AI runs on the user's laptop. No Claude/Anthropic or other account is needed.
2. **Privacy.** The internet may be used to DOWNLOAD models and updates only. Nothing the user makes or types is ever sent out:
   telemetry and analytics are off everywhere, cloud AI models are refused, servers bind to 127.0.0.1, and there are no upload, share or sync features. **[done]**
3. **No scanning of the user's files.** The AI only touches files or folders the user explicitly picks. No whole-computer search or indexing.
4. **Premium quality everywhere.** UI, outputs, reliability, error messages and docs.
5. **Hardware tiers.** Features that fit the laptop run in full. Features too heavy for the current hardware run as a polished **Basic** version and upgrade to **Full** automatically when the hardware improves. Tiers: Basic (CPU / 8 GB RAM), Plus (6–8 GB VRAM or 16 GB RAM), Pro (12 GB+ VRAM or 32 GB+ RAM). Re-detect on every start; the user can force Full with a warning.
6. **Safety first.** Kill switch, failsafe watchdog and Golden Copy can never be changed by the AI.
7. **Licences.** Mark non-commercial models (MusicGen, AudioLDM) clearly in the UI.

## 1. Architecture
- **UI:** Tauri + Svelte desktop app. Themes: **Dark Glass** (default) and **Living Nature** (forest green, stone, warm light); a theme switcher allows more.
- **Engine:** Python backend (FastAPI on 127.0.0.1) wrapping the existing `studio/` modules.
- **AI back-ends:** Ollama (text, code), ComfyUI (image, video, upscale), Kokoro / Chatterbox / Whisper (voice), MusicGen / AudioLDM (audio), FFmpeg (editing).
- **Installer:** Inno Setup `.exe` built by GitHub Actions; setup wizard with drive choice. **[done for v0.1]**

## 2. Phases
### Phase 1 — Foundation
- Desktop app shell: sidebar, home dashboard, gallery (hover previews, A/B compare), live job cards (preview, time left, pause/resume), Ctrl+K command search, undo/history, first-run tour, tooltips, shortcuts, adjustable text size
- Job queue with priorities; resume after crash; time and resource caps
- Hardware tier engine with Basic/Full badges
- **Profiles and Guest Mode:** owner PIN/Windows Hello; guests get a separate folder and can't see owner content, change settings, use Self-Improve, voice cloning, the coding agent on owner projects, or admin tools. Optional wipe-on-exit, per-feature guest permissions, kids' safe mode, time limits, usage log (no content).
- **Add-on system** (plug-in modules that can be switched off)
- **Self-Improve:** the AI edits the app on command. Plan → build in a safe copy → test → preview → user approves → apply. Default level is add-ons; core edits are advanced. Snapshot and rollback on every change; a privacy scan blocks network or upload code; protected parts can't be edited; user changes are kept separate from GitHub updates; optional push to GitHub.
- **Kill switch:** in-app STOP button, a desktop shortcut and a hotkey (Ctrl+Alt+K). A separate tiny program stops every AI process and locks Self-Improve until the owner unlocks it.
- **Erase:** undo AI changes / factory reset / full wipe (typed "ERASE"), plus a Windows uninstaller entry.
- **Failsafe watchdog:** separate process that auto-rolls back on crash, freeze or memory blow-up; safe start falls back to the last good version.
- **Golden Copy:** read-only original kept on the drive, a `v1.0-original` tag on GitHub, and an optional USB backup. Rebuild from it at any time.

### Phase 2 — Core creative at premium quality
Draft / Standard / Best presets for every tool, tuned per model. Platform-correct exports (resolution, fps, loudness). Timeline editor. Prompt helper chips.

### Phase 3 — Top ideas
7 (character bible), 6 (storyboard), 16 (one idea, many formats), 47 (recipe builder) + 46 (batch), 19 (dubbing), 43 (talking avatar), 73 (smart crop), 62 (camera director), 76 (audio enhancer), 89 (voice control).

### Phase 4 — Everything else, then polish
All remaining ideas below, final polish, then tag v1.0.

## 2b. Added after v0.1.0 [done]
- **Text engine switcher (Providers):** Ollama, LM Studio, Jan, llama.cpp, Microsoft Foundry Local, LocalAI, KoboldCpp, Lemonade and GPT4All, through their local servers. Only 127.0.0.1/localhost addresses are accepted.
- **AI Catalog:** every suggested model, engine, speed booster, image/video/voice/music tool and editing app, each with min/recommended requirements, a verdict for this laptop (FULL / SLOW / BASIC / NO), licence, and one-click install (Ollama pull, pip, ComfyUI model download, winget or the official website).
- **My Laptop & Benchmark:** CPU / RAM / GPU / VRAM / NPU / disk detection, hardware tier, CPU GFLOPS, disk speed, text tokens/s per model, image seconds per picture; history saved for comparison after upgrades.
- **Feature roadmap picker:** all ideas 1–90 shown in the app; the user marks a "build next" list (saved in settings as `wishlist`).
- Setup recommends newer models (Qwen 3.5 / Gemma 4; qwen3-coder:30b from 32 GB RAM).

## 3. Done in v0.1.0
Setup wizard (drive choice, hardware-based models, helper downloads); chat and file analysis; coding agent (Aider + Continue); story writer and story → video; image generation, AI edit, background removal, Real-ESRGAN upscale, thumbnails; Wan 2.2 video (1080p, 5/10 s, long continuous videos), trim/join/music/speed/reframe/60 fps/AI upscale; word-highlight captions; Kokoro TTS, Chatterbox cloning, Whisper, voice effects; MusicGen and AudioLDM; model manager, cleanup, updater, privacy check and monitor; CI checks and installer.

## 4. Idea list (B = Basic version when hardware is too weak)
**Smarter AI:** 1 AI council (B: one model twice + compare) · 2 self-check mode · 3 personal style memory · 4 prompt coach · 5 model auto-picker · 31 fine-tune on chosen writing (B: style examples) · 32 expert personas · 33 long-task planner · 34 fact-check highlighting · 35 prompt library · 88 learns from choices (local)
**Creative:** 6 storyboard first · 7 character bible · 8 style lock · 9 sketch to picture (B: clean-up + colour) · 10 animate photo (B: parallax + particles) · 11 landscape visualiser (B: labelled before/after + description) · 12 comic / children's book maker · 13 voice actor cast (B: Kokoro voices) · 14 mood soundtrack (B: user's music library) · 36 picture to 3D (B: depth relief) · 37 relighting · 38 object eraser · 39 outpainting · 40 seamless textures · 41 logo / icon maker · 42 beat-synced music video · 43 talking avatar (B: head motion + captions) · 44 two-host podcast · 45 colouring book · 61 mood board to style · 62 camera director · 63 shot variations · 64 season / weather changer · 65 colour grading · 66 animated titles · 67 AI B-roll filler · 68 branching stories · 69 world builder · 70 lyrics to music video (B: spoken word) · 71 kids' mode · 72 quote / meme cards
**Automation:** 15 idea bank · 16 one idea, many formats · 17 series mode · 18 quality checker (B: blur / brightness checks) · 19 dubbing (B: translated captions + voice) · 46 batch mode · 47 recipe builder · 48 content calendar · 49 SEO helper · 50 print-on-demand pack · 51 stock asset maker · 81 brief to project · 82 document writer (Word / PDF / PowerPoint)
**Coding:** 20 blueprint mode · 21 auto-tester loop · 22 APK GitHub Actions helper · 23 code explainer diagrams · 52 screenshot to app · 53 bug detective · 54 code to tutorial video
**Learning and productivity:** 24 mini courses + quiz + flashcards · 25 Revit / landscape tutor · 26 meeting / lecture notes · 27 trading journal analyser (analysis only) · 83 personal notebook (only what the user writes in it) · 86 practice partner · 87 daily creative challenge · 90 progress dashboard
**Editing utilities:** 73 smart crop for all platforms · 74 auto chapters · 75 silence / filler remover · 76 audio enhancer · 77 stabiliser · 78 photo / video restorer · 79 branding kit · 80 export presets · 84 quality score before export · 85 idea remix
**System:** 28 hardware autopilot · 29 resume after crash · 30 project vault · 55 priority job queue · 56 heat / battery guard · 57 model benchmark · 58 backup / restore to USB · 59 portable mode (external SSD) · 60 simple window app (superseded by the Tauri UI) · 89 voice control

**Better images (91–99):** 91 ControlNet pose/structure control · 92 face & hand fixer · 93 fast models (SDXL Lightning/Turbo) · 94 LoRA style packs · 95 train own style/character LoRA (slow on 6 GB) · 96 prompt from a picture · 97 region prompting · 98 smart upscale with added detail · 99 batch variations grid
**Better videos (100–105):** 100 picture-first video (SDXL still → Wan) · 101 keyframe start/end animation · 102 RIFE AI frame interpolation · 103 video-to-video restyle · 104 depth parallax 2.5D shots · 105 overnight render queue
**Logos & graphics (106–113):** 106 vector SVG logo maker · 107 logo variations pack · 108 brand kit generator · 109 sharp text in images · 110 mockup placer (shirts, mugs, billboards) · 111 icon set maker · 112 infographic builder · 113 social post templates
**Analysis (114–123):** 114 image analyser · 115 design critique · 116 colour palette extractor · 117 plant identifier for site photos · 118 site photo analyser · 119 video analyser (scenes, pacing, best thumbnail) · 120 chart/data reader to Excel · 121 offline OCR · 122 compare two images · 123 AI-image detector check

**AI video generation (124–138):** 124 scene continuity lock · 125 shot list to film · 126 motion strength slider · 127 seamless loop maker · 128 extend clip · 129 reverse-prompt from video · 130 motion prompt presets · 131 multi-shot consistency seed · 132 draft-then-final previews · 133 character/product 360° turnaround · 134 time-lapse generator (day/night, seasons, growth, construction) · 135 landscape walkthrough from plan/render · 136 weather & atmosphere add-ons · 137 cinemagraph · 138 product commercial maker
**Smart editing (139–154):** 139 text-based editing via transcript · 140 auto cut to music beats · 141 highlight finder · 142 scene detection · 143 auto zoom punch-ins · 144 jump-cut smoother · 145 auto reframe tracking · 146 picture-in-picture & split screen · 147 green screen remover · 148 AI background removal in video · 149 object removal in video · 150 speed ramping · 151 freeze-frame callouts · 152 transitions library · 153 overlay effects (grain, light leaks, VHS, letterbox) · 154 Ken Burns pro (subject-aware)
**Audio for video (155–159):** 155 auto ducking · 156 auto sound-effect placement · 157 voice-over sync · 158 platform loudness presets · 159 audio clean-up for filmed clips
**Text & captions (160–164):** 160 caption style packs · 161 keyword highlight captions · 162 multi-language subtitles · 163 animated callouts that follow objects · 164 kinetic typography
**Workflow & output (165–173):** 165 project timeline save · 166 edit templates · 167 proxy editing · 168 NVENC GPU export · 169 thumbnail from best frame · 170 intro/outro builder · 171 before/after slider video · 172 export checker · 173 video to GIF/sticker pack

**Rare image generation (174–200):** 174 tileable infinite zoom art · 175 image from a hummed melody's mood · 176 photo to miniature tilt-shift world · 177 isometric diorama from photo · 178 floor plan to 3D-look render · 179 sketch + photo fusion · 180 double-exposure portraits · 181 same scene in 10 art eras · 182 optical illusion art · 183 QR-code art that still scans · 184 paper-cut layered style · 185 stained-glass converter · 186 blueprint/technical-drawing style · 187 clay/plasticine style · 188 embroidery/knitted style · 189 photo mosaic from own photos · 190 watercolour with real paper texture · 191 botanical illustration plates · 192 map-style art of a place · 193 ink-wash (sumi-e) landscapes · 194 pixel art with game palettes · 195 low-poly converter · 196 photo to architectural section drawing · 197 seasonal planting plan visual · 198 garden future-growth preview (years 1/5/10) · 199 sky replacement with matching light · 200 material swapper
**Rare image editing (201–220):** 201 expression changer · 202 age progression for illustrations · 203 pose changer · 204 change camera angle of a photo · 205 depth-of-field/bokeh after shooting · 206 building perspective fixer · 207 shadow & reflection generator · 208 lighting direction mover · 209 clothing/colour swapper · 210 hair style changer · 211 glass reflection remover · 212 crowd/tourist remover · 213 wire & pole remover · 214 lens/motion-blur fixer · 215 low-light rescuer · 216 old map/drawing restorer · 217 era-correct colourising · 218 panorama stitcher + fill · 219 smart collage layout · 220 "explain the edit" history
**Rare video generation (221–240):** 221 story from a single photo · 222 talking painting/portrait · 223 dream-sequence morph · 224 infinite zoom-out reveal · 225 sketch comes to life · 226 paper-cutout stop-motion · 227 claymation style · 228 watercolour animation · 229 tilt-shift miniature motion · 230 liquid/smoke typography · 231 map journey animation · 232 plant growth seed to tree · 233 building rising from the ground · 234 landscape through-the-year loop · 235 weather moods of one place · 236 sky time-lapse from a still · 237 animated infographic video · 238 morph between two photos · 239 3D-photo camera orbit · 240 lyric/poem visual journey
**Rare video editing (241–260):** 241 edit by mood · 242 auto colour-match clips · 243 match look to a reference still · 244 AI video flicker removal · 245 fix AI warping/melting artefacts · 246 face consistency across frames · 247 lip-sync to new audio · 248 eye-contact correction · 249 change time of day in footage · 250 sky replacement in video · 251 realistic camera shake · 252 virtual dolly zoom · 253 split-toning & film emulation · 254 rotoscope outline effect · 255 ghost/trail motion · 256 glitch & data-mosh art · 257 clone effect · 258 hyperlapse from walk footage · 259 auto-blur faces & number plates · 260 remove duplicate/bad takes
**Rare tools & helpers (261–273):** 261 shot quality heat-map · 262 prompt A/B tester · 263 visual prompt builder (style cards) · 264 style DNA mixer · 265 reference board to consistent series · 266 auto storyboard from music · 267 scene emotion/pacing graph · 268 visual search inside the outputs folder only (never other files) · 269 version tree for every image/video · 270 one-click "make it cinematic" · 271 render time estimator · 272 GPU memory planner (fits 6 GB) · 273 "explain this effect" learning mode

## 5. Definition of done (every feature)
Works in Basic and Full where relevant · has presets · has a clear error message for every failure · is covered by an automated test · works in Guest Mode only if allowed · passes the privacy scan · is documented in TIPS.md.
