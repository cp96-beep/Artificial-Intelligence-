"""Local coding agent (like Claude Code): Aider in the terminal + Continue agent in VS Code. Fully offline."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import common as c

CODER_CHOICES = [
    ("qwen2.5-coder:7b", "8-16 GB RAM - quick, good for scripts and small apps"),
    ("qwen2.5-coder:14b", "16-32 GB RAM or 10 GB+ VRAM - much better"),
    ("devstral", "32 GB RAM or 16 GB+ VRAM - built for agent coding (multi-file)"),
    ("qwen3-coder:30b", "32 GB+ RAM / 24 GB VRAM - strongest local option"),
]


def coder_model():
    return c.settings().get("coder_model") or "qwen2.5-coder:7b"


def aider_exe():
    for p in (c.ROOT / "aider-venv" / "Scripts" / "aider.exe", c.ROOT / "aider-venv" / "bin" / "aider"):
        if p.exists():
            return p
    return None


def aider_cmd(folder, extra=None):
    exe = aider_exe()
    model = coder_model()
    c.check_local_model(model)
    cmd = [str(exe), "--model", f"ollama_chat/{model}",
           "--analytics-disable", "--no-check-update", "--no-show-release-notes", "--no-show-model-warnings",
           "--auto-lint", "--map-tokens", "2048"]
    if extra:
        cmd += extra
    return cmd


def _env():
    env = os.environ.copy()
    env["OLLAMA_API_BASE"] = "http://127.0.0.1:11434"
    env["AIDER_ANALYTICS"] = "false"
    env["AIDER_CHECK_UPDATE"] = "false"
    return env


def _launch(cmd, folder):
    """Open the agent in its own window so you can chat with it."""
    if sys.platform.startswith("win"):
        subprocess.Popen(cmd, cwd=folder, env=_env(), creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        subprocess.call(cmd, cwd=folder, env=_env())


def _ready():
    if not aider_exe():
        print("  [X] The coding agent pack is not installed. Run the setup again and choose 'Coding agent pack'.")
        return False
    if not c.ollama_ok():
        print("  [X] Ollama is not running. Open the Ollama app first.")
        return False
    if not shutil.which("git"):
        print("  [!] Git is not installed - the agent works best with Git (every change can be undone).")
    return True


TIPS = """
  HOW TO WORK WITH THE AGENT (in its window)
   - Just say what you want: "add a dark mode button", "fix the crash when the list is empty"
   - /add file.py      -> let it see and edit a file      /drop file.py -> remove it
   - /run python app.py -> run a command; errors can be sent back so it fixes them
   - /test <command>   -> run tests and let it fix failures
   - /undo             -> undo its last change (it saves every change with Git)
   - /architect        -> plan big changes first, then build them
   - /ask <question>   -> ask about the code without changing anything
   - /exit             -> close
