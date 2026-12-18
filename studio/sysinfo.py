"""Your laptop's specifications and real speed tests (benchmark). Results stay on this laptop."""
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import common as c

HISTORY = c.ROOT / "benchmarks.json"


def _run(cmd, timeout=15):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              shell=isinstance(cmd, str)).stdout.strip()
    except Exception:
        return ""


def detect_gpus():
    """List of {name, vram_gb, vendor}. NVIDIA memory comes from nvidia-smi (exact)."""
    gpus = []
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"])
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2:
            try:
                gpus.append({"name": parts[0], "vram_gb": round(float(parts[1]) / 1024, 1), "vendor": "NVIDIA",
                             "driver": parts[2] if len(parts) > 2 else ""})
            except ValueError:
                pass
    if sys.platform.startswith("win"):
        ps = ("Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name + '|' + $_.AdapterRAM }")
        out = _run(["powershell", "-NoProfile", "-Command", ps])
        for line in out.splitlines():
            name, _, ram = line.partition("|")
            name = name.strip()
            if not name or any(name == g["name"] for g in gpus):
                continue
            vendor = "NVIDIA" if "NVIDIA" in name.upper() else "AMD" if ("AMD" in name.upper() or "RADEON" in name.upper()) \
                else "Intel" if "INTEL" in name.upper() else "Other"
            try:
                vram = round(int(ram) / 1024 ** 3, 1)   # Windows caps this at 4 GB - approximate for non-NVIDIA
            except ValueError:
                vram = 0.0
            integrated = vendor == "Intel" or ("AMD" in vendor and "Graphics" in name and "RX" not in name)
            gpus.append({"name": name, "vram_gb": 0.0 if integrated else vram, "vendor": vendor,
                         "integrated": integrated})
    return gpus


def detect_npu():
    if not sys.platform.startswith("win"):
        return ""
    ps = ("Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -match 'Neural Processor|\\bNPU\\b|AI Boost|Hexagon|VPU' "
          "-and $_.FriendlyName -notmatch 'USB|HID|Input Device|Audio|Camera' } | Select-Object -First 1 -ExpandProperty FriendlyName")
    return _run(["powershell", "-NoProfile", "-Command", ps])


def specs():
    import psutil
    vm = psutil.virtual_memory()
    try:
        du = shutil.disk_usage(c.ROOT if c.ROOT.exists() else Path.home())
        disk_free, disk_total = du.free / 1024 ** 3, du.total / 1024 ** 3
    except Exception:
        disk_free = disk_total = 0
    cpu_name = platform.processor()
    if sys.platform.startswith("win"):
        cpu_name = _run(["powershell", "-NoProfile", "-Command",
                         "(Get-CimInstance Win32_Processor | Select-Object -First 1).Name"]) or cpu_name
    gpus = detect_gpus()
    best = max([g for g in gpus if not g.get("integrated")], key=lambda g: g["vram_gb"], default=None)
    return {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "cpu": cpu_name.strip() or "Unknown CPU",
        "cores": psutil.cpu_count(logical=False) or 0,
        "threads": psutil.cpu_count() or 0,
        "ram_gb": round(vm.total / 1024 ** 3),
        "ram_free_gb": round(vm.available / 1024 ** 3, 1),
        "gpus": gpus,
        "gpu": best["name"] if best else (gpus[0]["name"] if gpus else "None found"),
        "vram_gb": best["vram_gb"] if best else 0.0,
        "nvidia": bool(best and best["vendor"] == "NVIDIA"),
        "npu": detect_npu(),
        "disk_free_gb": round(disk_free),
        "disk_total_gb": round(disk_total),
        "ai_drive": str(c.ROOT),
    }


def tier(sp):
    if sp["vram_gb"] >= 12 or sp["ram_gb"] >= 32:
        t = "Pro"
    elif sp["vram_gb"] >= 6 or sp["ram_gb"] >= 16:
        t = "Plus"
    else:
        t = "Basic"
    note = ""
    if t == "Pro" and sp["vram_gb"] < 12:
        note = "Pro for text AI (RAM). Image/video speed depends on the graphics card."
    return t, note


def show_specs(sp=None):
    sp = sp or specs()
    t, note = tier(sp)
    c.header("MY LAPTOP")
    print(f"  Windows     : {sp['os']}")
    print(f"  Processor   : {sp['cpu']}  ({sp['cores']} cores / {sp['threads']} threads)")
    print(f"  Memory (RAM): {sp['ram_gb']} GB  ({sp['ram_free_gb']} GB free now)")
    for g in sp["gpus"] or [{"name": "None found", "vram_gb": 0}]:
        kind = "integrated" if g.get("integrated") else f"{g['vram_gb']} GB video memory"
        print(f"  Graphics    : {g['name']}  ({kind})")
    if sp["npu"]:
        print(f"  AI chip(NPU): {sp['npu']}")
    print(f"  AI drive    : {sp['disk_free_gb']} GB free of {sp['disk_total_gb']} GB  ({sp['ai_drive']})")
    print(f"\n  Hardware tier: {t}" + (f"  - {note}" if note else ""))
    return sp


# ------------------------------------------------------------------ benchmark
def bench_cpu():
    import numpy as np
    n = 1024
    a = np.random.rand(n, n).astype(np.float32)
    b = np.random.rand(n, n).astype(np.float32)
    a @ b
    t = time.perf_counter()
    reps = 8
    for _ in range(reps):
        a @ b
    dt = time.perf_counter() - t
    return round(2 * n ** 3 * reps / dt / 1e9, 1)        # GFLOPS


