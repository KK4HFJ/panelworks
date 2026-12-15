"""1.0.4's Visual Basic features (ROADMAP.md, "1.0.4"), and that 1.0.3-style code is unaffected.

  xvfb-run python tests/vb_features_104_test.py
"""
import json
import os
import shutil
import sys
import tempfile
import tkinter as tk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["PANELWORKS_NO_UPDATE_CHECK"] = "1"
os.environ.pop("PANELWORKS_EDITOR", None)
from panelworks.runtime import load_form  # noqa: E402

ok = True


def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")


CODE = r'''
log = []

def txtUpper_KeyPress(f, key_ascii):
    return ord(chr(key_ascii).upper())       # VB: KeyAscii = Asc(UCase(Chr(KeyAscii)))

def txtNoDigits_KeyPress(f, key_ascii):
    if chr(key_ascii).isdigit():
        return 0                              # cancels the key

def txtOld_KeyPress(f, key_ascii):
    if chr(key_ascii) == "x":
        return "break"                        # 1.0.3 style: Tk's "break" still cancels

def txtOld_Change(f):
    log.append("txtOld.Change")

def txtMulti_Change(f):
    log.append("txtMulti.Change")

def txtKeys_KeyDown(f, key_code, shift):
    log.append(("KeyDown", key_code, shift))

def txtKeys_KeyUp(f, key_code, shift):
    log.append(("KeyUp", key_code, shift))

def Form_Resize(f):
    log.append("Resize")

def Form_KeyDown(f, key_code, shift):
    log.append(("FormKeyDown", key_code))

def cmdOK_Click(f):
    log.append("OK")

def cmdCancel_Click(f):
    log.append("Cancel")

def picOld_MouseDown(f, x, y):               # 1.0.3 style
    log.append(("old down", x, y))

def picOld_MouseMove(f, x, y):
    log.append(("old move", x, y))

def picNew_MouseDown(f, x, y, button, shift):   # VB style, 1.0.4
    log.append(("new down", button, shift))

def picNew_MouseMove(f, x, y, button, shift):
    log.append(("new move", button))

stay = {"query": False, "unload": False}

def Form_QueryUnload(f):
    log.append("QueryUnload")
    return stay["query"]

def Form_Unload(f):
    log.append("Unload")
    return stay["unload"]
'''

FORM = {"name": "Vb104", "caption": "1.0.4 features", "width": 520, "height": 420,
        "code": "Vb104.py", "objects": {
            "lblWrap": {"type": "Label", "Caption": "a long caption that should wrap inside",
                        "Left": 10, "Top": 10, "Width": 120, "Height": 60, "WordWrap": True},
            "lblPlain": {"type": "Label", "Caption": "plain", "Left": 140, "Top": 10, "Width": 80,
                         "Height": 20},
            "txtUpper": {"type": "TextBox", "Left": 10, "Top": 80, "Width": 120, "Height": 22},
            "txtNoDigits": {"type": "TextBox", "Left": 140, "Top": 80, "Width": 120, "Height": 22},
            "txtOld": {"type": "TextBox", "Left": 270, "Top": 80, "Width": 120, "Height": 22,
                       "MaxLength": 5},
            "txtMulti": {"type": "TextBox", "Left": 10, "Top": 110, "Width": 200, "Height": 80,
                         "MultiLine": True, "ScrollBars": 2, "Text": "line one\nline two"},
            "txtKeys": {"type": "TextBox", "Left": 220, "Top": 110, "Width": 120, "Height": 22},
            "txtPlain": {"type": "TextBox", "Left": 220, "Top": 140, "Width": 120, "Height": 22},
            "cmdOK": {"type": "CommandButton", "Caption": "OK", "Left": 350, "Top": 110,
                      "Width": 70, "Height": 26, "Default": True},
            "cmdCancel": {"type": "CommandButton", "Caption": "Cancel", "Left": 430, "Top": 110,
                          "Width": 70, "Height": 26, "Cancel": True},
            "lstSorted": {"type": "ListBox", "Left": 10, "Top": 200, "Width": 150, "Height": 90,
                          "Sorted": True, "MultiSelect": 1},
            "lstTabs": {"type": "ListBox", "Left": 170, "Top": 200, "Width": 200, "Height": 90},
            "cboSorted": {"type": "ComboBox", "Left": 380, "Top": 200, "Width": 120, "Height": 24,
                          "Sorted": True},
            "picOld": {"type": "PictureBox", "Left": 10, "Top": 300, "Width": 100, "Height": 60},
            "picNew": {"type": "PictureBox", "Left": 120, "Top": 300, "Width": 100, "Height": 60,
                       "ToolTipText": "Click me"},
        }}

