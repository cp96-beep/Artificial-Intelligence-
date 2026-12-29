"""Unit tests for the local module apps (CRUD + scheduler/support/SEO)."""
import os
import sys
import tempfile

os.environ["LOCALAI_HOME"] = tempfile.mkdtemp(prefix="modapps_")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "studio"))

import module_apps as m  # noqa: E402

fails = []


def ok(cond, label):
    print(("  [OK] " if cond else "  [X] ") + label)
    if not cond:
        fails.append(label)


# ---- generic CRUD (workspace notes) ----
r = m.handle({"module": "workspace", "action": "save", "collection": "notes",
              "item": {"title": "Shopping", "body": "milk, eggs"}})
nid = r["item"]["id"]
ok(r["item"]["title"] == "Shopping" and nid, "workspace: create note")

r = m.handle({"module": "workspace", "action": "save", "collection": "notes",
              "item": {"id": nid, "title": "Shopping", "body": "milk, eggs, bread"}})
ok(r["item"]["id"] == nid and "bread" in r["item"]["body"], "workspace: update keeps id")

r = m.handle({"module": "workspace", "action": "list", "collection": "notes"})
ok(len(r["items"]) == 1, "workspace: list has 1 (update didn't duplicate)")

r = m.handle({"module": "workspace", "action": "delete", "collection": "notes", "id": nid})
ok(r["removed"] == 1 and not m.list_items("workspace", "notes"), "workspace: delete")

# ---- unknown module rejected ----
r = m.handle({"module": "nope", "action": "list", "collection": "x"})
ok("error" in r, "unknown module rejected")

# ---- projects board/card ----
m.handle({"module": "projects", "action": "save", "collection": "cards",
          "item": {"title": "Build UI", "column": "todo"}})
r = m.handle({"module": "projects", "action": "list", "collection": "cards"})
ok(len(r["items"]) == 1 and r["items"][0]["column"] == "todo", "projects: card saved")

# ---- scheduler booking (local) ----
r = m.handle({"action": "scheduler.book", "name": "Sam", "when": "2026-12-30 10:00", "type_id": "intro"})
ok(r.get("id") and r["status"] == "booked", "scheduler: booking recorded")
r = m.handle({"action": "scheduler.book", "name": "", "when": ""})
ok("error" in r, "scheduler: rejects empty booking")

r = m.handle({"action": "scheduler.ics"})
ok(r["ics"].startswith("BEGIN:VCALENDAR") and "DTSTART:20261230T100000" in r["ics"] and "BEGIN:VEVENT" in r["ics"],
   "scheduler: .ics export has event with parsed time")

# ---- support bot (no model running -> article fallback) ----
m.handle({"module": "support_desk", "action": "save", "collection": "articles",
          "item": {"title": "Refund policy", "body": "You can get a refund within 30 days of purchase."}})
m.handle({"module": "support_desk", "action": "save", "collection": "articles",
          "item": {"title": "Shipping times", "body": "Orders ship in 2 business days."}})
r = m.handle({"action": "support.ask", "question": "how do refunds work?"})
ok("refund" in r["answer"].lower() and r["sources"], "support: answers from best article")
r = m.handle({"action": "support.ask", "question": ""})
ok("error" in r, "support: rejects empty question")

# ---- SEO audit ----
html = ("<html><head><title>Best Garden Design Tips</title>"
        "<meta name='description' content='Learn the best garden design tips for small yards and patios in 2026.'>"
        "</head><body><h1>Best Garden Design</h1><h2>Plants</h2>"
        + ("<p>garden design ideas for your yard. </p>" * 60)
        + "<img src='a.jpg' alt='garden'><img src='b.jpg'></body></html>")
r = m.handle({"action": "seo.audit", "html": html, "keyword": "garden design"})
ok(r["title"] == "Best Garden Design Tips", "seo: reads title")
ok(len(r["h1"]) == 1, "seo: counts one h1")
ok(r["images_missing_alt"] == 1, "seo: flags image missing alt")
ok(0 <= r["score"] <= 100 and any(not i["ok"] for i in r["issues"]), "seo: scores + finds an issue")
r = m.handle({"action": "seo.audit", "html": ""})
ok("error" in r, "seo: rejects empty input")

# ---- SEO keywords ----
r = m.handle({"action": "seo.keywords", "seed": "landscape design"})
ok(len(r["ideas"]) > 10 and "best landscape design" in r["ideas"], "seo: keyword ideas generated")

print("\nTEST " + ("FAILED: " + "; ".join(fails) if fails else "PASSED"))
sys.exit(1 if fails else 0)
