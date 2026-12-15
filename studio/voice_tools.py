"""Voice AI: text-to-speech, speech-to-text, and voice editing."""
import shutil
import subprocess
from pathlib import Path

import common as c


def pick_voice():
    if not c.kokoro_installed():
        print("  (Kokoro AI voices not installed - using the built-in Windows voice.)")
        return None
    keys = list(c.KOKORO_VOICES)
    cur = c.settings()["voice"]
    k = c.choose("Voice", [f"{v}  -  {d}" + ("  (current)" if v == cur else "") for v, d in c.KOKORO_VOICES.items()],
                 keys.index(cur) + 1 if cur in keys else 1)
    return keys[k]


def text_to_speech():
    c.header("TEXT TO SPEECH")
    src = c.choose("Text from", ["Type it", "A text file (.txt / .md)"], 1)
    if src == 0:
        text = c.ask("Text to speak")
    else:
        p = c.ask_path("Text file")
        text = p.read_text(encoding="utf-8", errors="ignore") if p else ""
    if not text.strip():
        return
    voice = pick_voice()
    speed = c.ask_float("Speed (1 = normal)", c.settings().get("voice_speed", 1.0))
    d = c.new_output_dir("voice", text[:30])
    out = d / "speech.wav"
    print("  Generating voice...")
    c.tts(text, out, voice, speed)
    if c.yes("Also save as MP3?", "y"):
        mp3 = d / "speech.mp3"
        c.ffmpeg(["-i", out, "-c:a", "libmp3lame", "-q:a", "2", mp3])
        out = mp3
    print(f"  [OK] Saved: {out}")
    c.open_file(out)


def transcribe_file(src, srt_path=None, txt_path=None):
    """Speech-to-text with faster-whisper. Writes .srt and .txt. Returns True on success."""
    if not c.whisper_installed():
        print("  [X] Speech-to-text pack not installed. Run setup again and choose the Voice pack.")
        return False
    model = c.get_whisper()
    segments, info = model.transcribe(str(src), vad_filter=True)
    entries, text = [], []
    for s in segments:
        entries.append((s.start, s.end, s.text))
        text.append(s.text.strip())
        print(f"   [{s.start:6.1f}s] {s.text.strip()}")
    srt_path = Path(srt_path or Path(src).with_suffix(".srt"))
    c.write_srt(entries, srt_path)
    Path(txt_path or srt_path.with_suffix(".txt")).write_text("\n".join(text), encoding="utf-8")
    print(f"  Language: {info.language}")
    return True


def speech_to_text():
    c.header("SPEECH TO TEXT")
    src = c.ask_path("Audio or video file")
    if not src:
        return
    d = c.new_output_dir("voice", src.stem + "_text")
    if transcribe_file(src, d / f"{src.stem}.srt", d / f"{src.stem}.txt"):
        print(f"  [OK] Text and subtitles saved in: {d}")
        c.open_file(d)


def _edit(label, build_filter):
    src = c.ask_path("Audio file")
    if not src:
        return
    af = build_filter()
    if af is None:
        return
    d = c.new_output_dir("voice", src.stem + "_" + label)
    out = d / f"{src.stem}_{label}.wav"
    c.ffmpeg(["-i", src, "-vn", "-af", af, out])
    print(f"  [OK] Saved: {out}")
    c.open_file(out)


def edit_menu():
    def trim():
        a = c.ask_float("Start (seconds)", 0)
        b = c.ask_float("End (seconds)", 10)
        return f"atrim={a}:{b},asetpts=PTS-STARTPTS"

    def speed():
        s = max(0.5, min(2.0, c.ask_float("Speed 0.5-2 (pitch stays the same)", 1.2)))
        return f"atempo={s}"

    def pitch():
        semis = c.ask_float("Pitch change in semitones (-12 deeper ... +12 higher)", -3)
        ratio = 2 ** (semis / 12)
        return f"asetrate=44100*{ratio:.5f},aresample=44100,atempo={1 / ratio:.5f}"

    def clean():
        return "highpass=f=80,lowpass=f=12000,afftdn=nf=-25,acompressor=threshold=-20dB:ratio=3"

    def normalize():
        return "loudnorm=I=-16:TP=-1.5:LRA=11"

    def fade():
        s = c.ask_float("Fade in seconds", 1)
        return f"afade=t=in:d={s},areverse,afade=t=in:d={s},areverse"

    def robot():
        return "afftfilt=real='hypot(re,im)*sin(0)':imag='hypot(re,im)*cos(0)':win_size=512:overlap=0.75"

    def echo():
        return "aecho=0.8:0.85:60:0.35"

    def deep():
        return "asetrate=44100*0.8,aresample=44100,atempo=1.25,bass=g=4"

    tools = [("Trim", "trim", trim), ("Speed up / slow down", "speed", speed),
             ("Change pitch (deeper / higher voice)", "pitch", pitch),
             ("Clean noise + even out volume", "clean", clean), ("Normalize loudness (for YouTube)", "loud", normalize),
             ("Fade in / out", "fade", fade), ("Effect: deep movie-trailer voice", "deep", deep),
             ("Effect: echo / hall", "echo", echo), ("Effect: robot", "robot", robot)]
    k = c.choose("Voice edit", [t[0] for t in tools] + ["Back"], 1)
    if k < len(tools):
        _edit(tools[k][1], tools[k][2])


