"""Chat with the local AI, and analyze documents / data files."""
from pathlib import Path

import common as c

MAX_CHARS = 24000


def chat():
    c.header(f"CHAT  (model: {c.settings()['chat_model']})")
    print("  Type your message. 'exit' = back, 'clear' = new conversation, 'save' = save to a file.\n")
    history = []
    while True:
        try:
            user = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if user.lower() in ("exit", "quit", "back"):
            break
        if user.lower() == "clear":
            history = []
            print("(cleared)\n")
            continue
        if user.lower() == "save":
            d = c.new_output_dir("chats")
            (d / "chat.md").write_text("\n\n".join(f"**{m['role']}**: {m['content']}" for m in history), encoding="utf-8")
            print(f"(saved to {d / 'chat.md'})\n")
            continue
        if not user:
            continue
        print("AI: ", end="", flush=True)
        try:
            reply = c.llm(user, history=history)
        except Exception as e:
            print(f"\n[Error] {e}\nIs Ollama running? Open the Ollama app and try again.")
            continue
        history += [{"role": "user", "content": user}, {"role": "assistant", "content": reply}]
        print()


def read_file(path):
    """Return the text of a document, or a data summary for spreadsheets."""
    ext = path.suffix.lower()
    if ext in (".csv", ".xlsx", ".xls", ".tsv"):
        import pandas as pd
        if ext == ".csv":
            df = pd.read_csv(path)
        elif ext == ".tsv":
            df = pd.read_csv(path, sep="\t")
        else:
            df = pd.read_excel(path)
        with pd.option_context("display.max_columns", 50, "display.width", 200):
            return (f"DATA TABLE: {df.shape[0]} rows x {df.shape[1]} columns\n\nCOLUMNS AND TYPES:\n{df.dtypes.to_string()}"
                    f"\n\nSTATISTICS:\n{df.describe(include='all').to_string()}\n\nFIRST 25 ROWS:\n{df.head(25).to_string()}"
                    f"\n\nMISSING VALUES PER COLUMN:\n{df.isna().sum().to_string()}"), df
    if ext == ".pdf":
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages), None
    if ext == ".docx":
        import docx
        return "\n".join(p.text for p in docx.Document(str(path)).paragraphs), None
    return path.read_text(encoding="utf-8", errors="ignore"), None


def condense(text):
    """Long documents are summarised in pieces so they fit in the AI's memory."""
    if len(text) <= MAX_CHARS:
        return text
    pieces = [text[i:i + 12000] for i in range(0, len(text), 12000)]
    notes = []
    for i, p in enumerate(pieces, 1):
        print(f"  Reading part {i}/{len(pieces)}...")
        notes.append(c.llm("Write detailed notes of this part of a document, keeping all facts, names and numbers:\n\n" + p,
                           stream=False))
    return "NOTES FROM A LONG DOCUMENT:\n\n" + "\n\n".join(notes)


def analyze():
    c.header("ANALYZE A FILE")
    print("  Works with: PDF, Word (.docx), text, Markdown, CSV, Excel.")
    path = c.ask_path("File")
    if not path:
        return
    print("  Reading...")
    text, df = read_file(path)
    if not text.strip():
        print("  [X] No text found (scanned PDFs are pictures - not supported).")
        return
    context = condense(text)
    system = ("You are a careful analyst. Answer only from the provided file content. If the answer is not in it, "
              "say so. Use numbers and short lists.\n\nFILE: " + path.name + "\n\n" + context)
    history = []
    print("\n  Quick summary:\n")
    reply = c.llm("Give a short summary of this file and 3 interesting findings.", system=system)
    history += [{"role": "user", "content": "Summarise"}, {"role": "assistant", "content": reply}]
    if df is not None:
        print("  Tip: type 'chart <column>' to save a chart of a column.")
    print("\n  Ask questions about the file. 'exit' = back, 'save' = save the analysis.\n")
    while True:
        q = input("You: ").strip()
        if q.lower() in ("exit", "back", "quit", ""):
            if q == "":
                continue
            break
        if q.lower() == "save":
            d = c.new_output_dir("analysis", path.stem)
            (d / "analysis.md").write_text("\n\n".join(f"**{m['role']}**: {m['content']}" for m in history), encoding="utf-8")
            print(f"  (saved to {d})")
            continue
        if df is not None and q.lower().startswith("chart "):
            chart(df, q[6:].strip(), path.stem)
            continue
        print("AI: ", end="", flush=True)
        reply = c.llm(q, system=system, history=history[-8:])
        history += [{"role": "user", "content": q}, {"role": "assistant", "content": reply}]
        print()


def chart(df, column, name):
    if column not in df.columns:
        print(f"  Column not found. Columns: {', '.join(map(str, df.columns))}")
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    s = df[column]
    fig, ax = plt.subplots(figsize=(10, 5))
    if s.dtype.kind in "if":
        s.plot(ax=ax, title=column)
    else:
        s.value_counts().head(20).plot.bar(ax=ax, title=f"{column} (top 20)")
    fig.tight_layout()
    d = c.new_output_dir("analysis", name + "_chart")
    out = d / f"{column}.png"
    fig.savefig(out, dpi=120)
    plt.close(fig)
    print(f"  [OK] Chart saved: {out}")
    c.open_file(out)
