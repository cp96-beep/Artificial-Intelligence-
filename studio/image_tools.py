"""Image AI (Stable Diffusion via ComfyUI) and image editing."""
import shutil
import subprocess
from pathlib import Path

import common as c


def _aspect():
    return ["square", "wide", "tall"][c.choose("Shape", ["Square", "Wide 16:9", "Tall 9:16"], 1)]


def improve_prompt(idea):
    return c.llm(f"Turn this idea into one detailed image-generation prompt (subject, setting, lighting, "
                 f"camera, style, quality words). Reply with the prompt only, no quotes.\nIdea: {idea}",
                 stream=False).strip().strip('"')


def generate():
    c.header("GENERATE IMAGES")
    comfy = c.Comfy()
    if not comfy.ensure():
        return
    idea = c.ask("Describe the picture")
    if not idea:
        return
    prompt = idea
    if c.ollama_ok() and c.yes("Let the AI improve your prompt?", "y"):
        prompt = improve_prompt(idea)
        print(f"  Prompt: {prompt}")
    ckpt = c.pick_checkpoint(comfy)
    w, h = c.image_size(ckpt, _aspect())
    n = c.ask_int("How many pictures?", 2, 1, 20)
    d = c.new_output_dir("images", idea)
    (d / "prompt.txt").write_text(prompt, encoding="utf-8")
    files = []
    for i in range(n):
        print(f"  Picture {i + 1}/{n}")
        files += comfy.run(c.image_workflow(ckpt, prompt, width=w, height=h), d)
    print(f"  [OK] {len(files)} picture(s) saved in {d}")
    c.open_file(d)


def ai_edit():
    c.header("AI EDIT A PICTURE")
    print("  Changes a picture to match your description (style change, redraw, fix).")
    comfy = c.Comfy()
    if not comfy.ensure():
        return
    src = c.ask_path("Picture file")
    if not src:
        return
    prompt = c.ask("Describe how the result should look")
    strength = c.ask_float("Change strength 0.2 (small) - 0.8 (big)", 0.5)
    ckpt = c.pick_checkpoint(comfy)
    from PIL import Image
    with Image.open(src) as im:
        aspect = "square" if abs(im.width - im.height) < 0.15 * im.width else ("wide" if im.width > im.height else "tall")
    w, h = c.image_size(ckpt, aspect)
    d = c.new_output_dir("images", src.stem + "_edit")
    name = comfy.upload(src)
    files = comfy.run(c.image_workflow(ckpt, prompt, width=w, height=h,
                                       denoise=max(0.05, min(1.0, strength)), input_image=name), d)
    print(f"  [OK] Saved: {files[0] if files else d}")
    c.open_file(d)


def remove_background():
    src = c.ask_path("Picture file")
    if not src:
        return
    try:
        from rembg import remove
    except ImportError:
        print("  [X] Background remover not installed. Run setup again and choose the Image editing pack.")
        return
    from PIL import Image
    print("  Removing background (first use downloads a small model)...")
    d = c.new_output_dir("images", src.stem + "_nobg")
    out = d / f"{src.stem}_nobg.png"
    with Image.open(src) as im:
        remove(im).save(out)
    print(f"  [OK] Saved: {out}")
    c.open_file(out)


def resize_upscale():
    src = c.ask_path("Picture file")
    if not src:
        return
    from PIL import Image, ImageFilter
    factor = c.ask_float("Scale (2 = double size, 0.5 = half)", 2)
    d = c.new_output_dir("images", src.stem + "_resized")
    out = d / f"{src.stem}_x{factor}.png"
    with Image.open(src) as im:
        big = im.resize((int(im.width * factor), int(im.height * factor)), Image.LANCZOS)
        if factor > 1:
            big = big.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
        big.save(out)
    print(f"  [OK] Saved: {out}")
    c.open_file(out)


