"""1.0.4's new VB controls: HScrollBar, VScrollBar, StatusBar, and Picture on
CommandButton, CheckBox and OptionButton (ROADMAP.md, "1.0.4").

  xvfb-run python tests/vb_controls_104_test.py
"""
import json
import os
import re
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

def VScroll1_Change(f):
    log.append(("Change", f.VScroll1.Value))

def VScroll1_Scroll(f):
    log.append(("Scroll", f.VScroll1.Value))

def StatusBar1_PanelClick(f, index):
    log.append(("PanelClick", index))
'''

work = tempfile.mkdtemp(prefix="vbctl104-")
root0 = tk.Tk()
root0.withdraw()
img = tk.PhotoImage(master=root0, width=16, height=16)
img.put("red", to=(0, 0, 16, 16))
img.write(os.path.join(work, "go.png"), format="png")
root0.destroy()

form = {
    "name": "Vb104c", "caption": "1.0.4 controls", "width": 320, "height": 220, "code": "Vb104c.py",
    "objects": {
        "VScroll1": {"type": "VScrollBar", "Left": 290, "Top": 10, "Width": 17, "Height": 150,
                     "Min": 0, "Max": 100, "SmallChange": 1, "LargeChange": 10},
        "HScroll1": {"type": "HScrollBar", "Left": 10, "Top": 170, "Width": 200, "Height": 17},
        "StatusBar1": {"type": "StatusBar", "Left": 40, "Top": 40, "Width": 50, "Height": 22,
                       "Panels": ["Ready", "COM3", "[Time]", "[Caps]"]},
        "cmdGo": {"type": "CommandButton", "Caption": "Go", "Picture": "go.png",
                  "Left": 10, "Top": 10, "Width": 80, "Height": 60},
        "chkPic": {"type": "CheckBox", "Caption": "On", "Picture": "go.png",
                   "Left": 10, "Top": 80, "Width": 80, "Height": 25},
        "optPic": {"type": "OptionButton", "Caption": "A", "Picture": "go.png",
                   "Left": 10, "Top": 110, "Width": 80, "Height": 25},
        "cmdPlain": {"type": "CommandButton", "Caption": "Plain", "Left": 100, "Top": 10,
                     "Width": 80, "Height": 30},
    },
}
with open(os.path.join(work, "Vb104c.json"), "w") as fh:
    json.dump(form, fh)
with open(os.path.join(work, "Vb104c.py"), "w") as fh:
    fh.write(CODE)

f = load_form(os.path.join(work, "Vb104c.json"))
r = f.root
log = f.code.log
finished = False


def runtime_checks():
    global finished
    r.update()
    # ---- scroll bars ----------------------------------------------------------------
    v, h = f.VScroll1, f.HScroll1
    check("VScrollBar is Tk's own vertical scrollbar, drawn at 17 px",
          isinstance(v.widget, tk.Scrollbar) and str(v.widget.cget("orient")) == "vertical"
          and v.widget.winfo_width() == 17, v.widget.winfo_width())
    check("HScrollBar defaults are VB's: 0 to 32767, steps of 1",
          (h.Min, h.Max, h.Value, h.SmallChange, h.LargeChange) == (0, 32767, 0, 1, 1)
          and str(h.widget.cget("orient")) == "horizontal")
    v.Value = 40
    check("setting Value from code fires Change, as in VB", log[-1:] == [("Change", 40)], log)
    v.Value = 500
    check("Value is kept between Min and Max", v.Value == 100, v.Value)
    v.Value = 40
    del log[:]
    v._pressed(None)
    v._command("scroll", 1, "units")
    v._released(None)
    check("an arrow click moves SmallChange and fires Change once", v.Value == 41 and
          log == [("Change", 41)], log)
    del log[:]
    v._pressed(None)
    v._command("scroll", -1, "pages")
    v._released(None)
    check("a trough click moves LargeChange", v.Value == 31 and log == [("Change", 31)], log)
    del log[:]
    v._pressed(None)
    box = v._box()
    v._command("moveto", 0.5 * (1 - box))
    v._command("moveto", 1.0)
    v._released(None)
    check("dragging fires Scroll as it moves and one Change when let go",
          [e[0] for e in log] == ["Scroll", "Scroll", "Change"] and v.Value == 100, log)
    first, last = (float(x) for x in v.widget.get())
    check("the box sits at the end for Max", abs(last - 1.0) < 1e-6, (first, last))
    check("LargeChange sizes the box (10 of 100: a small box)", 0.05 < last - first < 0.15,
          last - first)
    v.Enabled = False
    del log[:]
    v._command("scroll", -1, "units")
    check("Enabled = False: the bar ignores the mouse", v.Value == 100 and not log and
          v.Enabled is False)
    v.Enabled = True
    h.Min, h.Max = 10, 0
    h.Value = 2
    h._command("scroll", 1, "units")
    check("Min more than Max: the bar runs backwards", h.Value == 1, h.Value)

    # ---- status bar -----------------------------------------------------------------
    s = f.StatusBar1
    r.update()
    w = s.widget
    check("StatusBar docks along the bottom, the form's full width (whatever Left/Top/Width say)",
          w.winfo_x() == 0 and w.winfo_width() == r.winfo_width() and
          w.winfo_y() + w.winfo_height() == r.winfo_height(),
          (w.winfo_x(), w.winfo_y(), w.winfo_width(), w.winfo_height(), r.winfo_width()))
    check("...and reports where it really is", s.Left == 0 and s.Width == r.winfo_width() and
          s.Top == r.winfo_height() - s.Height, (s.Left, s.Top, s.Width))
    check("Text is the first panel", s.Text == "Ready", s.Text)
    s.Text = "Weighing..."
    s.SetPanel(2, "COM4 open")
    check("SetPanel(i, text) and Panel(i), counting from 1 as in VB",
          s.Panel(1) == "Weighing..." and s.Panel(2) == "COM4 open", s.Panels)
    check("[Time] keeps the time", re.fullmatch(r"\d\d:\d\d", s.Panel(3)) is not None, s.Panel(3))
    check("[Caps] shows CAPS", s.Panel(4) == "CAPS", s.Panel(4))
    try:
        s.SetPanel(3, "x")
        check("an automatic panel can't be overwritten", False)
    except ValueError as e:
        check("an automatic panel can't be overwritten", "[Time]" in str(e), str(e))
    try:
        s.Panel(9)
        check("a panel that doesn't exist says which do", False)
    except IndexError as e:
        check("a panel that doesn't exist says which do", "1 to 4" in str(e), str(e))
    check("Panels keeps [Time] as written, other panels' current text",
          s.Panels == ["Weighing...", "COM4 open", "[Time]", "[Caps]"], s.Panels)
    s.widget.winfo_children()[1].event_generate("<Button-1>", x=2, y=2)
    r.update()
    check("PanelClick(index) says which panel", ("PanelClick", 2) in log, log)
    r.geometry("400x260")
    r.update()
    check("it follows the form when the form is resized",
          w.winfo_width() == r.winfo_width() == 400 and
          w.winfo_y() + w.winfo_height() == r.winfo_height(), (w.winfo_width(), w.winfo_y()))

    # ---- the phone view: scroll bars as sliders, the status bar as a line of text ---------
    from panelworks.webview import snapshot
    snap = snapshot(f)
    items = {it["name"]: it for it in (snap["items"] if isinstance(snap, dict) else snap)}
    check("phone view: a scroll bar is a slider", items["VScroll1"]["type"] == "Slider" and
          items["VScroll1"]["max"] == 100, items["VScroll1"])
    check("phone view: the status bar is a line of its panels",
          items["StatusBar1"]["type"] == "Label" and
          items["StatusBar1"]["caption"].startswith("Weighing...  |  COM4 open"),
          items["StatusBar1"].get("caption"))

    # ---- pictures on buttons ----------------------------------------------------------
    b, c, o = f.cmdGo, f.chkPic, f.optPic
    check("CommandButton Picture: the image above the caption, as VB drew graphical buttons",
          str(b.widget.cget("image")) != "" and str(b.widget.cget("compound")) == "top")
    check("CheckBox and OptionButton Picture: the image left of the caption",
          str(c.widget.cget("compound")) == "left" and str(o.widget.cget("compound")) == "left")
    check("a relative Picture is beside the form", b.Picture == "go.png")
    check("no Picture: exactly as before 1.0.4", f.cmdPlain.Picture == "" and
          str(f.cmdPlain.widget.cget("image")) == "")
    b.Picture = ""
    check("Picture = \"\" takes the image off", str(b.widget.cget("image")) == "")
    try:
        b.Picture = "missing.png"
        check("a missing picture file says so", False)
    except FileNotFoundError as e:
        check("a missing picture file says so", "missing.png" in str(e), str(e))
    finished = True
    r.after(50, r.destroy)


r.after(400, runtime_checks)
try:
    r.mainloop()
except tk.TclError:
    pass
check("every runtime check ran", finished)

# ---- the designer: toolbox, saving, defaults left out
from panelworks import designer as dz  # noqa: E402
check("the new tools are at the end of the toolbox (the book's toolbox is unchanged above them)",
      dz.VISUAL_ORDER[-3:] == ["HScrollBar", "VScrollBar", "StatusBar"] and
      dz.VISUAL_ORDER.index("AlarmPanel") == len(dz.VISUAL_ORDER) - 4)
d = dz.Designer(os.path.join(work, "Vb104c.json"))
d.root.withdraw()
name = d.add_object("VScrollBar")
spec = d.build_spec()
d.dirty = False
d.root.destroy()
o = spec["objects"]
check("designer names a new one VScroll1-style", name.startswith("VScroll"), name)
check("designer keeps set properties", o["VScroll1"].get("Max") == 100 and
      o["VScroll1"].get("LargeChange") == 10 and o["cmdGo"].get("Picture") == "go.png" and
      o["StatusBar1"].get("Panels") == ["Ready", "COM3", "[Time]", "[Caps]"], o["StatusBar1"])
check("designer leaves defaults out", "Picture" not in o["cmdPlain"] and
      "Min" not in o["VScroll1"] and "Max" not in o[name], (o["cmdPlain"], o[name]))

shutil.rmtree(work, ignore_errors=True)
print("ALL PASS" if ok else "SOME CHECKS FAILED")
sys.exit(0 if ok else 1)
