"""Shared framework for the 'cancel the subscriptions' module suite.

Milestone 1. Everything here is local-only and uses the standard library:
 - a registry of the planned modules (Workspace, Projects, Scheduler, ...)
 - one data folder per module on the drive the user chose (under LocalAI/modules)
 - per-module backup and restore (restore always makes a safety backup first)
 - a permission gate for any action that would send, publish or delete, or use
   the internet. Every such action is OFF until the owner grants it.

No code, names, icons or text are copied from any paid app. These are original
local modules that cover the same jobs.
"""
from __future__ import annotations

import json
import shutil
import time
import zipfile
from pathlib import Path

from common import ROOT

MODULES_DIR = ROOT / "modules"
BACKUP_DIR = ROOT / "module_backups"
PERMS_FILE = MODULES_DIR / "permissions.json"

# The suite. 'status' is honest: 'planned' until that module's milestone ships.
MODULES = [
    {"id": "voice_studio", "name": "Voice Studio", "covers": "text-to-speech, cloning, dubbing",
     "status": "partial", "note": "Basic TTS/voice already in the Voice tab; full suite later."},
    {"id": "voice_typing", "name": "Voice Typing", "covers": "hold-to-talk dictation into any app",
     "status": "planned", "note": "Needs a global hotkey + local Whisper on the laptop."},
    {"id": "workspace", "name": "Workspace", "covers": "pages, notes, databases",
     "status": "ready", "note": "Notes & pages - working in the app."},
    {"id": "scheduler", "name": "Scheduler", "covers": "booking pages, availability",
     "status": "ready", "note": "Local bookings - working; publishing a public page is opt-in."},
    {"id": "screen_recorder", "name": "Screen Recorder", "covers": "screen/webcam capture + edit",
     "status": "planned", "note": "Screen capture is tested on the laptop."},
    {"id": "projects", "name": "Projects", "covers": "tasks, boards, timeline",
     "status": "ready", "note": "Task board - working in the app."},
    {"id": "seo_lab", "name": "SEO Lab", "covers": "on-page audit, keyword ideas",
     "status": "ready", "note": "On-page audit & keyword ideas - working; live audit is opt-in."},
    {"id": "support_desk", "name": "Support Desk", "covers": "help centre + support bot",
     "status": "ready", "note": "Help articles + offline Q&A bot - working in the app."},
]
_MODULE_IDS = {m["id"] for m in MODULES}

# Permission keys for anything that leaves the PC or is destructive. All default OFF.
PERMISSIONS = {
    "internet.search": "Let modules use the internet search feature (sends only your search words).",
    "scheduler.publish": "Publish a booking page so other people can reach it online.",
    "seo.live_audit": "Audit your live website online (fetches your own pages).",
    "support.widget": "Serve the support-bot widget to a website.",
    "share.cloud_links": "Create cloud share links instead of local files only.",
    "module.delete": "Allow a module to delete items in its own data folder.",
}


def _safe_id(mod_id: str) -> str:
    if mod_id not in _MODULE_IDS:
        raise ValueError(f"Unknown module: {mod_id}")
    return mod_id


def module_dir(mod_id: str) -> Path:
    """The module's own data folder, created on demand. A module may only ever
    read and write inside here (no whole-computer search)."""
    d = MODULES_DIR / _safe_id(mod_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- permissions
def _load_perms() -> dict:
    if PERMS_FILE.exists():
        try:
            return json.loads(PERMS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_perms(p: dict) -> None:
    PERMS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PERMS_FILE.write_text(json.dumps(p, indent=2), encoding="utf-8")


def permission_list() -> list[dict]:
    granted = _load_perms()
    return [{"key": k, "what": PERMISSIONS[k], "granted": bool(granted.get(k))} for k in PERMISSIONS]


def is_allowed(key: str) -> bool:
    """The gate every network/publish/delete action must pass. Unknown keys are denied."""
    if key not in PERMISSIONS:
        return False
    return bool(_load_perms().get(key))


def set_permission(key: str, granted: bool) -> dict:
    if key not in PERMISSIONS:
        raise ValueError(f"Unknown permission: {key}")
    p = _load_perms()
    p[key] = bool(granted)
    _save_perms(p)
    return {"key": key, "granted": bool(granted)}


def require(key: str) -> None:
    """Raise unless the owner has granted this permission. Modules call this
    right before doing anything that sends, publishes or deletes."""
    if not is_allowed(key):
        what = PERMISSIONS.get(key, key)
        raise PermissionError(f"Blocked: '{what}' is off. Turn it on in the module's permissions first.")


# ---------------------------------------------------------------- backup / restore
def _ts() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def backup_module(mod_id: str, label: str = "") -> dict:
    """Zip a module's whole data folder. Nothing is deleted."""
    src = module_dir(mod_id)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    tag = f"{mod_id}_{_ts()}" + (f"_{label}" if label else "")
    zpath = BACKUP_DIR / f"{tag}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in src.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(src))
    return {"ok": True, "file": zpath.name, "when": _ts(), "size": zpath.stat().st_size}


def list_backups(mod_id: str) -> list[dict]:
    _safe_id(mod_id)
    if not BACKUP_DIR.exists():
        return []
    out = []
    for f in sorted(BACKUP_DIR.glob(f"{mod_id}_*.zip"), reverse=True):
        out.append({"file": f.name, "size": f.stat().st_size,
                    "when": time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime))})
    return out


def restore_module(mod_id: str, backup_file: str) -> dict:
    """Restore a module from one of its backups. A safety backup of the current
    state is made first, so a restore can always be undone."""
    _safe_id(mod_id)
    zpath = BACKUP_DIR / Path(backup_file).name  # name only - never an outside path
    if not zpath.exists() or zpath.parent != BACKUP_DIR:
        raise FileNotFoundError("Backup not found.")
    safety = backup_module(mod_id, label="before-restore")
    dst = module_dir(mod_id)
    for child in dst.iterdir():
        if child.is_file():
            child.unlink()
        else:
            shutil.rmtree(child, ignore_errors=True)
    with zipfile.ZipFile(zpath, "r") as z:
        for member in z.namelist():
            # guard against path traversal in a crafted zip
            target = (dst / member).resolve()
            if not str(target).startswith(str(dst.resolve())):
                raise ValueError("Unsafe path in backup.")
        z.extractall(dst)
    return {"ok": True, "restored": zpath.name, "safety_backup": safety["file"]}


def modules_overview() -> dict:
    out = []
    for m in MODULES:
        d = MODULES_DIR / m["id"]
        out.append({**m, "backups": len(list_backups(m["id"])),
                    "has_data": d.exists() and any(d.iterdir()) if d.exists() else False})
    return {"modules": out, "data_root": str(MODULES_DIR)}
