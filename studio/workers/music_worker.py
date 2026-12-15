"""Music generation with MusicGen (non-commercial licence). Runs in its own Python (audio-venv)."""
import json
import sys

args = json.load(open(sys.argv[1], encoding="utf-8"))

import scipy.io.wavfile  # noqa: E402
import torch  # noqa: E402
from transformers import AutoProcessor, MusicgenForConditionalGeneration  # noqa: E402

device = "cuda" if torch.cuda.is_available() else "cpu"
model_id = f"facebook/musicgen-{args.get('size', 'small')}"
processor = AutoProcessor.from_pretrained(model_id)
model = MusicgenForConditionalGeneration.from_pretrained(model_id).to(device)
if args.get("prefetch"):
    AutoProcessor.from_pretrained("facebook/musicgen-medium")
    MusicgenForConditionalGeneration.from_pretrained("facebook/musicgen-medium")
    sys.exit(0)

inputs = processor(text=[args["prompt"]], padding=True, return_tensors="pt").to(device)
tokens = min(1500, int(float(args.get("seconds", 30)) * 50) + 5)   # ~50 tokens per second, max ~30 s
audio = model.generate(**inputs, do_sample=True, guidance_scale=3.0, max_new_tokens=tokens)
rate = model.config.audio_encoder.sampling_rate
scipy.io.wavfile.write(args["out"], rate, audio[0, 0].cpu().numpy())
