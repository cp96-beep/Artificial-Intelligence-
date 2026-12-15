"""Story writing and full automation: idea -> story -> pictures/clips -> narration -> finished video."""
import math
import re
from pathlib import Path

import common as c

WRITER = ("You are a skilled creative writer. Write vivid, original stories with strong openings, "
          "clear structure, natural dialogue and a satisfying ending. Use plain text with a title on the first line.")


def write_story():
    c.header("STORY WRITER")
    idea = c.ask("Story idea (or leave empty for a surprise)") or "a surprising original story"
    genre = c.ask("Genre / mood", "adventure")
    audience = c.ask("Audience", "general")
    length = c.choose("Length", ["Short (~500 words)", "Medium (~1200 words)", "Long, in chapters (~3000 words)"], 1)
    words = [500, 1200, 3000][length]
    d = c.new_output_dir("stories", idea)
    print()
    if length < 2:
        story = c.llm(f"Write a {genre} story for a {audience} audience, about {words} words. Idea: {idea}", WRITER)
    else:
        outline = c.llm(f"Plan a {genre} story for a {audience} audience in 5 chapters. Idea: {idea}. "
                        "Give a title, then one line per chapter.", WRITER)
        story = outline.splitlines()[0] + "\n\n"
        for ch in range(1, 6):
            print(f"\n--- Chapter {ch} ---")
            story += f"Chapter {ch}\n" + c.llm(
                f"Story plan:\n{outline}\n\nStory so far (end):\n{story[-3000:]}\n\n"
                f"Write chapter {ch} only, about 600 words. Do not repeat earlier text.", WRITER) + "\n\n"
    path = d / "story.md"
    path.write_text(story, encoding="utf-8")
    while True:
        k = c.choose("Next", ["Rewrite with my changes", "Turn it into a narrated video", "Make an audiobook (voice)",
                              "Done"], 4)
        if k == 0:
            change = c.ask("What should change?")
            print()
            story = c.llm(f"Rewrite this story with these changes: {change}\n\n{story}", WRITER)
            path.write_text(story, encoding="utf-8")
        elif k == 1:
            story_to_video(story)
        elif k == 2:
            out = d / "audiobook.wav"
            print("  Recording audiobook...")
            c.tts(re.sub(r"[#*_]", "", story), out)
            print(f"  [OK] Saved: {out}")
        else:
            break
    print(f"  [OK] Story saved: {path}")
    c.open_file(path)


def _split_subtitles(text, start, end, max_chars=70):
    """Split narration into short subtitle lines, timed by length."""
    sentences = re.split(r"(?<=[.!?,;:])\s+", text.strip())
    chunks, cur = [], ""
    for s in sentences:
        if len(cur) + len(s) > max_chars and cur:
            chunks.append(cur)
            cur = s
        else:
            cur = (cur + " " + s).strip()
    if cur:
        chunks.append(cur)
    total = sum(len(x) for x in chunks) or 1
    t, out = start, []
    for ch in chunks:
        dt = (end - start) * len(ch) / total
        out.append((t, t + dt, ch))
        t += dt
    return out


