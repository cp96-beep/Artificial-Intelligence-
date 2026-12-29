"""Local 'cancel the subscriptions' module apps.

Every module stores its data ONLY on this PC, inside its own folder
(modules_fw.module_dir). Nothing here reaches the internet: anything that would
leave the PC (publishing a booking page, a live SEO audit, a support widget) is
gated by modules_fw permissions, which are all OFF by default and are handled by
the existing permission endpoints - this file never calls out on its own.

These replace common paid subscriptions with local equivalents:
  workspace     -> notes / pages / simple databases   (Notion-style)
  projects      -> tasks / boards / timeline           (Trello/Asana-style)
  scheduler     -> booking types / availability        (Calendly-style, local)
  support_desk  -> help articles + an offline Q&A bot  (Intercom/Zendesk-style)
  seo_lab       -> on-page audit + keyword ideas        (basic SEO tools)

All logic is standard-library only, so it always runs. The support bot uses the
local text model if one is running, and falls back to the best-matching article.
"""
import json
import re
import time
import uuid

import modules_fw as fw

# Modules that have a working data app here (the others are hardware-bound or partial).
BUILDABLE = {"workspace", "projects", "scheduler", "support_desk", "seo_lab"}

# The main collection per module, for at-a-glance counts in the Apps tab.
PRIMARY = {"workspace": ("notes", "note"), "projects": ("cards", "task"),
           "scheduler": ("bookings", "booking"), "support_desk": ("articles", "article")}


def counts():
    """How many items each module holds, for the Apps overview."""
    out = {}
    for mod, (coll, noun) in PRIMARY.items():
        n = len(_load(mod, coll))
        out[mod] = {"n": n, "noun": noun}
    return out


# ---------------------------------------------------------------- tiny JSON store
def _file(mod, collection):
    safe = re.sub(r"[^a-z0-9_]+", "", str(collection).lower()) or "items"
    return fw.module_dir(mod) / (safe + ".json")


def _load(mod, collection):
    try:
        data = json.loads(_file(mod, collection).read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save(mod, collection, items):
    p = _file(mod, collection)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)  # atomic: a crash mid-write can't corrupt the real file
    return items


def _now():
    return time.strftime("%Y-%m-%d %H:%M")


def _nid():
    return uuid.uuid4().hex[:12]


# ---------------------------------------------------------------- generic CRUD
def list_items(mod, collection):
    return _load(mod, collection)


def save_item(mod, collection, item):
    if not isinstance(item, dict):
        raise ValueError("item must be an object")
    item = dict(item)
    items = _load(mod, collection)
    iid = item.get("id")
    if iid:
        for i, it in enumerate(items):
            if it.get("id") == iid:
                item["created"] = it.get("created", _now())
                item["updated"] = _now()
                items[i] = item
                _save(mod, collection, items)
                return item
    item["id"] = _nid()
    item["created"] = item["updated"] = _now()
    items.append(item)
    _save(mod, collection, items)
    return item


def delete_item(mod, collection, item_id):
    items = _load(mod, collection)
    kept = [it for it in items if it.get("id") != item_id]
    _save(mod, collection, kept)
    return {"ok": True, "removed": len(items) - len(kept)}


# ---------------------------------------------------------------- scheduler
def _ics_esc(s):
    return (str(s or "").replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _ics_dt(when):
    """Parse 'YYYY-MM-DD HH:MM' (or with 'T'/seconds) into a floating local
    iCalendar timestamp 'YYYYMMDDTHHMMSS'. Returns '' if it can't be parsed."""
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?", str(when or ""))
    if not m:
        return ""
    y, mo, d, h, mi, se = m.groups()
    return f"{y}{mo}{d}T{h}{mi}{se or '00'}"


def scheduler_ics(body):
    """Build a calendar file (.ics) from the local bookings so they can be
    imported into any calendar app. Fully offline - just formats stored data."""
    bookings = _load("scheduler", "bookings")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0",
             "PRODID:-//Local AI Studio//Scheduler//EN", "CALSCALE:GREGORIAN"]
    for b in bookings:
        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:{b.get('id', _nid())}@localai")
        lines.append("SUMMARY:" + _ics_esc("Booking: " + b.get("name", "")))
        dt = _ics_dt(b.get("when", ""))
        if dt:
            lines.append("DTSTART:" + dt)
        extra = b.get("note", "")
        if b.get("email"):
            extra = (extra + " | " if extra else "") + b["email"]
        if extra:
            lines.append("DESCRIPTION:" + _ics_esc(extra))
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return {"ics": "\r\n".join(lines), "count": len(bookings)}


