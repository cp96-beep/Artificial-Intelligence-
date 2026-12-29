"""Short-movie composition: scene transitions, title/graphics cards, and stitching
scenes + audio into one film.

Everything here is ffmpeg + PIL - it runs locally on the CPU, needs no GPU and no
network. The scene clips themselves are produced by the video engine (Wan 2.2);
this module arranges them into a finished movie: it adds real transitions between
scenes, title/intro/outro graphics and on-screen text, and lays music/narration
underneath.
"""
import shutil
import subprocess
from pathlib import Path

import common as c

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# Friendly name -> ffmpeg xfade transition. "cut" means a hard cut (no overlap).
# These are transitions present across ffmpeg builds (no exotic ones that could fail).
TRANSITIONS = {
    "cut": None,
    "crossfade": "fade",
    "dissolve": "dissolve",
    "fade through black": "fadeblack",
    "fade through white": "fadewhite",
    "wipe left": "wipeleft", "wipe right": "wiperight",
    "wipe up": "wipeup", "wipe down": "wipedown",
    "slide left": "slideleft", "slide right": "slideright",
    "slide up": "slideup", "slide down": "slidedown",
    "circle open": "circleopen", "circle close": "circleclose",
    "radial": "radial",
}


def _ffprobe_exe():
    return shutil.which("ffprobe") or c.ffmpeg_exe().replace("ffmpeg", "ffprobe")


