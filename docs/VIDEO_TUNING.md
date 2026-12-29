# Video generation — tuning reference (Wan 2.2 TI2V-5B)

Our model is **Wan 2.2 TI2V-5B** — a *single-stage* model at 24 fps, clip length
121 frames per ~5 s part (frame counts follow 4n+1). This is different from the
14B T2V/I2V models, which are *dual-expert* (high-noise + low-noise). Settings
that assume the 14B dual-expert path do **not** apply to us.

## What's wired in the app now
- **Accuracy presets** (Video tab → Accuracy): Fast 8 steps · Balanced 20 · Accurate 30.
- **CFG** by Motion: Subtle 4 · Normal 5 · Strong 6. (Higher than ~6 causes flicker.)
- **Motion shift** default **8.0** — the validated ComfyUI default for TI2V-5B.
  Adjustable in Advanced (try 5–6 on long runs if detail looks soft).
- **Sampler / Scheduler** (Advanced): default **uni_pc / simple**; alternatives
  euler, dpmpp_2m, res_multistep + sgm_uniform/beta/normal/karras.
- **Negative prompt** already covers warping, morphing, melting, flicker, ghosting,
  motion smear, jerky motion, duplicated limbs.
- **Deflicker + crossfade** on the joined output; **each part saved separately**.
- **VRAM mode** (Settings): Low/Very low/CPU for the 6 GB card.

## Reference values (from 2026 ComfyUI practice)
| Lever | Standard (what we use) | Notes |
|---|---|---|
| Steps | 20 (balanced), 30 (accurate) | i2v benefits from 30–40 (must match the start image) |
| CFG | 5 | >6 introduces flicker |
| Shift | 8.0 (5B default) | 14B rule "lower shift at more steps" does NOT apply to 5B |
| Sampler/sched | uni_pc / simple | euler/simple also standard; res_multistep can help detail |
| FPS / length | 24 fps, 121-frame parts | frame count is 4n+1 |
| Resolution | 480p on 6 GB | pushing resolution improves quality more than raising cfg/steps |

## Biggest future win — staged for a laptop session
**Lightning / LightX2V 4-step distill LoRA** → ~20× faster, near-base quality at
**4–6 steps, CFG 1, shift 5**. On a 6 GB card that turns a multi-minute part into
roughly a minute, so you can afford higher resolution.

Status (as of this research): the Lightning repo (`lightx2v/Wan2.2-Lightning`,
Apache-2.0) lists **TI2V-5B among its base models**, but the released 4-step LoRAs
so far target the **A14B** models; a clean **TI2V-5B 4-step** path was still on their
to-do / not yet wired (community issue dahai80/fusion-mlx#1217). So we do **not**
auto-add it yet — adding the wrong file would break generation.

**To do on the laptop when a 5B-compatible LoRA is confirmed:**
1. Download the TI2V-5B 4-step LoRA into `ComfyUI/models/loras/`.
2. Add a `LoraLoaderModelOnly` node between `UNETLoader` and `ModelSamplingSD3`
   (strength 1.0).
3. Set steps 4–6, CFG 1, shift 5, sampler euler/uni_pc, scheduler simple.
4. Verify no NaN / oversaturation at 4/6/8 steps, then add a one-click catalog
   entry + an "Ultra-fast (4-step LoRA)" accuracy preset.

## Other laptop-session quality nodes (optional, need custom nodes)
- **RIFE frame interpolation** — smooth, realistic motion (biggest visible win).
- **Enhance-A-Video / NAG** — detail and prompt-adherence boosters.
- **ControlNet / IP-Adapter** — copy a pose/shot or keep a subject across the clip.