def scheduler_book(body):
    """Record a booking locally. Publishing a page online is a separate,
    permission-gated step - this only writes to the local bookings file."""
    name = (body.get("name") or "").strip()
    when = (body.get("when") or "").strip()
    type_id = body.get("type_id") or ""
    if not name or not when:
        raise ValueError("A name and a time are required.")
    booking = {"name": name, "when": when, "type_id": type_id,
               "email": (body.get("email") or "").strip(),
               "note": (body.get("note") or "").strip(), "status": "booked"}
    return save_item("scheduler", "bookings", booking)


# ---------------------------------------------------------------- support bot
def _words(s):
    return set(re.findall(r"[a-z0-9]+", (s or "").lower()))


def support_ask(body):
    """Answer a visitor's question from the stored help articles, offline.
    Ranks articles by word overlap, then (if a local model is running) phrases a
    grounded answer; otherwise returns the best article verbatim."""
    question = (body.get("question") or "").strip()
    if not question:
        raise ValueError("Type a question first.")
    articles = _load("support_desk", "articles")
    if not articles:
        return {"answer": "No help articles yet. Add some in the Support Desk.",
                "sources": [], "used_model": False}
    qw = _words(question)
    scored = []
    for a in articles:
        aw = _words(a.get("title", "")) | _words(a.get("body", ""))
        overlap = len(qw & aw)
        title_bonus = 2 * len(qw & _words(a.get("title", "")))
        score = overlap + title_bonus
        if score:
            scored.append((score, a))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [a for _, a in scored[:3]]
    if not top:  # nothing matched - offer the most recent articles as a fallback
        top = articles[-3:]
    sources = [{"id": a.get("id"), "title": a.get("title", "")} for a in top]

    # Try the local model for a natural, grounded answer; fall back on any failure.
    try:
        import providers
        context = "\n\n".join(f"[{a.get('title','')}]\n{a.get('body','')}" for a in top)[:4000]
        msgs = [
            {"role": "system", "content":
             "You are a support assistant. Answer ONLY from the help articles below. "
             "If they don't contain the answer, say so and suggest contacting support. "
             "Be short and clear.\n\n" + context},
            {"role": "user", "content": question},
        ]
        answer = providers.chat(msgs, stream=False)
        if answer and answer.strip():
            return {"answer": answer.strip(), "sources": sources, "used_model": True}
    except Exception:
        pass
    best = top[0]
    return {"answer": best.get("body", "").strip() or best.get("title", ""),
            "sources": sources, "used_model": False}


# ---------------------------------------------------------------- SEO lab
_STOP = _words("the a an and or of to in for on with your you our we is are it this that "
               "be as at by from how what why when where who which will can your their")


