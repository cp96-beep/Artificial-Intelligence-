"""Download every helper model now (while online) so all features work offline later.
Run by the setup wizard. Safe to run again."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["LOCALAI_PREFETCH"] = "1"
import common as c  # noqa: E402

# downloads must be allowed while prefetching
os.environ.pop("HF_HUB_OFFLINE", None)
os.environ.pop("TRANSFORMERS_OFFLINE", None)


def step(name, fn):
    print(f"  - {name} ...", flush=True)
    try:
        fn()
        print(f"    [OK] {name}")
    except ImportError:
        print(f"    (not installed - skipped)")
    except Exception as e:
        print(f"    [!] {name} failed: {e}")


def kokoro():
    from kokoro import KPipeline
    tmp = Path(tempfile.gettempdir()) / "localai_voice_test.wav"
    for lang in ("a", "b"):
        KPipeline(lang_code=lang)
    for v in c.KOKORO_VOICES:
        c.tts("Hello.", tmp, voice=v)


def whisper():
    from faster_whisper import WhisperModel
    for size in {c.settings().get("whisper_model", "small"), "base"}:
        WhisperModel(size, device="cpu", compute_type="int8")


def rembg():
    from rembg import new_session
    new_session("u2net")


if __name__ == "__main__":
    print("\n  Downloading helper models for offline use:")
    step("AI voices (Kokoro)", kokoro)
    step("Speech-to-text (Whisper)", whisper)
    step("Background remover", rembg)
    for venv, script, label in (("clone-venv", "clone_worker.py", "Voice cloning (Chatterbox)"),
                                ("audio-venv", "music_worker.py", "Music generator (MusicGen)"),
                                ("audio-venv", "sfx_worker.py", "Sound effects (AudioLDM)")):
        if c.worker_python(venv):
            print(f"  - {label} ...", flush=True)
            ok = c.run_worker(venv, script, {"prefetch": True})
            print(f"    [{'OK' if ok else '!'}] {label}")
    sys.exit(0)