def ai_upscale():
    c.header("AI UPSCALE (Real-ESRGAN)")
    src = c.ask_path("Picture file (or a folder of pictures)")
    if not src:
        return
    files = sorted(p for p in src.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")) \
        if src.is_dir() else [src]
    if not files:
        print("  No pictures found.")
        return
    d = c.new_output_dir("images", (src.stem if src.is_file() else src.name) + "_upscaled")
    c.ai_upscale_files(files, d)
    print(f"  [OK] {len(files)} picture(s) upscaled 4x into {d}")
    c.open_file(d)


def _font(size, bold=True):
    from PIL import ImageFont
    names = ["impact.ttf", "arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "DejaVuSans.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except Exception:
            continue
    return ImageFont.load_default()


def thumbnail():
    c.header("THUMBNAIL MAKER (1280x720)")
    topic = c.ask("What is the video about?")
    if not topic:
        return
    text = c.ask("Big text on the thumbnail (Enter = AI suggests)")
    if not text and c.ollama_ok():
        text = c.llm(f"Write a punchy YouTube thumbnail text of 2 to 5 words for a video about: {topic}. "
                     "Reply with the words only, no quotes or emojis.", stream=False).strip().strip('"').upper()
        print(f"  Text: {text}")
    bg = c.ask_path("Background picture (Enter = AI makes one)") if c.yes("Use your own background picture?", "n") else None
    d = c.new_output_dir("thumbnails", topic)
    from PIL import Image, ImageDraw, ImageFilter
    if bg:
        im = Image.open(bg).convert("RGB")
    else:
        comfy = c.Comfy()
        if not comfy.ensure():
            return
        ckpt = c.pick_checkpoint(comfy)
        w, h = c.image_size(ckpt, "wide")
        prompt = improve_prompt(f"eye-catching YouTube thumbnail background for: {topic}, dramatic lighting, "
                                "vivid colours, clear subject, empty space on the left") if c.ollama_ok() else topic
        files = comfy.run(c.image_workflow(ckpt, prompt, width=w, height=h), d / "_bg")
        im = Image.open(files[0]).convert("RGB")
    from PIL import ImageOps
    im = ImageOps.fit(im, (1280, 720), Image.LANCZOS)
    # dark gradient on the left so text is readable
    shade = Image.new("L", (1280, 720), 0)
    sd = ImageDraw.Draw(shade)
    for x in range(1280):
        sd.line([(x, 0), (x, 720)], fill=int(max(0, 170 - x * 0.22)))
    im = Image.composite(Image.new("RGB", im.size, (0, 0, 0)), im, shade)
    color = [(255, 230, 0), (255, 255, 255), (0, 230, 255), (255, 70, 70)][
        c.choose("Text colour", ["Yellow", "White", "Cyan", "Red"], 1)]
    words = (text or topic).upper().split()
    lines, line = [], ""
    for w in words:
        if len(line) + len(w) > 12 and line:
            lines.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    lines.append(line)
    size = 150 if len(lines) <= 2 else 110
    font = _font(size)
    dr = ImageDraw.Draw(im)
    y = (720 - len(lines) * int(size * 1.05)) // 2
    for ln in lines[:4]:
        dr.text((60, y), ln, font=font, fill=color, stroke_width=max(6, size // 14), stroke_fill=(0, 0, 0))
        y += int(size * 1.05)
    out = d / "thumbnail.png"
    im.save(out)
    im.save(d / "thumbnail.jpg", quality=92)
    print(f"  [OK] Saved: {out}")
    c.open_file(out)


def quick_adjust():
    src = c.ask_path("Picture file")
    if not src:
        return
    from PIL import Image, ImageEnhance, ImageOps
    with Image.open(src) as im:
        im = im.convert("RGB")
        k = c.choose("Adjustment", ["Brightness", "Contrast", "Colour", "Sharpness", "Black & white",
                                    "Auto-fix (contrast + colour)", "Crop to 16:9", "Crop to 9:16"], 6)
        if k < 4:
            amt = c.ask_float("Amount (1 = no change, 1.3 = more, 0.7 = less)", 1.2)
            im = [ImageEnhance.Brightness, ImageEnhance.Contrast, ImageEnhance.Color, ImageEnhance.Sharpness][k](im).enhance(amt)
        elif k == 4:
            im = ImageOps.grayscale(im)
        elif k == 5:
            im = ImageEnhance.Color(ImageOps.autocontrast(im, cutoff=1)).enhance(1.15)
        else:
            ratio = 16 / 9 if k == 6 else 9 / 16
            im = ImageOps.fit(im, (im.width, int(im.width / ratio)) if ratio > im.width / im.height
                              else (int(im.height * ratio), im.height))
        d = c.new_output_dir("images", src.stem + "_adjusted")
        out = d / f"{src.stem}_adjusted.png"
        im.save(out)
    print(f"  [OK] Saved: {out}")
    c.open_file(out)


def open_editor():
    candidates = [Path(r"C:\Program Files\Krita (x64)\bin\krita.exe"),
                  *Path(r"C:\Program Files").glob("GIMP*/bin/gimp*.exe")]
    for p in candidates:
        if p.exists():
            subprocess.Popen([str(p)])
            return
    exe = shutil.which("krita") or shutil.which("gimp")
    if exe:
        subprocess.Popen([exe])
    else:
        print("  Krita / GIMP not installed. Run setup again to install them.")


def menu():
    actions = [("Generate pictures from text", generate), ("AI edit / restyle a picture", ai_edit),
               ("Remove background", remove_background),
               ("AI upscale (4x sharper, one picture or a folder)", ai_upscale),
               ("Thumbnail maker (YouTube 1280x720)", thumbnail),
               ("Simple resize", resize_upscale),
               ("Quick adjust (brightness, colour, crop...)", quick_adjust),
               ("Open Krita / GIMP (manual editing)", open_editor), ("Back", None)]
    while True:
        c.header("IMAGE AI & EDITING")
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
