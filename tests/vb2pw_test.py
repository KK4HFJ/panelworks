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

# ---- 1.0.4: COMCTL32 StatusBar panels and VB scroll bars convert to PanelWorks' own -------
api = os.path.join(work, "bar")
os.makedirs(api)
frm = ('VERSION 5.00\r\nObject = "{6B7E6392-850A-101B-AFC0-4210102A8DA7}#1.3#0"; "COMCTL32.OCX"\r\n'
       'Begin VB.Form frmBar\r\n   Caption = "Bar"\r\n   ClientHeight = 3000\r\n   ClientWidth = 4500\r\n'
       '   Begin VB.VScrollBar VScroll1\r\n      Height = 2000\r\n      Left = 4200\r\n      Max = 50\r\n'
       '      LargeChange = 5\r\n      Top = 0\r\n      Width = 255\r\n   End\r\n'
       '   Begin ComctlLib.StatusBar StatusBar1\r\n      Align = 2  \'Align Bottom\r\n'
       '      Height = 315\r\n      Left = 0\r\n      Top = 2685\r\n      Width = 4500\r\n'
       '      BeginProperty Panels {0713E89E-850A-101B-AFC0-4210102A8DA7}\r\n         NumPanels = 3\r\n'
       '         BeginProperty Panel1 {0713E89F-850A-101B-AFC0-4210102A8DA7}\r\n'
       '            Text = "Ready"\r\n            Object.Tag = ""\r\n         EndProperty\r\n'
       '         BeginProperty Panel2 {0713E89F-850A-101B-AFC0-4210102A8DA7}\r\n'
       '            Style = 1\r\n         EndProperty\r\n'
       '         BeginProperty Panel3 {0713E89F-850A-101B-AFC0-4210102A8DA7}\r\n'
       '            Style = 5\r\n         EndProperty\r\n      EndProperty\r\n   End\r\nEnd\r\n'
       'Attribute VB_Name = "frmBar"\r\nPrivate Sub VScroll1_Change()\r\n'
       '    StatusBar1.Panels(1).Text = "At " & VScroll1.Value\r\n'
       '    Caption = StatusBar1.Panels(1).Text\r\nEnd Sub\r\n')
with open(os.path.join(api, "frmBar.frm"), "w", newline="") as fh:
    fh.write(frm)
subprocess.run([sys.executable, os.path.join(TOOL, "vb2pw.py"), os.path.join(api, "frmBar.frm"),
                "-o", os.path.join(api, "out")], capture_output=True, text=True)
bar = json.load(open(os.path.join(api, "out", "frmBar.json"), encoding="utf-8"))["objects"]
check("VB scroll bar -> VScrollBar with its Max and LargeChange",
      bar["VScroll1"]["type"] == "VScrollBar" and bar["VScroll1"].get("Max") == 50 and
      bar["VScroll1"].get("LargeChange") == 5, bar["VScroll1"])
check("COMCTL32 StatusBar -> StatusBar with its panels (text, Caps, Time)",
      bar["StatusBar1"]["type"] == "StatusBar" and
      bar["StatusBar1"].get("Panels") == ["Ready", "[Caps]", "[Time]"], bar["StatusBar1"])
barpy = open(os.path.join(api, "out", "frmBar.py"), encoding="utf-8").read()
check("StatusBar1.Panels(1).Text = ... -> SetPanel(1, ...); reading it -> Panel(1)",
      'f.StatusBar1.SetPanel(1, "At " + CStr(f.VScroll1.Value))' in barpy and
      "f.StatusBar1.Panel(1)" in barpy and "TODO" not in barpy.split("def ", 1)[-1],
      "" if "SetPanel" in barpy else barpy[-400:])
r = subprocess.run([sys.executable, os.path.join(TOOL, "tests", "harness.py"),
                    os.path.join(api, "out", "frmBar.json"), os.path.join(TOOL, "tests", "check_bar.py")],
                   cwd=os.path.join(api, "out"), capture_output=True, text=True, timeout=120)
check("...and it runs: moving the scroll bar writes the status bar",
      r.returncode == 0, "" if r.returncode == 0 else (r.stdout + r.stderr)[-500:])

shutil.rmtree(work, ignore_errors=True)
print("ALL PASS" if ok else "SOME CHECKS FAILED")