def join_audio():
    print("  Add audio files in order. Enter on an empty line to finish.")
    files = []
    while True:
        p = c.ask_path(f"File {len(files) + 1}")
        if not p:
            break
        files.append(p)
    if len(files) < 2:
        return
    d = c.new_output_dir("voice", "joined")
    gap = c.ask_float("Silence between files (seconds)", 0.3)
    inputs, parts = [], []
    for i, p in enumerate(files):
        inputs += ["-i", p]
        parts.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo,apad=pad_dur={gap}[a{i}]")
    fc = ";".join(parts) + ";" + "".join(f"[a{i}]" for i in range(len(files))) + f"concat=n={len(files)}:v=0:a=1[o]"
    out = d / "joined.wav"
    c.ffmpeg(inputs + ["-filter_complex", fc, "-map", "[o]", out])
    print(f"  [OK] Saved: {out}")
    c.open_file(out)


def voice_clone():
    c.header("VOICE CLONING (Chatterbox - runs on this laptop)")
    print("  Make speech in a voice from a 10-30 second sample recording.")
    print("  Only clone your own voice, or a voice you have clear permission to use.")
    if not c.yes("Is this your voice or do you have permission?", "y"):
        return
    ref = c.ask_path("Voice sample (wav/mp3, 10-30 s, clean, one speaker)")
    if not ref:
        return
    k = c.choose("Text from", ["Type it", "A text file"], 1)
    text = c.ask("Text to speak") if k == 0 else (lambda p: p.read_text(encoding="utf-8", errors="ignore") if p else "")(c.ask_path("Text file"))
    if not text.strip():
        return
    emotion = c.ask_float("Expressiveness 0.3 (calm) - 1.0 (dramatic)", 0.5)
    d = c.new_output_dir("voice", "clone")
    ref_wav = d / "reference.wav"
    c.ffmpeg(["-i", ref, "-ac", "1", "-ar", "24000", "-t", "30", ref_wav])
    out = d / "cloned.wav"
    print("  Generating (first time loads the model - can take a minute)...")
    if c.run_worker("clone-venv", "clone_worker.py", {"ref": str(ref_wav), "text": text, "out": str(out),
                                                       "exaggeration": emotion}):
        print(f"  [OK] Saved: {out}")
        c.open_file(out)


def open_audacity():
    for p in [Path(r"C:\Program Files\Audacity\Audacity.exe"), Path(r"C:\Program Files (x86)\Audacity\Audacity.exe")]:
        if p.exists():
            subprocess.Popen([str(p)])
            return
    exe = shutil.which("audacity")
    if exe:
        subprocess.Popen([exe])
    else:
        print("  Audacity is not installed. Run setup again to install it.")


def menu():
    actions = [("Text to speech (AI voice)", text_to_speech), ("Voice cloning (your own voice)", voice_clone),
               ("Speech to text / subtitles", speech_to_text),
               ("Edit a voice recording (pitch, speed, clean, effects)", edit_menu),
               ("Join audio files", join_audio), ("Open Audacity (manual editing)", open_audacity), ("Back", None)]
    while True:
        c.header("VOICE AI & EDITING")
        k = c.choose("What do you want to do?", [a[0] for a in actions], 1)
        fn = actions[k][1]
        if fn is None:
            return
        try:
            fn()
        except KeyboardInterrupt:
            print("\n  Cancelled.")
        except Exception as e:
            print(f"\n  [X] {e}")
        c.pause()
