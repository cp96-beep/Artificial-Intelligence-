"""Quick check that the studio imports and the FFmpeg editing pipeline works (no AI models needed)."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["LOCALAI_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "studio"))

import common as c  # noqa: E402
import audio_tools, catalog, hub_tools, providers, sysinfo, captions, chat_tools, code_tools, image_tools, manage_tools, story_tools, studio, video_tools, voice_tools  # noqa

c.ROOT.mkdir(parents=True, exist_ok=True)
clip = c.ROOT / "t.mp4"
c.ffmpeg(["-f", "lavfi", "-i", "testsrc=s=320x240:d=2", "-f", "lavfi", "-i", "sine=d=2", "-shortest", clip])
assert 1.5 < c.media_duration(clip) < 2.5
words = [(0.1, 0.5, "hello"), (0.5, 0.9, "world")]
ass = captions.write_ass(words, c.ROOT / "c.ass", 320, 240)
c.burn_subtitles(clip, ass, c.ROOT / "sub.mp4")
assert (c.ROOT / "sub.mp4").stat().st_size > 1000
try:
    c.check_local_model("some-model:cloud")
    raise SystemExit("cloud guard failed")
except RuntimeError:
    pass
sp = dict(sysinfo.specs(), ram_gb=32, vram_gb=0.0, nvidia=False)
assert catalog.verdict([i for i in catalog.CATALOG if i["name"] == "qwen3.5:4b"][0], sp)[0] == "full"
assert providers.is_local_url("http://127.0.0.1:1234/v1") and not providers.is_local_url("https://api.example.com/v1")
print("SMOKE TEST PASSED")
