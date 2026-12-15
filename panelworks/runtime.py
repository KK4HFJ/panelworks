"""
PanelWorks runtime - event-driven desktop forms on Tkinter, driven by a JSON
form file. The object model follows classic RAD tools (VB, Delphi):

Concepts:
  Form      - the window. Holds named objects.
  Object    - a control (Label1, Command1, Timer1...). Addressed by name.
  Property  - get_X / set_X pair on the control class (Caption, Text, Value...)
  Method    - m_X on the control class (AddItem, SetFocus, Clear...)
  Event     - fired as Object_Event and dispatched to a handler function of
              the same name in the form's code module (Command1_Click).

Thread rule (same as VB): only the GUI thread touches controls. Other threads
(the MCP server) go through Form.call(), which queues work onto the GUI thread.
"""

import importlib.util
import gc
import inspect
import json
import keyword
import os
import queue
import re
import sys
import threading
import time
import traceback
import tkinter as tk
from collections import deque
from concurrent.futures import Future
from tkinter import messagebox, ttk
import tkinter.font as tkfont

from .util import as_flag, jsonable


# --------------------------------------------------------------------------
# Tk objects must be deleted on the GUI thread
# --------------------------------------------------------------------------
# Python's cycle collector runs on whichever thread happens to trigger it. If that's a
# background thread (MQTT, Serial, Modbus, SNMP, the phone view) and it frees a Tk font,
# variable or image, tkinter asks the GUI thread to do the deletion and waits, while the
# GUI thread waits for the collection to finish: a deadlock. So off the GUI thread these
# deletions are parked, and the form's event pump does them on the GUI thread.
_GUI_THREAD = threading.main_thread()
_parked_tk = []
_parked_lock = threading.Lock()


def _gui_thread_only(cls):
    original = cls.__del__

    def __del__(self):
        if threading.current_thread() is _GUI_THREAD:
            original(self)
        else:
            with _parked_lock:
                _parked_tk.append((original, self))     # keeps it alive until the GUI thread frees it
    cls.__del__ = __del__


for _cls in (tkfont.Font, tk.Variable, tk.Image):
    if "__del__" in vars(_cls):
        _gui_thread_only(_cls)


def free_parked_tk():
    """Delete Tk objects other threads let go of. Runs on the GUI thread (the form's pump)."""
    if not _parked_tk:
        return
    with _parked_lock:
        items = list(_parked_tk)
        _parked_tk.clear()
    for original, obj in items:
        try:
            original(obj)
        except Exception:
            pass


# --------------------------------------------------------------------------
# Base object: anything with a Name, properties, methods and events
# --------------------------------------------------------------------------
# ---- control arrays -------------------------------------------------------------
# An element of a control array is named like VB's: Lamp(0), Lamp(1)... That is its key in the
# form file, MCP and connections. In code f.Lamp is the whole array, f.Lamp(3) one element,
# and one procedure Lamp_Click(f, index, ...) handles them all.
NAME_PATTERN = r"[A-Za-z_]\w*(?:\(\d+\))?"          # a plain name or an array element
_ARRAY_NAME = re.compile(r"^([A-Za-z_]\w*)\((\d+)\)$")


def split_name(name):
    """'Lamp(3)' -> ('Lamp', 3); 'Label1' -> ('Label1', None)."""
    m = _ARRAY_NAME.match(name or "")
    return (m.group(1), int(m.group(2))) if m else (name, None)


# The form's own attributes: a control with one of these names can't be reached as f.name
# (f.web would be the form's phone-view server, not your control).
_FORM_ATTRS = {"bus", "code", "code_file", "forms", "hooks", "linkwatch", "main", "mqtt_cfg", "objects",
               "owner", "path", "root", "spec_caption", "spec_name", "web", "web_cfg", "webhooks_cfg"}


def reserved_name(name):
    """True if name is taken by the form itself, so f.name wouldn't reach the control."""
    base = split_name(name)[0] or ""
    if base.startswith("_") or base in _FORM_ATTRS:
        return True
    form_cls = globals().get("Form")
    return bool(form_cls) and hasattr(form_cls, base) and not base.startswith(("get_", "set_", "m_"))


def valid_object_name(name):
    base, _ = split_name(name)
    return bool(base) and base.isidentifier() and not keyword.iskeyword(base) and base not in ("Form", "Me")


class ControlArray:
    """f.Lamp for a control array: f.Lamp(3) or f.Lamp[3] is one element; for lamp in f.Lamp,
    len(f.Lamp), f.Lamp.Count / LBound / UBound / Indexes; Load(i) and Unload(i) as in VB."""

    def __init__(self, form, base):
        self._form, self.Name = form, base

    def _members(self):
        out = []
        for n, o in self._form.objects.items():
            b, i = split_name(n)
            if b == self.Name and i is not None:
                out.append((i, o))
        return sorted(out, key=lambda t: t[0])

    def __call__(self, index):
        for i, o in self._members():
            if i == int(index):
                return o
        raise IndexError(f"{self.Name}({index}) doesn't exist. Elements: "
                         + (", ".join(str(i) for i, _ in self._members()) or "none"))

    __getitem__ = __call__

    def __iter__(self):
        return iter([o for _, o in self._members()])

    def __len__(self):
        return len(self._members())

    def __repr__(self):
        return f"<control array {self.Name}: {', '.join(str(i) for i in self.Indexes)}>"

    @property
    def Count(self): return len(self._members())

    @property
    def Indexes(self): return [i for i, _ in self._members()]

    @property
    def LBound(self):
        m = self._members()
        return m[0][0] if m else None

    @property
    def UBound(self):
        m = self._members()
        return m[-1][0] if m else None

    def Load(self, index):
        """VB's Load Lamp(8): a new element copied from the lowest one, hidden until you
        set Visible = True. Returns it."""
        index = int(index)
        name = f"{self.Name}({index})"
        if name in self._form.objects:
            raise ValueError(f"{name} already exists")
        if index < 0:
            raise ValueError("An index can't be negative")
        first = self._members()
        if not first:
            raise ValueError(f"There's no {self.Name} array to copy from")
        src = first[0][1]
        spec = {"type": src.TYPE, **src.persist()}
        if "Visible" in src.property_names():
            spec["Visible"] = False
        o = self._form._add(name, spec)
        object.__setattr__(o, "_loaded_at_run_time", True)
        if hasattr(o, "widget") and hasattr(src, "widget"):
            try:
                tk.Misc.lift(o.widget, src.widget)
            except Exception:
                pass
        return o

    def Unload(self, index):
        """VB's Unload Lamp(8): removes an element that Load made (not one drawn in the designer)."""
        o = self(index)
        if not getattr(o, "_loaded_at_run_time", False):
            raise ValueError(f"{o.Name} was drawn in the designer; only elements made with Load can be unloaded "
                             "(set Visible = False to hide it)")
        self._form.remove_object(o.Name)


# --------------------------------------------------------------------------
# VB keyboard, mouse and cursor conventions (1.0.4)
# --------------------------------------------------------------------------
_VB_KEYS = {"BackSpace": 8, "Tab": 9, "Return": 13, "KP_Enter": 13, "Shift_L": 16, "Shift_R": 16,
            "Control_L": 17, "Control_R": 17, "Alt_L": 18, "Alt_R": 18, "Pause": 19,
            "Caps_Lock": 20, "Escape": 27, "space": 32, "Prior": 33, "Next": 34, "End": 35,
            "Home": 36, "Left": 37, "Up": 38, "Right": 39, "Down": 40, "Insert": 45,
            "Delete": 46, "KP_Multiply": 106, "KP_Add": 107, "KP_Subtract": 109,
            "KP_Decimal": 110, "KP_Divide": 111}


def vb_key_code(e):
    """VB's KeyCode (vbKeyA = 65, vbKeyReturn = 13, vbKeyF1 = 112...) for a Tk key event."""
    k = e.keysym
    if k in _VB_KEYS:
        return _VB_KEYS[k]
    if len(k) == 1 and k.isalnum():
        return ord(k.upper())
    if k.startswith("F") and k[1:].isdigit() and 1 <= int(k[1:]) <= 24:
        return 111 + int(k[1:])
    if k.startswith("KP_") and k[3:].isdigit():
        return 96 + int(k[3:])
    return 0


def vb_shift(e):
    """VB's Shift argument: 1 Shift, 2 Ctrl, 4 Alt, added together."""
    st = int(getattr(e, "state", 0) or 0)
    alt = 0x20000 if sys.platform == "win32" else 0x10 if sys.platform == "darwin" else 0x8
    return (1 if st & 0x1 else 0) | (2 if st & 0x4 else 0) | (4 if st & alt else 0)


def vb_button(num):
    """Tk button number -> VB's Button: 1 left, 2 right, 4 middle."""
    num = int(num or 1)
    if sys.platform == "darwin":
        return {1: 1, 2: 2, 3: 4}.get(num, 1)
    return {1: 1, 3: 2, 2: 4}.get(num, 1)


# VB's MousePointer numbers -> Tk cursor names that exist on every platform
MOUSE_POINTERS = {0: "", 1: "arrow", 2: "crosshair", 3: "xterm", 4: "icon", 5: "fleur",
                  6: "bottom_left_corner", 7: "sb_v_double_arrow", 8: "bottom_right_corner",
                  9: "sb_h_double_arrow", 10: "center_ptr", 11: "watch", 12: "X_cursor",
                  13: "watch", 14: "question_arrow", 15: "fleur"}


