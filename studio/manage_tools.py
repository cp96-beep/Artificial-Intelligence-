"""Model manager, disk cleanup, privacy switch and updates."""
import os
import shutil
import time
from pathlib import Path

import common as c

MODEL_EXT = {".safetensors", ".ckpt", ".pth", ".pt", ".bin", ".gguf", ".onnx"}


# ------------------------------------------------------------------ models
def ollama_models():
    import ollama
    res = ollama.list()
    items = res.get("models", []) if isinstance(res, dict) else getattr(res, "models", [])
    out = []
    for m in items:
        get = (lambda k: m.get(k)) if isinstance(m, dict) else (lambda k: getattr(m, k, None))
        out.append((get("model") or get("name"), int(get("size") or 0)))
    return out


def comfy_models():
    base = c.ROOT / "ComfyUI" / "models"
    if not base.exists():
        return []
    return sorted(((p, p.stat().st_size) for p in base.rglob("*") if p.suffix.lower() in MODEL_EXT),
                  key=lambda x: -x[1])


def model_manager():
    while True:
        c.header("MODEL MANAGER")
        k = c.choose("Show", ["Text AI models (Ollama)", "Image / video / upscale models (ComfyUI)",
                              "Download a new text model", "Back"], 1)
        if k == 0:
            if not c.ollama_ok():
                print("  Ollama is not running. Open the Ollama app first.")
                c.pause()
                continue
            models = ollama_models()
            total = sum(s for _, s in models)
            print(f"\n  {len(models)} text models, {c.human(total)} in total:")
            for i, (n, s) in enumerate(models, 1):
                cur = "  <- in use" if n == c.settings()["chat_model"] else ""
                print(f"    {i:2}) {n:35} {c.human(s):>10}{cur}")
            pick = c.ask("Number to DELETE (Enter = keep all)")
            if pick.isdigit() and 1 <= int(pick) <= len(models):
                name = models[int(pick) - 1][0]
                if c.yes(f"Delete {name}?", "n"):
                    import ollama
                    ollama.delete(name)
                    print("  [OK] Deleted.")
            c.pause()
        elif k == 1:
            models = comfy_models()
            print(f"\n  {len(models)} files, {c.human(sum(s for _, s in models))} in total:")
            for i, (p, s) in enumerate(models, 1):
                print(f"    {i:2}) {p.parent.name + '/' + p.name:60} {c.human(s):>10}")
            pick = c.ask("Number to DELETE (Enter = keep all)")
            if pick.isdigit() and 1 <= int(pick) <= len(models):
                p = models[int(pick) - 1][0]
                if c.yes(f"Delete {p.name}?", "n"):
                    p.unlink()
                    print("  [OK] Deleted.")
            c.pause()
        elif k == 2:
            if c.offline():
                print("  Offline mode is ON. Use 'Privacy: internet switch' to go online, then come back.")
                c.pause()
                continue
            print("  Good choices: llama3.1:8b, qwen2.5:7b, gemma3:4b, gemma3:12b, mistral-nemo, qwen2.5-coder:7b")
            name = c.ask("Model name (from ollama.com/library)")
            if not name:
                continue
            if c.is_cloud_model(name):
                print("  [X] That is an online cloud model - not allowed (your text would leave the laptop).")
                c.pause()
                continue
            import ollama
            for p in ollama.pull(name, stream=True):
                st = p.get("status", "") if isinstance(p, dict) else getattr(p, "status", "")
                done = (p.get("completed") if isinstance(p, dict) else getattr(p, "completed", None)) or 0
                tot = (p.get("total") if isinstance(p, dict) else getattr(p, "total", None)) or 0
                pct = f"{done * 100 // tot}%" if tot else ""
                print(f"\r  {st[:50]:50} {pct:>5}", end="", flush=True)
            print("\n  [OK] Done.")
            if c.yes("Use it as your chat model?", "y"):
                c.save_setting("chat_model", name)
            c.pause()
        else:
            return


