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
    for k in ("set", "get", "methods", "events", "reserved"):
        for x in sorted(set(a.get(k, ())) - set(b.get(k, ()))):
            (added if k == "reserved" else removed).append(f"{t}.{x} ({k})")
        for x in sorted(set(b.get(k, ())) - set(a.get(k, ()))):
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

# ---- 3. Windows-only code is flagged, never translated silently ---------------------
api = os.path.join(work, "api")
os.makedirs(api)
files = {
    "modApi.bas": 'Attribute VB_Name = "modApi"\r\n'
                  'Public Declare Function Ping Lib "net.dll" (ByVal s As String, ByVal n As Long) As Long\r\n'
                  'Public Function Where() As String\r\n    Where = App.Path\r\nEnd Function\r\n',
    "modUse.bas": 'Attribute VB_Name = "modUse"\r\n'
                  'Public Sub UseIt()\r\n    Dim s As String, o As Object\r\n    s = "x"\r\n'
                  '    Ping s, ByVal Len(s)\r\n    Set o = New Thing\r\n'
                  '    Set o = Controls.Add("VB.Label", "lbl1")\r\nEnd Sub\r\n',
    "api.vbp": "Type=Exe\r\nModule=modApi; modApi.bas\r\nModule=modUse; modUse.bas\r\n"
               "Class=Thing; Thing.cls\r\nName=\"Api\"\r\n",
}
for name, text in files.items():
    with open(os.path.join(api, name), "w", newline="") as fh:
        fh.write(text)
r = subprocess.run([sys.executable, os.path.join(TOOL, "vb2pw.py"), os.path.join(api, "api.vbp"),
                    "-o", os.path.join(api, "out")], capture_output=True, text=True)
use = open(os.path.join(api, "out", "modUse.py"), encoding="utf-8").read()
check("API call declared in another module is flagged",
      "TODO(vb2pw): calls the Windows API function Ping (Declare in modApi)" in use)
check("ByVal in a call is accepted", "Ping(s, Len(s))" in use, use[-400:])
check("New on a class module is flagged", "TODO(vb2pw): New Thing: class modules" in use)
check("Controls.Add is flagged, not mistranslated",
      "Controls.Add/Remove" in use and "Controls.Add[" not in use)
# a control named like the form's own attributes, and VB's system colours
frm = ('VERSION 5.00\r\nBegin VB.Form frmRes\r\n   Caption = "Res"\r\n   ClientHeight = 1500\r\n'
       '   ClientWidth = 3000\r\n   Begin VB.TextBox code\r\n      Height = 300\r\n      Left = 120\r\n'
       '      Top = 120\r\n      Width = 2000\r\n   End\r\nEnd\r\nAttribute VB_Name = "frmRes"\r\n'
       'Private Sub Form_Load()\r\n    code.Text = "typed"\r\n'
       '    code.ForeColor = vbWindowText\r\n    code.BackColor = vbInfoBackground\r\nEnd Sub\r\n')
with open(os.path.join(api, "frmRes.frm"), "w", newline="") as fh:
    fh.write(frm)
subprocess.run([sys.executable, os.path.join(TOOL, "vb2pw.py"), os.path.join(api, "frmRes.frm"),
                "-o", os.path.join(api, "res")], capture_output=True, text=True)
res = open(os.path.join(api, "res", "frmRes.py"), encoding="utf-8").read()
check("control named like a form attribute is reached as f[\"code\"]",
      'f["code"].Text = "typed"' in res and "f.code." not in res,
      "" if 'f["code"]' in res else res[-300:])
r = subprocess.run([sys.executable, os.path.join(TOOL, "tests", "harness.py"),
                    os.path.join(api, "res", "frmRes.json"),
                    os.path.join(TOOL, "tests", "check_reserved.py")],
                   cwd=os.path.join(api, "res"), capture_output=True, text=True, timeout=120)
check("…and it runs, with vbWindowText/vbInfoBackground as colours", r.returncode == 0,
      "" if r.returncode == 0 else (r.stdout + r.stderr)[-400:])

r = subprocess.run([sys.executable, "-c", "import modApi; print(modApi.Where())"],
                   cwd=work, env=dict(os.environ, PYTHONPATH=os.path.join(api, "out")),
                   capture_output=True, text=True)   # its own vbcompat, run from elsewhere
check("App.Path in a module is the program's folder",
      r.stdout.strip() and os.path.samefile(r.stdout.strip(), os.path.join(api, "out")),
      r.stdout + r.stderr[-300:])

# ---- 4. the worked example: tools/vb2pw/examples/mastodon-for-workgroups ------------
# converted/ is vb2pw's untouched output (the manual quotes it), panelworks/ the hand-fixed
# program. If the converter's output changes, converted/ must be regenerated (and the
# manual's account of it checked); the hand-fixed program must keep working.
EX = os.path.join(TOOL, "examples", "mastodon-for-workgroups")
regen = os.path.join(work, "mfw")
subprocess.run([sys.executable, os.path.join(TOOL, "vb2pw.py"),
                os.path.join(EX, "vb6", "msw.fbp.vbp"), "-o", regen], capture_output=True, text=True)


def body(path):                 # without the "Made by / Converted by ... on <date>" lines
    with open(path, encoding="utf-8") as fh:
        return [ln for ln in fh.read().splitlines() if " vb2pw " not in ln]


stale = sorted(n for n in os.listdir(os.path.join(EX, "converted"))
               if body(os.path.join(EX, "converted", n)) != body(os.path.join(regen, n)))
stale += sorted(n for n in os.listdir(regen) if n != "vbcompat.py" and
                not os.path.exists(os.path.join(EX, "converted", n)))
