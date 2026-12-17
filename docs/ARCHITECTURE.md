# Local AI Studio — Architecture

Everything runs on the laptop. The internet is used only to download models/updates, or to call a
cloud AI when the owner explicitly instructs it for one task.

## How the parts talk

```
                 ┌─────────────────────────────────────────────┐
                 │         USER (desktop app / text menu)        │
                 │   Chat · Studios · Catalog · Settings · HUD   │
                 └───────────────────────┬───────────────────────┘
                                         │  (calls on 127.0.0.1 only)
                 ┌───────────────────────▼───────────────────────┐
                 │        STUDIO CORE  (Python orchestrator)       │
                 │  providers.py · common.py · tools · job queue   │
                 │  model manager · privacy guard · kill switch    │
                 └───┬──────────────┬───────────────┬─────────────┘
                     │              │               │
         ┌───────────▼──┐   ┌───────▼──────┐  ┌─────▼───────────────┐
         │ TEXT ENGINE  │   │   ComfyUI    │  │  VOICE / AUDIO      │
         │ Ollama       │   │ 127.0.0.1:   │  │  Kokoro, Whisper,   │
         │ 127.0.0.1:   │   │ 8188         │  │  Chatterbox,        │
         │ 11434        │   │ (image/video │  │  MusicGen, AudioLDM │
         │ (or LM Studio│   │  /upscale)   │  │  (own venvs)        │
         │  Jan, etc.)  │   └──────┬───────┘  └─────────────────────┘
         └──────────────┘          │
                                   │
                          ┌────────▼────────┐        ┌──────────────────────┐
                          │  FFmpeg         │        │  OPTIONAL CLOUD       │
                          │  (edit/encode)  │        │  (only on instruction)│
                          └─────────────────┘        │  Claude/OpenAI/Gemini │
                                                      │  Grok/Qwen — previewed│
                     ┌──────────────────────────┐    │  & approved per task  │
                     │  LOCAL STORAGE            │    └──────────────────────┘
                     │  models · outputs · vault │
                     └──────────────────────────┘
```

## Flow of a request
1. User types/speaks an instruction in the app.
2. Studio Core (Python) plans the steps and picks models to fit the GPU (model manager).
3. It calls the local engines over 127.0.0.1: Ollama for text, ComfyUI for image/video, the voice/audio
   venvs for sound, FFmpeg for editing.
4. Results are saved to local storage and shown in the app.
5. Cloud is used only if the owner named it for that task; the request is previewed and approved first.

## Safety layer (outside the AI's reach)
Kill switch · failsafe watchdog · Golden Copy · privacy guard · anti-Ultron rules. Self-Improve and
agents are sandboxed and need approval.
