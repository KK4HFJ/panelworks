"""xvfb-run python layout_only.py out_dir/*.json : load each form WITHOUT its code; report errors.
--shot NAME.json saves NAME.png"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..", "..", "..")))  # repo root
import json, os, sys, tempfile
import panelworks.runtime as rt
from PIL import ImageGrab
shots = set(a for a in sys.argv[1:] if a.startswith("--shot="))
shots = {a.split("=", 1)[1] for a in shots}
ok = bad = 0
for path in [a for a in sys.argv[1:] if not a.startswith("--")]:
    spec = json.load(open(path, encoding="utf-8"))
    spec.pop("code", None)
    tmp = os.path.join(tempfile.mkdtemp(), os.path.basename(path))
    for k, v in spec["objects"].items():                    # pictures stay relative to the form
        if v.get("Picture"):
            v["Picture"] = os.path.join(os.path.dirname(os.path.abspath(path)), v["Picture"])
    json.dump(spec, open(tmp, "w"))
    try:
        f = rt.load_form(tmp)
        f.root.update()
        if os.path.basename(path) in shots:
            r = f.root
            r.after(600, lambda: None); r.update(); import time; time.sleep(0.6); r.update()
            x, y = r.winfo_rootx(), r.winfo_rooty()
            ImageGrab.grab(bbox=(x, y, x + r.winfo_width(), y + r.winfo_height())).save(
                "/tmp/shot_" + os.path.basename(path).replace(".json", ".png"))
        f.root.destroy()
        ok += 1
    except Exception as e:
        bad += 1
        print(f"FAIL {path}: {type(e).__name__}: {e}")
print(f"{ok}/{ok + bad} layouts load")