check("example: converted/ is what vb2pw writes today", not stale,
      f"{stale} differ. Regenerate: python tools/vb2pw/vb2pw.py {os.path.relpath(EX, ROOT)}/vb6/"
      f"msw.fbp.vbp -o {os.path.relpath(EX, ROOT)}/converted, delete its vbcompat.py, and check "
      "docs/manual/15-coming-from-vb.md still describes it" if stale else "")
with open(os.path.join(TOOL, "vbcompat.py"), "rb") as a, \
        open(os.path.join(EX, "panelworks", "vbcompat.py"), "rb") as b:
    same = a.read() == b.read()
    check("example: its vbcompat.py is the converter's", same,
          "" if same else "copy tools/vb2pw/vbcompat.py into the example's panelworks/ folder")
app = os.path.join(work, "mfw-app")
shutil.copytree(os.path.join(EX, "panelworks"), app,
                ignore=shutil.ignore_patterns("mastodon.ini", "__pycache__"))
r = subprocess.run([sys.executable, os.path.join(TOOL, "tests", "harness.py"),
                    os.path.join(app, "main.json"), os.path.join(TOOL, "tests", "check_mastodon.py")],
                   cwd=app, capture_output=True, text=True, timeout=120)
for line in r.stdout.splitlines():
    if line.startswith("FAIL"):
        print("   ", line)
last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]
check("example: Mastodon for Workgroups runs against a fake Mastodon server", r.returncode == 0,
      last)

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

# ---- INI files through vbcompat, and one TODO per WinINet web request -------------------
ini = os.path.join(work, "ini")
os.makedirs(ini)
bas = ('Attribute VB_Name = "modIni"\r\n'
       'Private Declare Function GetPrivateProfileString Lib "kernel32" Alias '
       '"GetPrivateProfileStringA" (ByVal lpApplicationName As String, ByVal lpKeyName As Any, '
       'ByVal lpDefault As String, ByVal lpReturnedString As String, ByVal nSize As Long, '
       'ByVal lpFileName As String) As Long\r\n'
       'Private Declare Function WritePrivateProfileString Lib "kernel32" Alias '
       '"WritePrivateProfileStringA" (ByVal lpApplicationName As String, ByVal lpKeyName As Any, '
       'ByVal lpString As Any, ByVal lpFileName As String) As Long\r\n'
       'Private Declare Function InternetOpen Lib "wininet.dll" Alias "InternetOpenA" '
       '(ByVal sAgent As String, ByVal lAccessType As Long, ByVal sProxyName As String, '
       'ByVal sProxyBypass As String, ByVal lFlags As Long) As Long\r\n'
       'Private Declare Function InternetCloseHandle Lib "wininet.dll" '
       '(ByVal hInet As Long) As Integer\r\n'
       'Public Function ReadIni(Section As String, Key As String, Path As String) As String\r\n'
       '    Dim RetVal As String * 255, v As Long\r\n'
       '    v = GetPrivateProfileString(Section, Key, "none", RetVal, 255, Path)\r\n'
       '    ReadIni = Left(RetVal, v)\r\nEnd Function\r\n'
       'Public Sub WriteIni(Section As String, Key As String, Value As String, Path As String)\r\n'
       '    WritePrivateProfileString Section, Key, Value, Path\r\nEnd Sub\r\n'
       'Public Sub Web()\r\n    Dim h As Long\r\n    h = InternetOpen("x", 0, vbNullString, '
       'vbNullString, 0)\r\n    InternetCloseHandle h\r\n    InternetCloseHandle h\r\nEnd Sub\r\n')
with open(os.path.join(ini, "modIni.bas"), "w", newline="") as fh:
    fh.write(bas)
subprocess.run([sys.executable, os.path.join(TOOL, "vb2pw.py"), os.path.join(ini, "modIni.bas"),
                "-o", os.path.join(ini, "out")], capture_output=True, text=True)
inipy = open(os.path.join(ini, "out", "modIni.py"), encoding="utf-8").read()
check("GetPrivateProfileString with a buffer -> v = len(RetVal := ...) from vbcompat",
      'v = len(RetVal := GetPrivateProfileString(Section, Key, "none", 255, Path))' in inipy,
      "" if "len(RetVal :=" in inipy else inipy[-700:])
todo_lines = [ln for ln in inipy.splitlines() if "TODO(vb2pw):" in ln]
check("INI Declares and calls aren't TODOs; WinINet: one for the Declares, one per request",
      len(todo_lines) == 2 and inipy.count("# vb2pw: WinINet") == 3,
      "" if len(todo_lines) == 2 else todo_lines)
r = subprocess.run([sys.executable, "-c",
                    "import modIni, os\n"
                    "p = os.path.join('cfg', 'my.ini')\n"
                    "assert modIni.ReadIni('auth', 'token', p) == 'none'\n"
                    "modIni.WriteIni('auth', 'Token', 'abc', p)\n"
                    "modIni.WriteIni('Auth', 'server', 'x.org', p)\n"
                    "assert modIni.ReadIni('AUTH', 'token', p) == 'abc', modIni.ReadIni('AUTH', 'token', p)\n"
                    "assert open(p).read().split() == ['[auth]', 'Token=abc', 'server=x.org']\n"
                    "print('ok')"],
                   cwd=os.path.join(ini, "out"), capture_output=True, text=True, timeout=60)
check("...and the converted INI module reads and writes an INI file (keys ignore case)",
      r.stdout.strip() == "ok", (r.stdout + r.stderr)[-500:])

shutil.rmtree(work, ignore_errors=True)
print("ALL PASS" if ok else "SOME CHECKS FAILED")