def _vprops(path):
    """(width, height, fps) of a video, via ffprobe; safe defaults if unreadable."""
    try:
        out = subprocess.run(
            [_ffprobe_exe(), "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height,r_frame_rate", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True).stdout.strip()
        w, h, rate = out.split(",")[:3]
        num, den = (rate.split("/") + ["1"])[:2]
        fps = round(float(num) / float(den)) if float(den) else 24
        return int(w), int(h), int(fps) or 24
    except Exception:
        return 1280, 720, 24


def _esc(text):
    """Escape text for ffmpeg drawtext."""
    return (str(text).replace("\\", "\\\\").replace(":", "\\:")
            .replace("'", "\u2019").replace("%", "\\%"))


def join_scenes(clips, out_mp4, transition="crossfade", dur=0.6, deflicker=True):
    """Join scene clips with a transition at each seam. transition is a key of
    TRANSITIONS ('cut' = hard cut). Every clip is normalized to the first clip's
    size/fps/pixel-format so the join never fails on a mismatch."""
    clips = [Path(x) for x in clips if Path(x).exists()]
    if not clips:
        raise RuntimeError("no clips to join")
    if len(clips) == 1:
        shutil.copy(clips[0], out_mp4)
        return Path(out_mp4)
    w, h, fps = _vprops(clips[0])
    xf = TRANSITIONS.get(transition, "fade")

    inputs = []
    for cl in clips:
        inputs += ["-i", str(cl)]
    norm = []
    for i in range(len(clips)):
        norm.append(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
                    f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},"
                    f"format=yuv420p,settb=AVTB[v{i}]")
    filt = ";".join(norm) + ";"

    if xf is None:  # hard cut -> simple concat
        cats = "".join(f"[v{i}]" for i in range(len(clips)))
        filt += f"{cats}concat=n={len(clips)}:v=1:a=0[vout]"
    else:
        durs = [c.media_duration(cl) for cl in clips]
        last = "[v0]"
        total = durs[0]
        for i in range(1, len(clips)):
            off = max(0.0, total - dur)
            lbl = "[vout]" if i == len(clips) - 1 else f"[x{i}]"
            filt += f"{last}[v{i}]xfade=transition={xf}:duration={dur}:offset={off:.3f}{lbl};"
            last = lbl
            total += durs[i] - dur
        filt = filt.rstrip(";")

    mapl = "[vout]"
    if deflicker:
        filt += ";[vout]deflicker=mode=pm:size=10[vfin]"
        mapl = "[vfin]"
    c.ffmpeg(inputs + ["-filter_complex", filt, "-map", mapl,
                       "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                       "-pix_fmt", "yuv420p", str(out_mp4)])
    return Path(out_mp4)


def make_title_card(out_mp4, title, subtitle="", seconds=3.0, w=1280, h=720, fps=24,
                    bg=(14, 14, 22), fg=(255, 255, 255)):
    """Render a title/intro/outro graphic as a short silent clip."""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (w, h), bg)
    d = ImageDraw.Draw(img)

    def font(sz):
        try:
            return ImageFont.truetype(FONT_BOLD, sz)
        except Exception:
            return ImageFont.load_default()

    def center(text, fnt, y, fill):
        box = d.textbbox((0, 0), text, font=fnt)
        d.text(((w - (box[2] - box[0])) // 2, y), text, font=fnt, fill=fill)

    tf = font(max(30, w // 16))
    center(title, tf, int(h * 0.42), fg)
    if subtitle:
        sf = font(max(18, w // 34))
        center(subtitle, sf, int(h * 0.56), (200, 200, 215))
    # thin accent rule under the title
    d.rectangle([int(w * 0.4), int(h * 0.40), int(w * 0.6), int(h * 0.40) + 3], fill=(120, 140, 255))

    png = Path(out_mp4).with_suffix(".png")
    img.save(png)
    c.ffmpeg(["-loop", "1", "-i", str(png), "-t", f"{seconds}", "-r", str(fps),
              "-vf", "format=yuv420p", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out_mp4)])
    return Path(out_mp4)


def overlay_text(clip, out_mp4, text, where="bottom", start=None, end=None, size=None,
                 fg="white", box=True):
    """Burn a title / lower-third / caption onto a clip. where = top|center|bottom.
    start/end (seconds) show it only during that window; omit for the whole clip."""
    w, h, _ = _vprops(clip)
    size = size or max(22, w // 26)
    y = {"top": f"{int(h * 0.08)}", "center": "(h-text_h)/2",
         "bottom": f"h-text_h-{int(h * 0.08)}"}.get(where, f"h-text_h-{int(h * 0.08)}")
    boxpart = ":box=1:boxcolor=black@0.45:boxborderw=16" if box else ""
    enable = ""
    if start is not None and end is not None:
        enable = f":enable='between(t,{start},{end})'"
    vf = (f"drawtext=fontfile={FONT_BOLD}:text='{_esc(text)}':fontcolor={fg}:"
          f"fontsize={size}:x=(w-text_w)/2:y={y}{boxpart}{enable}")
    c.ffmpeg(["-i", str(clip), "-vf", vf, "-c:v", "libx264", "-preset", "medium",
              "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out_mp4)])
    return Path(out_mp4)


def _build_audio(video, music, narration, work):
    """One audio track for the movie: narration over ducked, looped music, trimmed
    to the video length. Returns a path, or None if no audio was supplied."""
    vid_len = max(0.1, c.media_duration(video))
    have_m = music and Path(music).exists()
    have_n = narration and Path(narration).exists()
    if not (have_m or have_n):
        return None
    out = work / "audio.m4a"
    if have_m and have_n:
        c.ffmpeg(["-stream_loop", "-1", "-i", str(music), "-i", str(narration),
                  "-filter_complex",
                  "[0:a]volume=0.3[m];[1:a]volume=1.0[n];"
                  "[m][n]amix=inputs=2:duration=first:dropout_transition=0[a]",
                  "-map", "[a]", "-t", f"{vid_len}", "-c:a", "aac", str(out)])
    elif have_m:
        c.ffmpeg(["-stream_loop", "-1", "-i", str(music), "-t", f"{vid_len}",
                  "-c:a", "aac", str(out)])
    else:
        c.ffmpeg(["-i", str(narration), "-t", f"{vid_len}", "-c:a", "aac", str(out)])
    return out


def assemble_movie(scene_clips, out_mp4, transition="crossfade", trans_dur=0.6,
                   title=None, subtitle=None, end_text=None, music=None, narration=None,
                   title_seconds=3.0, work_dir=None):
    """Assemble finished scene clips into one movie: optional title card, scenes
    joined with the chosen transition, optional end card, then music/narration mixed
    underneath. Returns the movie path."""
    scene_clips = [Path(s) for s in scene_clips if Path(s).exists()]
    if not scene_clips:
        raise RuntimeError("No scene clips to assemble.")
    work = Path(work_dir or Path(out_mp4).parent / "_movie")
    work.mkdir(parents=True, exist_ok=True)
    w, h, fps = _vprops(scene_clips[0])

    parts = []
    if title:
        parts.append(make_title_card(work / "title.mp4", title, subtitle or "",
                                     title_seconds, w, h, fps))
    parts += scene_clips
    if end_text:
        parts.append(make_title_card(work / "end.mp4", end_text, "", title_seconds, w, h, fps))

    joined = work / "joined.mp4"
    join_scenes(parts, joined, transition=transition, dur=trans_dur)

    audio = _build_audio(joined, music, narration, work)
    if audio:
        c.ffmpeg(["-i", str(joined), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                  "-c:v", "copy", "-c:a", "aac", "-shortest", str(out_mp4)])
    else:
        shutil.copy(joined, out_mp4)
    return Path(out_mp4)
