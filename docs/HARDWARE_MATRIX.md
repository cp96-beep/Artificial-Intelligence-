# Hardware Compatibility Matrix

Owner's laptop: **Intel Core i7 · 32 GB RAM · NVIDIA RTX 2060 6 GB · Windows**.
Legend: ✅ runs well · 🟡 works, slower · 🟦 Basic version now, full later · ❌ not practical here.

| Capability | Model/engine | Min | Recommended | On this laptop |
|---|---|---|---|---|
| Chat / writing | qwen3.5:4b, llama3.2:3b | 8 GB RAM | 12 GB | ✅ |
| Chat (bigger) | gemma4:12b | 16 GB RAM | 24 GB | ✅ (CPU+GPU) |
| Chat (largest) | qwen3.5:27b | 32 GB RAM | 24 GB VRAM | 🟡 |
| Coding agent | qwen3-coder:30b | 32 GB RAM | 24 GB VRAM | 🟡 (best local coder) |
| Images (light) | SD 1.5 | 4 GB VRAM | 6 GB | ✅ |
| Images (quality) | SDXL | 6 GB VRAM | 8 GB | 🟡 (~20–60 s/image) |
| Image upscale | Real-ESRGAN 4x | 4 GB VRAM | — | ✅ |
| Video (fast) | LTX-Video 2B Distilled | 6 GB VRAM | 8 GB | 🟡 best video pick |
| Video (mid) | WanGP | 6 GB VRAM | 8 GB | 🟡 |
| Video (quality) | Wan 2.2 5B | 6 GB + 32 GB RAM | 12 GB VRAM | 🟡 slow, overnight |
| Voice (TTS) | Kokoro | 8 GB RAM | — | ✅ (CPU) |
| Speech-to-text | Whisper small | 8 GB RAM | — | ✅ |
| Voice cloning | Chatterbox | 6 GB VRAM | — | ✅ |
| Music / SFX | MusicGen / AudioLDM | 8 GB RAM | 8 GB VRAM | 🟡 non-commercial |
| World models / NeRF / 4D | various | 12 GB+ VRAM | 16–24 GB | 🟦 |
| Big-model training | — | 24 GB+ VRAM | datacentre | ❌ (use LoRA 🟡) |

**Upgrade path:** a 12–16 GB NVIDIA card moves most 🟡/🟦 rows to ✅ automatically; the studio
re-detects hardware on each start.
