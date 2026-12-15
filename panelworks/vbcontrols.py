"""
VB's scroll bars and status bar (new in 1.0.4).

HScrollBar, VScrollBar: VB's scroll bars, as Tk's own scrollbar. Whole numbers, as in VB.

    Min, Max        0 and 32767 by default; Min may be more than Max (the bar runs backwards)
    Value           where the box is; setting it from code fires Change, as in VB
    SmallChange     the step for the arrows (default 1)
    LargeChange     the step for a click in the trough (default 1); it also sizes the box

    def VScroll1_Scroll(f):        # while the box is dragged
        f.lblPos.Caption = f.VScroll1.Value
    def VScroll1_Change(f):        # after any move: arrow, trough, end of a drag, or code
        f.picMap.Top = -f.VScroll1.Value

StatusBar: a bar along the bottom of the form, the full width of it, as VB's StatusBar.

    Panels      one line per panel: its text, or [Time], [Date], [Caps] or [Num] for a panel
                that keeps itself up to date. The first panel takes the spare width.
    Text        the first panel's text (VB's SimpleText)

    f.StatusBar1.Text = "Reading..."            # the first panel
    f.StatusBar1.SetPanel(2, "COM3 open")       # panel 2 (panels count from 1, as in VB)
    f.StatusBar1.Panel(2)                       # -> "COM3 open"

    def StatusBar1_PanelClick(f, index):        # a panel was clicked (1 = the first)

[Caps] and [Num] change when a key is pressed in the form (Tk has no other way to see
them); macOS has no Num Lock, so [Num] stays off there.
"""
import sys
import time
import tkinter as tk

from .runtime import Control, register_control


def _int(v, name):
    try:
        return int(round(float(v)))
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number") from None


class _ScrollBar(Control):
    EVENTS = ("Change", "Scroll", "GotFocus", "LostFocus")
    ORIENT = "vertical"
    PERSIST_ORDER = ("Min", "Max", "SmallChange", "LargeChange", "Value")
    COLORS = False

    def create(self, parent):
        for k, v in dict(_min=0, _max=32767, _value=0, _small=1, _large=1, _drag_from=None,
                         _dragged=False, _enabled=True).items():
            object.__setattr__(self, k, v)
        sb = tk.Scrollbar(parent, orient=self.ORIENT, command=self._command)
        sb.bind("<ButtonPress-1>", self._pressed, add="+")
        sb.bind("<ButtonRelease-1>", self._released, add="+")
        return sb

    def __init__(self, form, name, spec):
        super().__init__(form, name, spec)
        self._bind_focus()
        self._show()

    # ---- moving the box -------------------------------------------------------------
    def _span(self):
        return abs(self._max - self._min)

    def _box(self):
        """The box's share of the bar: LargeChange out of the range, as Windows draws it."""
        span = self._span()
        if span == 0:
            return 1.0
        return max(0.06, min(0.5, self._large / (span + self._large)))

    def _show(self):
        span, box = self._span(), self._box()
        pos = 0.0 if span == 0 else abs(self._value - self._min) / span
        first = pos * (1.0 - box)
        self.widget.set(first, first + box)

    def _clamp(self, v):
        lo, hi = sorted((self._min, self._max))
        return max(lo, min(hi, int(v)))

    def _move_to(self, v):
        v = self._clamp(v)
        if v == self._value:
            return False
        object.__setattr__(self, "_value", v)
        self._show()
        return True

    def _pressed(self, _e):
        object.__setattr__(self, "_drag_from", self._value)
        object.__setattr__(self, "_dragged", False)

    def _command(self, *args):
        """Tk asks: ("scroll", n, "units"|"pages") for arrows and trough, ("moveto", f) for drags."""
        if not self._enabled:
            return
        sign = 1 if self._max >= self._min else -1
        if args[0] == "scroll":
            step = self._small if args[2] == "units" else self._large
            if self._move_to(self._value + sign * int(args[1]) * step):
                self.fire("Change")
        elif args[0] == "moveto":
            box = self._box()
            frac = 0.0 if box >= 1.0 else max(0.0, min(1.0, float(args[1]) / (1.0 - box)))
            object.__setattr__(self, "_dragged", True)
            if self._move_to(self._min + sign * round(frac * self._span())):
                self.fire("Scroll")

    def _released(self, _e):
        """The end of a drag is a Change (arrows and trough clicks fired theirs already)."""
        before = self._drag_from
        object.__setattr__(self, "_drag_from", None)
        if self._dragged and before is not None and before != self._value:
            self.fire("Change")
        object.__setattr__(self, "_dragged", False)

    # ---- properties -----------------------------------------------------------------
    def get_Enabled(self): return self._enabled         # Tk's scrollbar has no state option
    def set_Enabled(self, v):
        from .util import as_flag
        object.__setattr__(self, "_enabled", as_flag(v))   # off: the bar ignores the mouse

    def get_Min(self): return self._min
    def set_Min(self, v):
        object.__setattr__(self, "_min", _int(v, "Min"))
        object.__setattr__(self, "_value", self._clamp(self._value))
        self._show()

    def get_Max(self): return self._max
    def set_Max(self, v):
        object.__setattr__(self, "_max", _int(v, "Max"))
        object.__setattr__(self, "_value", self._clamp(self._value))
        self._show()

    def get_Value(self): return self._value
    def set_Value(self, v):
        if self._move_to(_int(v, "Value")):
            self.fire("Change")                          # VB fires Change when code sets Value

    def get_SmallChange(self): return self._small
    def set_SmallChange(self, v):
        v = _int(v, "SmallChange")
        if v < 1:
            raise ValueError("SmallChange must be 1 or more")
        object.__setattr__(self, "_small", v)

    def get_LargeChange(self): return self._large
    def set_LargeChange(self, v):
        v = _int(v, "LargeChange")
        if v < 1:
            raise ValueError("LargeChange must be 1 or more")
        object.__setattr__(self, "_large", v)
        self._show()


