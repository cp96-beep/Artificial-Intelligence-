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

# safetensors completeness guard (prevents the 'extends past end of file' crash from a failed download)
import json as _json, struct as _struct
_hdr = _json.dumps({"t": {"dtype": "F32", "shape": [2], "data_offsets": [0, 8]}}).encode()
_good = c.ROOT / "good.safetensors"; _bad = c.ROOT / "bad.safetensors"
_good.write_bytes(_struct.pack("<Q", len(_hdr)) + _hdr + b"\x00" * 8)
_bad.write_bytes(_struct.pack("<Q", len(_hdr)) + _hdr + b"\x00" * 4)   # truncated
assert c.safetensors_complete(_good) is True
assert c.safetensors_complete(_bad) is False

# local module apps (Workspace/Projects/Scheduler/Support/SEO) - CRUD + special actions
import module_apps as _ma
_r = _ma.handle({"module": "workspace", "action": "save", "collection": "notes", "item": {"title": "t", "body": "b"}})
assert _r["item"]["id"] and _ma.handle({"module": "workspace", "action": "list", "collection": "notes"})["items"]
assert "error" in _ma.handle({"module": "nope", "action": "list", "collection": "x"})
assert _ma.handle({"action": "scheduler.book", "name": "A", "when": "2026-12-31 10:00"}).get("id")
assert 0 <= _ma.handle({"action": "seo.audit", "html": "<title>x</title><h1>x</h1><p>" + "w " * 400 + "</p>"})["score"] <= 100
assert len(_ma.handle({"action": "seo.keywords", "seed": "x"})["ideas"]) > 5
assert _ma.handle({"action": "support.ask", "question": "hi"})  # no articles -> graceful message

# video generation params: shift auto-matches steps; presets + sampler/scheduler wired
assert c.video_shift_for(8) == 8.0 and c.video_shift_for(30) == 8.0  # 5B default is 8.0
assert c.video_preset("accurate")["steps"] == 30
_wf = c.wan22_workflow("u", "cl", "v", "a fox", steps=30)
assert _wf["7"]["inputs"]["shift"] == 8.0 and _wf["8"]["inputs"]["sampler_name"] == "uni_pc"
_wf2 = c.wan22_workflow("u", "cl", "v", "a fox", steps=8, shift=5.0, sampler="euler", scheduler="beta")
assert _wf2["7"]["inputs"]["shift"] == 5.0 and _wf2["8"]["inputs"]["scheduler"] == "beta"

# cinematic presets compose into a prompt suffix
assert c.cinematic_suffix({"shot": "wide shot", "camera": "slow dolly push-in"}) == ", wide shot, slow dolly push-in"
assert c.cinematic_suffix({}) == "" and c.cinematic_suffix({"shot": ""}) == ""

# movie composition: transitions, title card, full assembly (ffmpeg only, no GPU)
import movie as _mv, subprocess as _sp
_ff = c.ffmpeg_exe()
_s1, _s2 = c.ROOT / "s1.mp4", c.ROOT / "s2.mp4"
for _p, _col in ((_s1, "red"), (_s2, "blue")):
    _sp.run([_ff, "-y", "-f", "lavfi", "-i", f"color=c={_col}:s=256x144:d=2:r=24", "-pix_fmt", "yuv420p", str(_p)],
            capture_output=True)
_mv.join_scenes([_s1, _s2], c.ROOT / "joined.mp4", transition="wipe left", dur=0.4)
assert (c.ROOT / "joined.mp4").stat().st_size > 1000
_mv.make_title_card(c.ROOT / "title.mp4", "Test", "sub", 1.0, 256, 144, 24)
assert abs(c.media_duration(c.ROOT / "title.mp4") - 1.0) < 0.3
_mv.assemble_movie([_s1, _s2], c.ROOT / "movie.mp4", transition="crossfade",
                   title="T", end_text="End", work_dir=c.ROOT / "_mv")
assert (c.ROOT / "movie.mp4").stat().st_size > 1000
print("SMOKE TEST PASSED")