# ------------------------------------------------------------------ disk
def disk_report():
    c.header("DISK USAGE")
    print(f"  AI home: {c.ROOT}\n")
    rows = []
    for p in sorted(c.ROOT.iterdir()) if c.ROOT.exists() else []:
        if p.is_dir():
            rows.append((p.name, c.folder_size(p)))
    for name, size in sorted(rows, key=lambda r: -r[1]):
        print(f"    {name:30} {c.human(size):>10}")
    try:
        total, used, free = shutil.disk_usage(c.ROOT)
        print(f"\n  Drive free space: {c.human(free)} of {c.human(total)}")
    except Exception:
        pass


def cleanup():
    c.header("CLEANUP")
    targets = []
    for name in ("output", "temp", "input"):
        p = c.ROOT / "ComfyUI" / name
        if p.exists():
            targets.append((f"ComfyUI {name} copies (your results are already in outputs)", p, True))
    parts = [p for p in c.OUTPUTS.rglob("*") if p.is_dir() and (p.name.endswith("_parts") or p.name in
                                                                    ("frames", "frames_up", "_bg", "_tmp"))]
    for p in parts:
        targets.append((f"Working frames: {p.relative_to(c.OUTPUTS)}", p, False))
    for name in ("pip-cache",):
        p = c.ROOT / name
        if p.exists():
            targets.append(("Download cache (safe to delete)", p, False))
    if not targets:
        print("  Nothing to clean.")
    total = 0
    for label, p, inside in targets:
        size = c.folder_size(p)
        total += size
        print(f"    {c.human(size):>10}  {label}")
    if targets and c.yes(f"Free {c.human(total)} by deleting these?", "y"):
        for _, p, inside in targets:
            if inside:
                for child in p.iterdir():
                    shutil.rmtree(child, ignore_errors=True) if child.is_dir() else child.unlink(missing_ok=True)
            else:
                shutil.rmtree(p, ignore_errors=True)
        print("  [OK] Cleaned.")
    days = c.ask_int("Also list creations older than how many days? (0 = skip)", 0, 0, 3650)
    if days:
        cutoff = time.time() - days * 86400
        old = [p for kind in c.OUTPUTS.iterdir() if kind.is_dir() for p in kind.iterdir()
               if p.is_dir() and p.stat().st_mtime < cutoff] if c.OUTPUTS.exists() else []
        size = sum(c.folder_size(p) for p in old)
        print(f"  {len(old)} old projects, {c.human(size)}")
        for p in old[:30]:
            print(f"    {p.relative_to(c.OUTPUTS)}")
        if old and c.yes("Delete them permanently?", "n"):
            for p in old:
                shutil.rmtree(p, ignore_errors=True)
            print("  [OK] Deleted.")


# ------------------------------------------------------------------ privacy & updates
def privacy():
    c.header("PRIVACY")
    if c.offline():
        print("  Offline mode: ON")
        print("  The AI programs are blocked from the internet by Windows Firewall.")
        print("  Nothing you make is uploaded anywhere. AI works fully on this laptop.")
    else:
        print("  Offline mode: OFF (internet allowed)")
        print("  Still private: these tools only talk to programs on this laptop and send no data,")
        print("  but downloads (new models, updates) are possible now.")
    print("\n  To switch, Windows will ask for permission (it changes firewall rules).")
    if c.yes("Open the Internet Switch now?", "n"):
        launcher = c.ROOT / "Internet Switch.bat"
        if launcher.exists():
            os.startfile(str(launcher))  # noqa
            print("  After switching, restart Local AI Studio.")
        else:
            print("  Internet Switch.bat not found - run the setup again.")


def update():
    launcher = c.ROOT / "Update Local AI.bat"
    if not launcher.exists():
        print("  Update Local AI.bat not found - run the setup again.")
        return
    print("  The updater opens in a new window. It turns the internet on only while updating,")
    print("  then puts offline mode back the way it was. Close Local AI Studio after it starts.")
    if c.yes("Start the update?", "y"):
        os.startfile(str(launcher))  # noqa


def menu():
    actions = [("Model manager (see sizes, delete, download)", model_manager), ("Disk usage", disk_report),
               ("Clean up space", cleanup), ("Privacy: offline / internet switch", privacy),
               ("Update everything (from your GitHub)", update), ("Back", None)]
    while True:
        c.header("MANAGE")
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
