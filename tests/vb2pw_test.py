"""vb2pw (tools/vb2pw, the Visual Basic converter) stays in step with PanelWorks.

1. Contract: tools/vb2pw/pw_types.json must match what PanelWorks really has for every
   type the converter writes. A property, method, event or type that disappears or is
   renamed would break converted panels; one that's added should reach the converter.
   Either way: python tools/vb2pw/make_pw_types.py (and fix vb2pw.py if something went).
2. Behaviour: the sample VB6 project is converted and run in PanelWorks, driven like a user
   would, and a stress module is run against VB6's own answers.

  xvfb-run python tests/vb2pw_test.py
"""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "vb2pw")
sys.path.insert(0, ROOT)
sys.path.insert(0, TOOL)
import make_pw_types  # noqa: E402

ok = True


def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")


# ---- 1. contract ------------------------------------------------------------------
with open(make_pw_types.PATH, encoding="utf-8") as fh:
    committed = json.load(fh)
live = make_pw_types.current_types()
removed, added = [], []
for t in sorted(set(committed) | set(live)):
    a, b = committed.get(t), live.get(t)
    if b is None:
        removed.append(f"{t} (the whole type)")
        continue
    if a is None:
        added.append(f"{t} (new type)")
        continue
    for k in ("set", "get", "methods", "events"):
        for x in sorted(set(a[k]) - set(b[k])):
            removed.append(f"{t}.{x} ({k})")
        for x in sorted(set(b[k]) - set(a[k])):
            added.append(f"{t}.{x} ({k})")
check("nothing vb2pw relies on was removed or renamed", not removed,
      ("; ".join(removed) + ". Converted panels would break: update tools/vb2pw/vb2pw.py, "
       "then run python tools/vb2pw/make_pw_types.py") if removed else "")
check("pw_types.json is up to date", not added,
      ("new: " + "; ".join(added) + ". Run python tools/vb2pw/make_pw_types.py so the "
       "converter can use them") if added else "")

# ---- 2. behaviour -----------------------------------------------------------------
work = tempfile.mkdtemp(prefix="vb2pw-")
out = os.path.join(work, "out")
r = subprocess.run([sys.executable, os.path.join(TOOL, "vb2pw.py"),
                    os.path.join(TOOL, "samples", "ScaleProject", "ScaleProject.vbp"), "-o", out],
                   capture_output=True, text=True)
check("sample project converts", r.returncode == 0, r.stderr[-500:])
for form, script in (("frmScale", "check_scale.py"), ("frmSettings", "check_settings.py")):
    r = subprocess.run([sys.executable, os.path.join(TOOL, "tests", "harness.py"),
                        os.path.join(out, form + ".json"), os.path.join(TOOL, "tests", script)],
                       cwd=out, capture_output=True, text=True, timeout=120)
    last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
    for line in r.stdout.splitlines():
        if line.startswith("FAIL"):
            print("   ", line)
    check(f"{form} runs in PanelWorks", r.returncode == 0, last)

tort = os.path.join(work, "tort")
subprocess.run([sys.executable, os.path.join(TOOL, "vb2pw.py"),
                os.path.join(TOOL, "samples", "Torture", "modTorture.bas"), "-o", tort],
               capture_output=True, text=True)
sys.path.insert(0, tort)
m = importlib.import_module("modTorture")
for label, got, want in (
        ("Fact recursion", m.Fact(5), 120),
        ("Select Case Is/To/lists", [m.Grade(x) for x in (95, 85, 72, 40)], ["A", "B", "C", "F"]),
        ("ParamArray", m.SumAll(1, 2, 3.5), 6.5),
        ("Optional defaults", (m.Greet(), m.Greet("Steve", True)), ("Hello, World.", "Hello, Steve!")),
        ("ReDim Preserve", m.Grow(), 18),
        ("operators and precedence", m.Maths(), "3,1,64,-4,263,False,True"),
        ("Do/While/Loop Until", m.Loops(), 25),
        ("2-D arrays", m.Grid2D(), 23),
        ("TypeOf ... Is", m.Kinds(), "coll,notbox"),
        ("string functions, Format, Val, CInt", m.Strs(),
         "THE|fox|5|The_quick_brown_fox|3.14|1,234,567|26%|x|19|True|12.5|2|4")):
    check(f"VB semantics: {label}", got == want, f"got {got!r}")

shutil.rmtree(work, ignore_errors=True)
print("ALL PASS" if ok else "SOME CHECKS FAILED")
