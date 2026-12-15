"""Local music and sound-effect generation (MusicGen + AudioLDM) - runs on this laptop."""
import common as c

LICENSE_NOTE = ("  NOTE: MusicGen and AudioLDM models are licensed for NON-COMMERCIAL use.\n"
                "  Fine for personal projects and practice. For monetized videos use royalty-free music.")


def music():
    c.header("MUSIC GENERATOR (MusicGen)")
    print(LICENSE_NOTE)
    prompt = c.ask("Describe the music (genre, mood, instruments, tempo)", "calm cinematic piano with soft strings")
    seconds = c.ask_int("Length in seconds (longer = looped smoothly)", 30, 5, 600)
    size = ["small", "medium"][c.choose("Quality", ["Standard (faster, works on CPU)", "High (needs a good GPU)"], 1)]
    d = c.new_output_dir("music", prompt)
    piece = d / "piece.wav"
    gen = min(seconds, 30)
    print(f"  Composing {gen}s... (first use loads the model)")
    if not c.run_worker("audio-venv", "music_worker.py", {"prompt": prompt, "seconds": gen, "size": size,
                                                           "out": str(piece)}):
        return
    out = d / "music.wav"
    if seconds > gen:
        _loop(piece, out, seconds)
    else:
        piece.replace(out)
    print(f"  [OK] Saved: {out}")
    c.open_file(out)


def _loop(src, out, seconds, xfade=3.0):
    """Repeat a clip with crossfades until it is long enough, then fade out the end."""
    dur = c.media_duration(src)
    n = max(2, int(seconds // max(1.0, dur - xfade)) + 1)
    inputs = []
    for _ in range(n):
        inputs += ["-i", src]
    chain, last = [], "[0:a]"
    for i in range(1, n):
        chain.append(f"{last}[{i}:a]acrossfade=d={xfade}[x{i}]")
        last = f"[x{i}]"
    chain.append(f"{last}atrim=0:{seconds},afade=t=out:st={max(0, seconds - 3)}:d=3[o]")
    c.ffmpeg(inputs + ["-filter_complex", ";".join(chain), "-map", "[o]", out])


def sound_effect():
    c.header("SOUND EFFECTS (AudioLDM)")
    print(LICENSE_NOTE)
    prompt = c.ask("Describe the sound", "heavy rain on a tin roof with distant thunder")
    seconds = c.ask_int("Length in seconds", 5, 1, 30)
    count = c.ask_int("How many versions?", 2, 1, 6)
    d = c.new_output_dir("sfx", prompt)
    print("  Generating... (first use loads the model)")
    if c.run_worker("audio-venv", "sfx_worker.py", {"prompt": prompt, "seconds": seconds, "count": count,
                                                     "out_dir": str(d)}):
        print(f"  [OK] Saved in: {d}")
        c.open_file(d)


def menu():
    actions = [("Generate background music", music), ("Generate sound effects", sound_effect), ("Back", None)]
    while True:
        c.header("MUSIC & SOUND EFFECTS")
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
