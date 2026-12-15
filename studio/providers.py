"""Text AI engines ("providers"). All of them run on THIS laptop.
Ollama is used natively; the others are reached through their local OpenAI-compatible server.
Privacy rule: only addresses on this computer (127.0.0.1 / localhost) are accepted."""
import json
from urllib.parse import urlparse

import common as c

# name -> default local address and how to start it
ENGINES = {
    "ollama":        {"label": "Ollama", "url": "http://127.0.0.1:11434", "kind": "ollama",
                      "start": "Opens automatically with Windows (Ollama app)."},
    "lmstudio":      {"label": "LM Studio", "url": "http://127.0.0.1:1234/v1", "kind": "openai",
                      "start": "LM Studio > Developer tab > Start server (load a model first)."},
    "jan":           {"label": "Jan", "url": "http://127.0.0.1:1337/v1", "kind": "openai",
                      "start": "Jan > Settings > Local API Server > Start."},
    "llamacpp":      {"label": "llama.cpp server", "url": "http://127.0.0.1:8080/v1", "kind": "openai",
                      "start": "Run: llama-server -m <model.gguf> --host 127.0.0.1 --port 8080"},
    "foundry":       {"label": "Microsoft Foundry Local", "url": "http://127.0.0.1:5273/v1", "kind": "openai",
                      "start": "Run: foundry model run <model>  (then check the port with: foundry service status)"},
    "localai":       {"label": "LocalAI", "url": "http://127.0.0.1:8081/v1", "kind": "openai",
                      "start": "Start LocalAI on port 8081 (8080 is used by llama.cpp/Open WebUI)."},
    "koboldcpp":     {"label": "KoboldCpp", "url": "http://127.0.0.1:5001/v1", "kind": "openai",
                      "start": "Open KoboldCpp, load a GGUF model, Launch."},
    "lemonade":      {"label": "Lemonade (AMD)", "url": "http://127.0.0.1:8000/api/v1", "kind": "openai",
                      "start": "Start Lemonade Server from the Start menu."},
    "gpt4all":       {"label": "GPT4All", "url": "http://127.0.0.1:4891/v1", "kind": "openai",
                      "start": "GPT4All > Settings > Enable Local API Server."},
}


def is_local_url(url):
    host = (urlparse(url).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def current():
    s = c.settings()
    name = s.get("engine", "ollama")
    eng = dict(ENGINES.get(name, ENGINES["ollama"]))
    eng["name"] = name
    eng["url"] = s.get("engine_url") or eng["url"]
    if not is_local_url(eng["url"]):
        raise RuntimeError("Blocked: the text engine address is not on this laptop. Only 127.0.0.1/localhost is allowed.")
    return eng


def _openai_models(url):
    import requests
    r = requests.get(url.rstrip("/") + "/models", timeout=5)
    r.raise_for_status()
    return [m.get("id") for m in r.json().get("data", []) if m.get("id")]


def alive(eng=None):
    eng = eng or current()
    try:
        import requests
        if eng["kind"] == "ollama":
            requests.get(eng["url"] + "/api/tags", timeout=3)
        else:
            _openai_models(eng["url"])
        return True
    except Exception:
        return False


def models(eng=None):
    eng = eng or current()
    if eng["kind"] == "ollama":
        return c.list_models()
    return _openai_models(eng["url"])


def chat(messages, model=None, stream=True, json_mode=False):
    """Send a chat to the chosen local engine. Prints live when stream=True. Returns the full text."""
    eng = current()
    if eng["kind"] == "ollama":
        import ollama
        model = model or c.settings()["chat_model"]
        c.check_local_model(model)
        kw = {"format": "json"} if json_mode else {}
        if not stream:
            return ollama.chat(model=model, messages=messages, **kw)["message"]["content"]
        text = ""
        for chunk in ollama.chat(model=model, messages=messages, stream=True, **kw):
            piece = chunk["message"]["content"]
            text += piece
            print(piece, end="", flush=True)
        print()
        return text
    import requests
    model = model or c.settings().get("engine_model") or (models(eng) or ["local-model"])[0]
    c.check_local_model(model)
    body = {"model": model, "messages": messages, "stream": stream}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    url = eng["url"].rstrip("/") + "/chat/completions"
    if not stream:
        r = requests.post(url, json=body, timeout=600)
        if r.status_code >= 400 and json_mode:          # some engines don't support json mode
            body.pop("response_format")
            r = requests.post(url, json=body, timeout=600)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    text = ""
    with requests.post(url, json=body, stream=True, timeout=600) as r:
        r.raise_for_status()
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                piece = json.loads(data)["choices"][0].get("delta", {}).get("content") or ""
            except Exception:
                piece = ""
            text += piece
            print(piece, end="", flush=True)
    print()
    return text


def choose_engine():
    c.header("TEXT AI ENGINE")
    cur = c.settings().get("engine", "ollama")
    names = list(ENGINES)
    opts = []
    for n in names:
        e = dict(ENGINES[n], name=n)
        state = "running" if alive(e) else "not running"
        opts.append(f"{e['label']:26} {state:12}" + ("  <- current" if n == cur else ""))
    k = c.choose("Which engine should the studio use for chat, stories, analysis?", opts, names.index(cur) + 1)
    name = names[k]
    eng = dict(ENGINES[name], name=name)
    url = c.ask("Local address", eng["url"])
    if not is_local_url(url):
        print("  [X] Not allowed - only addresses on this laptop (127.0.0.1 / localhost).")
        return
    eng["url"] = url
    c.save_setting("engine", name)
    c.save_setting("engine_url", "" if url == ENGINES[name]["url"] else url)
    if not alive(eng):
        print(f"  [!] {eng['label']} is not running yet. How to start it: {eng['start']}")
        return
    ms = [m for m in models(eng) if not c.is_cloud_model(m)]
    if ms:
        pick = ms[c.choose("Model", ms, 1)]
        if name == "ollama":
            c.save_setting("chat_model", pick)
        else:
            c.save_setting("engine_model", pick)
    print(f"  [OK] Using {eng['label']}.")
