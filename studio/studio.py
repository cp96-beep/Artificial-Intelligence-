"""Local AI Studio - main menu. Everything runs on this computer."""
import sys

import common as c


def status():
    import providers
    try:
        eng = providers.current()["label"]
    except Exception:
        eng = "?"
    ollama = f"{eng} running" if c.ollama_ok() else f"{eng} NOT running"
    comfy = "running" if c.Comfy().alive() else "starts automatically when needed"
    s = c.settings()
    print("  Privacy: AI runs on this laptop - no telemetry, no uploads, no cloud AI")
    model = s['chat_model'] if s.get('engine', 'ollama') == 'ollama' else s.get('engine_model', 'auto')
    print(f"  Text AI: {ollama}   |   model: {model}")
    print(f"  Image/Video AI (ComfyUI): {comfy}")
    print(f"  Your files are saved in: {c.OUTPUTS}")


def settings_menu():
    while True:
        c.header("SETTINGS")
        s = c.settings()
        k = c.choose("Change", [f"Chat model ({s['chat_model']})", f"Voice ({s['voice']})",
                                f"Voice speed ({s.get('voice_speed', 1.0)})",
                                f"Speech-to-text accuracy ({s.get('whisper_model', 'small')})",
                                "(Downloading models is in Manage > Model manager)", "Open the outputs folder",
                                "Back"], 7)
        if k == 0:
            models = [m for m in c.list_models() if not c.is_cloud_model(m)]
            if models:
                c.save_setting("chat_model", models[c.choose("Installed models", models)])
        elif k == 1:
            import voice_tools
            v = voice_tools.pick_voice()
            if v:
                c.save_setting("voice", v)
        elif k == 2:
            c.save_setting("voice_speed", c.ask_float("Voice speed", 1.0))
        elif k == 3:
            c.save_setting("whisper_model", ["base", "small", "medium"][c.choose(
                "Accuracy", ["base (fast)", "small (balanced)", "medium (best, slower)"], 2)])
        elif k == 4:
            import manage_tools
            manage_tools.model_manager()
        elif k == 5:
            c.OUTPUTS.mkdir(parents=True, exist_ok=True)
            c.open_file(c.OUTPUTS)
        else:
            return


def main():
    import audio_tools
    import chat_tools
    import code_tools
    import hub_tools
    import image_tools
    import manage_tools
    import story_tools
    import video_tools
    import voice_tools

    if len(sys.argv) > 1 and sys.argv[1] == "chat":
        chat_tools.chat()
        return
    if len(sys.argv) > 1 and sys.argv[1] == "code":
        code_tools.menu()
        return
    actions = [("Chat with AI", chat_tools.chat),
               ("Analyze a document or data file (PDF, Word, Excel, CSV)", chat_tools.analyze),
               ("Coding agent (like Claude Code - builds and edits apps)", code_tools.menu),
               ("Stories & automation (story writer, story -> video)", story_tools.menu),
               ("Image AI & editing", image_tools.menu),
               ("Video AI & editing (1080p, 10 s clips, long continuous videos)", video_tools.menu),
               ("Voice AI & editing (text-to-speech, cloning, speech-to-text, effects)", voice_tools.menu),
               ("Music & sound effects", audio_tools.menu),
               ("My laptop, benchmark & AI catalog (choose models / engines)", hub_tools.menu),
               ("Manage (models, disk space, privacy, updates)", manage_tools.menu),
               ("Settings", settings_menu),
               ("Exit", None)]
    while True:
        c.header("LOCAL AI STUDIO")
        status()
        k = c.choose("Main menu", [a[0] for a in actions], 1)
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


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