def seo_audit(body):
    """On-page SEO check of pasted HTML (or plain text). Fully local - it never
    fetches anything. Auditing a live URL is a separate, permission-gated action."""
    html = body.get("html") or body.get("text") or ""
    target = (body.get("keyword") or "").strip().lower()
    if not html.strip():
        raise ValueError("Paste a page's HTML or text to audit.")

    def tag(name):
        m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", html, re.I | re.S)
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""

    title = tag("title")
    md = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']', html, re.I)
    meta_desc = (md.group(1).strip() if md else "")
    h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.I | re.S)
    h2s = re.findall(r"<h2[^>]*>(.*?)</h2>", html, re.I | re.S)
    imgs = re.findall(r"<img\b[^>]*>", html, re.I)
    imgs_no_alt = [i for i in imgs if not re.search(r'\balt\s*=\s*["\'][^"\']+["\']', i, re.I)]
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()
    words = re.findall(r"[a-z0-9']+", text.lower())
    wc = len(words)

    issues = []

    def chk(ok, msg):
        issues.append({"ok": bool(ok), "msg": msg})

    chk(title, "Has a <title>")
    chk(10 <= len(title) <= 60, f"Title length good (is {len(title)}, aim 10–60)")
    chk(meta_desc, "Has a meta description")
    chk(50 <= len(meta_desc) <= 160, f"Meta description length good (is {len(meta_desc)}, aim 50–160)")
    chk(len(h1s) == 1, f"Exactly one <h1> (found {len(h1s)})")
    chk(len(h2s) >= 1, f"Has subheadings <h2> (found {len(h2s)})")
    chk(not imgs_no_alt, f"All images have alt text ({len(imgs_no_alt)} missing)")
    chk(wc >= 300, f"Enough body text (≈{wc} words, aim 300+)")
    if target:
        chk(target in title.lower(), f"Keyword in title")
        chk(target in meta_desc.lower(), f"Keyword in meta description")
        chk(any(target in h.lower() for h in h1s), f"Keyword in H1")
        dens = round(100 * " ".join(words).count(target) / max(wc, 1), 2)
        chk(0.3 <= dens <= 3.0, f"Keyword density healthy ({dens}%, aim 0.3–3%)")

    score = round(100 * sum(1 for i in issues if i["ok"]) / max(len(issues), 1))
    return {"score": score, "title": title, "meta_desc": meta_desc,
            "h1": h1s, "h2_count": len(h2s), "word_count": wc,
            "images": len(imgs), "images_missing_alt": len(imgs_no_alt),
            "issues": issues}


def seo_keywords(body):
    """Offline keyword ideas from a seed word - combinatorial expansion with
    common intent modifiers. No network, no live search volumes."""
    seed = (body.get("seed") or "").strip().lower()
    if not seed:
        raise ValueError("Type a seed keyword.")
    pre = ["best", "cheap", "free", "top", "how to", "diy", "local", "online", "professional", "affordable"]
    post = ["near me", "for beginners", "ideas", "cost", "services", "software", "examples",
            "vs", "reviews", "tips", "guide", "tutorial", "2026"]
    qwords = ["how", "what", "why", "where", "when", "which"]
    ideas = []
    for p in pre:
        ideas.append(f"{p} {seed}")
    for p in post:
        ideas.append(f"{seed} {p}")
    for q in qwords:
        ideas.append(f"{q} {seed}")
    # de-dupe, keep order
    seen, out = set(), []
    for k in ideas:
        if k not in seen:
            seen.add(k)
            out.append(k)
    return {"seed": seed, "ideas": out}


# ---------------------------------------------------------------- dispatcher
_SPECIAL = {
    "scheduler.book": scheduler_book,
    "scheduler.ics": scheduler_ics,
    "support.ask": support_ask,
    "seo.audit": seo_audit,
    "seo.keywords": seo_keywords,
}


def handle(body):
    """Single entry point for /api/mod. body = {module, action, ...}."""
    if not isinstance(body, dict):
        return {"error": "bad request"}
    action = body.get("action")
    mod = body.get("module")

    if action == "counts":
        return {"counts": counts()}

    # special per-module actions
    if action in _SPECIAL:
        try:
            return _SPECIAL[action](body)
        except Exception as e:
            return {"error": str(e)}

    # generic CRUD (needs a known buildable module + a collection)
    if mod not in BUILDABLE:
        return {"error": f"Unknown or not-yet-built module: {mod}"}
    collection = body.get("collection")
    try:
        if action == "list":
            return {"items": list_items(mod, collection)}
        if action == "save":
            return {"item": save_item(mod, collection, body.get("item") or {})}
        if action == "delete":
            return delete_item(mod, collection, body.get("id"))
    except Exception as e:
        return {"error": str(e)}
    return {"error": f"Unknown action: {action}"}
