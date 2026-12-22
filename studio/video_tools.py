"""Video AI (Wan 2.2) and video editing (FFmpeg)."""
import math
from pathlib import Path

import common as c


def _quality_aspect():
    q = c.choose("Video quality", [
        "480p (lightest - best for a 6 GB card)",
        "720p (good balance)",
        "1080p (made at 720p, upscaled - recommended)",
        "1080p AI-upscaled (sharpest, adds time)",
        "1080p native (needs a 16 GB+ graphics card, very slow)"], 2)
    quality = ["480p", "720p", "1080p", "1080p-ai", "1080p-native"][q]
    a = c.choose("Shape", ["Wide 16:9 (YouTube)", "Tall 9:16 (Shorts / Reels / TikTok)"], 1)
    return quality, ["wide", "tall"][a]


def ai_clip():
    """One shot, 5 s or 10 s (10 s = two parts joined seamlessly)."""
    c.header("AI VIDEO CLIP")
    prompt = c.ask("Describe the shot (subject, action, camera, lighting)")
    if not prompt:
        return
    seconds = [5, 10][c.choose("Length", ["5 seconds", "10 seconds"], 1)]
    quality, aspect = _quality_aspect()
    start = None
    if c.yes("Start from your own picture?", "n"):
        start = c.ask_path("Picture file")
    parts = math.ceil(seconds / 5)
    shots = [prompt] + [f"{prompt}. The motion continues smoothly from the previous moment."] * (parts - 1)
    out_dir = c.new_output_dir("videos", prompt)
    print(f"\n  Making {seconds}s of video in {parts} part(s). Each part can take 5-30 minutes on a laptop.")
    out = c.make_continuous_video(shots, out_dir / "clip.mp4", quality, aspect, start_image=start,
                                  max_seconds=seconds)
    print(f"\n  [OK] Saved: {out}")
    c.open_file(out)


def long_video():
    """Continuous video made of many small parts that flow into each other."""
    c.header("LONG CONTINUOUS VIDEO (small parts)")
    print("  Each part is ~5 seconds and starts from the last frame of the part before.")
    mode = c.choose("How do you want to plan the shots?", [
        "Give an idea - the AI writes the shots",
        "Type each shot myself"], 1)
    if mode == 0:
        idea = c.ask("What happens in the video?")
        if not idea:
            return
        seconds = c.ask_int("Total length in seconds", 30, 5, 600)
        n = math.ceil(seconds / 5)
        print("\n  Writing the shot list...")
        data = c.llm_json(
            f"Plan a continuous video of {n} shots, about 5 seconds each, for this idea: {idea}\n"
            "Each shot must continue directly from the end of the previous one (same characters, place and "
            "style, smooth action). Write each shot as a detailed visual prompt for a video AI: subject, "
            "action, camera movement, lighting, style. Return JSON: {\"shots\": [\"...\", ...]}")
        shots = [str(s) for s in data.get("shots", [])][:n]
        if not shots:
            print("  [X] The AI did not return shots. Try again.")
            return
    else:
        print("  Type one shot per line. Press Enter on an empty line to finish.")
        shots = []
        while True:
            line = input(f"  Shot {len(shots) + 1}: ").strip()
            if not line:
                break
            shots.append(line)
        if not shots:
            return
    print("\n  Shot list:")
    for i, s in enumerate(shots, 1):
        print(f"   {i}. {s}")
    if not c.yes("Make this video?"):
        return
    quality, aspect = _quality_aspect()
    start = c.ask_path("Optional starting picture (Enter to skip)") if c.yes("Start from your own picture?", "n") else None
    out_dir = c.new_output_dir("videos", shots[0])
    (out_dir / "shots.txt").write_text("\n".join(shots), encoding="utf-8")
    out = c.make_continuous_video(shots, out_dir / "video.mp4", quality, aspect, start_image=start)
    print(f"\n  [OK] Saved: {out}")
    if c.yes("Add music or narration now?", "n"):
        add_music(out)
    c.open_file(out)


# ------------------------------------------------------------------ editing
def _in_out(label="video"):
    src = c.ask_path(f"{label.capitalize()} file")
    if not src:
        return None, None
    out_dir = c.new_output_dir("edits", src.stem)
    return src, out_dir


def trim():
    src, d = _in_out()
    if not src:
        return
    print(f"  Length: {c.media_duration(src):.1f} s")
    a = c.ask_float("Start at (seconds)", 0)
    b = c.ask_float("End at (seconds)", round(c.media_duration(src), 1))
    out = d / f"{src.stem}_trim.mp4"
    c.ffmpeg(["-ss", a, "-to", b, "-i", src, "-c:v", "libx264", "-crf", "18", "-c:a", "aac", out])
    _done(out)


