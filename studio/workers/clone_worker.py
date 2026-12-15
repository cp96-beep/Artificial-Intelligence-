"""Voice cloning with Chatterbox (MIT licence). Runs in its own Python (clone-venv)."""
import json
import re
import sys

args = json.load(open(sys.argv[1], encoding="utf-8"))

import torch  # noqa: E402
import torchaudio as ta  # noqa: E402
from chatterbox.tts import ChatterboxTTS  # noqa: E402

device = "cuda" if torch.cuda.is_available() else "cpu"
model = ChatterboxTTS.from_pretrained(device=device)
if args.get("prefetch"):
    sys.exit(0)

text = re.sub(r"\s+", " ", args["text"]).strip()
sentences = re.split(r"(?<=[.!?])\s+", text)
chunks, cur = [], ""
for s in sentences:                      # ~250 characters per chunk keeps quality high
    if len(cur) + len(s) > 250 and cur:
        chunks.append(cur)
        cur = s
    else:
        cur = (cur + " " + s).strip()
if cur:
    chunks.append(cur)

pieces = []
gap = torch.zeros(1, int(model.sr * 0.25))
for i, chunk in enumerate(chunks, 1):
    print(f"  Speaking part {i}/{len(chunks)}", flush=True)
    wav = model.generate(chunk, audio_prompt_path=args["ref"],
                         exaggeration=float(args.get("exaggeration", 0.5)), cfg_weight=float(args.get("cfg", 0.5)))
    pieces += [wav.cpu(), gap]
ta.save(args["out"], torch.cat(pieces, dim=1), model.sr)
