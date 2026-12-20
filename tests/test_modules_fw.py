import os, sys, tempfile, shutil
os.environ['LOCALAI_HOME'] = tempfile.mkdtemp(prefix='mfw_')
sys.path.insert(0, 'studio')
import modules_fw as m

def check(cond, msg):
    if not cond: raise AssertionError(msg)
    print("ok:", msg)

# module dir created, unknown rejected
d = m.module_dir("workspace"); check(d.exists(), "module_dir creates folder")
try:
    m.module_dir("nope"); raise SystemExit("should have rejected")
except ValueError: print("ok: unknown module rejected")

# permissions default off
check(m.is_allowed("internet.search") is False, "permission off by default")
check(any(not p["granted"] for p in m.permission_list()), "permission_list shows off")
m.set_permission("internet.search", True)
check(m.is_allowed("internet.search") is True, "permission grant persists")
m.require("internet.search")  # should not raise
m.set_permission("internet.search", False)
try:
    m.require("internet.search"); raise SystemExit("require should block")
except PermissionError: print("ok: require() blocks when off")
check(m.is_allowed("bogus.key") is False, "unknown permission denied")

# backup / restore round trip
(d / "page1.json").write_text('{"title":"hello"}', encoding="utf-8")
b = m.backup_module("workspace"); check(b["ok"], "backup created")
check(len(m.list_backups("workspace")) >= 1, "backup listed")
(d / "page1.json").write_text('{"title":"BROKEN"}', encoding="utf-8")   # change it
r = m.restore_module("workspace", b["file"])
check(r["ok"], "restore ok")
check((d / "page1.json").read_text(encoding="utf-8") == '{"title":"hello"}', "restore brought back original")
check(r["safety_backup"], "restore made a safety backup first")

print("\nALL MODULES_FW TESTS PASSED")
