# Learning your characters from reference images

You want the AI to learn a specific person/character (and their look, and ideally
their movement) from images you provide, then reuse them across images and video.
There are **two ways**, and they're very different in cost.

## Path 1 — Reference (NO training) — works on your 6 GB card now ⭐
Give one or a few reference images; the AI matches the look at generation time. No
training step, instant, light on VRAM. Good for "keep this face / outfit / style."

- **img2img reference** — already in the app (reference image + strength). ✅
- **IP-Adapter** (needs a custom node, laptop) — much stronger likeness: keep a face
  or subject from 1–4 photos, change everything else. This is the sweet spot for
  character consistency without training. 🧪
- **Character library** (buildable now, no GPU): save a character = name + description
  + reference images + locked seed. The app reuses them automatically in images,
  keyframes and movie scenes. 🔧 — this is the collector your training set lives in too.

This path is what I'd build first: it gives you consistent characters today.

## Path 2 — Training a character LoRA (real fine-tuning) — GPU, laptop session
Train a small add-on ("LoRA") from ~10–20 images of the person/character so the model
truly knows them by a trigger word. Stronger and more flexible than references, but
it's a real training run.

Feasibility on your laptop (RTX 2060, 6 GB):
- **SD 1.5 character LoRA — yes, feasible.** ~15–30 min per character at 512px with
  low-VRAM settings (gradient checkpointing, batch size 1, AdamW8bit). 6 GB is enough.
- **SDXL LoRA — very tight / usually no** on 6 GB (needs ~10–12 GB). Stick to SD 1.5.
- **Movement/motion training — not practical locally yet.** Teaching *motion* means a
  video/AnimateDiff motion LoRA, which needs far more VRAM and video clips. For now,
  "movement" is better handled by: a start keyframe of the character + motion prompts
  ("walking, turning"), or (laptop) driving motion from a reference video (video2video).

### What a training run needs (laptop)
1. **Dataset**: 10–20 clear images of the character, varied angles/expressions, plain-ish
   backgrounds. (The Character Library collects these.)
2. **Captions**: a text file per image (auto-caption with a local tagger, or a trigger
   word like `ohwx person`).
3. **Trainer**: `kohya_ss` / `sd-scripts` or `diffusers` training, with low-VRAM flags:
   `--network_module=networks.lora --mixed_precision=fp16 --gradient_checkpointing
   --xformers --train_batch_size=1 --optimizer_type=AdamW8bit --max_train_steps≈1500`.
4. **Output**: a `.safetensors` LoRA → drop in `ComfyUI/models/loras/`, trigger it by
   word + `LoraLoaderModelOnly`. The app already supports loading LoRAs.

### What I can build toward it now (no GPU)
- 🔧 Character Library (name, description, reference images, seed).
- 🔧 Dataset manager: import images, crop to square, auto-caption stub, export a ready
  training folder + a generated `train.ps1` with the low-VRAM command above.
- 🔧 "Train" button that runs that script **on the laptop** (the heavy step happens
  there, with the GPU); the app shows progress and installs the LoRA when done.
- 🧪 The actual training + IP-Adapter: laptop session (GPU + custom nodes/packages).

## Recommended order
1. **Character Library + reference path** (consistent characters now, 6 GB-friendly).
2. **IP-Adapter** on the laptop (strong likeness, no training).
3. **Dataset manager + SD 1.5 LoRA training** on the laptop for characters you reuse a lot.
4. Movement via keyframe + motion prompts now; reference-video-driven motion later.
