"""Run a converted form in real PanelWorks and drive it from a test script.

    xvfb-run python harness.py Form.json check_script.py
The script defines test(f, ok, step): f is the live form; ok(label, condition) records a check;
step(ms, fn) schedules fn after ms. Message boxes are answered automatically (Yes/OK) and logged.
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..", "..", "..")))  # repo root
import importlib.util
import sys
import tkinter.messagebox as mb
import tkinter.simpledialog as sd

import panelworks.runtime as rt

boxes = []
for name in ("showinfo", "showwarning", "showerror"):
    setattr(mb, name, lambda title=None, msg=None, _n=name, **k: boxes.append((_n, title, msg)) or "ok")
for name in ("askyesno", "askokcancel", "askretrycancel"):
    setattr(mb, name, lambda title=None, msg=None, _n=name, **k: boxes.append((_n, title, msg)) or True)
mb.askyesnocancel = lambda title=None, msg=None, **k: boxes.append(("askyesnocancel", title, msg)) or True
sd.askstring = lambda title=None, prompt=None, **k: boxes.append(("askstring", title, prompt)) or "typed"

form_path, script = sys.argv[1], sys.argv[2]
spec = importlib.util.spec_from_file_location("check", script)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

results, errors = [], []
f = rt.load_form(form_path)
_orig_fire = rt.Form.fire


def ok(label, cond, detail=""):
    results.append((bool(cond), label, detail))
    print(("PASS " if cond else "FAIL ") + label + (f"   [{detail}]" if detail and not cond else ""))


def step(ms, fn):
    def run():
        try:
            fn()
        except Exception as e:
            import traceback
            traceback.print_exc()
            errors.append(f"{fn.__name__}: {e!r}")
    f.root.after(ms, run)


check.test(f, ok, step, boxes)
f.root.after(check.DURATION_MS, f.root.destroy)
f.root.mainloop()
fails = [r for r in results if not r[0]]
print(f"\n{len(results) - len(fails)}/{len(results)} checks passed; {len(errors)} script errors; "
      f"{len(boxes)} message boxes")
sys.exit(1 if fails or errors else 0)