def join():
    print("  Add clips in order. Press Enter on an empty line to finish.")
    clips = []
    while True:
        p = c.ask_path(f"Clip {len(clips) + 1}")
        if not p:
            break
        clips.append(p)
    if len(clips) < 2:
        print("  Need at least 2 clips.")
        return
    d = c.new_output_dir("edits", "joined")
    quality = c.choose("Output size", ["1920x1080 wide", "1080x1920 tall", "1280x720 wide"], 1)
    w, h = [(1920, 1080), (1080, 1920), (1280, 720)][quality]
    fade = c.yes("Smooth crossfade between clips?", "n")
    inputs, filters = [], []
    for i, p in enumerate(clips):
        inputs += ["-i", p]
        filters.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,"
                       f"setsar=1,fps=30,format=yuv420p[v{i}]")
        if c.has_audio(p):
            filters.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo[a{i}]")
        else:
            dur = c.media_duration(p)
            filters.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{dur:.3f}[a{i}]")
    if fade:
        t = 0.6
        v, a, offset = "[v0]", "[a0]", c.media_duration(clips[0]) - t
        for i in range(1, len(clips)):
            filters.append(f"{v}[v{i}]xfade=transition=fade:duration={t}:offset={offset:.3f}[vx{i}]")
            filters.append(f"{a}[a{i}]acrossfade=d={t}[ax{i}]")
            v, a = f"[vx{i}]", f"[ax{i}]"
            offset += c.media_duration(clips[i]) - t
        maps = [v, a]
    else:
        filters.append("".join(f"[v{i}][a{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=1[vo][ao]")
        maps = ["[vo]", "[ao]"]
    out = d / "joined.mp4"
    c.ffmpeg(inputs + ["-filter_complex", ";".join(filters), "-map", maps[0], "-map", maps[1],
                       "-c:v", "libx264", "-crf", "18", "-c:a", "aac", out])
    _done(out)


def add_music(src=None):
    if src is None:
        src, d = _in_out()
        if not src:
            return
    else:
        d = Path(src).parent
    music = c.ask_path("Music / narration audio file")
    if not music:
        return
    vol = c.ask_float("Music volume (0.1 = quiet background, 1.0 = full)", 0.2)
    keep = c.has_audio(src) and c.yes("Keep the video's own sound too?")
    out = d / f"{Path(src).stem}_music.mp4"
    if keep:
        fc = f"[1:a]volume={vol},aloop=loop=-1:size=2e9[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        fc = f"[1:a]volume={vol},aloop=loop=-1:size=2e9,apad[a]"
    c.ffmpeg(["-i", src, "-i", music, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
              "-c:v", "copy", "-c:a", "aac", "-shortest", out])
    _done(out)


def auto_subtitles():
    src, d = _in_out()
    if not src:
        return
    if not c.whisper_installed():
        print("  [X] Needs the Voice pack (speech-to-text). Run setup again and choose it.")
        return
    import captions
    style = captions.ask_style()
    out = d / f"{src.stem}_subtitled.mp4"
    if style:
        w, h = _video_size(src)
        print("  Listening for word timings...")
        words = captions.words_from_audio(src)
        ass = captions.write_ass(words, d / "captions.ass", w, h, color=style["color"], position=style["position"])
        c.burn_subtitles(src, ass, out)
    else:
        import voice_tools
        srt = d / "subtitles.srt"
        if not voice_tools.transcribe_file(src, srt):
            return
        c.burn_subtitles(src, srt, out)
    _done(out)


def _video_size(path):
    import re
    import subprocess
    res = subprocess.run([c.ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", res.stderr)
    return (int(m.group(1)), int(m.group(2))) if m else (1920, 1080)


def smooth_60fps():
    src, d = _in_out()
    if not src:
        return
    fps = [60, 48, 30][c.choose("Make it smoother", ["60 fps (smoothest)", "48 fps", "30 fps"], 1)]
    print("  Creating in-between frames (motion interpolation) - can take a while for long videos...")
    out = d / f"{src.stem}_{fps}fps.mp4"
    c.ffmpeg(["-i", src, "-vf", f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1",
              "-c:v", "libx264", "-crf", "18", "-c:a", "copy", out])
    _done(out)


def ai_upscale_video():
    src, d = _in_out()
    if not src:
        return
    w, h = _video_size(src)
    tall = h > w
    target = [(1920, 1080), (3840, 2160)][c.choose("Upscale to", ["1080p", "4K (very slow, big files)"], 1)]
    fw, fh = (target[1], target[0]) if tall else target
    dur = c.media_duration(src)
    print(f"  {dur:.1f} s of video. AI upscaling takes about 1-4 s per frame on a laptop GPU.")
    if not c.yes("Continue?"):
        return
    frames = d / "frames"
    frames.mkdir(exist_ok=True)
    c.ffmpeg(["-i", src, frames / "f%06d.png"])
    fps = "30"
    import re
    import subprocess
    res = subprocess.run([c.ffmpeg_exe(), "-hide_banner", "-i", str(src)], capture_output=True, text=True)
    m = re.search(r"(\d+(?:\.\d+)?) fps", res.stderr)
    if m:
        fps = m.group(1)
    up = c.ai_upscale_files(sorted(frames.glob("f*.png")), d / "frames_up", fw, fh)
    out = d / f"{src.stem}_{fh if not tall else fw}p_ai.mp4"
    args = ["-framerate", fps, "-i", up / "f%06d.png"]
    if c.has_audio(src):
        args += ["-i", src, "-map", "0:v", "-map", "1:a", "-c:a", "aac"]
    c.ffmpeg(args + ["-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-shortest", out])
    import shutil
    shutil.rmtree(frames, ignore_errors=True)
    shutil.rmtree(up, ignore_errors=True)
    _done(out)


def speed():
    src, d = _in_out()
    if not src:
        return
    s = c.ask_float("Speed (0.5 = slow motion, 2 = double speed)", 2)
    s = max(0.25, min(4.0, s))
    atempo = []
    rest = s
    while rest > 2.0:
        atempo.append("atempo=2.0")
        rest /= 2.0
    while rest < 0.5:
        atempo.append("atempo=0.5")
        rest /= 0.5
    atempo.append(f"atempo={rest:.4f}")
    out = d / f"{src.stem}_x{s}.mp4"
    args = ["-i", src, "-vf", f"setpts=PTS/{s}"]
    args += ["-af", ",".join(atempo)] if c.has_audio(src) else ["-an"]
    c.ffmpeg(args + ["-c:v", "libx264", "-crf", "18", out])
    _done(out)


def reframe():
    src, d = _in_out()
    if not src:
        return
    k = c.choose("Change to", ["Tall 1080x1920 (Shorts/Reels)", "Wide 1920x1080", "Square 1080x1080"], 1)
    w, h = [(1080, 1920), (1920, 1080), (1080, 1080)][k]
    how = c.choose("How to fit", ["Crop to fill", "Fit with blurred background"], 2)
    if how == 0:
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
        args = ["-i", src, "-vf", vf]
    else:
        fc = (f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=20:5[bg];"
              f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[v]")
        args = ["-i", src, "-filter_complex", fc, "-map", "[v]", "-map", "0:a?"]
    out = d / f"{src.stem}_{w}x{h}.mp4"
    c.ffmpeg(args + ["-c:v", "libx264", "-crf", "18", "-c:a", "aac", out])
    _done(out)


def upscale_1080():
    src, d = _in_out()
    if not src:
        return
    tall = c.yes("Is it a tall (vertical) video?", "n")
    w, h = (1080, 1920) if tall else (1920, 1080)
    out = d / f"{src.stem}_1080p.mp4"
    c.ffmpeg(["-i", src, "-vf", f"scale={w}:{h}:flags=lanczos:force_original_aspect_ratio=decrease,"
              f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,unsharp=5:5:0.6", "-c:v", "libx264", "-crf", "18",
              "-c:a", "copy", out])
    _done(out)


def extract_audio():
    src, d = _in_out()
    if not src:
        return
    out = d / f"{src.stem}.mp3"
    c.ffmpeg(["-i", src, "-vn", "-c:a", "libmp3lame", "-q:a", "2", out])
    _done(out)


def last_frame():
    src, d = _in_out()
    if not src:
        return
    out = d / f"{src.stem}_last_frame.png"
    c.ffmpeg(["-sseof", "-0.1", "-i", src, "-frames:v", "1", "-update", "1", out])
    print("  Tip: use this picture as the start of a new AI clip to continue the scene.")
    _done(out)


def _done(out):
    print(f"\n  [OK] Saved: {out}")
    c.open_file(out)


def menu():
    actions = [
        ("AI video clip (5 s or 10 s, up to 1080p)", ai_clip),
        ("AI long continuous video (many small parts)", long_video),
        ("Trim / cut a video", trim),
        ("Join clips (optional crossfade)", join),
        ("Add music or voice-over", add_music),
        ("Auto captions (word-highlight or simple)", auto_subtitles),
        ("Make motion smoother (60 fps)", smooth_60fps),
        ("AI upscale a video (1080p / 4K, sharp)", ai_upscale_video),
        ("Change speed (slow motion / fast)", speed),
        ("Change shape (tall / wide / square)", reframe),
        ("Quick upscale to 1080p (fast, not AI)", upscale_1080),
        ("Extract audio as MP3", extract_audio),
        ("Save the last frame (to continue a clip)", last_frame),
        ("Back", None),
    ]
    while True:
        c.header("VIDEO AI & EDITING")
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