"""


def open_project():
    c.header("CODING AGENT - work on a project folder")
    if not _ready():
        return
    folder = c.ask_path("Project folder")
    if not folder or not folder.is_dir():
        return
    print(TIPS)
    print(f"  Model: {coder_model()}  (change in Coding > Choose coding model)")
    _launch(aider_cmd(folder), folder)
    print("  The agent opened in a new window.")


def new_project():
    c.header("CODING AGENT - build something new")
    if not _ready():
        return
    desc = c.ask("Describe what to build (e.g. 'a Python app that renames my photos by date with a simple window')")
    if not desc:
        return
    lang = c.ask("Language / tools", "Python")
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", c.ask("Project name", "my_app")).strip("_") or "my_app"
    folder = c.OUTPUTS / "code" / name
    folder.mkdir(parents=True, exist_ok=True)
    if shutil.which("git") and not (folder / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=folder)
    plan = (f"Build this project in {lang}: {desc}\n"
            "Create all needed files with complete working code (no placeholders), a README.md that explains "
            "how to run it, and a requirements/dependency file if needed. Keep it simple and well commented.")
    print("\n  The agent is building the first version. It will then stay open so you can ask for changes.")
    print(TIPS)
    _launch(aider_cmd(folder, ["--yes-always", "--message", plan]), folder)
    if sys.platform.startswith("win"):
        print(f"  Building in a new window. Files will appear in: {folder}")
        print("  When it finishes, choose 'Work on a project folder' with that folder to keep improving it.")
    c.open_file(folder)


def explain_or_fix():
    c.header("QUICK CODE HELP (no agent)")
    k = c.choose("What do you need?", ["Explain a code file", "Find bugs in a code file",
                                       "Write a script from a description", "Explain an error message"], 1)
    model = coder_model()
    system = "You are an expert programmer. Be precise, practical and explain simply for a beginner."
    if k in (0, 1):
        p = c.ask_path("Code file")
        if not p:
            return
        code = p.read_text(encoding="utf-8", errors="ignore")[:20000]
        task = "Explain what this code does, step by step, simply." if k == 0 else \
            "Find bugs, risks and mistakes in this code. For each: where, why, and the fixed code."
        print()
        c.llm(f"{task}\n\nFILE {p.name}:\n```\n{code}\n```", system=system, model=model)
    elif k == 2:
        desc = c.ask("What should the script do?")
        lang = c.ask("Language", "Python")
        print()
        ans = c.llm(f"Write a complete, working {lang} script that: {desc}\nGive the full code in one code block, "
                    "then short instructions to run it.", system=system, model=model)
        m = re.search(r"```[a-zA-Z0-9]*\n(.*?)```", ans, re.S)
        if m and c.yes("Save the code to a file?", "y"):
            ext = {"python": ".py", "javascript": ".js", "powershell": ".ps1", "html": ".html", "batch": ".bat",
                   "c#": ".cs", "java": ".java", "kotlin": ".kt", "dart": ".dart"}.get(lang.lower(), ".txt")
            d = c.new_output_dir("code", desc[:30])
            out = d / f"script{ext}"
            out.write_text(m.group(1), encoding="utf-8")
            print(f"  [OK] Saved: {out}")
            c.open_file(d)
    else:
        print("  Paste the error. Press Enter on an empty line to finish.")
        lines = []
        while True:
            ln = input()
            if not ln:
                break
            lines.append(ln)
        print()
        c.llm("Explain this error simply and how to fix it, step by step:\n\n" + "\n".join(lines),
              system=system, model=model)


def open_vscode():
    folder = c.ask_path("Project folder (Enter = just open VS Code)") if c.yes("Open a project folder?", "y") else None
    code = shutil.which("code")
    if not code:
        print("  VS Code not found. Run setup again to install it.")
        return
    subprocess.Popen([code] + ([str(folder)] if folder else []), shell=sys.platform.startswith("win"))
    print("  In VS Code: click the Continue icon on the left, switch the mode to 'Agent',")
    print("  and pick 'Local Coder'. It can read, create and edit files in your project.")


def choose_model():
    c.header("CHOOSE CODING MODEL")
    installed = [m for m in c.list_models() if not c.is_cloud_model(m)] if c.ollama_ok() else []
    print("  Bigger = smarter but slower. Installed models are marked with *.")
    opts = []
    for name, desc in CODER_CHOICES:
        star = "*" if any(m == name or m.startswith(name + ":") or m == name + ":latest" for m in installed) else " "
        opts.append(f"{star} {name:20} {desc}")
    others = [m for m in installed if not any(m.startswith(n.split(":")[0]) for n, _ in CODER_CHOICES)]
    opts += [f"* {m}" for m in others]
    k = c.choose("Coding model", opts, 1)
    name = CODER_CHOICES[k][0] if k < len(CODER_CHOICES) else others[k - len(CODER_CHOICES)]
    if not any(m == name or m == name + ":latest" for m in installed):
        if c.offline():
            print("  That model is not downloaded and offline mode is ON. Go online (Manage > Privacy) first.")
            return
        import ollama
        print(f"  Downloading {name}...")
        for p in ollama.pull(name, stream=True):
            st = p.get("status", "") if isinstance(p, dict) else getattr(p, "status", "")
            print(f"\r  {st[:60]:60}", end="", flush=True)
        print()
    c.save_setting("coder_model", name)
    print(f"  [OK] Coding model: {name}")
    print("  (VS Code Continue uses the model chosen during setup - rerun setup to change it there.)")


def menu():
    actions = [("Work on a project folder with the agent (like Claude Code)", open_project),
               ("Build a new app / script from a description", new_project),
               ("Quick code help (explain, find bugs, write a script, explain errors)", explain_or_fix),
               ("Open VS Code with the AI agent (Continue)", open_vscode),
               ("Choose coding model", choose_model), ("Back", None)]
    while True:
        c.header(f"CODING AGENT  (model: {coder_model()})")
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