@register_control
class HScrollBar(_ScrollBar):
    """VB's horizontal scroll bar: Min, Max, Value, SmallChange, LargeChange; Change, Scroll."""
    TYPE = "HScrollBar"
    ORIENT = "horizontal"
    DEFAULT_SIZE = (200, 17)


@register_control
class VScrollBar(_ScrollBar):
    """VB's vertical scroll bar: Min, Max, Value, SmallChange, LargeChange; Change, Scroll."""
    TYPE = "VScrollBar"
    ORIENT = "vertical"
    DEFAULT_SIZE = (17, 150)


# ======================================================================================
AUTO_PANELS = {"[time]": "Time", "[date]": "Date", "[caps]": "Caps", "[num]": "Num"}


@register_control
class StatusBar(Control):
    """A bar along the bottom of the form, full width, in panels: Panels, Text; SetPanel(i, text)."""
    TYPE = "StatusBar"
    EVENTS = ("PanelClick", "PanelDblClick")
    RUNTIME_ONLY = ("Text",)              # it's the first panel: Panels saves it
    DEFAULT_SIZE = (300, 22)
    COLORS = False

    def create(self, parent):
        object.__setattr__(self, "_defs", [""])
        object.__setattr__(self, "_labels", [])
        object.__setattr__(self, "_locks", {"Caps": False, "Num": False})
        object.__setattr__(self, "_ticking", False)
        return tk.Frame(parent, bd=0, highlightthickness=0)

    def __init__(self, form, name, spec):
        super().__init__(form, name, spec)
        self._build()

    # Always along the bottom, as wide as the form, whatever Left, Top and Width say
    def _place(self):
        if self._visible and not getattr(self, "_tab_hidden", False):
            self.widget.place(x=0, rely=1.0, y=0, anchor="sw", relwidth=1.0,
                              height=self._geom["height"])
            self.widget.lift()
        else:
            self.widget.place_forget()

    def _parent_size(self):
        p = self.widget.master
        try:
            p.update_idletasks()
            w, h = p.winfo_width(), p.winfo_height()
            if w > 1 and h > 1:
                return w, h
            return int(p.cget("width")), int(p.cget("height"))
        except (tk.TclError, ValueError):
            return self._geom["width"], self._geom["y"] + self._geom["height"]

    def get_Left(self): return 0
    def get_Top(self): return max(0, self._parent_size()[1] - self._geom["height"])
    def get_Width(self): return self._parent_size()[0]

    # ---- panels ---------------------------------------------------------------------
    def _build(self):
        for lab in self._labels:
            lab.destroy()
        labels = []
        for i, d in enumerate(self._defs):
            auto = AUTO_PANELS.get(d.strip().lower())
            lab = tk.Label(self.widget, text="" if auto else d, relief="sunken", bd=1, anchor="w",
                           padx=4, font=self._tkfont)
            lab._auto = auto
            lab.bind("<Button-1>", lambda e, n=i + 1: self.fire("PanelClick", n))
            lab.bind("<Double-Button-1>", lambda e, n=i + 1: self.fire("PanelDblClick", n))
            if i == 0:
                lab.pack(side="left", fill="both", expand=True, padx=(1, 1), pady=1)
            else:
                lab.pack(side="left", fill="y", padx=(0, 1), pady=1)
            labels.append(lab)
        object.__setattr__(self, "_labels", labels)
        if any(lab._auto in ("Caps", "Num") for lab in labels):
            self._watch_locks()
        self._tick()

    def _tick(self):
        """Keep [Time] and [Date] panels current, once a second while there are any."""
        if not self.widget.winfo_exists():
            return
        now = time.localtime()
        clock = False
        for lab in self._labels:
            if lab._auto == "Time":
                lab.configure(text=time.strftime("%H:%M", now)); clock = True
            elif lab._auto == "Date":
                lab.configure(text=time.strftime("%Y-%m-%d", now)); clock = True
            elif lab._auto in ("Caps", "Num"):
                on = self._locks[lab._auto]
                lab.configure(text=lab._auto.upper(), fg="black" if on else "gray60")
        if clock and not self._ticking:
            object.__setattr__(self, "_ticking", True)
            self.widget.after(1000, self._tick_again)

    def _tick_again(self):
        object.__setattr__(self, "_ticking", False)
        self._tick()

    def _watch_locks(self):
        if getattr(self, "_locks_watched", False):
            return
        object.__setattr__(self, "_locks_watched", True)
        num_bit = 0x8 if sys.platform.startswith("win") else (0 if sys.platform == "darwin" else 0x10)

        def key(e):
            self._locks["Caps"] = bool(e.state & 0x2)
            self._locks["Num"] = bool(num_bit and e.state & num_bit)
            self._tick()
        try:
            self.widget.winfo_toplevel().bind("<KeyRelease>", key, add="+")
        except tk.TclError:
            pass

    def _apply_font(self):
        super()._apply_font()
        for lab in getattr(self, "_labels", []):
            lab.configure(font=self._tkfont)

    def get_Panels(self):
        return [d if AUTO_PANELS.get(d.strip().lower()) else self._labels[i].cget("text")
                for i, d in enumerate(self._defs)]

    def set_Panels(self, v):
        if isinstance(v, str):
            v = v.split("\n")
        defs = [str(x) for x in (v or [])] or [""]
        object.__setattr__(self, "_defs", defs)
        self._build()

    def panel_texts(self):
        """Every panel's text as shown (the phone view uses this)."""
        return [lab.cget("text") for lab in self._labels]

    def _label(self, index):
        i = int(index)
        if not 1 <= i <= len(self._labels):
            raise IndexError(f"{self.Name} has panels 1 to {len(self._labels)}, not {i}")
        return self._labels[i - 1]

    def m_SetPanel(self, index, text):
        """Set panel index's text (panels count from 1, as in VB)."""
        lab = self._label(index)
        if lab._auto:
            raise ValueError(f"{self.Name} panel {index} is [{lab._auto}]: it sets itself")
        lab.configure(text=str(text))
        self._defs[int(index) - 1] = str(text)

    def m_Panel(self, index):
        """Panel index's text (panels count from 1, as in VB)."""
        return self._label(index).cget("text")

    def get_Text(self): return self._labels[0].cget("text") if self._labels else ""
    def set_Text(self, v):
        if self._labels and self._labels[0]._auto:
            raise ValueError(f"{self.Name}'s first panel is [{self._labels[0]._auto}]: it sets itself")
        self.m_SetPanel(1, v)

    def get_Enabled(self): return True
    def set_Enabled(self, v): pass