def bench_disk(size_mb=512):
    folder = c.ROOT if c.ROOT.exists() else Path(tempfile.gettempdir())
    f = folder / "_bench.tmp"
    block = os.urandom(1024 * 1024)
    t = time.perf_counter()
    with open(f, "wb") as fh:
        for _ in range(size_mb):
            fh.write(block)
        fh.flush()
        os.fsync(fh.fileno())
    w = size_mb / (time.perf_counter() - t)
    t = time.perf_counter()
    with open(f, "rb") as fh:
        while fh.read(8 * 1024 * 1024):
            pass
    r = size_mb / (time.perf_counter() - t)
    f.unlink(missing_ok=True)
    return round(w), round(r)


def bench_text(model):
    """Tokens per second of a local Ollama model (reading + writing speed)."""
    import requests
    body = {"model": model, "prompt": "Write a 120-word description of a calm forest at sunrise.",
            "stream": False, "options": {"num_predict": 160}}
    r = requests.post("http://127.0.0.1:11434/api/generate", json=body, timeout=900).json()
    gen = r.get("eval_count", 0) / max(1e-9, r.get("eval_duration", 1) / 1e9)
    read = r.get("prompt_eval_count", 0) / max(1e-9, r.get("prompt_eval_duration", 1) / 1e9)
    load = r.get("load_duration", 0) / 1e9
    return round(gen, 1), round(read, 1), round(load, 1)


def bench_image():
    comfy = c.Comfy()
    if not comfy.alive():
        return None
    ckpts = comfy.checkpoints()
    if not ckpts:
        return None
    ckpt = ckpts[0]
    t = time.perf_counter()
    d = Path(tempfile.mkdtemp())
    comfy.run(c.image_workflow(ckpt, "a red apple on a wooden table", width=512, height=512, steps=20), d)
    shutil.rmtree(d, ignore_errors=True)
    return ckpt, round(time.perf_counter() - t, 1)


def rating(value, good, ok):
    return "Excellent" if value >= good else "Good" if value >= ok else "Slow"


def run_benchmark():
    sp = show_specs()
    print("\n  Running speed tests (about 1-5 minutes). Close other heavy programs for fair results.\n")
    res = {"date": time.strftime("%Y-%m-%d %H:%M"), "specs": {k: v for k, v in sp.items() if k != "gpus"}}
    print("  [1] Processor math speed...", end=" ", flush=True)
    res["cpu_gflops"] = bench_cpu()
    print(f"{res['cpu_gflops']} GFLOPS  ({rating(res['cpu_gflops'], 300, 100)})")
    print("  [2] AI drive speed...", end=" ", flush=True)
    w, r = bench_disk()
    res["disk_write_mbs"], res["disk_read_mbs"] = w, r
    print(f"write {w} MB/s, read {r} MB/s  ({rating(r, 1500, 400)} - affects model loading time)")
    res["text"] = {}
    if c.ollama_ok():
        installed = [m for m in c.list_models() if not c.is_cloud_model(m) and "embed" not in m]
        if installed:
            print("  [3] Text AI speed (tokens per second; ~5 = readable, 15+ = fast, 30+ = instant):")
            pick = installed if c.yes(f"Test all {len(installed)} installed models? (n = just the chat model)", "n") \
                else [c.settings().get("chat_model", installed[0])]
            for m in pick:
                try:
                    gen, read, load = bench_text(m)
                    res["text"][m] = {"tokens_per_s": gen, "read_per_s": read, "load_s": load}
                    print(f"      {m:28} {gen:6} tok/s  ({rating(gen, 25, 8)})   load {load}s")
                except Exception as e:
                    print(f"      {m:28} failed: {e}")
    else:
        print("  [3] Text AI: Ollama not running - skipped.")
    if c.yes("Test image AI speed too (starts ComfyUI if needed, ~1-3 min)?", "n"):
        if c.Comfy().ensure():
            print("  [4] Image AI: one 512x512 picture, 20 steps...", end=" ", flush=True)
            r_img = bench_image()
            if r_img:
                res["image"] = {"model": r_img[0], "seconds": r_img[1]}
                print(f"{r_img[1]} s  ({'Excellent' if r_img[1] < 10 else 'Good' if r_img[1] < 40 else 'Slow'})")
            else:
                print("no image model installed - skipped.")
    hist = load_history()
    hist.append(res)
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    HISTORY.write_text(json.dumps(hist[-50:], indent=2), encoding="utf-8")
    print("\n  [OK] Results saved. Compare them after upgrades in 'Benchmark history'.")
    return res


def load_history():
    try:
        return json.loads(HISTORY.read_text(encoding="utf-8"))
    except Exception:
        return []


def show_history():
    hist = load_history()
    c.header("BENCHMARK HISTORY")
    if not hist:
        print("  No results yet - run the benchmark first.")
        return
    for h in hist[-10:]:
        sp = h.get("specs", {})
        text = ", ".join(f"{m} {v['tokens_per_s']} tok/s" for m, v in h.get("text", {}).items()) or "-"
        img = f"{h['image']['seconds']} s/picture" if h.get("image") else "-"
        print(f"  {h['date']}  RAM {sp.get('ram_gb')} GB | GPU {sp.get('gpu')} {sp.get('vram_gb')} GB | "
              f"CPU {h.get('cpu_gflops')} GFLOPS | disk {h.get('disk_read_mbs')} MB/s")
        print(f"      text: {text} | image: {img}")
