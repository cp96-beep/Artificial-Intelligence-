"""Sound effects with AudioLDM (non-commercial licence). Runs in its own Python (audio-venv)."""
import json
import sys
from pathlib import Path

args = json.load(open(sys.argv[1], encoding="utf-8"))

import scipy.io.wavfile  # noqa: E402
import torch  # noqa: E402
from diffusers import AudioLDMPipeline  # noqa: E402

device = "cuda" if torch.cuda.is_available() else "cpu"
dtype = torch.float16 if device == "cuda" else torch.float32
pipe = AudioLDMPipeline.from_pretrained("cvssp/audioldm-s-full-v2", torch_dtype=dtype).to(device)
if args.get("prefetch"):
    sys.exit(0)

out_dir = Path(args["out_dir"])
for i in range(int(args.get("count", 1))):
    print(f"  Version {i + 1}", flush=True)
    audio = pipe(args["prompt"], negative_prompt="low quality, noise, distortion", num_inference_steps=50,
                 audio_length_in_s=float(args.get("seconds", 5))).audios[0]
    scipy.io.wavfile.write(out_dir / f"sfx_{i + 1}.wav", 16000, audio)
