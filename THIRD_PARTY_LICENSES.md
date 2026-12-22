# Third-party licenses

Local AI Studio is meant to be sellable, so every bundled model and tool must allow
commercial use. The rule: prefer MIT / Apache-2.0 / BSD. OpenRAIL models are allowed
(they permit commercial use with use-based restrictions). Anything non-commercial, or
with a revenue cap or registration requirement, is **flagged** and only used with the
owner's approval.

Licences verified from the model's own page where possible. This is a living document.

## Currently used

| Component | Role | Licence | Commercial? |
|---|---|---|---|
| Ollama | local LLM runtime | MIT | Yes |
| Stable Diffusion 1.5 | image model | CreativeML OpenRAIL-M | Yes (use-based restrictions) |
| Wan 2.1 / 2.2 (TI2V 5B, VAE, umt5 encoder) | video model | Apache-2.0 | Yes |
| Real-ESRGAN | AI upscaler | BSD-3-Clause | Yes |
| FFmpeg | video/audio engine | LGPL/GPL (used as a separate program, not linked) | Yes |
| diffusers / transformers / accelerate | libraries | Apache-2.0 | Yes |

> Note: chat models (Gemma, Qwen) and some audio models (e.g. MusicGen) carry their own
> terms — Gemma and MusicGen in particular have extra conditions. These are **downloaded by
> the user's own choice** from the AI Catalog, not bundled, and each shows its licence there.
> MusicGen weights are CC-BY-NC (non-commercial) — flagged; use for personal output only
> unless replaced with a permissive music model.

## Evaluated for the image/video upgrade (Dec 2026)

| Candidate | Purpose | Licence | Verdict |
|---|---|---|---|
| **AnimateDiff motion modules** (guoyww) | light video on 6 GB (alongside Wan) | **Apache-2.0** | ✅ Safe — add |
| **LCM-LoRA (SD 1.5)** (latent-consistency) | near-instant image "fast mode" | **OpenRAIL++** | ✅ Safe — add (commercial OK, no revenue cap) |
| SD-Turbo / SDXL-Turbo (Stability) | fast image model | Stability AI **Community License** | ⚠️ Conditional — free commercial use only under $1M annual revenue, and requires registration with Stability AI. Prefer LCM-LoRA instead. |
| CodeFormer | face restoration | **S-Lab License 1.0 — NON-COMMERCIAL** | 🚫 Do not ship. Use a permissive face-restore or skip. |
| DreamShaper / Realistic Vision (Civitai fine-tunes) | better SD 1.5 quality | OpenRAIL-M **+ per-model Civitai creator terms** | ⚠️ Check each model's own page — some Civitai models add commercial limits. Approve per model. |

## Decisions

- **Fast image mode → LCM-LoRA** (not SD-Turbo), to avoid the revenue cap + registration.
- **Light video → AnimateDiff** (Apache-2.0) runs on 6 GB; **Wan is kept** as the higher-quality option.
- **Face restoration → CodeFormer is excluded** (non-commercial). Real-ESRGAN (BSD) stays for upscaling; a permissive face model to be chosen later.
- Better SD 1.5 fine-tunes: held pending per-model licence approval.
