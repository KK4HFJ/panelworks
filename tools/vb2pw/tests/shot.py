"""xvfb-run python shot.py Form.json out.png [tab]: screenshot a converted form."""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..", "..", "..")))  # repo root
import sys
import panelworks.runtime as rt
from PIL import ImageGrab
f = rt.load_form(sys.argv[1])
def grab():
    if len(sys.argv) > 3:
        f.tabMain.Tab = int(sys.argv[3]); f.fire("tabMain", "Click", 0); f.root.update()
    r = f.root
    r.update()
    x, y, w, h = r.winfo_rootx(), r.winfo_rooty(), r.winfo_width(), r.winfo_height()
    ImageGrab.grab(bbox=(x, y - 25, x + w, y + h)).save(sys.argv[2])
    r.destroy()
f.root.after(1200, grab)
f.root.mainloop()