work = tempfile.mkdtemp(prefix="vb104-")
with open(os.path.join(work, "Vb104.json"), "w") as fh:
    json.dump(FORM, fh)
with open(os.path.join(work, "Vb104.py"), "w") as fh:
    fh.write(CODE)
f = load_form(os.path.join(work, "Vb104.json"))
log = f.code.log
r = f.root


def type_into(name, text):
    w = f.objects[name].widget
    w.focus_force()
    r.update()
    for ch in text:
        ks = {" ": "space", "\n": "Return"}.get(ch, ch)
        w.event_generate("<KeyPress>", keysym=ks)
        w.event_generate("<KeyRelease>", keysym=ks)
    r.update()


def events(name=None):
    return [(e["object"], e["event"]) for e in f.events_since(0, include_timer=True)
            if name is None or e["object"] == name]


finished = []


def run():
    try:
        checks()
        finished.append(True)
    except Exception:
        import traceback
        traceback.print_exc()


def checks():
    r.update()
    # ---- Label WordWrap
    check("WordWrap on: caption wraps at the width", int(f.lblWrap.widget.cget("wraplength")) > 0,
          f.lblWrap.widget.cget("wraplength"))
    check("WordWrap off by default: no wrapping (as in 1.0.3)",
          str(f.lblPlain.widget.cget("wraplength")) == "0" and f.lblPlain.WordWrap is False)
    f.lblWrap.Width = 200
    check("WordWrap follows Width", int(f.lblWrap.widget.cget("wraplength")) == 196)

    # ---- KeyPress return values, MaxLength
    type_into("txtUpper", "abc")
    check("KeyPress returning a code changes the key", f.txtUpper.Text == "ABC", f.txtUpper.Text)
    type_into("txtNoDigits", "a1b2")
    check("KeyPress returning 0 cancels the key", f.txtNoDigits.Text == "ab", f.txtNoDigits.Text)
    type_into("txtOld", "axbcdefg")
    check("1.0.3: KeyPress returning \"break\" still cancels; MaxLength 5 stops typing",
          f.txtOld.Text == "abcde", f.txtOld.Text)
    check("1.0.3: a TextBox's default is an Entry, MaxLength 0",
          f.txtPlain.widget.winfo_class() == "Entry" and f.txtPlain.MaxLength == 0)

    # ---- SelStart / SelLength / SelText
    f.txtOld.SelStart = 1
    f.txtOld.SelLength = 3
    check("SelStart/SelLength select text", (f.txtOld.SelStart, f.txtOld.SelLength, f.txtOld.SelText)
          == (1, 3, "bcd"), (f.txtOld.SelStart, f.txtOld.SelLength, f.txtOld.SelText))

    # ---- MultiLine and ScrollBars
    m = f.txtMulti
    check("MultiLine: a Text widget holding both lines",
          m.widget.winfo_class() == "Text" and m.Text == "line one\nline two")
    check("ScrollBars 2: a vertical scroll bar", any(
        c.winfo_class() == "Scrollbar" for c in m.widget.master.winfo_children()))
    log.clear()
    m.Text = "changed"
    check("MultiLine: setting Text fires Change once", log.count("txtMulti.Change") == 1, log)
    log.clear()
    type_into("txtMulti", "z")
    check("MultiLine: typing fires Change", "txtMulti.Change" in log and m.Text.endswith("z"), m.Text)
    m.SelStart = 2
    m.SelLength = 3
    check("MultiLine: SelStart/SelLength", m.SelText == "ang", m.SelText)
    m.Locked = True
    before = m.Text
    type_into("txtMulti", "zz")
    check("MultiLine: Locked stops typing", m.Text == before)
    m.Locked = False
    m.MultiLine = False
    check("MultiLine off again: an Entry with the text", m.widget.winfo_class() == "Entry"
          and m.Text == "changedz", m.Text)
    m.MultiLine = True

    # ---- KeyDown / KeyUp
    log.clear()
    type_into("txtKeys", "a")
    check("KeyDown and KeyUp with VB key codes", ("KeyDown", 65, 0) in log and ("KeyUp", 65, 0) in log,
          log)
    check("Form_KeyDown sees keys too (like VB's KeyPreview)", ("FormKeyDown", 65) in log)
    n0 = len([e for e in events("txtPlain") if e[1] in ("KeyDown", "KeyUp")])
    type_into("txtPlain", "q")
    check("no KeyDown/KeyUp procedure: nothing logged (as in 1.0.3)",
          len([e for e in events("txtPlain") if e[1] in ("KeyDown", "KeyUp")]) == n0)

    # ---- Default and Cancel
    log.clear()
    type_into("txtPlain", "\n")
    check("Enter presses the Default button", log.count("OK") == 1, log)
    log.clear()
    w = f.txtPlain.widget
    w.event_generate("<KeyPress>", keysym="Escape")
    r.update()
    check("Esc presses the Cancel button", log.count("Cancel") == 1, log)
    log.clear()
    type_into("txtMulti", "\n")
    check("Enter in a MultiLine box is a new line, not Default", "OK" not in log)
    f.cmdCancel.Default = True
    check("only one Default button", f.cmdCancel.Default and not f.cmdOK.Default)
    f.cmdOK.Default = True

    # ---- ListBox / ComboBox
    for item in ("pear", "Apple", "fig"):
        f.lstSorted.AddItem(item)
    check("Sorted ListBox, ignoring case", f.lstSorted.List == ["Apple", "fig", "pear"],
          f.lstSorted.List)
    f.lstSorted.AddItem("banana")
    check("NewIndex is where AddItem put it", f.lstSorted.NewIndex == 1, f.lstSorted.NewIndex)
    f.lstSorted.Selected[0] = True
    f.lstSorted.Selected[2] = True
    check("MultiSelect 1 and Selected(i)", f.lstSorted.Selected == [True, False, True, False]
          and f.lstSorted.SelCount == 2, f.lstSorted.Selected)
    f.lstTabs.AddItem("ABC123\tSteel\t41250 lb")
    f.lstTabs.AddItem("plain item")
    shown = f.lstTabs.widget.get(0)
    check("tab stops: code sees the tabs, the screen shows aligned columns",
          f.lstTabs.List[0] == "ABC123\tSteel\t41250 lb" and "\t" not in shown and "Steel" in shown)
    check("items without tabs show unchanged", f.lstTabs.widget.get(1) == "plain item")
    for item in ("kg", "lb", "g"):
        f.cboSorted.AddItem(item)
    check("Sorted ComboBox and NewIndex", f.cboSorted.List == ["g", "kg", "lb"]
          and f.cboSorted.NewIndex == 0, (f.cboSorted.List, f.cboSorted.NewIndex))

    # ---- ToolTipText
    check("ToolTipText set: shown on hover", f.picNew.ToolTipText == "Click me"
          and f.picNew._tooltip is not None)
    check("no ToolTipText: nothing bound (as in 1.0.3)", getattr(f.picOld, "_tooltip", None) is None
          and not f.txtPlain.widget.bind("<Enter>"))

    # ---- mouse: Button and Shift only for procedures that take them
    log.clear()
    for name in ("picOld", "picNew"):
        c = f.objects[name].widget
        c.event_generate("<ButtonPress-1>", x=5, y=5)
        c.event_generate("<ButtonRelease-1>", x=5, y=5)
        c.event_generate("<ButtonPress-3>", x=5, y=5)
        c.event_generate("<ButtonRelease-3>", x=5, y=5)
        c.event_generate("<Motion>", x=8, y=8)
    r.update()
    old = [x for x in log if x[0].startswith("old")]
    new = [x for x in log if x[0].startswith("new")]
    check("1.0.3-style MouseDown(f, x, y): left button only, no hover moves",
          old == [("old down", 5.0, 5.0)], old)
    check("VB-style MouseDown(f, x, y, button, shift): left 1, right 2, and hover moves",
          ("new down", 1, 0) in new and ("new down", 2, 0) in new and ("new move", 0) in new, new)

    # ---- Form: Resize, Left/Top, MousePointer, Enabled, WindowState
    log.clear()
    r.geometry("560x430")
    r.update()
    check("Form_Resize fires when the size changes", "Resize" in log, log)
    f.Left, f.Top = 40, 50
    r.update()
    check("Form Left and Top", (f.Left, f.Top) == (40, 50), (f.Left, f.Top))
    f.MousePointer = 11
    check("MousePointer 11 is the hourglass", str(r.cget("cursor")) == "watch" and f.MousePointer == 11)
    f.MousePointer = 0
    f.Enabled = False
    check("Form Enabled False holds the window busy", f.Enabled is False)
    f.Enabled = True
    check("Form Enabled True again", f.Enabled is True)
    f.WindowState = 1
    r.update()
    if f.WindowState == 1:
        check("WindowState 1 minimizes", True)
    else:
        print("SKIP  WindowState 1: no window manager here (Xvfb), so nothing can minimize")
    f.WindowState = 0
    r.update()
    check("WindowState 0 is normal", f.WindowState == 0, r.state())

    # ---- QueryUnload / Unload returning True keep the form open
    f.code.stay["query"] = True
    f.m_Unload()
    check("Form_QueryUnload returning True keeps it open", not f._closing and "QueryUnload" in log)
    f.code.stay["query"] = False
    f.code.stay["unload"] = True
    f.m_Unload()
    check("Form_Unload returning True keeps it open", not f._closing and r.winfo_exists())
    f.code.stay["unload"] = False
    log.clear()
    f.m_Unload()
    check("returning nothing closes, as in 1.0.3", f._closing and log == ["QueryUnload", "Unload"], log)


r.after(500, run)
r.after(6000, lambda: r.destroy() if r.winfo_exists() else None)
try:
    r.mainloop()
except tk.TclError:
    pass

check("every runtime check ran", finished)

# ---- the designer saves the new properties when set, and only then
from panelworks.designer import Designer  # noqa: E402
d = Designer(os.path.join(work, "Vb104.json"))
d.root.withdraw()
spec = d.build_spec()
d.dirty = False
d.root.destroy()
o = spec["objects"]
check("designer keeps set properties", o["txtMulti"].get("MultiLine") is True
      and o["txtMulti"].get("ScrollBars") == 2 and o["cmdOK"].get("Default") is True
      and o["lblWrap"].get("WordWrap") is True and o["lstSorted"].get("MultiSelect") == 1,
      {k: o[k] for k in ("txtMulti", "cmdOK")})
check("designer leaves defaults out", "WordWrap" not in o["lblPlain"] and "MultiLine" not in
      o["txtPlain"] and "ToolTipText" not in o["picOld"] and "MaxLength" not in o["txtKeys"])

shutil.rmtree(work, ignore_errors=True)
print("ALL PASS" if ok else "SOME CHECKS FAILED")
sys.exit(0 if ok else 1)
