"""TikTok-style captions: each spoken word lights up. Uses Whisper word timings (on this laptop)."""
from pathlib import Path

import common as c

STYLES = {
    "yellow": "&H0000FFFF&",
    "green": "&H0000FF66&",
    "pink": "&H00B469FF&",
    "cyan": "&H00FFFF00&",
}


def words_from_audio(path, offset=0.0):
    model = c.get_whisper()
    segments, _ = model.transcribe(str(path), word_timestamps=True, vad_filter=True)
    words = []
    for seg in segments:
        for w in (seg.words or []):
            text = w.word.strip()
            if text:
                words.append((w.start + offset, w.end + offset, text))
    return words


def _t(sec):
    cs = int(round(max(0.0, sec) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def _clean(t):
    return t.replace("{", "(").replace("}", ")").replace("\\", "/")


def write_ass(words, path, width=1920, height=1080, per_line=4, color="yellow", upper=True, position="bottom"):
    """Write an .ass subtitle file where the current word is highlighted and slightly enlarged."""
    hi = STYLES.get(color, STYLES["yellow"])
    size = int(min(width, height) * 0.075)
    align = {"bottom": 2, "middle": 5, "top": 8}[position]
    margin = int(height * (0.14 if position == "bottom" else 0.08))
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {width}", f"PlayResY: {height}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: Word,Arial Black,{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,"
        f"{max(3, size // 12)},2,{align},60,60,{margin},1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for g in range(0, len(words), per_line):
        group = words[g:g + per_line]
        group_end = group[-1][1]
        for i, (start, end, _) in enumerate(group):
            stop = group[i + 1][0] if i + 1 < len(group) else max(end, group_end)
            parts = []
            for j, (_, _, w) in enumerate(group):
                w = _clean(w.upper() if upper else w)
                if j == i:
                    parts.append(f"{{\\c{hi}\\fscx112\\fscy112}}{w}{{\\c&H00FFFFFF&\\fscx100\\fscy100}}")
                else:
                    parts.append(w)
            lines.append(f"Dialogue: 0,{_t(start)},{_t(stop)},Word,,0,0,0,,{' '.join(parts)}")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return Path(path)


def ask_style():
    k = c.choose("Caption style", ["Word-by-word highlight (TikTok/Shorts style)", "Simple subtitles"], 1)
    if k == 1:
        return None
    color = list(STYLES)[c.choose("Highlight colour", [s.capitalize() for s in STYLES], 1)]
    pos = ["bottom", "middle", "top"][c.choose("Position", ["Bottom", "Middle", "Top"], 1)]
    return {"color": color, "position": pos}