def _title_card(text, path, size):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", size, (18, 20, 28))
    dr = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("arial.ttf", size[1] // 18)
    except Exception:
        font = ImageFont.load_default()
    words, lines, line = text.split(), [], ""
    for w in words:
        if len(line) + len(w) > 32:
            lines.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    lines.append(line)
    y = size[1] // 2 - len(lines) * size[1] // 36
    for ln in lines[:8]:
        tw = dr.textlength(ln, font=font)
        dr.text(((size[0] - tw) / 2, y), ln, fill=(235, 235, 240), font=font)
        y += size[1] // 16
    im.save(path)


def story_to_video(story_text=None):
    c.header("STORY -> VIDEO (automatic)")
    if story_text is None:
        k = c.choose("Start from", ["An idea (AI writes the script)", "A story text file"], 1)
        if k == 0:
            idea = c.ask("Video idea")
            if not idea:
                return
            minutes = c.ask_float("Length in minutes", 1)
            print("\n  Writing script...")
            story_text = c.llm(f"Write a narrated video script (narration only, no stage directions) about: {idea}. "
                               f"About {int(minutes * 140)} words.", WRITER, stream=False)
        else:
            p = c.ask_path("Story file")
            if not p:
                return
            story_text = p.read_text(encoding="utf-8", errors="ignore")

    style = c.ask("Visual style", "cinematic, detailed, soft lighting")
    aspect = ["wide", "tall"][c.choose("Shape", ["Wide 16:9 (YouTube)", "Tall 9:16 (Shorts/Reels/TikTok)"], 1)]
    mode = c.choose("Visuals", [
        "Pictures with slow camera motion (fast - minutes)",
        "AI animated clips, continuous (slow - can take hours, needs a good GPU)"], 1)
    quality = "1080p"
    if mode == 1 and c.yes("AI-upscale the animated clips for extra sharpness? (slower)", "n"):
        quality = "1080p-ai"
    n_scenes = c.ask_int("Number of scenes", 6, 1, 40)
    voice = None
    try:
        import voice_tools
        voice = voice_tools.pick_voice()
    except Exception:
        pass
    subs = c.yes("Add captions?", "y")
    cap_style = None
    if subs and c.whisper_installed():
        import captions
        cap_style = captions.ask_style()
    music = c.ask_path("Background music file (Enter to skip)") if c.yes("Add background music?", "n") else None

    print("\n  Splitting the story into scenes...")
    data = c.llm_json(
        f"Split this story into exactly {n_scenes} scenes for a narrated video. For each scene give: "
        f"'narration' (the exact words to be spoken, taken from the story, all of the story must be covered) and "
        f"'visual' (a detailed visual prompt for an image AI showing the scene; keep characters and look consistent; "
        f"style: {style}). Return JSON: {{\"title\": \"...\", \"scenes\": [{{\"narration\": \"...\", \"visual\": \"...\"}}]}}"
        f"\n\nSTORY:\n{story_text[:12000]}")
    scenes = [s for s in data.get("scenes", []) if s.get("narration")]
    title = data.get("title", "story")
    if not scenes:
        print("  [X] The AI could not split the story. Try a bigger model in Settings.")
        return
    d = c.new_output_dir("story_videos", title)
    (d / "script.txt").write_text("\n\n".join(f"[{i+1}] {s['narration']}\nVISUAL: {s.get('visual','')}"
                                              for i, s in enumerate(scenes)), encoding="utf-8")
    W, H = (1920, 1080) if aspect == "wide" else (1080, 1920)

    comfy = c.Comfy()
    comfy_ok = comfy.ensure()
    ckpt = None
    if comfy_ok:
        try:
            ckpt = c.pick_checkpoint(comfy)
        except Exception as e:
            print(f"  [!] {e}")
    if mode == 1 and not comfy_ok:
        print("  [!] Animated mode needs ComfyUI - using pictures instead.")
        mode = 0

    clips, srt_entries, word_entries, t = [], [], [], 0.0
    for i, sc in enumerate(scenes, 1):
        print(f"\n  ===== Scene {i}/{len(scenes)} =====")
        sdir = d / f"scene{i:02}"
        sdir.mkdir(exist_ok=True)
        wav = sdir / "voice.wav"
        print("  Voice...")
        c.tts(sc["narration"], wav, voice)
        dur = c.media_duration(wav) + 0.4

        img = sdir / "image.png"
        if ckpt:
            print("  Picture...")
            w, h = c.image_size(ckpt, aspect)
            files = comfy.run(c.image_workflow(ckpt, f"{sc.get('visual', '')}, {style}", width=w, height=h,
                                               prefix=f"story{i:02}"), sdir)
            files[0].replace(img) if files else _title_card(sc["narration"], img, (W, H))
        else:
            _title_card(sc["narration"], img, (W, H))

        clip = sdir / "clip.mp4"
        if mode == 1:
            parts = max(1, math.ceil(dur / 5))
            shots = [f"{sc.get('visual', '')}, {style}"] + \
                    [f"{sc.get('visual', '')}, {style}, the action continues smoothly"] * (parts - 1)
            silent = sdir / "animated.mp4"
            c.make_continuous_video(shots, silent, quality, aspect, start_image=img if ckpt else None,
                                    max_seconds=dur)
            c.ffmpeg(["-i", silent, "-i", wav, "-filter_complex",
                      f"[0:v]tpad=stop_mode=clone:stop_duration=5,fps=30,format=yuv420p[v];[1:a]apad[a]",
                      "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}", "-c:v", "libx264", "-crf", "18",
                      "-c:a", "aac", "-ar", "44100", "-ac", "2", clip])
        else:
            frames = int(dur * 30)
            zoom_in = i % 2 == 1
            z = "min(zoom+0.0007,1.15)" if zoom_in else "if(eq(on,0),1.15,max(zoom-0.0007,1.0))"
            vf = (f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                  f"zoompan=z='{z}':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps=30,"
                  f"format=yuv420p")
            c.ffmpeg(["-i", img, "-i", wav, "-filter_complex", f"[0:v]{vf}[v];[1:a]apad[a]",
                      "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "veryfast",
                      "-crf", "20", "-c:a", "aac", "-ar", "44100", "-ac", "2", clip])
        clips.append(clip)
        srt_entries += _split_subtitles(sc["narration"], t, t + dur - 0.3)
        if cap_style:
            import captions
            word_entries += captions.words_from_audio(wav, offset=t)
        t += dur

    print("\n  Putting the video together...")
    lst = d / "list.txt"
    lst.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in clips), encoding="utf-8")
    joined = d / "joined.mp4"
    c.ffmpeg(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined])

    current = joined
    if music:
        mixed = d / "with_music.mp4"
        c.ffmpeg(["-i", current, "-i", music, "-filter_complex",
                  "[1:a]volume=0.15,aloop=loop=-1:size=2e9[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
                  "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", mixed])
        current = mixed
    final = d / ((re.sub(r"[^A-Za-z0-9 _-]", "", title)[:40].strip().replace(" ", "_") or "video") + ".mp4")
    if subs and cap_style and word_entries:
        import captions
        ass = captions.write_ass(word_entries, d / "captions.ass", W, H, color=cap_style["color"],
                                 position=cap_style["position"])
        c.burn_subtitles(current, ass, final)
    elif subs:
        srt = d / "subtitles.srt"
        c.write_srt(srt_entries, srt)
        c.burn_subtitles(current, srt, final)
    else:
        current.replace(final)
    print(f"\n  [OK] Finished video: {final}  ({t / 60:.1f} min)")
    c.open_file(final)


def menu():
    actions = [("Write a story", write_story), ("Story / idea -> finished narrated video", story_to_video),
               ("Back", None)]
    while True:
        c.header("STORIES & AUTOMATION")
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