def expand_tabs(text, font, stop_chars=8):
    """VB's ListBox tab stops: pad each tab with spaces to the next stop (stop_chars average
    character widths). Text without a tab comes back unchanged."""
    if "\t" not in text:
        return text
    stop = max(1, font.measure("0") * stop_chars)
    space = max(1, font.measure(" "))
    out = ""
    for i, part in enumerate(text.split("\t")):
        if i:
            target = (font.measure(out) // stop + 1) * stop
            out += " " * max(1, -(-(target - font.measure(out)) // space))
        out += part
    return out


class _ToolTip:
    """A small yellow tip shown after the pointer rests on a widget (ToolTipText)."""
    def __init__(self, widget, text):
        self.widget, self.text, self.tip, self.after = widget, text, None, None
        widget.bind("<Enter>", self._enter, add="+")
        widget.bind("<Leave>", self._leave, add="+")
        widget.bind("<ButtonPress>", self._leave, add="+")

    def _enter(self, e):
        if self.text:
            self.after = self.widget.after(600, self._show)

    def _show(self):
        self.after = None
        try:
            x = self.widget.winfo_rootx() + 12
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
            self.tip = tk.Toplevel(self.widget)
            self.tip.wm_overrideredirect(True)
            self.tip.wm_geometry(f"+{x}+{y}")
            tk.Label(self.tip, text=self.text, bg="#ffffe1", relief="solid", borderwidth=1,
                     padx=4, pady=1).pack()
        except tk.TclError:
            self.tip = None

    def _leave(self, e=None):
        if self.after:
            self.widget.after_cancel(self.after)
            self.after = None
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None


class VBObject:
    TYPE = "Object"
    EVENTS: tuple = ()
    PERSIST_ORDER: tuple = ()   # props to write first when saving (e.g. List before ListIndex)
    RUNTIME_ONLY: tuple = ()    # settable while running, but not at design time or in the file

    def __init__(self, form, name, spec):
        object.__setattr__(self, "_form", form)
        object.__setattr__(self, "Name", name)
        object.__setattr__(self, "_tag", "")
        # property <- MQTT topic. "subscribe" is the documented key; "bind" is an alias.
        sub = {**(spec.get("bind") or {}), **(spec.get("subscribe") or {})}
        object.__setattr__(self, "_bind", sub or None)
        object.__setattr__(self, "_bind_key", "bind" if "bind" in spec and "subscribe" not in spec
                           else "subscribe")
        object.__setattr__(self, "_publish", spec.get("publish"))  # event -> MQTT topic
        object.__setattr__(self, "_webhook", spec.get("webhook"))  # event -> HTTP POST (n8n)

    # ---- property plumbing -------------------------------------------------
    @classmethod
    def property_names(cls):
        return sorted(n[4:] for n in dir(cls) if n.startswith("get_"))

    @classmethod
    def method_names(cls):
        return sorted(n[2:] for n in dir(cls) if n.startswith("m_"))

    def get(self, prop):
        fn = getattr(type(self), "get_" + prop, None)
        if fn is None:
            raise AttributeError(f"{self.Name} ({self.TYPE}) has no property '{prop}'")
        return fn(self)

    def set(self, prop, value):
        fn = getattr(type(self), "set_" + prop, None)
        if fn is None:
            if hasattr(type(self), "get_" + prop):
                raise AttributeError(f"{self.Name}.{prop} is read-only")
            raise AttributeError(f"{self.Name} ({self.TYPE}) has no property '{prop}'")
        fn(self, value)

    def call(self, method, *args):
        fn = getattr(type(self), "m_" + method, None)
        if fn is None:
            raise AttributeError(f"{self.Name} ({self.TYPE}) has no method '{method}'")
        return fn(self, *args)

    # VB-style attribute access: Label1.Caption = "Hi", Text1.SetFocus()
    def __getattr__(self, name):
        cls = type(self)
        if hasattr(cls, "get_" + name):
            return getattr(cls, "get_" + name)(self)
        if hasattr(cls, "m_" + name):
            return lambda *a, **k: getattr(cls, "m_" + name)(self, *a, **k)
        raise AttributeError(f"{object.__getattribute__(self, 'Name')} has no member '{name}'")

    def __setattr__(self, name, value):
        if hasattr(type(self), "set_" + name):
            getattr(type(self), "set_" + name)(self, value)
        else:
            object.__setattr__(self, name, value)

    def fire(self, event, *args, **kw):
        if kw:                                           # 1.0.4 events and arguments
            fire_new = getattr(self._form, "fire_new", None)
            return fire_new(self.Name, event, *args, **kw) if fire_new else None
        return self._form.fire(self.Name, event, *args)

    def get_Index(self):
        """The element's number in a control array (Lamp(3) -> 3), or "" if it isn't in one."""
        i = split_name(self.Name)[1]
        return "" if i is None else i

    def snapshot(self):
        props = {}
        for p in self.property_names():
            try:
                props[p] = self.get(p)
            except Exception as e:  # pragma: no cover
                props[p] = f"<error: {e}>"
        return props

    def persist(self):
        """Settable properties, in an order that can be replayed to rebuild."""
        names = [p for p in self.property_names() if hasattr(type(self), "set_" + p)
                 and p not in self.RUNTIME_ONLY]
        names.sort(key=lambda p: (p not in self.PERSIST_ORDER, p))
        return {p: self.get(p) for p in names}

    def destroy(self):
        pass

    def on_form_loaded(self):
        pass

    def link_state(self):
        """(label, up) if this control talks to something the link banner should watch, else None.
        See linkwatch.Watched."""
        return None

    # common
    def get_Tag(self):
        return self._tag

    def set_Tag(self, v):
        object.__setattr__(self, "_tag", str(v))

    def get_Type(self):
        return self.TYPE


# --------------------------------------------------------------------------
# Visible controls: geometry, Visible, Enabled, font, colors
# --------------------------------------------------------------------------
class Control(VBObject):
    TYPE = "Control"
    DEFAULT_SIZE = (100, 25)
    COLORS = True     # plain tk widgets take bg/fg; ttk ones don't

    def __init__(self, form, name, spec):
        super().__init__(form, name, spec)
        w, h = self.DEFAULT_SIZE
        object.__setattr__(self, "_geom", {"x": 10, "y": 10, "width": w, "height": h})
        object.__setattr__(self, "_visible", True)
        object.__setattr__(self, "_font", {"family": "Helvetica", "size": 10, "bold": False})
        object.__setattr__(self, "_tkfont", tkfont.Font(root=form.root, family="Helvetica", size=10))
        object.__setattr__(self, "widget", self.create(form.root))
        self._apply_font()
        self._place()

    def create(self, parent):
        raise NotImplementedError

    def destroy(self):
        self.widget.destroy()

    def _place(self):
        if self._visible and not getattr(self, "_tab_hidden", False):
            g = self._geom
            self.widget.place(x=g["x"], y=g["y"], width=g["width"], height=g["height"])
        else:
            self.widget.place_forget()

    def _apply_font(self):
        f = self._font
        self._tkfont.configure(family=f["family"], size=f["size"],
                               weight="bold" if f["bold"] else "normal")
        try:
            self.widget.configure(font=self._tkfont)
        except tk.TclError:
            pass

    # geometry (VB names, pixels)
    def get_Left(self):   return self._geom["x"]
    def set_Left(self, v): self._geom["x"] = int(v); self._place()
    def get_Top(self):    return self._geom["y"]
    def set_Top(self, v):  self._geom["y"] = int(v); self._place()
    def get_Width(self):  return self._geom["width"]
    def set_Width(self, v): self._geom["width"] = int(v); self._place()
    def get_Height(self): return self._geom["height"]
    def set_Height(self, v): self._geom["height"] = int(v); self._place()

    def get_Visible(self): return self._visible
    def set_Visible(self, v):
        object.__setattr__(self, "_visible", as_flag(v)); self._place()

    # TabPage: which page of a TabStrip the control sits on (only matters inside one)
    def get_TabPage(self): return getattr(self, "_tabpage", 0)
    def set_TabPage(self, v):
        object.__setattr__(self, "_tabpage", max(0, int(v)))
        if getattr(self._form, "_loaded", False):
            apply_tabs(self._form)

    def on_screen(self):
        """Visible and not on a hidden TabStrip page."""
        return self._visible and not getattr(self, "_tab_hidden", False)

    def persist(self):
        props = super().persist()
        if props.get("TabPage") == 0:                 # only saved for controls on a page
            del props["TabPage"]
        return props

    def get_Enabled(self):
        return str(self.widget.cget("state")) != "disabled"
    def set_Enabled(self, v):
        self.widget.configure(state="normal" if as_flag(v) else "disabled")

    def get_FontName(self): return self._font["family"]
    def set_FontName(self, v): self._font["family"] = str(v); self._apply_font()
    def get_FontSize(self): return self._font["size"]
    def set_FontSize(self, v): self._font["size"] = int(v); self._apply_font()
    def get_FontBold(self): return self._font["bold"]
    def set_FontBold(self, v): self._font["bold"] = as_flag(v); self._apply_font()

    # ToolTipText, as in VB: a tip shown when the pointer rests on the control. Nothing is
    # attached to the widget until some text is set.
    def get_ToolTipText(self): return getattr(self, "_tooltip_text", "")
    def set_ToolTipText(self, v):
        object.__setattr__(self, "_tooltip_text", str(v))
        tip = getattr(self, "_tooltip", None)
        if tip is not None:
            tip.text = str(v)
        elif str(v):
            object.__setattr__(self, "_tooltip", _ToolTip(self.tip_widget(), str(v)))

    def tip_widget(self):
        return self.widget

    def m_SetFocus(self):
        self.widget.focus_set()

    def m_Refresh(self):
        self.widget.update_idletasks()

    def _bind_focus(self):
        self.widget.bind("<FocusIn>", lambda e: self.fire("GotFocus"), add="+")
        self.widget.bind("<FocusOut>", lambda e: self.fire("LostFocus"), add="+")


class ColorMixin:
    def get_BackColor(self): return str(self.widget.cget("bg"))
    def set_BackColor(self, v): self.widget.configure(bg=v)
    def get_ForeColor(self): return str(self.widget.cget("fg"))
    def set_ForeColor(self, v): self.widget.configure(fg=v)


ColourMixin = ColorMixin      # its name up to 1.0.1, kept for custom controls that import it


# --------------------------------------------------------------------------
# The controls
# --------------------------------------------------------------------------
class Label(ColorMixin, Control):
    TYPE = "Label"
    EVENTS = ("Click", "DblClick")

    def create(self, parent):
        w = tk.Label(parent, text=self.Name, anchor="w")
        w.bind("<Button-1>", lambda e: self.fire("Click"))
        w.bind("<Double-Button-1>", lambda e: self.fire("DblClick"))
        return w

    def get_Caption(self): return self.widget.cget("text")
    def set_Caption(self, v):
        self.widget.configure(text=str(v))
        self._fit()

    # AutoSize, as in VB: the label grows/shrinks to fit its caption and font.
    # While it's on, Width and Height follow the text and can't be set by hand.
    def get_AutoSize(self): return getattr(self, "_autosize", False)
    def set_AutoSize(self, v):
        object.__setattr__(self, "_autosize", as_flag(v))
        self._fit()

    # WordWrap, as in VB: the caption wraps at the label's width. Off by default (1.0.3's
    # labels never wrapped); vb2pw turns it on, since VB labels wrapped.
    def get_WordWrap(self): return getattr(self, "_wordwrap", False)
    def set_WordWrap(self, v):
        object.__setattr__(self, "_wordwrap", as_flag(v))
        self._wrap()
        self._fit()

    def _wrap(self):
        if getattr(self, "_wordwrap", False):
            self.widget.configure(wraplength=max(1, self._geom["width"] - 4))
        elif str(self.widget.cget("wraplength")) not in ("0", ""):
            self.widget.configure(wraplength=0)

    def _fit(self):
        if not getattr(self, "_autosize", False):
            return
        self.widget.update_idletasks()
        if not getattr(self, "_wordwrap", False):          # WordWrap + AutoSize: width stays
            self._geom["width"] = self.widget.winfo_reqwidth()
        self._geom["height"] = self.widget.winfo_reqheight()
        self._place()

    def _apply_font(self):
        super()._apply_font()
        self._fit()

    def set_Width(self, v):
        if getattr(self, "_autosize", False) and not getattr(self, "_wordwrap", False):
            return self._fit()
        Control.set_Width(self, v)
        if getattr(self, "_wordwrap", False):
            self._wrap()
            self._fit()

    def set_Height(self, v):
        if getattr(self, "_autosize", False):
            return self._fit()
        Control.set_Height(self, v)

    def get_Alignment(self):
        return {"w": "Left", "center": "Center", "e": "Right"}[str(self.widget.cget("anchor"))]
    def set_Alignment(self, v):
        # any case ("right", "RIGHT"); justify too, so each line of a multi-line caption follows it
        a = str(v).strip().title()
        if a not in ("Left", "Center", "Right"):
            raise ValueError(f"Alignment: Left, Center or Right, not {v!r}")
        self.widget.configure(anchor={"Left": "w", "Center": "center", "Right": "e"}[a],
                              justify=a.lower())


def load_picture(form, path, name="picture"):
    """A PhotoImage for an image file; a relative path is beside the form file. Pillow reads
    any format and is used when installed; without it PNG and GIF work."""
    full = path
    if not os.path.isabs(path):
        fp = getattr(form, "path", None)
        full = os.path.join(os.path.dirname(os.path.abspath(fp)) if fp else os.getcwd(), path)
    if not os.path.isfile(full):
        raise FileNotFoundError(f"{name}: no picture file {path!r}")
    try:
        from PIL import Image, ImageTk
        return ImageTk.PhotoImage(Image.open(full), master=form.root)
    except ImportError:
        pass
    except Exception:                                    # a broken Pillow: plain Tk below
        pass
    try:
        return tk.PhotoImage(master=form.root, file=full)
    except tk.TclError:
        raise ValueError(f"{name}: can't read {os.path.basename(full)}. Without the Pillow library "
                         "only PNG and GIF work; for JPEG and other formats install it with: "
                         + install_command("pillow", "pictures")) from None


class PictureMixin:
    """Picture on a CommandButton, CheckBox or OptionButton (VB's graphical buttons): an
    image file shown with the caption, above it on a button, left of it otherwise. A
    relative path is beside the form. "" (the default) shows none, exactly as before 1.0.4."""
    PICTURE_SIDE = "left"

    def get_Picture(self): return getattr(self, "_picture", "")
    def set_Picture(self, v):
        v = str(v or "").strip()
        object.__setattr__(self, "_picture", v)          # kept even if the file is missing
        if not v:
            object.__setattr__(self, "_photo", None)
            self.widget.configure(image="", compound="none")
            return
        photo = load_picture(self._form, v, self.Name)
        object.__setattr__(self, "_photo", photo)        # Tk shows nothing if it's collected
        self.widget.configure(image=photo, compound=self.PICTURE_SIDE)


class CommandButton(PictureMixin, ColorMixin, Control):
    TYPE = "CommandButton"
    EVENTS = ("Click", "GotFocus", "LostFocus")
    PICTURE_SIDE = "top"                                 # as VB drew a graphical button

    def create(self, parent):
        return tk.Button(parent, text=self.Name, command=lambda: self.fire("Click"))

    def __init__(self, form, name, spec):
        super().__init__(form, name, spec)
        self._bind_focus()

    def get_Caption(self): return self.widget.cget("text")
    def set_Caption(self, v): self.widget.configure(text=str(v))

    def m_Click(self):
        """Press the button from code, like 'Command1.Value = True' in VB."""
        if self.get_Enabled():
            self.widget.invoke()

    # Default (Enter presses it) and Cancel (Esc presses it), as in VB. One of each per form.
    def get_Default(self): return getattr(self, "_default", False)
    def set_Default(self, v):
        v = as_flag(v)
        if v:
            for o in self._form.objects.values():
                if o is not self and isinstance(o, CommandButton) and o.get_Default():
                    object.__setattr__(o, "_default", False)
                    o.widget.configure(default="normal")
        object.__setattr__(self, "_default", v)
        if v or str(self.widget.cget("default")) == "active":
            self.widget.configure(default="active" if v else "normal")
        watch = getattr(self._form, "_watch_keys", None)
        if watch:
            watch()

    def get_Cancel(self): return getattr(self, "_cancel", False)
    def set_Cancel(self, v):
        v = as_flag(v)
        if v:
            for o in self._form.objects.values():
                if o is not self and isinstance(o, CommandButton):
                    object.__setattr__(o, "_cancel", False)
        object.__setattr__(self, "_cancel", v)
        watch = getattr(self._form, "_watch_keys", None)
        if watch:
            watch()


class TextBox(ColorMixin, Control):
    TYPE = "TextBox"
    EVENTS = ("Change", "KeyPress", "KeyDown", "KeyUp", "GotFocus", "LostFocus")
    PERSIST_ORDER = ("MultiLine",)

    def create(self, parent):
        object.__setattr__(self, "_var", tk.StringVar(parent, ""))
        object.__setattr__(self, "_suppress", False)
        w = tk.Entry(parent, textvariable=self._var)
        self._var.trace_add("write", lambda *a: None if self._suppress else self.fire("Change"))
        self._bind_keys(w)
        return w

    def __init__(self, form, name, spec):
        super().__init__(form, name, spec)
        self._bind_focus()

    # ---- keys: KeyDown, KeyPress (may change or cancel the key), MaxLength, KeyUp ----------
    def _bind_keys(self, w):
        w.bind("<Key>", self._on_key)
        w.bind("<KeyRelease>", lambda e: self.fire("KeyUp", vb_key_code(e), vb_shift(e),
                                                   only_if_wanted=True))

    def _on_key(self, e):
        self.fire("KeyDown", vb_key_code(e), vb_shift(e), only_if_wanted=True)
        if not e.char:
            return None
        r = self.fire("KeyPress", ord(e.char))
        if r == "break":                                 # as in 1.0.3: Tk's own "break"
            return "break"
        ch = e.char
        if type(r) is int:                               # KeyPress returned a key code
            if r == 0:
                return "break"                           # 0 cancels the key, as in VB
            if r != ord(e.char):
                ch = chr(r)
        maxlen = getattr(self, "_maxlength", 0)
        if maxlen and ch.isprintable() and not self._has_selection() \
                and len(self.get_Text()) >= maxlen:
            return "break"
        if ch != e.char:
            self._insert(ch)
            return "break"
        return None

    def _has_selection(self):
        try:
            if self.get_MultiLine():
                return bool(self.widget.tag_ranges("sel"))
            return bool(self.widget.selection_present())
        except tk.TclError:
            return False

    def _insert(self, ch):
        w = self.widget
        try:
            if self._has_selection():
                w.delete("sel.first", "sel.last")
        except tk.TclError:
            pass
        w.insert("insert", ch)

    # ---- Text -------------------------------------------------------------------------------
    def get_Text(self):
        if self.get_MultiLine():
            return self.widget.get("1.0", "end-1c")
        return self._var.get()

    def set_Text(self, v):                               # fires Change, as in VB
        if self.get_MultiLine():
            w = self.widget
            state = str(w.cget("state"))
            quiet = self._suppress
            w.configure(state="normal")
            object.__setattr__(self, "_suppress", True)
            w.delete("1.0", "end")
            w.insert("1.0", str(v))
            w.update_idletasks()
            w.edit_modified(False)
            object.__setattr__(self, "_suppress", quiet)
            w.configure(state=state)
            if not quiet:
                self.fire("Change")
        else:
            self._var.set(str(v))

    def get_Locked(self):
        if self.get_MultiLine():
            return getattr(self, "_locked", False)
        return str(self.widget.cget("state")) == "readonly"

    def set_Locked(self, v):
        if self.get_MultiLine():
            object.__setattr__(self, "_locked", as_flag(v))
            self._text_state()
        else:
            self.widget.configure(state="readonly" if as_flag(v) else "normal")

    def get_Enabled(self):
        if self.get_MultiLine():
            return getattr(self, "_enabled", True)
        return Control.get_Enabled(self)

    def set_Enabled(self, v):
        if self.get_MultiLine():
            object.__setattr__(self, "_enabled", as_flag(v))
            self._text_state()
        else:
            Control.set_Enabled(self, v)

    def _text_state(self):
        on = getattr(self, "_enabled", True) and not getattr(self, "_locked", False)
        self.widget.configure(state="normal" if on else "disabled")

    def get_PasswordChar(self):
        if self.get_MultiLine():
            return getattr(self, "_password", "")
        return str(self.widget.cget("show"))

    def set_PasswordChar(self, v):
        object.__setattr__(self, "_password", str(v))
        if not self.get_MultiLine():                     # VB ignores it on multi-line boxes
            self.widget.configure(show=str(v))

    def get_SelText(self):
        try:
            if self.get_MultiLine():
                return self.widget.get("sel.first", "sel.last")
            return self.widget.selection_get()
        except tk.TclError:
            return ""

    # ---- SelStart / SelLength (character positions, as in VB) --------------------------------
    def _pos(self, index):
        if self.get_MultiLine():
            return len(self.widget.get("1.0", index))
        return int(self.widget.index(index))

    def _idx(self, n):
        return f"1.0 + {int(n)} chars" if self.get_MultiLine() else int(n)

    def get_SelStart(self):
        try:
            if self._has_selection():
                return self._pos("sel.first")
            return self._pos("insert")
        except tk.TclError:
            return 0

    def set_SelStart(self, v):
        w = self.widget
        n = max(0, min(int(v), len(self.get_Text())))
        if self.get_MultiLine():
            w.tag_remove("sel", "1.0", "end")
            w.mark_set("insert", self._idx(n))
        else:
            w.selection_clear()
            w.icursor(n)

    def get_SelLength(self):
        try:
            if self._has_selection():
                return self._pos("sel.last") - self._pos("sel.first")
        except tk.TclError:
            pass
        return 0

    def set_SelLength(self, v):
        start = self.get_SelStart()
        end = max(start, min(start + int(v), len(self.get_Text())))
        w = self.widget
        if self.get_MultiLine():
            w.tag_remove("sel", "1.0", "end")
            if end > start:
                w.tag_add("sel", self._idx(start), self._idx(end))
            w.mark_set("insert", self._idx(end))
        else:
            w.selection_clear()
            if end > start:
                w.selection_range(start, end)
            w.icursor(end)

    # ---- MaxLength (typing only, as in VB; 0 = no limit) ------------------------------------
    def get_MaxLength(self): return getattr(self, "_maxlength", 0)
    def set_MaxLength(self, v): object.__setattr__(self, "_maxlength", max(0, int(v)))

    # ---- MultiLine and ScrollBars --------------------------------------------------------------
    # MultiLine off is 1.0.3's one-line Entry, untouched. On, the box is a Tk Text widget (in a
    # frame when it has scroll bars). ScrollBars: 0 none, 1 horizontal, 2 vertical, 3 both;
    # without a horizontal bar long lines wrap at words, as in VB.
    def get_MultiLine(self): return getattr(self, "_multiline", False)

    def set_MultiLine(self, v):
        v = as_flag(v)
        if v == self.get_MultiLine():
            return
        keep = {"text": self.get_Text(), "locked": self.get_Locked(), "enabled": self.get_Enabled(),
                "bg": self.widget.cget("bg"), "fg": self.widget.cget("fg"),
                "password": self.get_PasswordChar()}
        old_outer = getattr(self, "_outer", None)
        self.widget.destroy()
        if old_outer is not None:
            old_outer.destroy()
        object.__setattr__(self, "_outer", None)
        object.__setattr__(self, "_multiline", v)
        object.__setattr__(self, "_suppress", True)
        if v:
            object.__setattr__(self, "widget", self._make_text())
        else:
            w = tk.Entry(self._form.root, textvariable=self._var)
            self._bind_keys(w)
            object.__setattr__(self, "widget", w)
        object.__setattr__(self, "_suppress", False)
        self.widget.configure(bg=keep["bg"], fg=keep["fg"])
        self._bind_focus()
        self._apply_font()
        tip = getattr(self, "_tooltip", None)
        if tip is not None:
            object.__setattr__(self, "_tooltip", _ToolTip(self.tip_widget(), tip.text))
        object.__setattr__(self, "_suppress", True)
        self.set_Text(keep["text"]) if v else self._var.set(keep["text"])
        object.__setattr__(self, "_suppress", False)
        self.set_PasswordChar(keep["password"])
        self.set_Locked(keep["locked"])
        self.set_Enabled(keep["enabled"])
        self._place()

    def _make_text(self):
        bars = getattr(self, "_scrollbars", 0)
        parent = self._form.root
        outer = None
        if bars:
            outer = tk.Frame(parent, borderwidth=0, highlightthickness=0)
            outer.grid_rowconfigure(0, weight=1)
            outer.grid_columnconfigure(0, weight=1)
            parent = outer
        w = tk.Text(parent, wrap="none" if bars in (1, 3) else "word", undo=True,
                    width=1, height=1, relief="sunken", borderwidth=1)
        if outer is not None:
            w.grid(row=0, column=0, sticky="nsew")
            if bars in (2, 3):
                sb = tk.Scrollbar(outer, orient="vertical", command=w.yview)
                sb.grid(row=0, column=1, sticky="ns")
                w.configure(yscrollcommand=sb.set)
            if bars in (1, 3):
                sb = tk.Scrollbar(outer, orient="horizontal", command=w.xview)
                sb.grid(row=1, column=0, sticky="ew")
                w.configure(xscrollcommand=sb.set)
        object.__setattr__(self, "_outer", outer)

        def modified(e):
            if w.edit_modified():
                w.edit_modified(False)
                if not self._suppress:
                    self.fire("Change")
        w.bind("<<Modified>>", modified)
        self._bind_keys(w)
        return w

    def get_ScrollBars(self): return getattr(self, "_scrollbars", 0)

    def set_ScrollBars(self, v):
        v = int(v)
        if v not in (0, 1, 2, 3):
            raise ValueError("ScrollBars: 0 none, 1 horizontal, 2 vertical or 3 both")
        if v == self.get_ScrollBars():
            return
        object.__setattr__(self, "_scrollbars", v)
        if self.get_MultiLine():                         # rebuild the box with the new bars
            object.__setattr__(self, "_multiline", True)
            self.set_MultiLine(False)
            self.set_MultiLine(True)

    def _place(self):
        outer = getattr(self, "_outer", None)
        if outer is None:
            return Control._place(self)
        if self._visible and not getattr(self, "_tab_hidden", False):
            g = self._geom
            outer.place(x=g["x"], y=g["y"], width=g["width"], height=g["height"])
            outer.lift()
        else:
            outer.place_forget()

    def tip_widget(self):
        return self.widget

    def destroy(self):
        outer = getattr(self, "_outer", None)
        self.widget.destroy()
        if outer is not None:
            outer.destroy()

    def m_Clear(self): self.set_Text("") if self.get_MultiLine() else self._var.set("")


class CheckBox(PictureMixin, ColorMixin, Control):
    TYPE = "CheckBox"
    EVENTS = ("Click",)

    def create(self, parent):
        object.__setattr__(self, "_var", tk.IntVar(parent, 0))
        return tk.Checkbutton(parent, text=self.Name, variable=self._var, anchor="w",
                              command=lambda: self.fire("Click"))

    def get_Caption(self): return self.widget.cget("text")
    def set_Caption(self, v): self.widget.configure(text=str(v))

    def get_Value(self): return self._var.get()            # 0 / 1, like vbUnchecked/vbChecked
    def set_Value(self, v):
        v = 1 if as_flag(v) else 0
        if v != self._var.get():
            self._var.set(v)
            self.fire("Click")                               # VB fires Click on code changes


class OptionButton(PictureMixin, ColorMixin, Control):
    """Radio button. Buttons sharing a Group are mutually exclusive."""
    TYPE = "OptionButton"
    EVENTS = ("Click",)
    PERSIST_ORDER = ("Group",)

    def create(self, parent):
        object.__setattr__(self, "_group", "default")
        var = self._form._option_group("default")
        return tk.Radiobutton(parent, text=self.Name, variable=var, value=self.Name,
                              anchor="w", command=lambda: self.fire("Click"))

    def get_Caption(self): return self.widget.cget("text")
    def set_Caption(self, v): self.widget.configure(text=str(v))

    def persist(self):
        props = super().persist()
        if getattr(self, "_auto_group", False):      # group came from its Frame: not saved
            props["Group"] = "default"
        return props

    def get_Group(self): return self._group
    def set_Group(self, v):
        was_on = self.get_Value()
        old = self._form._option_group(self._group)
        object.__setattr__(self, "_auto_group", False)
        object.__setattr__(self, "_group", str(v))
        new = self._form._option_group(str(v))
        self.widget.configure(variable=new)
        if was_on:                                   # the selection moves with the button
            old.set("")
            new.set(self.Name)

    def get_Value(self): return self._form._option_group(self._group).get() == self.Name
    def set_Value(self, v):
        v = as_flag(v)
        if v and not getattr(self._form, "_loaded", True):   # the designer's host has no _loaded
            # while loading, every button is still in "default", so a later one would take this
            # one's selection; auto_option_groups sets it again once each is in its frame's group
            object.__setattr__(self, "_saved_on", True)
        if v and not self.get_Value():
            self._form._option_group(self._group).set(self.Name)
            self.fire("Click")


class _Selected(list):
    """ListBox.Selected: read it like VB's List1.Selected(i), set it with
    f.List1.Selected[i] = True (MultiSelect boxes)."""
    def __init__(self, box):
        sel = set(box.widget.curselection())
        super().__init__(i in sel for i in range(box.widget.size()))
        self._box = box

    def __setitem__(self, i, v):
        w = self._box.widget
        i = int(i)
        if not 0 <= i < w.size():
            raise IndexError(f"{self._box.Name}.Selected({i}): no item {i}")
        if as_flag(v):
            if self._box.get_MultiSelect() == 0:
                w.selection_clear(0, "end")
            w.selection_set(i)
        else:
            w.selection_clear(i)
        super().__setitem__(i, bool(as_flag(v)))
        self._box.fire("Click")


def _sort_key(s):
    return str(s).lower()                                # VB sorts without regard to case


class ListBox(ColorMixin, Control):
    TYPE = "ListBox"
    EVENTS = ("Click", "DblClick")
    DEFAULT_SIZE = (120, 100)
    PERSIST_ORDER = ("Sorted", "MultiSelect", "List")

    def create(self, parent):
        object.__setattr__(self, "_raw", [])            # the items as code sees them (tabs kept)
        object.__setattr__(self, "_newindex", -1)
        w = tk.Listbox(parent, exportselection=False)
        w.bind("<<ListboxSelect>>", lambda e: self.fire("Click"))
        w.bind("<Double-Button-1>", lambda e: self.fire("DblClick"))
        return w

    def _shown(self, s):
        return expand_tabs(s, self._tkfont) if "\t" in s else s

    def _apply_font(self):
        super()._apply_font()
        if any("\t" in x for x in getattr(self, "_raw", [])):   # tab stops follow the font
            sel = self.widget.curselection()
            self._redraw()
            for i in sel:
                self.widget.selection_set(i)

    def _redraw(self):
        self.widget.delete(0, "end")
        for x in self._raw:
            self.widget.insert("end", self._shown(x))

    def get_List(self): return list(self._raw)
    def set_List(self, items):
        self._raw[:] = [str(i) for i in items]
        if self.get_Sorted():
            self._raw.sort(key=_sort_key)
        self._redraw()

    def get_ListCount(self): return len(self._raw)

    def get_ListIndex(self):
        sel = self.widget.curselection()
        return sel[0] if sel else -1
    def set_ListIndex(self, i):
        i = int(i)
        self.widget.selection_clear(0, "end")
        if 0 <= i < self.widget.size():
            self.widget.selection_set(i)
            self.widget.see(i)
            self.fire("Click")

    def get_Text(self):
        i = self.get_ListIndex()
        return self._raw[i] if i >= 0 else ""

    def m_AddItem(self, item, index=None):
        item = str(item)
        if self.get_Sorted():
            keys = [_sort_key(x) for x in self._raw]
            import bisect
            i = bisect.bisect_right(keys, _sort_key(item))
        elif index is None:
            i = len(self._raw)
        else:
            i = max(0, min(int(index), len(self._raw)))
        self._raw.insert(i, item)
        self.widget.insert(i, self._shown(item))
        object.__setattr__(self, "_newindex", i)

    def m_RemoveItem(self, index):
        i = int(index)
        self.widget.delete(i)
        del self._raw[i]

    def m_Clear(self):
        self.widget.delete(0, "end")
        self._raw.clear()
        object.__setattr__(self, "_newindex", -1)

    # 1.0.4: Sorted, NewIndex, MultiSelect, Selected (VB's names and numbers)
    def get_Sorted(self): return getattr(self, "_sorted", False)
    def set_Sorted(self, v):
        object.__setattr__(self, "_sorted", as_flag(v))
        if self.get_Sorted() and self._raw != sorted(self._raw, key=_sort_key):
            self.set_List(self._raw)

    def get_NewIndex(self):
        """Where the last AddItem put its item (useful with Sorted), -1 before any."""
        return self._newindex

    def get_MultiSelect(self): return getattr(self, "_multiselect", 0)
    def set_MultiSelect(self, v):
        v = int(v)
        if v not in (0, 1, 2):
            raise ValueError("MultiSelect: 0 none, 1 simple or 2 extended")
        object.__setattr__(self, "_multiselect", v)
        self.widget.configure(selectmode={0: "browse", 1: "multiple", 2: "extended"}[v])

    def get_Selected(self): return _Selected(self)

    def get_SelCount(self): return len(self.widget.curselection())


class ComboBox(Control):
    TYPE = "ComboBox"
    EVENTS = ("Click", "Change")
    PERSIST_ORDER = ("Sorted", "List")

    def create(self, parent):
        object.__setattr__(self, "_var", tk.StringVar(parent, ""))
        object.__setattr__(self, "_newindex", -1)
        w = ttk.Combobox(parent, textvariable=self._var)
        w.bind("<<ComboboxSelected>>", lambda e: self.fire("Click"))
        w.bind("<KeyRelease>", lambda e: self.fire("Change"))
        return w

    def get_Enabled(self): return not self.widget.instate(["disabled"])
    def set_Enabled(self, v): self.widget.state(["!disabled"] if as_flag(v) else ["disabled"])

    def get_List(self): return list(self.widget.cget("values"))
    def set_List(self, items):
        items = [str(i) for i in items]
        if self.get_Sorted():
            items.sort(key=_sort_key)
        self.widget.configure(values=items)
    def get_ListCount(self): return len(self.get_List())

    def get_ListIndex(self): return self.widget.current()
    def set_ListIndex(self, i):
        self.widget.current(int(i)); self.fire("Click")

    def get_Text(self): return self._var.get()
    def set_Text(self, v): self._var.set(str(v))

    def m_AddItem(self, item):
        items = self.get_List()
        item = str(item)
        if self.get_Sorted():
            import bisect
            i = bisect.bisect_right([_sort_key(x) for x in items], _sort_key(item))
        else:
            i = len(items)
        items.insert(i, item)
        self.widget.configure(values=items)
        object.__setattr__(self, "_newindex", i)

    def m_Clear(self):
        self.widget.configure(values=[]); self._var.set("")
        object.__setattr__(self, "_newindex", -1)

    def get_Sorted(self): return getattr(self, "_sorted", False)
    def set_Sorted(self, v):
        object.__setattr__(self, "_sorted", as_flag(v))
        if self.get_Sorted():
            self.set_List(self.get_List())

    def get_NewIndex(self): return self._newindex


class Shape(Control):
    """Rectangle or oval, handy as an indicator lamp. Shape = 'Rectangle' | 'Oval'."""
    TYPE = "Shape"
    EVENTS = ("Click",)
    DEFAULT_SIZE = (30, 30)

    def create(self, parent):
        object.__setattr__(self, "_shape", "Oval")
        object.__setattr__(self, "_fill", "gray")
        object.__setattr__(self, "_border", "black")
        c = tk.Canvas(parent, highlightthickness=0, bg=self._form.root.cget("bg"))
        c.bind("<Configure>", lambda e: self._draw())
        c.bind("<Button-1>", lambda e: self.fire("Click"))
        return c

    def _draw(self):
        c = self.widget
        c.delete("all")
        w, h = self._geom["width"], self._geom["height"]
        draw = c.create_oval if self._shape == "Oval" else c.create_rectangle
        draw(1, 1, w - 2, h - 2, fill=self._fill, outline=self._border, width=2)

    def _place(self):
        super()._place()
        self._draw()

    def get_Enabled(self): return True
    def set_Enabled(self, v): pass

    def get_Shape(self): return self._shape
    def set_Shape(self, v): object.__setattr__(self, "_shape", v); self._draw()
    def get_FillColor(self): return self._fill
    def set_FillColor(self, v): object.__setattr__(self, "_fill", v); self._draw()
    def get_BorderColor(self): return self._border
    def set_BorderColor(self, v): object.__setattr__(self, "_border", v); self._draw()


class ProgressBar(Control):
    TYPE = "ProgressBar"
    EVENTS = ()
    DEFAULT_SIZE = (150, 20)
    PERSIST_ORDER = ("Max",)

    def create(self, parent):
        return ttk.Progressbar(parent, maximum=100, value=0)

    def get_Enabled(self): return True
    def set_Enabled(self, v): pass

    def get_Max(self): return float(self.widget.cget("maximum"))
    def set_Max(self, v): self.widget.configure(maximum=float(v))
    def get_Value(self): return float(self.widget.cget("value"))
    def set_Value(self, v): self.widget.configure(value=max(0.0, min(float(v), self.get_Max())))


class Container(ColorMixin, Control):
    """Base for controls that hold others by geometry (Frame, TabStrip). Controls drawn
    inside the rectangle belong to it: they move with it in the designer, are hidden or
    disabled with it at run time, and OptionButtons inside it form their own group."""
    TYPE = "Container"

    def _place(self):
        super()._place()
        stack_containers(self._form)               # always behind what's drawn on it

    def contents(self, deep=True):
        """Names of the visual controls inside this rectangle (nested containers' too).
        TabStrip pages overlap, so a Frame only holds controls on its own TabPage."""
        x, y, w, h = self.get_Left(), self.get_Top(), self.get_Width(), self.get_Height()
        page = None if self.TYPE == "TabStrip" else self.get_TabPage()
        out = []
        for n, o in self._form.objects.items():
            if o is self or not hasattr(o, "widget") or not hasattr(o, "get_Left"):
                continue
            if page is not None and o.get_TabPage() != page:
                continue
            ox, oy = o.get_Left(), o.get_Top()
            if x <= ox and y <= oy and ox + o.get_Width() <= x + w and oy + o.get_Height() <= y + h:
                out.append(n)
        return out

    def set_TabPage(self, v):
        if getattr(self._form, "_loaded", False) and getattr(self, "_built", False):
            self.to_page(v)                                # run time: the contents come along
        else:                                              # loading: each control has its own
            object.__setattr__(self, "_tabpage", max(0, int(v)))

    def to_page(self, v):
        """Move to another TabStrip page, taking the contents along."""
        inside = self.contents()
        object.__setattr__(self, "_tabpage", max(0, int(v)))
        for n in inside:
            o = self._form.objects[n]
            if isinstance(o, Container):
                o.to_page(v)
            else:
                object.__setattr__(o, "_tabpage", max(0, int(v)))
        if getattr(self._form, "_loaded", False):
            apply_tabs(self._form)

    def set_Visible(self, v):
        Control.set_Visible(self, v)
        if getattr(self._form, "_loaded", False):          # run time: VB hides the contents too
            for n in self.contents():
                self._form.objects[n].set("Visible", v)

    def get_Enabled(self): return getattr(self, "_enabled", True)

    def _show_enabled(self, v):
        pass

    def set_Enabled(self, v):
        v = as_flag(v)
        if v != self.get_Enabled():
            self._show_enabled(v)
        object.__setattr__(self, "_enabled", v)
        if getattr(self._form, "_loaded", False):
            for n in self.contents():
                try:
                    self._form.objects[n].set("Enabled", v)
                except Exception:
                    pass


class Frame(Container):
    """A captioned box that groups controls, like VB's Frame."""
    TYPE = "Frame"
    EVENTS = ("Click",)
    DEFAULT_SIZE = (200, 120)

    def create(self, parent):
        w = tk.LabelFrame(parent, text=self.Name, padx=4, pady=2)
        w.bind("<Button-1>", lambda e: self.fire("Click"))
        return w

    def get_Caption(self): return self.widget.cget("text")
    def set_Caption(self, v): self.widget.configure(text=str(v))

    def _show_enabled(self, v):                  # a LabelFrame has no state: gray the caption
        if not v:
            object.__setattr__(self, "_fg_was", self.widget.cget("fg"))
        self.widget.configure(fg=getattr(self, "_fg_was", "black") if v else "gray55")


def frame_of(form, name):
    """The innermost container (Frame or TabStrip) holding control `name`, or None."""
    best = None
    for o in form.objects.values():
        if isinstance(o, Container) and name in o.contents():
            if best is None or o.get_Width() * o.get_Height() < best.get_Width() * best.get_Height():
                best = o
    return best


def auto_option_groups(form):
    """OptionButtons left in the 'default' group take their frame's name as group,
    so each frame (or each page of a TabStrip) is its own set of choices, as in VB."""
    for n, o in form.objects.items():
        if o.TYPE == "OptionButton" and (o.get_Group() == "default" or getattr(o, "_auto_group", False)):
            fr = frame_of(form, n)
            if fr is not None:
                g = fr.Name if fr.TYPE != "TabStrip" else f"{fr.Name}.{o.get_TabPage()}"
                o.set_Group(g)
                object.__setattr__(o, "_auto_group", True)     # not saved back to the file
            elif getattr(o, "_auto_group", False):            # moved out of its frame
                o.set_Group("default")
    for o in form.objects.values():                          # saved "Value": true, now in its group
        if o.TYPE == "OptionButton" and getattr(o, "_saved_on", False):
            object.__setattr__(o, "_saved_on", False)
            form._option_group(o.get_Group()).set(o.Name)


def apply_tabs(form):
    """Show only the controls on each TabStrip's current page. A control's page is
    decided by its innermost container: on a TabStrip it is its own TabPage; inside a
    Frame it follows the Frame. Cheap enough to run after any layout change."""
    memo = {}

    def hidden(n, depth=0):
        if n in memo:
            return memo[n]
        memo[n] = False                                  # guards against cycles
        c = frame_of(form, n)
        h = False
        if c is not None and depth < 20:
            if c.TYPE == "TabStrip":
                h = form.objects[n].get_TabPage() != c.get_Tab()
            h = h or hidden(c.Name, depth + 1)
        memo[n] = h
        return h

    for n, o in list(form.objects.items()):
        if not hasattr(o, "widget") or not hasattr(o, "get_Left"):
            continue
        h = hidden(n)
        if h != getattr(o, "_tab_hidden", False):
            object.__setattr__(o, "_tab_hidden", h)
            o._place()


def stack_containers(form):
    """Containers go behind everything, bigger ones further back, so a Frame on a
    TabStrip sits above the strip and below its own contents."""
    conts = [o for o in form.objects.values() if isinstance(o, Container) and hasattr(o, "widget")]
    for o in sorted(conts, key=lambda c: c.get_Width() * c.get_Height()):
        try:
            tk.Misc.lower(o.widget)                # Misc: a Canvas's own lower() is tag_lower
        except tk.TclError:
            pass


class Timer(VBObject):
    """Invisible, like VB's Timer. Interval in ms; Interval 0 or Enabled False stops it."""
    TYPE = "Timer"
    EVENTS = ("Timer",)
    PERSIST_ORDER = ("Interval",)

    def __init__(self, form, name, spec):
        super().__init__(form, name, spec)
        object.__setattr__(self, "_interval", 1000)
        object.__setattr__(self, "_enabled", False)
        object.__setattr__(self, "_after", None)

    def _schedule(self):
        if self._after:
            self._form.root.after_cancel(self._after)
            object.__setattr__(self, "_after", None)
        if self._enabled and self._interval > 0:
            object.__setattr__(self, "_after", self._form.root.after(self._interval, self._tick))

    def _tick(self):
        object.__setattr__(self, "_after", None)
        self.fire("Timer")
        self._schedule()

    def destroy(self):
        object.__setattr__(self, "_enabled", False)
        self._schedule()

    def get_Interval(self): return self._interval
    def set_Interval(self, v): object.__setattr__(self, "_interval", int(v)); self._schedule()
    def get_Enabled(self): return self._enabled
    def set_Enabled(self, v): object.__setattr__(self, "_enabled", as_flag(v)); self._schedule()


CONTROL_TYPES = {cls.TYPE: cls for cls in
                 (Label, CommandButton, TextBox, CheckBox, OptionButton,
                  ListBox, ComboBox, Shape, ProgressBar, Frame, Timer)}


def register_control(cls):
    """Decorator for add-on control types (see mqtt.py)."""
    CONTROL_TYPES[cls.TYPE] = cls
    return cls


# --------------------------------------------------------------------------
# The Form
# --------------------------------------------------------------------------
class Form:
    """A window built from a JSON spec. Objects are reachable as form.Name."""

    EVENTS = ("Load", "Unload", "QueryUnload", "Resize", "KeyDown", "KeyUp", "LinkDown", "LinkUp")

    def __init__(self, spec, path=None, code=None, owner=None):
        self.__dict__["objects"] = {}
        self.path = path
        self.spec_name = spec.get("name", "Form1")
        self.spec_caption = spec.get("caption", self.spec_name)     # as designed: for messages
        self.code_file = spec.get("code")
        # The first form is the program's main window; forms opened with Show() are
        # child windows of it (one Tk, one event loop), as in VB.
        self.owner = owner
        self.main = owner.main if owner is not None else self
        self.forms = owner.forms if owner is not None else {}      # shared: name -> open Form
        self.forms[self.spec_name] = self
        self.root = tk.Tk() if owner is None else tk.Toplevel(owner.root)
        self._option_vars = {}
        self._queue = queue.Queue()
        self._gui_thread = threading.get_ident()
        self._events = deque(maxlen=2000)
        self._seq = 0
        self._cond = threading.Condition()
        self._closing = False
        self._loaded = False          # events are held until Form_Load
        self.mqtt_cfg = spec.get("mqtt")
        self.bus = None
        if self.mqtt_cfg:
            from .mqtt import Bus
            self.bus = Bus(self, self.mqtt_cfg)
        self.web_cfg = spec.get("web")
        self.web = None
        self.webhooks_cfg = spec.get("webhooks")
        from .linkwatch import LinkWatch
        self.linkwatch = LinkWatch(self, show=spec.get("linkBanner", True))
        self.hooks = None
        if self.webhooks_cfg is not None or any(
                "webhook" in o for o in spec.get("objects", {}).values()):
            from .webhooks import Webhooks
            self.hooks = Webhooks(self, self.webhooks_cfg)

        self.root.title(spec.get("caption", self.spec_name))
        from .util import set_window_icon
        set_window_icon(self.root)
        self.root.geometry(f'{spec.get("width", 400)}x{spec.get("height", 300)}')
        self._back_color = spec.get("backColor")      # saved again only if the form had one, or code set one
        if self._back_color:
            self.root.configure(bg=self._back_color)
        self.root.protocol("WM_DELETE_WINDOW", self.m_Unload)

        # code module (the "event procedures"), like a VB .frm code section
        self.code = code
        if self.code is None and self.code_file:
            base = os.path.dirname(os.path.abspath(path)) if path else os.getcwd()
            self.code = load_code(os.path.join(base, self.code_file))

        for name, ospec in spec.get("objects", {}).items():
            self._add(name, ospec)
            if reserved_name(name):
                print(f"[form] '{name}' is also a name the form itself uses, so f.{name} won't reach this "
                      f"control; use f[\"{name}\"] or rename it in the designer")
        auto_option_groups(self)
        if spec.get("menu"):
            from . import menus
            menus.install(self, spec["menu"])
        apply_tabs(self)
        stack_containers(self)                     # frames stay behind their contents
        self._watch_keys()
        self._last_size = None
        self.root.bind("<Configure>", self._on_configure, add="+")

        self._pump_after = self.root.after(20, self._pump)
        self._load_after = self.root.after(0, self._load)

    def start_web(self, cfg=None):
        """Serve the phone view (see webview.py). Returns the WebView, or None on error."""
        from .webview import WebView
        try:
            self.web = WebView(self, cfg if cfg is not None else (self.web_cfg or {})).start()
        except OSError as e:
            print(f"[web] couldn't start the phone view: {e}")
            self.web = None
            return None
        how = "PIN " + self.web.pin + (" (made up for this run: set one with \"pin\")" if self.web.pin_was_generated else "")
        print(f"[web] phone view: {'  '.join(self.web.urls())}   {how}")
        return self.web

    def _load(self):
        self._load_after = None
        self._loaded = True
        if self.web_cfg is not None and self.web is None and self.owner is None:
            self.start_web()
        if self.bus:
            self.bus.start()
        if self.hooks:
            self.hooks.start()
        for o in list(self.objects.values()):
            o.on_form_loaded()
        self.fire("Form", "Load")
        self.fire_new("Form", "Resize", only_if_wanted=True)     # VB: Load, then Resize
        self.linkwatch.start()

    # ---- form.Label1 style access -------------------------------------------
    def __getattr__(self, name):
        objs = self.__dict__.get("objects", {})
        if name in objs:
            return objs[name]
        if any(split_name(n)[0] == name and split_name(n)[1] is not None for n in objs):
            return ControlArray(self, name)
        cls = type(self)
        if hasattr(cls, "get_" + name):
            return getattr(cls, "get_" + name)(self)
        if hasattr(cls, "m_" + name):
            return lambda *a, **k: getattr(cls, "m_" + name)(self, *a, **k)
        raise AttributeError(f"Form has no object or member '{name}'")

    def __setattr__(self, name, value):
        if hasattr(type(self), "set_" + name):
            getattr(type(self), "set_" + name)(self, value)
        else:
            self.__dict__[name] = value

    def __getitem__(self, name):
        return self.obj(name)

    def obj(self, name):
        if name in ("Form", "Me"):
            return self
        try:
            return self.objects[name]
        except KeyError:
            raise KeyError(f"No object named '{name}'. Objects: {', '.join(self.objects) or 'none'}")

    # ---- form properties / methods (so 'Form' is addressable like any object)
    Name = "Form"
    TYPE = "Form"
    property_names = classmethod(VBObject.property_names.__func__)
    method_names = classmethod(VBObject.method_names.__func__)
    get = VBObject.get
    set = VBObject.set
    call = VBObject.call

    def snapshot(self):
        """Properties as plain values: other forms are given by name (for MCP and JSON)."""
        props = VBObject.snapshot(self)
        for k, v in list(props.items()):
            if isinstance(v, Form):
                props[k] = v.spec_name
            elif isinstance(v, dict) and all(isinstance(x, Form) for x in v.values()):
                props[k] = sorted(v)
            elif v is None and k == "Owner":
                props[k] = None
        return props

    def get_Type(self): return "Form"
    def get_Caption(self): return self.root.title()
    def set_Caption(self, v): self.root.title(str(v))
    def get_Width(self): return self.root.winfo_width()
    def set_Width(self, v): self.root.geometry(f"{int(v)}x{self.root.winfo_height()}")
    def get_Height(self): return self.root.winfo_height()
    def set_Height(self, v): self.root.geometry(f"{self.root.winfo_width()}x{int(v)}")
    def get_BackColor(self): return str(self.root.cget("bg"))
    def set_BackColor(self, v):
        self.root.configure(bg=v)
        self._back_color = str(v)
    def get_LinkBanner(self): return self.linkwatch.show
    def set_LinkBanner(self, v):
        self.linkwatch.show = as_flag(v)
        self.linkwatch.draw()
    def get_LinksDown(self): return self.linkwatch.links_down()

    # ---- 1.0.4: position, WindowState, Enabled, MousePointer (VB's names and numbers) -------
    def _xy(self):
        self.root.update_idletasks()                     # a position just set isn't applied yet
        m = re.search(r"([+-]-?\d+)([+-]-?\d+)$", self.root.geometry())
        return (int(m.group(1)), int(m.group(2))) if m else (self.root.winfo_x(), self.root.winfo_y())

    def get_Left(self): return self._xy()[0]
    def set_Left(self, v): self.root.geometry(f"+{int(v)}+{self._xy()[1]}")
    def get_Top(self): return self._xy()[1]
    def set_Top(self, v): self.root.geometry(f"+{self._xy()[0]}+{int(v)}")

    def get_WindowState(self):
        """0 normal, 1 minimized, 2 maximized."""
        st = str(self.root.state())
        if st == "iconic":
            return 1
        if st == "zoomed":
            return 2
        try:
            if as_flag(self.root.attributes("-zoomed")):
                return 2
        except tk.TclError:
            pass
        return 0

    def set_WindowState(self, v):
        v = int(v)
        if v not in (0, 1, 2):
            raise ValueError("WindowState: 0 normal, 1 minimized or 2 maximized")
        if v == 1:
            self.root.iconify()
            return
        self.root.deiconify()
        try:
            self.root.state("zoomed" if v == 2 else "normal")
        except tk.TclError:                              # X11: no "zoomed" state
            self.root.attributes("-zoomed", v == 2)

    def get_Enabled(self):
        try:
            return not as_flag(self.root.tk.call("tk", "busy", "status", self.root))
        except tk.TclError:
            return True

    def set_Enabled(self, v):
        """False ignores the mouse and keyboard on the whole form, as in VB."""
        try:
            if as_flag(v):
                self.root.tk.call("tk", "busy", "forget", self.root)
            else:
                self.root.tk.call("tk", "busy", "hold", self.root, "-cursor", "")
        except tk.TclError:
            pass

    def get_MousePointer(self): return getattr(self, "_mousepointer", 0)

    def set_MousePointer(self, v):
        """VB's numbers: 0 default, 1 arrow, 2 cross, 3 I-beam, 11 hourglass, 14 arrow and
        question, 15 size all... The controls show it too unless they have their own."""
        v = int(v)
        if v not in MOUSE_POINTERS:
            raise ValueError("MousePointer: 0 to 15 (VB's numbers; 11 is the hourglass)")
        self.__dict__["_mousepointer"] = v
        self.root.configure(cursor=MOUSE_POINTERS[v])

    # ---- 1.0.4: Resize, KeyDown/KeyUp, Default and Cancel buttons -----------------------------
    def _on_configure(self, e):
        if e.widget is not self.root:
            return
        size = (e.width, e.height)
        if size != self._last_size:
            self._last_size = size
            self.fire_new("Form", "Resize", only_if_wanted=True)

    def _watch_keys(self):
        if self.__dict__.get("_keys_watched"):
            return
        self.__dict__["_keys_watched"] = True
        self.root.bind("<KeyPress>", self._form_key, add="+")
        self.root.bind("<KeyRelease>", lambda e: self.fire_new("Form", "KeyUp", vb_key_code(e),
                                                            vb_shift(e), only_if_wanted=True),
                       add="+")

    def _button(self, flag):
        for o in self.objects.values():
            if isinstance(o, CommandButton) and getattr(o, flag, False):
                return o
        return None

    def _form_key(self, e):
        self.fire_new("Form", "KeyDown", vb_key_code(e), vb_shift(e), only_if_wanted=True)
        if e.keysym in ("Return", "KP_Enter"):
            b = self._button("_default")
            w = e.widget
            if b is None or isinstance(w, (tk.Text, tk.Button)):
                return None                              # Enter belongs to that control
            target = b
        elif e.keysym == "Escape":
            target = self._button("_cancel")
            if target is None:
                return None
        else:
            return None
        if target.on_screen() and target.get_Enabled():
            target.m_Click()
            return "break"
        return None

    # ---- several forms (VB's Show / Hide / Forms) ------------------------------------
    def get_Forms(self):
        """The open forms, by name: f.Forms["Settings"].txtValue.Text"""
        return dict(self.forms)

    def get_Owner(self):
        """The form that showed this one (None for the main form)."""
        return self.owner

    def get_Main(self):
        return self.main

    def get_AppPath(self):
        """VB's App.Path: the folder for files the panel keeps (settings, logs). The form
        file's folder normally; the program's own folder in a Make EXE build, never the
        temporary folder it unpacks into. The Data control keeps its database here too."""
        from .util import data_dir
        return data_dir(self.path)

    def _find_form_file(self, name):
        base = os.path.dirname(os.path.abspath(self.path)) if self.path else os.getcwd()
        cands = [name] if name.lower().endswith(".json") else [name + ".json", name]
        for c in cands:
            p = c if os.path.isabs(c) else os.path.join(base, c)
            if os.path.isfile(p):
                return p
        for fn in sorted(os.listdir(base)):                  # by the form's name inside the file
            if fn.lower().endswith(".json"):
                try:
                    with open(os.path.join(base, fn), encoding="utf-8-sig") as fh:
                        if json.load(fh).get("name") == name:
                            return os.path.join(base, fn)
                except (OSError, ValueError):
                    continue
        raise FileNotFoundError(f"No form '{name}' in {base} (looked for {name}.json and form names)")

    def m_Show(self, name=None, modal=False):
        """f.Show("Settings") opens another form (Settings.json beside this one) and
        returns it; already open, it's brought to the front. modal=True waits until
        it's closed, like VB's vbModal. f.Show() with no name shows this form again."""
        if name is None:
            self.root.deiconify()
            self.root.lift()
            return self
        other = self.forms.get(name)
        if other is None or other._closing:
            path = self._find_form_file(name)
            with open(path, encoding="utf-8-sig") as fh:
                spec = json.load(fh)
            if spec.get("name", "Form1") in self.forms and not self.forms[spec.get("name", "Form1")]._closing:
                other = self.forms[spec.get("name", "Form1")]
            else:
                other = Form(spec, path=path, owner=self)
                other._center_over(self)
                if other._load_after:                   # as in VB: Form_Load has run when Show returns
                    other.root.after_cancel(other._load_after)
                    other._load()
        other.root.deiconify()
        other.root.lift()
        if modal:
            other.root.transient(self.root)
            other.root.update_idletasks()
            try:
                other.root.grab_set()
            except tk.TclError:
                pass
            self.root.wait_window(other.root)       # this procedure carries on when it closes
        return other

    def m_Hide(self):
        """Hide the window without unloading it (Show brings it back as it was)."""
        self.root.withdraw()

    def _center_over(self, other):
        try:
            other.root.update_idletasks()
            w = self.root.winfo_reqwidth() if self.root.winfo_width() < 2 else self.root.winfo_width()
            g = self.root.geometry().split("+")[0]
            w, h = (int(x) for x in g.split("x"))
            x = other.root.winfo_rootx() + (other.root.winfo_width() - w) // 2
            y = other.root.winfo_rooty() + (other.root.winfo_height() - h) // 3
            self.root.geometry(f"{w}x{h}+{max(0, x)}+{max(0, y)}")
        except (tk.TclError, ValueError):
            pass

    def m_MsgBox(self, prompt, title=None):
        messagebox.showinfo(title or self.get_Caption(), str(prompt), parent=self.root)

    def m_Unload(self):
        if self._closing:
            return
        if self.fire_new("Form", "QueryUnload", only_if_wanted=True) is True:
            return                                  # Form_QueryUnload returned True: stay open
        if self.main is self:                       # closing the main form closes the rest
            for other in list(self.forms.values()):
                if other is not self:
                    other.m_Unload()
        self._closing = True
        self.linkwatch.stop()
        if self.fire("Form", "Unload") is True:     # Form_Unload returned True: stay open
            self._closing = False
            self.linkwatch.start()
            return
        if self.web:
            threading.Thread(target=self.web.stop, daemon=True).start()
        if self.forms.get(self.spec_name) is self:
            del self.forms[self.spec_name]
        for o in self.objects.values():
            o.destroy()
        if self.bus:
            self.bus.stop()
        if self.hooks:
            self.hooks.stop()
        for aid in (self._pump_after, self._load_after):
            if aid:
                try:
                    self.root.after_cancel(aid)
                except tk.TclError:
                    pass
        self.root.after(10, self._destroy_root)

    def _destroy_root(self):
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        # Free the form's Tk objects (fonts, variables) here, on the GUI thread. Left to chance,
        # Python's cycle collector can run on a background thread (SNMP, MQTT, Modbus) and
        # touching Tk from there can hang or crash.
        gc.collect()

    # ---- objects -------------------------------------------------------------
    def _option_group(self, group):
        if group not in self._option_vars:
            self._option_vars[group] = tk.StringVar(self.root, "")
        return self._option_vars[group]

    def _add(self, name, ospec):
        if name in self.objects or name in ("Form", "Me"):
            raise ValueError(f"Object '{name}' already exists")
        if not valid_object_name(name):
            raise ValueError(f"'{name}' is not a valid object name (letters, digits and _, "
                             "or an array element like Lamp(3))")
        base, idx = split_name(name)
        if idx is None and any(split_name(n)[0] == name and split_name(n)[1] is not None for n in self.objects):
            raise ValueError(f"'{name}' is a control array here; name this one {name}(n)")
        if idx is not None and base in self.objects:
            raise ValueError(f"There's already a single control called {base}; "
                             f"rename it {base}(0) to make an array")
        typ = ospec.get("type")
        cls = CONTROL_TYPES.get(typ)
        if cls is None:
            why = missing_type_message(typ)
            raise ValueError(f"{name}: {why}" if why else
                             f"Unknown type '{typ}'. Types: {', '.join(CONTROL_TYPES)}")
        o = cls(self, name, ospec)
        self.objects[name] = o
        props = {k: v for k, v in ospec.items() if k not in ("type", "bind", "subscribe", "publish", "webhook")}
        order = list(cls.PERSIST_ORDER)
        for k in sorted(props, key=lambda p: (p not in order, order.index(p) if p in order else 0)):
            o.set(k, props[k])
        object.__setattr__(o, "_built", True)
        if self._loaded and hasattr(o, "widget"):     # added at run time: page and stacking
            apply_tabs(self)
            stack_containers(self)
        if self.bus and o._bind:
            self.bus.register(o)
        if o._webhook and self.hooks is None:
            from .webhooks import Webhooks
            self.hooks = Webhooks(self, self.webhooks_cfg)
        if self._loaded:
            o.on_form_loaded()
        return o

    def add_object(self, name, type, properties=None):
        if reserved_name(name):
            raise ValueError(f"'{name}' is a name the form itself uses (f.{name} would mean the form's, "
                             "not your control). Choose another, e.g. with a prefix like web1 or tmrMain")
        return self._add(name, {"type": type, **(properties or {})})

    def remove_object(self, name):
        o = self.obj(name)
        if self.bus:
            self.bus.unregister(name)
        o.destroy()
        del self.objects[name]

    def to_spec(self):
        return {
            "name": self.spec_name,
            "caption": self.get_Caption(),
            "width": self.get_Width(),
            "height": self.get_Height(),
            **({"backColor": self._back_color} if self._back_color else {}),
            **({"code": self.code_file} if self.code_file else {}),
            **({"mqtt": self.mqtt_cfg} if self.mqtt_cfg else {}),
            **({"webhooks": self.webhooks_cfg} if self.webhooks_cfg is not None else {}),
            **({"web": self.web_cfg} if self.web_cfg is not None else {}),
            **({"linkBanner": False} if not self.linkwatch.show else {}),
            **({"menu": self._menu_spec()} if getattr(self, "_menu_top", None) else {}),
            "objects": {n: {"type": o.TYPE, **o.persist(),
                            **({o._bind_key: o._bind} if o._bind else {}),
                            **({"publish": o._publish} if o._publish else {}),
                            **({"webhook": o._webhook} if o._webhook else {})}
                        for n, o in self.objects.items() if o.TYPE != "Menu"},
        }

    def _menu_spec(self):
        from . import menus
        return menus.to_spec(self)

    def save(self, path=None):
        path = path or self.path
        if not path:
            raise ValueError("No path given and form was not loaded from a file")
        spec = self.to_spec()
        if self.code_file and not os.path.isabs(self.code_file) and self.path:
            # keep the code module findable when saving to a different folder
            code_abs = os.path.join(os.path.dirname(os.path.abspath(self.path)), self.code_file)
            try:
                spec["code"] = os.path.relpath(code_abs, os.path.dirname(os.path.abspath(path)))
            except ValueError:             # Windows: different drive, no relative path exists
                spec["code"] = code_abs
            spec["code"] = spec["code"].replace(os.sep, "/")
        with open(path, "w", encoding="utf-8") as f:   # forms are always UTF-8
            json.dump(spec, f, indent=2, ensure_ascii=False)
        return os.path.abspath(path)

    def describe(self):
        def handlers_for(name, events):
            base = split_name(name)[0]
            return [e for e in events if self.code and hasattr(self.code, f"{base}_{e}")]
        out = {
            "Form": {"type": "Form", "properties": self.snapshot(),
                     "methods": self.method_names(), "events": list(self.EVENTS),
                     "handlers": handlers_for("Form", self.EVENTS)},
        }
        for n, o in self.objects.items():
            out[n] = {"type": o.TYPE, "properties": o.snapshot(),
                      "methods": o.method_names(), "events": list(o.EVENTS),
                      "handlers": handlers_for(n, o.EVENTS)}
        return out

    # ---- events ----------------------------------------------------------------
    def _takes(self, obj, event, nargs):
        """Is there a procedure for this event that takes nargs arguments (f included,
        plus the index for an array element)?"""
        base, index = split_name(obj)
        h = getattr(self.code, f"{base}_{event}", None) if self.code is not None else None
        if h is None:
            return False
        try:
            ps = list(inspect.signature(h).parameters.values())
        except (TypeError, ValueError):
            return False
        if any(p.kind == p.VAR_POSITIONAL for p in ps):
            return False                                 # *args: 1.0.3 style, leave it alone
        return len(ps) >= nargs + (index is not None)

    def wanted(self, obj, event):
        """Does anything listen for this event: a procedure, a publish or a webhook?"""
        base, _ = split_name(obj)
        if self.code is not None and getattr(self.code, f"{base}_{event}", None) is not None:
            return True
        o = self if obj in ("Form", "Me") else self.objects.get(obj)
        for attr in ("_publish", "_webhook"):
            if event in (getattr(o, attr, None) or {}):
                return True
        return False

    def fire_new(self, obj, event, *args, extra=(), only_if_wanted=False):
        """Events and arguments added in 1.0.4, raised so 1.0.3 panels can't tell.

        extra: arguments added in 1.0.4 (MouseDown's button and shift). Procedures that
        declare them get them; the event log, MQTT and webhooks see only args, as before.
        only_if_wanted=True: events added in 1.0.4 (KeyDown, KeyUp, Resize, QueryUnload) are
        logged and sent only when a procedure, publish or webhook listens for them.
        only_if_wanted="extra": mouse events 1.0.3 never raised (hover, right/middle button)
        reach only procedures that declare the extra arguments: never 1.0.3-style ones,
        MQTT or webhooks."""
        if not self._loaded:
            return None
        if only_if_wanted == "extra":
            if not self._takes(obj, event, len(args) + 2):
                return None
        elif only_if_wanted and not self.wanted(obj, event):
            return None
        self.__dict__["_pending_extra"] = tuple(extra)
        try:
            return self.fire(obj, event, *args)
        finally:
            self.__dict__.pop("_pending_extra", None)

    def fire(self, obj, event, *args):
        """Record the event, then run Obj_Event(form, *args) from the code module."""
        extra = self.__dict__.pop("_pending_extra", ())
        if not self._loaded:
            return None
        with self._cond:
            self._seq += 1
            rec = {"seq": self._seq, "time": round(time.time(), 3),
                   "object": obj, "event": event, "args": jsonable(list(args))}
            self._events.append(rec)
            self._cond.notify_all()
        result = None
        base, index = split_name(obj)
        handler = getattr(self.code, f"{base}_{event}", None) if self.code else None
        call_args = (args if index is None else (index,) + tuple(args)) + extra   # arrays: Lamp_Click(f, index, ...)
        if handler is not None:
            try:
                n = len(inspect.signature(handler).parameters)
                result = handler(*((self,) + tuple(call_args))[:n])
            except Exception as e:
                traceback.print_exc()
                rec["error"] = f"{type(e).__name__}: {e}"
        if self.bus:
            try:
                self.bus.on_event(self.obj(obj), event, args)
            except Exception as e:
                rec["mqtt_error"] = f"{type(e).__name__}: {e}"
        if self.hooks and event not in ("WebhookResponse", "WebhookError"):
            try:
                self.hooks.on_event(self.obj(obj), event, args)
            except Exception as e:
                rec["webhook_error"] = f"{type(e).__name__}: {e}"
        return result

    def events_since(self, since=0, include_timer=False):
        with self._cond:
            return [e for e in self._events
                    if e["seq"] > since and (include_timer or e["event"] != "Timer")]

    def wait_event(self, obj=None, event=None, since=None, timeout=30.0):
        """Block (on a non-GUI thread) until a matching event arrives."""
        deadline = time.time() + timeout
        with self._cond:
            start = self._seq if since is None else since
            while True:
                for e in self._events:
                    if e["seq"] > start and (obj is None or e["object"] == obj) \
                            and (event is None or e["event"] == event):
                        return e
                left = deadline - time.time()
                if left <= 0 or self._closing:
                    return None
                self._cond.wait(left)

    # ---- cross-thread calls ------------------------------------------------------
    def call_on_gui(self, fn, *args, timeout=10.0):
        """Run fn on the GUI thread and return its result (raises its exception)."""
        if threading.get_ident() == self._gui_thread:
            return fn(*args)
        if self._closing:
            raise RuntimeError("Form is closed")
        fut = Future()
        self._queue.put((fn, args, fut))
        return fut.result(timeout)

    def post(self, fn, *args):
        """Queue fn(*args) for the GUI thread without waiting (safe from any thread)."""
        if not self._closing:
            self._queue.put((fn, args, None))

    def _pump(self):
        free_parked_tk()
        while True:
            try:
                fn, args, fut = self._queue.get_nowait()
            except queue.Empty:
                break
            if fut is None:                       # posted: nobody is waiting
                try:
                    fn(*args)
                except Exception:
                    traceback.print_exc()
                continue
            try:
                fut.set_result(fn(*args))
            except Exception as e:
                fut.set_exception(e)
        if not self._closing:
            self._pump_after = self.root.after(20, self._pump)

    def run(self):
        self.root.mainloop()


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def load_code(path):
    spec = importlib.util.spec_from_file_location(
        "pwcode_" + os.path.splitext(os.path.basename(path))[0], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_form(path):
    with open(path, encoding="utf-8-sig") as f:   # UTF-8, tolerate a Notepad BOM
        spec = json.load(f)
    return Form(spec, path=path)


# Controls whose library is an optional extra. If the library isn't installed the control
# isn't registered, and a form or toolbox that wants it says what to install.
OPTIONAL_TYPES = {}       # type -> (library, extra or None, the import error)


def install_command(lib, extra=None):
    """The exact command for the Python running PanelWorks (so it lands in the right venv)."""
    target = f'"panelworks[{extra}]"' if extra else lib
    exe = os.path.normpath(os.path.abspath(sys.executable)) if sys.executable else "python"
    exe = f'"{exe}"' if " " in exe else exe
    return f"{exe} -m pip install {target}"


def missing_type_message(typ):
    """Why control type typ isn't available, and how to fix it ('' if it isn't an optional one)."""
    if typ not in OPTIONAL_TYPES:
        return ""
    lib, extra, _err = OPTIONAL_TYPES[typ]
    return (f"The {typ} control needs the {lib} library, which isn't installed. Install it with:\n"
            f"  {install_command(lib, extra)}\n"
            f"then start PanelWorks again.")


def _optional(types, lib, extra, load):
    try:
        load()
    except ImportError as e:
        for t in types:
            OPTIONAL_TYPES[t] = (lib, extra, str(e))


def _load_mqtt():
    from . import mqtt as _mqtt  # noqa: F401


_optional(["MQTT"], "paho-mqtt", "mqtt", _load_mqtt)      # MQTT control + JSON bind/publish/mirror

from . import chart as _chart  # noqa: F401,E402  (Chart control)
from . import picture as _picture  # noqa: F401,E402  (PictureBox control)
from . import slider as _slider  # noqa: F401,E402  (Slider control)
from . import vbcontrols as _vbcontrols  # noqa: F401,E402  (HScrollBar, VScrollBar, StatusBar)
from . import gauge as _gauge  # noqa: F401,E402  (Gauge control)
from . import alarms as _alarms  # noqa: F401,E402  (Alarms + AlarmPanel)
from . import segdisplay as _segdisplay  # noqa: F401,E402  (SegmentDisplay)
from . import webrequest as _webrequest  # noqa: F401,E402  (WebRequest: web APIs, stdlib only)
from . import influx as _influx  # noqa: F401,E402  (InfluxDB: logging for Grafana, stdlib only)
from . import nut as _nut  # noqa: F401,E402  (NUT: a UPS through Network UPS Tools, stdlib only)
from . import devicewatch as _devicewatch  # noqa: F401,E402  (Watchdog: "last heard" for MQTT devices)
from . import tabstrip as _tabstrip  # noqa: F401,E402  (TabStrip: pages of controls)

def _load_modbus():
    from . import modbus as _modbus  # noqa: F401


def _load_snmp():
    from . import snmp as _snmp  # noqa: F401


_optional(["Modbus"], "pymodbus", "modbus", _load_modbus)
_optional(["SNMP"], "pysnmp", "snmp", _load_snmp)
from . import data as _data  # noqa: F401,E402  (Data and Grid controls)

def _load_serial():
    from . import serialport as _serialport  # noqa: F401


_optional(["Serial"], "pyserial", None, _load_serial)      # normally installed with PanelWorks
