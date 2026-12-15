#!/usr/bin/env python3
"""vb2pw: convert Visual Basic 6 forms and projects to PanelWorks.

UNDER DEVELOPMENT: it drives the PanelWorks 1.0.4 work (see ROADMAP.md). Output will improve
as PanelWorks gains the features VB code relies on; check the report and every TODO.

    python vb2pw.py Project1.vbp            # every form and module in the project
    python vb2pw.py Form1.frm -o out        # one form
    python vb2pw.py Form1.frm --annotate    # keep each VB line as a comment above its Python

For each form it writes Name.json (the PanelWorks form) and Name.py (event procedures),
copies vbcompat.py (VB's functions: Mid, Val, Format, MsgBox...) beside them, and writes
CONVERSION_REPORT.md listing everything that needs a person to look at it. Lines the
converter isn't sure of are marked  # TODO(vb2pw):  in the Python.

The layout converts completely for the standard controls. The code is translated
statement by statement; most event code runs as converted, but read every TODO.

MIT license. Part of PanelWorks: https://github.com/KK4HFJ/panelworks
"""
import argparse
import datetime
import json
import keyword
import os
import re
import shutil
import struct
import sys

__version__ = "0.2.0.dev0"
HERE = os.path.dirname(os.path.abspath(__file__))
TODO = "TODO(vb2pw)"

# Windows API INI-file calls that vbcompat provides (on configparser), by API name.
INI_SHIMS = {n.lower(): n for n in (
    "GetPrivateProfileString", "GetPrivateProfileSection", "GetPrivateProfileInt",
    "WritePrivateProfileString", "WritePrivateProfileSection")}
# ...and the argument VB passed a string buffer in, for the two that fill one in.
INI_BUFFER_ARG = {"getprivateprofilestring": 3, "getprivateprofilesection": 1}
WININET_NOTE = "use a WebRequest control and its Fetch method instead (manual chapter 19)"

# ====================================================================================
# What PanelWorks has (exported from panelworks.runtime: settable/readable properties,
# methods, events per control type)
# ====================================================================================
try:
    with open(os.path.join(HERE, "pw_types.json"), encoding="utf-8") as _fh:
        PW = json.load(_fh)
except FileNotFoundError:                     # make_pw_types.py is about to write it
    PW = {}
PWL = {t: {k: {x.lower(): x for x in v} for k, v in d.items() if k not in ("events", "reserved")}
       for t, d in PW.items()}
# A control named like one of the form's own attributes (code, path, main, root...) can't be
# reached as f.name in PanelWorks; the converted code uses f["name"] for those.
RESERVED = set(PW.get("Form", {}).get("reserved", ()))


def ctl_ref(name):
    return f'f["{name}"]' if name in RESERVED else f"f.{name}"
for _t, _d in PW.items():
    PWL[_t]["events"] = {e.lower(): e for e in _d["events"]}
    PWL[_t]["member"] = {**PWL[_t]["get"], **PWL[_t]["set"], **PWL[_t]["methods"]}


def pw_member(ptype, name):
    """Proper-case PanelWorks member name, or None."""
    if ptype not in PWL:
        return None
    return PWL[ptype]["member"].get(name.lower())


# PanelWorks 1.0.4 and later: extra mouse arguments, KeyPress and Unload return values
PW_104 = "queryunload" in PWL.get("Form", {}).get("events", {})


def pw_has(ptype, prop):
    """Does this PanelWorks type have a settable property? Used to switch from a workaround
    to the real thing as soon as PanelWorks gains it (and make_pw_types.py is re-run)."""
    return ptype in PW and prop in PW[ptype]["set"]


def pw_is_method(ptype, name):
    return ptype in PWL and name.lower() in PWL[ptype]["methods"]


# ====================================================================================
# Reading .frm / .frx
# ====================================================================================
class Raw(str):
    """An unquoted value from a .frm (^X, {F1}, True...)."""


class FrxRef:
    def __init__(self, file, offset, dollar):
        self.file, self.offset, self.dollar = file, offset, dollar

    def __repr__(self):
        return f"FrxRef({self.file}:{self.offset:04X})"


class Node:
    def __init__(self, cls, name):
        self.cls, self.name = cls, name
        self.props = {}          # lower-case key -> (Key, value)
        self.groups = {}         # lower-case group name -> dict
        self.children = []

    def get(self, key, default=None):
        kv = self.props.get(key.lower())
        return default if kv is None else kv[1]

    def has(self, key):
        return key.lower() in self.props


def strip_comment(s):
    """Remove a trailing ' comment that is outside double quotes."""
    q = False
    for i, ch in enumerate(s):
        if ch == '"':
            q = not q
        elif ch == "'" and not q:
            return s[:i].rstrip()
    return s


def parse_value(raw):
    raw = strip_comment(raw).strip()
    m = re.fullmatch(r'(\$?)"([^"]+\.(?:frx|ctx|dsx))":([0-9A-Fa-f]+)', raw, re.I)
    if m:
        return FrxRef(m.group(2), int(m.group(3), 16), bool(m.group(1)))
    if raw.startswith('"'):
        end = raw.rfind('"')
        return raw[1:end].replace('""', '"')
    m = re.fullmatch(r"&H([0-9A-Fa-f]+)&?", raw)
    if m:
        return int(m.group(1), 16)
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    if re.fullmatch(r"-?\d*\.\d+(?:[eE][+-]?\d+)?|-?\d+[eE][+-]?\d+", raw):
        return float(raw)
    return Raw(raw)


def parse_group(lines, i):
    """Read a BeginProperty ... EndProperty group starting after its header line."""
    out = {}
    while i < len(lines):
        s = lines[i].strip()
        i += 1
        if re.match(r"EndProperty\b", s, re.I):
            return out, i
        m = re.match(r"BeginProperty\s+(\S+)", s, re.I)
        if m:
            sub, i = parse_group(lines, i)
            out[m.group(1).lower()] = sub
            continue
        m = re.match(r"([\w.()]+)\s*=\s*(.*)$", s)
        if m:
            out[m.group(1).lower()] = parse_value(m.group(2))
    return out, i


def parse_frm(text):
    """-> (root Node, code lines, object references from the header)"""
    lines = text.splitlines()
    i, root, stack, objrefs = 0, None, [], []
    while i < len(lines):
        s = lines[i].strip()
        i += 1
        if root is None and s.lower().startswith("object ="):
            objrefs.append(s)
            continue
        m = re.match(r"Begin\s+(\S+)\s+(\S+)", s)
        if m:
            cls = m.group(1)
            if "." not in cls:
                cls = "VB." + cls              # VB3/VB4 wrote "Begin CommandButton Command1"
            node = Node(cls, m.group(2))
            if stack:
                stack[-1].children.append(node)
            else:
                root = node
            stack.append(node)
            continue
        if re.fullmatch(r"End", s) and stack:
            stack.pop()
            if not stack:
                break
            continue
        m = re.match(r"BeginProperty\s+(\S+)", s, re.I)
        if m and stack:
            g, i = parse_group(lines, i)
            stack[-1].groups[m.group(1).lower()] = g
            continue
        m = re.match(r"([\w.()]+)\s*=\s*(.*)$", s)
        if m and stack:
            stack[-1].props[m.group(1).lower()] = (m.group(1), parse_value(m.group(2)))
    return root, lines[i:], objrefs


class Frx:
    """Reads lists, long strings and pictures out of a form's .frx file."""
    def __init__(self, folder):
        self.folder, self.cache = folder, {}

    def data(self, name):
        if name not in self.cache:
            path = os.path.join(self.folder, name)
            if not os.path.exists(path):        # Windows file names: try any case
                for f in os.listdir(self.folder):
                    if f.lower() == name.lower():
                        path = os.path.join(self.folder, f)
                        break
            try:
                with open(path, "rb") as fh:
                    self.cache[name] = fh.read()
            except OSError:
                self.cache[name] = None
        return self.cache[name]

    def string(self, ref):
        d = self.data(ref.file)
        if d is None:
            return None
        o = ref.offset
        for size, fmt in ((4, "<I"), (2, "<H"), (1, "<B")):     # VB used all three
            if o + size > len(d):
                continue
            n = struct.unpack_from(fmt, d, o)[0]
            body = d[o + size:o + size + n]
            if 0 < n <= len(d) - o - size and all(32 <= b or b in (9, 10, 13) for b in body):
                return body.decode("cp1252")
        return None

    def list(self, ref):
        d = self.data(ref.file)
        if d is None or ref.offset + 2 > len(d):
            return None
        o = ref.offset
        count = struct.unpack_from("<H", d, o)[0]
        o += 2
        items = []
        for _ in range(count):
            if o + 2 > len(d):
                return None
            n = struct.unpack_from("<H", d, o)[0]
            items.append(d[o + 2:o + 2 + n].decode("cp1252"))
            o += 2 + n
        return items

    MAGIC = ((b"BM", "bmp"), (b"GIF8", "gif"), (b"\xff\xd8\xff", "jpg"), (b"\x89PNG", "png"),
             (b"\x00\x00\x01\x00", "ico"), (b"\xd7\xcd\xc6\x9a", "wmf"))

    def picture(self, ref):
        """-> (extension, bytes) or None. Pictures sit behind a small header in the .frx."""
        d = self.data(ref.file)
        if d is None:
            return None
        o = ref.offset
        for k in range(0, 48):
            for magic, ext in self.MAGIC:
                if d.startswith(magic, o + k):
                    start = o + k
                    if k >= 4:
                        n = struct.unpack_from("<I", d, start - 4)[0]
                        if 0 < n <= len(d) - start:
                            return ext, d[start:start + n]
                    if ext == "bmp":
                        n = struct.unpack_from("<I", d, start + 2)[0]
                        return ext, d[start:start + n]
                    return None
        return None


# ====================================================================================
# Form layout
# ====================================================================================
CONTROL_MAP = {
    "vb.label": "Label", "vb.commandbutton": "CommandButton", "vb.textbox": "TextBox",
    "vb.checkbox": "CheckBox", "vb.optionbutton": "OptionButton", "vb.listbox": "ListBox",
    "vb.combobox": "ComboBox", "vb.frame": "Frame", "vb.shape": "Shape", "vb.line": "Shape",
    "vb.timer": "Timer", "vb.picturebox": "PictureBox", "vb.image": "PictureBox",
    "vb.hscrollbar": "HScrollBar", "vb.vscrollbar": "VScrollBar",      # Slider before 1.0.4
    "mscomctllib.statusbar": "StatusBar", "comctllib.statusbar": "StatusBar",
    "mscomctllib.progressbar": "ProgressBar", "comctllib.progressbar": "ProgressBar",
    "mscomctllib.slider": "Slider", "comctllib.slider": "Slider",
    "mscommlib.mscomm": "Serial",
    "tabdlg.sstab": "TabStrip", "mscomctllib.tabstrip": "TabStrip", "comctllib.tabstrip": "TabStrip",
    "msflexgridlib.msflexgrid": "Grid", "mshierarchicalflexgridlib.mshflexgrid": "Grid",
    "msdatagridlib.datagrid": "Grid", "msdbgrid.dbgrid": "Grid",
    "richtextlib.richtextbox": "TextBox", "vb.gauge": "Gauge",
}
# Things PanelWorks has no equivalent for, and what to do instead.
UNSUPPORTED = {
    "mscomdlg.commondialog": "use tkinter.filedialog / colorchooser in code",
    "mswinsocklib.winsock": "use the MQTT control or Python's socket module",
    "inetctlsobjects.inet": "use the WebRequest control (Fetch)",
    "vb.data": "Jet/Access Data control: use the PanelWorks Data control (SQLite)",
    "vb.drivelistbox": "use tkinter.filedialog", "vb.dirlistbox": "use tkinter.filedialog",
    "vb.filelistbox": "use tkinter.filedialog",
    "vb.ole": "no equivalent", "mscomctllib.imagelist": "no equivalent (pictures are files)",
    "mscomctllib.toolbar": "use CommandButtons or the menu",
    "mscomctllib.treeview": "no equivalent yet",
    "mscomctllib.listview": "use the Grid control", "mscomct2.dtpicker": "use a TextBox",
    "mscomct2.updown": "use a Slider or two CommandButtons", "mscomct2.animation": "no equivalent",
    "vb.spinbutton": "use a Slider or two CommandButtons", "vb.mciwnd": "no media player control",
    "vb.commondialog": "use tkinter.filedialog / colorchooser in code",
    "vb.mmcontrol": "no media player control", "mci.mmcontrol": "no media player control",
}
# VB's default property, used when code names a control alone (Text1 = "x").
DEFAULT_PROP = {
    "vb.label": "Caption", "vb.textbox": "Text", "vb.checkbox": "Value", "vb.optionbutton": "Value",
    "vb.listbox": "Text", "vb.combobox": "Text", "vb.hscrollbar": "Value", "vb.vscrollbar": "Value",
    "mscomctllib.slider": "Value", "comctllib.slider": "Value", "mscomctllib.progressbar": "Value",
    "comctllib.progressbar": "Value", "vb.frame": "Caption", "vb.timer": "Enabled",
    "vb.picturebox": "Picture", "vb.image": "Picture", "vb.commandbutton": "Value",
    "tabdlg.sstab": "Tab", "richtextlib.richtextbox": "Text",
}
# VB properties that matter but don't carry over: worth a line in the report.
NOTABLE_DROPS = {"multiline": "TextBox MultiLine (PanelWorks TextBox is one line)",
                 "scrollbars": "ScrollBars", "sorted": "Sorted (sort the List in Form_Load)",
                 "multiselect": "MultiSelect", "tooltiptext": "ToolTipText",
                 "maxlength": "MaxLength (check it in KeyPress)", "datasource": "DataSource",
                 "datafield": "DataField", "default": "Default (Enter key)",
                 "cancel": "Cancel (Esc key)", "style": "Style",
                 "picture": "Picture (an image on a button or check box)",
                 "mouseicon": "MouseIcon (a custom mouse pointer image)"}
PICTURE_PROPS = {"picture", "mouseicon"}       # PictureBox/Image read their own; others: report
FLAG_PROPS = {"multiline", "sorted", "default", "cancel"}
DEFAULT_FONTS = {"ms sans serif", "ms shell dlg", "ms shell dlg 2", "system", "tahoma"}
TWIPS_PER = {1: 1.0, 2: 20.0, 5: 1440.0, 6: 56.7, 7: 567.0}   # ScaleMode -> twips per unit


def color(v):
    """A VB color (&H00BBGGRR&) -> "#rrggbb"; system colors (&H8000000x&) -> None."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        v = int(v) & 0xFFFFFFFF
        if v & 0x80000000:
            return None
        return "#%02x%02x%02x" % (v & 255, (v >> 8) & 255, (v >> 16) & 255)
    return None


def flag(v):
    if isinstance(v, Raw):
        return v.strip().lower() in ("true", "-1", "1")
    if isinstance(v, (int, float)):
        return v != 0
    return bool(v)


class Units:
    """Converts a container's coordinates (in its ScaleMode) to pixels."""
    def __init__(self, scalemode=1, tpp=15.0):
        self.mode, self.tpp = scalemode, tpp

    def px(self, v):
        if v is None:
            return None
        if self.mode == 3:
            return int(round(float(v)))
        return int(round(float(v) * TWIPS_PER.get(self.mode, 1.0) / self.tpp))


class ControlInfo:
    def __init__(self, name, vbclass, ptype, array=False):
        self.name, self.vbclass, self.ptype, self.array = name, vbclass, ptype, array


class FormInfo:
    def __init__(self, name):
        self.name = name
        self.controls = {}       # lower name -> ControlInfo
        self.menus = {}          # lower name -> name
        self.skipped = {}        # lower name -> reason
        self.scalemode = 1


class Report:
    def __init__(self):
        self.sections = []

    def section(self, title):
        s = {"title": title, "items": []}
        self.sections.append(s)
        return s["items"]

    def markdown(self, header):
        out = [header, ""]
        for s in self.sections:
            out.append(f"## {s['title']}")
            out.append("")
            out += [f"  - {x.strip()}" if x.startswith("  ") else f"- {x}"
                    for x in s["items"]] or ["- Nothing to report."]
            out.append("")
        return "\n".join(out)


def font_props(fnt, out, ptype, keep_default=False):
    """VB's font -> FontName/FontSize/FontBold. VB's default was MS Sans Serif 8.25, which is
    smaller than PanelWorks' Helvetica 10, so the size is always written to keep text fitting."""
    fnt = fnt or {}
    name = fnt.get("name")
    size = fnt.get("size", 8.25)
    weight = fnt.get("weight", 400)
    bold = fnt.get("bold")
    if isinstance(name, str) and name.lower() not in DEFAULT_FONTS:
        out["FontName"] = name
    if isinstance(size, (int, float)) and not keep_default:
        out["FontSize"] = max(6, int(round(float(size))))
    if (isinstance(weight, (int, float)) and weight >= 700) or (bold is not None and flag(bold)):
        out["FontBold"] = True


def wrap_caption(text, width, height, size_pt, bold=False):
    """VB Labels word-wrap inside their box; Tk Labels don't. Pre-wrap the caption when the
    box is tall enough for more than one line. Widths are estimated (average character
    about 0.55 em, 0.6 bold)."""
    px = size_pt * 96 / 72
    line_h = px * 1.1
    lines_fit = int(height // line_h) if line_h else 1
    if lines_fit < 2 or "\n" in text:
        return text
    per_char = px * (0.6 if bold else 0.55)
    max_chars = max(1, int(width // per_char))
    if len(text) <= max_chars:
        return text
    out, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > max_chars:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}" if cur else word
    out.append(cur)
    if len(out) > lines_fit:
        return text
    return "\n".join(out)


def node_font(node, ambient):
    """A control's font: its Font block (VB4-6), its FontName/FontSize props (VB3), or its
    container's."""
    if "font" in node.groups:
        return node.groups["font"]
    direct = {k[4:].lower(): node.get(k) for k in ("FontName", "FontSize", "FontBold")
              if node.has(k)}
    if direct:
        merged = dict(ambient or {})
        merged.update(direct)
        return merged
    return ambient


class LayoutConverter:
    def __init__(self, root, frm_path, report, tpp=15.0, native_fonts=False):
        self.root, self.report, self.tpp = root, report, tpp
        self.native_fonts = native_fonts
        self.frx = Frx(os.path.dirname(os.path.abspath(frm_path)))
        self.objects = {}
        self.info = None
        self.notes = []
        self.skipped_items = []
        self.pictures = {}       # file name -> bytes

    def note(self, msg):
        self.notes.append(msg)

    def frx_value(self, node, key, v, kind="str"):
        if not isinstance(v, FrxRef):
            return v
        got = (self.frx.list(v) if kind == "list" else self.frx.string(v))
        if got is None:
            self.note(f"`{node.name}.{key}` is stored in {v.file}, which couldn't be read; "
                      f"set it by hand")
        return got

    # --------------------------------------------------------------------------- form
    def convert(self, form_name):
        r = self.root
        self.info = FormInfo(form_name)
        spec = {"name": form_name}
        cap = r.get("Caption")
        # VB leaves Caption out of the .frm when it's empty (a new form's "Form1" is written
        # out); PanelWorks would show the form's name, so say "" outright
        spec["caption"] = self.frx_value(r, "Caption", cap) if cap is not None else ""
        units = Units(int(r.get("ScaleMode", 1)) if isinstance(r.get("ScaleMode", 1), int) else 1,
                      self.tpp)
        w = r.get("ClientWidth", r.get("Width", 4800))
        h = r.get("ClientHeight", r.get("Height", 3600))
        spec["width"] = int(round(float(w) / self.tpp))
        spec["height"] = int(round(float(h) / self.tpp))
        bc = color(r.get("BackColor"))
        if bc:
            spec["backColor"] = bc
        spec["code"] = f"{form_name}.py"
        if r.cls.lower() == "vb.mdiform":
            self.note("This was an MDI form. PanelWorks has no MDI: each child form opens "
                      "in its own window (f.Show(\"Child\")).")
        self.info.scalemode = units.mode
        if units.mode not in (1, 3) and units.mode not in TWIPS_PER:
            self.note(f"Form ScaleMode {units.mode} isn't understood; positions read as twips.")
        menus = [c for c in r.children if c.cls.lower() == "vb.menu"]
        if menus:
            spec["menu"] = [self.menu_item(m) for m in menus]
        form_font = node_font(r, None)
        for c in r.children:
            if c.cls.lower() != "vb.menu":
                self.control(c, (0, 0), units, form_font, None, None)
        spec["objects"] = self.ordered(self.objects)
        return spec

    @staticmethod
    def ordered(objs):
        """Control array elements together and in index order (VB saves them backwards)."""
        out, done = {}, set()
        for k in objs:
            m = re.fullmatch(r"(\w+)\((\d+)\)", k)
            if not m:
                out[k] = objs[k]
                continue
            if m.group(1) in done:
                continue
            done.add(m.group(1))
            els = sorted((kk for kk in objs if re.fullmatch(rf"{m.group(1)}\(\d+\)", kk)),
                         key=lambda kk: int(kk[kk.index("(") + 1:-1]))
            for kk in els:
                out[kk] = objs[kk]
        return out

    # --------------------------------------------------------------------------- menus
    SHORT_KEYS = {"del": "Del", "delete": "Del", "insert": "Ins", "ins": "Ins", "esc": "Esc",
                  "enter": "Enter", "return": "Enter"}

    def shortcut(self, raw):
        s = str(raw).strip()
        mods = []
        while s and s[0] in "^+%":
            mods.append({"^": "Ctrl", "+": "Shift", "%": "Alt"}[s[0]])
            s = s[1:]
        if s.startswith("{") and s.endswith("}"):
            key = s[1:-1]
            if re.fullmatch(r"F\d{1,2}", key, re.I):
                key = key.upper()
            elif key.lower() in self.SHORT_KEYS:
                key = self.SHORT_KEYS[key.lower()]
            else:
                return None
        elif len(s) == 1:
            key = s.upper()
        else:
            return None
        order = [m for m in ("Ctrl", "Alt", "Shift") if m in mods]
        return "+".join(order + [key])

    def menu_item(self, m):
        idx = m.get("Index")
        name = f"{m.name}({idx})" if idx is not None else m.name
        cap = m.get("Caption", "")
        if cap == "-":
            item = {"caption": "-"}
        else:
            item = {"name": name, "caption": cap}
            if m.has("Shortcut"):
                sc = self.shortcut(m.get("Shortcut"))
                if sc:
                    item["shortcut"] = sc
                else:
                    self.note(f"Menu `{name}` shortcut `{m.get('Shortcut')}` has no PanelWorks "
                              f"equivalent; dropped")
            for vbk, pwk in (("Checked", "checked"), ("Enabled", "enabled"), ("Visible", "visible")):
                if m.has(vbk):
                    v = flag(m.get(vbk))
                    if v != (vbk != "Checked"):
                        item[pwk] = v
        self.info.menus[m.name.lower()] = m.name
        if m.name.lower() not in self.info.controls:
            self.info.controls[m.name.lower()] = ControlInfo(m.name, "vb.menu", "MenuItem", idx is not None)
        subs = [c for c in m.children if c.cls.lower() == "vb.menu"]
        if subs:
            item["items"] = [self.menu_item(c) for c in subs]
        return item

    # --------------------------------------------------------------------------- controls
    def control(self, node, origin, units, ambient_font, tab_page, sstab):
        cls = node.cls.lower()
        idx = node.get("Index")
        key = f"{node.name}({idx})" if idx is not None else node.name
        ptype = CONTROL_MAP.get(cls)
        if ptype in ("HScrollBar", "VScrollBar") and PW and ptype not in PW:
            ptype = "Slider"                       # PanelWorks before 1.0.4
        if ptype == "StatusBar" and PW and ptype not in PW:
            ptype = None                           # before 1.0.4: reported, use a Label
        lname = node.name.lower()
        if ptype is None:
            reason = UNSUPPORTED.get(cls, "no PanelWorks equivalent")
            self.info.skipped[lname] = f"{node.cls}: {reason}"
            self.skipped_items.append(f"`{key}` ({node.cls}): {reason}")
            return
        if lname not in self.info.controls:
            self.info.controls[lname] = ControlInfo(node.name, cls, ptype, idx is not None)

        # position, in this container's units
        left, top = node.get("Left"), node.get("Top")
        if sstab is not None and isinstance(left, (int, float)) and left < -60000:
            left += 75000                              # SSTab parks hidden-tab controls here
        o = {"type": ptype}
        x = origin[0] + (units.px(left) or 0)
        y = origin[1] + (units.px(top) or 0)
        if left is not None:
            o["Left"] = x
        if top is not None:
            o["Top"] = y
        if node.has("Width"):
            o["Width"] = units.px(node.get("Width"))
        if node.has("Height"):
            o["Height"] = units.px(node.get("Height"))
        if not node.has("Caption") and pw_member(ptype, "Caption") == "Caption":
            o["Caption"] = ""        # empty in VB (left out of the .frm); PanelWorks shows the name
        for k in ("Caption", "Text"):
            if node.has(k):
                v = self.frx_value(node, k, node.get(k))
                if v is not None:
                    if isinstance(v, str):
                        v = v.replace("\r\n", "\n").replace("\r", "\n")
                    if k == "Caption" and isinstance(v, str):
                        v = re.sub(r"&(.)", lambda m: m.group(1), v)   # VB access keys: &Weigh
                    o[k] = v
        for k in ("Visible", "Enabled"):
            if node.has(k):
                o[k] = flag(node.get(k))
        if node.has("Tag") and node.get("Tag") != "":
            o["Tag"] = self.frx_value(node, "Tag", node.get("Tag"))
        bc, fc = color(node.get("BackColor")), color(node.get("ForeColor"))
        if bc and not (node.has("BackStyle") and node.get("BackStyle") == 0):
            o["BackColor"] = bc
        if fc:
            o["ForeColor"] = fc
        fnt = node_font(node, ambient_font)
        font_props(fnt, o, ptype, self.native_fonts)
        if tab_page is not None:
            o["TabPage"] = tab_page

        handler = getattr(self, "c_" + cls.split(".")[-1], None)
        if handler:
            handler(node, o, units, origin)

        for k, (orig, val) in node.props.items():
            if k not in NOTABLE_DROPS:
                continue
            proper = {p.lower(): p for p in PW.get(ptype, {}).get("set", [])}.get(k)
            if k in PICTURE_PROPS and (proper or ptype == "PictureBox"):
                continue                              # the type's handler dealt with it
            if k == "mouseicon" and node.get("MousePointer", 0) != 99:
                continue                              # VB used it only with MousePointer 99
            if k == "picture" and ptype in ("CommandButton", "CheckBox", "OptionButton") and \
                    node.get("Style", 0) != 1:
                continue                              # VB showed it only with Style 1 (Graphical)
            if proper:                                # PanelWorks has it: carry it over
                if k not in o:
                    o[proper] = flag(val) if k in FLAG_PROPS else val
                continue
            if k == "style" and val == 1 and ptype in ("CommandButton", "CheckBox", "OptionButton") \
                    and pw_has(ptype, "Picture"):
                continue                              # Graphical: its Picture carries the look
            if (k == "style" and val == 0) or (k == "scrollbars" and val == 0) or \
                    (k in FLAG_PROPS and not flag(val)) or (k == "multiselect" and val == 0):
                continue
            self.note(f"`{key}`: {NOTABLE_DROPS[k]} isn't carried over")

        allowed = set(PW[ptype]["set"])
        o = {k: v for k, v in o.items() if k == "type" or k in allowed}
        self.objects[key] = o

        # children: Frames, PictureBoxes and SSTabs hold controls drawn inside them
        kids = [c for c in node.children if c.cls.lower() != "vb.menu"]
        if kids:
            child_origin = (o.get("Left", x), o.get("Top", y))
            if cls == "vb.picturebox":
                cu = Units(node.get("ScaleMode", 1) if isinstance(node.get("ScaleMode", 1), int) else 1,
                           self.tpp)
                if node.get("BorderStyle", 1) == 1:
                    child_origin = (child_origin[0] + 2, child_origin[1] + 2)
                self.note(f"`{key}` (PictureBox) held other controls; they're placed over it, "
                          f"but a PanelWorks PictureBox doesn't move or hide them with it. "
                          f"A Frame does.")
            else:
                cu = Units(1, self.tpp)
            pages = self.sstab_pages(node) if cls == "tabdlg.sstab" else {}
            for c in kids:
                ci = c.get("Index")
                ckey = f"{c.name}({ci})" if ci is not None else c.name
                page = pages.get(ckey.lower(), pages.get(c.name.lower(), tab_page))
                self.control(c, child_origin, cu, fnt, page,
                             node if cls == "tabdlg.sstab" else sstab)

    def sstab_pages(self, node):
        pages = {}
        for k, (orig, v) in node.props.items():
            m = re.fullmatch(r"tab\((\d+)\)\.control\(\d+\)", k)
            if m and isinstance(v, str):
                pages[v.lower()] = int(m.group(1))
        return pages

    # --------------------------------------------------------------------------- per type
    def c_label(self, n, o, u, origin):
        a = n.get("Alignment")
        if a in (1, 2):
            o["Alignment"] = {1: "Right", 2: "Center"}[a]
        if n.has("AutoSize") and flag(n.get("AutoSize")):
            o["AutoSize"] = True
        elif pw_has("Label", "WordWrap"):
            o["WordWrap"] = True                  # VB Labels wrap inside their box
        elif isinstance(o.get("Caption"), str) and "Width" in o and "Height" in o:
            o["Caption"] = wrap_caption(o["Caption"], o["Width"], o["Height"],
                                        o.get("FontSize", 8), o.get("FontBold", False))

    def c_textbox(self, n, o, u, origin):
        multi = n.has("MultiLine") and flag(n.get("MultiLine")) and pw_has("TextBox", "MultiLine")
        if isinstance(o.get("Text"), str) and "\n" in o["Text"] and not multi:
            o["Text"] = " ".join(x.strip() for x in o["Text"].splitlines() if x.strip())
        if n.has("Locked") and flag(n.get("Locked")):
            o["Locked"] = True
        pc = n.get("PasswordChar")
        if isinstance(pc, str) and pc:
            o["PasswordChar"] = pc

    def c_richtextbox(self, n, o, u, origin):
        o.pop("Text", None)
        self.note(f"`{n.name}` was a RichTextBox; it's now a plain TextBox (no formatting)")

    def c_checkbox(self, n, o, u, origin):
        self._graphical(n, o)
        v = n.get("Value", 0)
        if v == 2:
            self.note(f"`{n.name}` was grayed (Value 2); PanelWorks CheckBoxes are 0 or 1")
        if v:
            o["Value"] = 1

    def c_optionbutton(self, n, o, u, origin):
        self._graphical(n, o)
        if n.has("Value") and flag(n.get("Value")):
            o["Value"] = True

    def c_listbox(self, n, o, u, origin):
        if n.has("List"):
            items = self.frx_value(n, "List", n.get("List"), "list")
            if items:
                o["List"] = items

    c_combobox = c_listbox

    def c_frame(self, n, o, u, origin):
        pass

    def c_shape(self, n, o, u, origin):
        kind = n.get("Shape", 0)
        o["Shape"] = "Oval" if kind in (2, 3) else "Rectangle"
        if kind in (1, 3, 5) and "Width" in o and "Height" in o:     # square / circle
            s = min(o["Width"], o["Height"])
            o["Left"] = o.get("Left", 0) + (o["Width"] - s) // 2
            o["Top"] = o.get("Top", 0) + (o["Height"] - s) // 2
            o["Width"] = o["Height"] = s
        if kind in (4, 5):
            self.note(f"`{n.name}`: rounded corners aren't drawn; it's a plain rectangle")
        if n.get("FillStyle", 1) == 0:
            o["FillColor"] = color(n.get("FillColor", 0)) or "black"
        elif n.get("BackStyle", 0) == 1:
            o["FillColor"] = color(n.get("BackColor")) or "white"
        else:
            o["FillColor"] = ""
            if n.get("FillStyle", 1) not in (0, 1):
                self.note(f"`{n.name}`: hatch FillStyle isn't drawn")
        bcol = color(n.get("BorderColor"))
        if n.get("BorderStyle", 1) == 0:
            o["BorderColor"] = o["FillColor"] or ""
        elif bcol:
            o["BorderColor"] = bcol
        o.pop("BackColor", None)

    def c_line(self, n, o, u, origin):
        x1, y1, x2, y2 = (u.px(n.get(k, 0)) for k in ("X1", "Y1", "X2", "Y2"))
        bw = max(1, int(n.get("BorderWidth", 1)))
        col = color(n.get("BorderColor")) or "black"
        thick = max(3, bw)
        if y1 == y2:
            o.update(Left=origin[0] + min(x1, x2), Top=origin[1] + y1 - thick // 2,
                     Width=max(abs(x2 - x1), 1), Height=thick)
        elif x1 == x2:
            o.update(Left=origin[0] + x1 - thick // 2, Top=origin[1] + min(y1, y2),
                     Width=thick, Height=max(abs(y2 - y1), 1))
        else:
            self.note(f"`{n.name}` was a diagonal Line; it's now a box around it. Draw it with "
                      f"a PictureBox's Line method instead")
            o.update(Left=origin[0] + min(x1, x2), Top=origin[1] + min(y1, y2),
                     Width=abs(x2 - x1), Height=abs(y2 - y1))
            o["Shape"] = "Rectangle"
            o["FillColor"] = ""
            o["BorderColor"] = col
            return
        o["Shape"] = "Rectangle"
        o["FillColor"] = col
        o["BorderColor"] = col

    def c_timer(self, n, o, u, origin):
        o["Interval"] = int(n.get("Interval", 0))
        o["Enabled"] = flag(n.get("Enabled", -1)) and o["Interval"] > 0

    def c_picturebox(self, n, o, u, origin):
        if n.get("AutoSize") is not None and flag(n.get("AutoSize")):
            o["AutoSize"] = True
        if n.has("BorderStyle"):
            o["BorderStyle"] = int(n.get("BorderStyle"))
        for k in ("FillColor",):
            c = color(n.get(k))
            if c:
                o[k] = c
        if n.has("DrawWidth"):
            o["DrawWidth"] = int(n.get("DrawWidth"))
        pic = n.get("Picture")
        if isinstance(pic, FrxRef):
            got = self.frx.picture(pic)
            if got:
                ext, data = got
                fname = f"{n.name}.{ext}"
                self.pictures[fname] = data
                o["Picture"] = fname
                if ext in ("bmp", "jpg", "ico", "wmf"):
                    self.note(f"`{n.name}`: picture saved as {fname}. PanelWorks shows "
                              f"{ext.upper()} with Pillow installed (pip install pillow)"
                              + ("; WMF needs converting to PNG" if ext == "wmf" else ""))
            else:
                self.note(f"`{n.name}`: its picture couldn't be read from {pic.file}; set "
                          f"Picture by hand")

    def c_image(self, n, o, u, origin):
        o["BorderStyle"] = int(n.get("BorderStyle", 0))
        if n.has("Stretch") and flag(n.get("Stretch")):
            o["Stretch"] = True
        self.c_picturebox(n, o, u, origin)
        self.note(f"`{n.name}` was an Image control; it's a PictureBox with no border")

    def _slider(self, n, o, vertical):
        o["Orientation"] = "Vertical" if vertical else "Horizontal"
        for k in ("Min", "Max", "Value", "SmallChange", "LargeChange", "TickFrequency"):
            if n.has(k):
                o[k] = n.get(k)
        if "Max" not in o:
            o["Max"] = 32767 if n.cls.lower().endswith("scrollbar") else 10

    def _scrollbar(self, n, o, vertical):
        if not pw_has("VScrollBar", "Value"):          # PanelWorks before 1.0.4: a Slider
            return self._slider(n, o, vertical)
        for k in ("Min", "Max", "Value", "SmallChange", "LargeChange"):
            if n.has(k):
                o[k] = n.get(k)

    def c_hscrollbar(self, n, o, u, origin):
        self._scrollbar(n, o, False)

    def c_vscrollbar(self, n, o, u, origin):
        self._scrollbar(n, o, True)

    def c_statusbar(self, n, o, u, origin):
        """COMCTL32's StatusBar: panels from its Panels block. Styles: 0 text, 1 Caps, 2 Num,
        5 Time, 6 Date; 3 Ins, 4 Scroll and 7 Kana have no PanelWorks panel."""
        if n.get("Style", 0) == 1:                       # sbrSimple: one panel, SimpleText
            o["Panels"] = [str(n.get("SimpleText", "") or "")]
            return
        grp = n.groups.get("panels", {})
        auto = {1: "[Caps]", 2: "[Num]", 5: "[Time]", 6: "[Date]"}
        panels = []
        for i in range(1, int(grp.get("numpanels", 1) or 1) + 1):
            p = grp.get(f"panel{i}", {})
            style = int(p.get("style", 0) or 0)
            if style in auto:
                panels.append(auto[style])
            else:
                if style:
                    self.note(f"`{n.name}` panel {i}: style {style} (Ins, Scroll or Kana) "
                              f"isn't a PanelWorks panel; it's plain text")
                panels.append(str(p.get("text", "") or ""))
        o["Panels"] = panels or [""]
        if n.has("Align") and n.get("Align") not in (2,):
            self.note(f"`{n.name}`: a StatusBar always sits along the bottom in PanelWorks")

    def _graphical(self, n, o):
        """VB shows a CommandButton's, CheckBox's or OptionButton's Picture only when its
        Style is 1 (Graphical); with Style 0 VB ignored it, so it's left out here too."""
        pic = n.get("Picture")
        if not isinstance(pic, FrxRef) or n.get("Style", 0) != 1:
            return
        if not pw_has(CONTROL_MAP.get(n.cls.lower(), ""), "Picture"):
            self.note(f"`{n.name}`: its picture isn't carried over (PanelWorks 1.0.4 shows them)")
            return
        got = self.frx.picture(pic)
        if not got:
            self.note(f"`{n.name}`: its picture couldn't be read from {pic.file}; set Picture by hand")
            return
        ext, data = got
        fname = f"{n.name}.{ext}"
        self.pictures[fname] = data
        o["Picture"] = fname
        if ext in ("bmp", "jpg", "ico", "wmf"):
            self.note(f"`{n.name}`: picture saved as {fname}. PanelWorks shows {ext.upper()} "
                      f"with Pillow installed (pip install pillow)"
                      + ("; WMF needs converting to PNG" if ext == "wmf" else ""))

    def c_commandbutton(self, n, o, u, origin):
        self._graphical(n, o)

    def c_slider(self, n, o, u, origin):
        self._slider(n, o, n.get("Orientation", 0) == 1)

    def c_progressbar(self, n, o, u, origin):
        o["Max"] = n.get("Max", 100)
        if n.get("Value"):
            o["Value"] = n.get("Value")
        if n.get("Min", 0):
            self.note(f"`{n.name}`: ProgressBar Min {n.get('Min')} isn't supported (always 0)")

    def c_mscomm(self, n, o, u, origin):
        o["Port"] = f"COM{n.get('CommPort', 1)}"
        o["Settings"] = n.get("Settings", "9600,n,8,1")
        self.note(f"`{n.name}` (MSComm) is a Serial control. It raises DataArrival(f, line) "
                  f"once per whole line instead of OnComm; check its code")

    def c_sstab(self, n, o, u, origin):
        count = int(n.get("Tabs", 3))
        o["Tabs"] = [n.get(f"TabCaption({i})", f"Tab {i}") for i in range(count)]
        if n.get("Tab"):
            o["Tab"] = n.get("Tab")

    def c_tabstrip(self, n, o, u, origin):
        tabs = n.groups.get("tabs", {})
        caps = []
        for k in sorted((k for k in tabs if re.fullmatch(r"tab\d+", k)), key=lambda s: int(s[3:])):
            caps.append(tabs[k].get("caption", k))
        o["Tabs"] = caps or ["Tab 1"]
        self.note(f"`{n.name}` (Common Controls TabStrip) didn't hold controls in VB. In "
                  f"PanelWorks a TabStrip's pages do: give each control a TabPage")

    def c_gauge(self, n, o, u, origin):
        for k in ("Min", "Max", "Value"):
            if n.has(k):
                o[k] = n.get(k)
        if n.get("Style", 0) in (0, 1):
            self.note(f"`{n.name}` was a bar-style Gauge; PanelWorks draws a dial (use a "
                      f"ProgressBar if you want the bar back)")

    def c_msflexgrid(self, n, o, u, origin):
        cols = int(n.get("Cols", 2)) - int(n.get("FixedCols", 1))
        o["Columns"] = [f"Column{i + 1}" for i in range(max(1, cols))]
        self.note(f"`{n.name}` (FlexGrid) is a Grid with columns Column1..; TextMatrix and "
                  f"Row/Col code needs rewriting with Grid's AddRow/Cell")

    c_mshflexgrid = c_datagrid = c_dbgrid = c_msflexgrid


# ====================================================================================
# Code: tokens
# ====================================================================================
TOKEN_RE = re.compile(r"""
   (?P<ws>[ \t]+)
  |(?P<comment>'.*$)
  |(?P<str>"(?:[^"]|"")*")
  |(?P<date>\#\d{1,4}[/-]\d{1,2}[/-]\d{1,4}(?:\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp][Mm])?)?\#
           |\#\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp][Mm])?\#)
  |(?P<hex>&[Hh][0-9A-Fa-f]+&?)
  |(?P<oct>&[Oo][0-7]+&?)
  |(?P<num>(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?[%&!\#@]?)
  |(?P<id>[A-Za-z_][A-Za-z0-9_]*[$%!\#@]?)
  |(?P<op>:=|<>|<=|>=|[-+*/\\^&=<>(),.;:\#!])
""", re.X)


class Tok:
    __slots__ = ("kind", "text", "sp")

    def __init__(self, kind, text, sp):
        self.kind, self.text, self.sp = kind, text, sp

    @property
    def low(self):
        return self.text.lower()

    def __repr__(self):
        return f"{self.kind}:{self.text}"


def tokenize(s):
    toks, comment, sp, pos = [], None, False, 0
    while pos < len(s):
        m = TOKEN_RE.match(s, pos)
        if not m:
            toks.append(Tok("op", s[pos], sp))
            pos += 1
            sp = False
            continue
        kind, text = m.lastgroup, m.group()
        pos = m.end()
        if kind == "ws":
            sp = True
            continue
        if kind == "comment":
            comment = text[1:]
            break
        if kind == "id" and text.lower() == "rem" and not toks:
            comment = s[pos:].lstrip()
            break
        if kind == "id" and text[-1] in "$%!#@":
            text = text[:-1]
        toks.append(Tok(kind, text, sp))
        sp = False
    return toks, comment


def split_top(toks, sep_texts, keep_empty=True):
    """Split a token list at top-level separators (outside parentheses)."""
    parts, cur, depth = [], [], 0
    for t in toks:
        if t.kind == "op" and t.text == "(":
            depth += 1
        elif t.kind == "op" and t.text == ")":
            depth -= 1
        if depth == 0 and ((t.kind == "op" and t.text in sep_texts) or
                           (t.kind == "id" and t.low in sep_texts)):
            parts.append((cur, t))
            cur = []
            continue
        cur.append(t)
    parts.append((cur, None))
    return parts


def find_top(toks, word, start=0):
    depth = 0
    for i in range(start, len(toks)):
        t = toks[i]
        if t.kind == "op" and t.text == "(":
            depth += 1
        elif t.kind == "op" and t.text == ")":
            depth -= 1
        elif depth == 0 and (t.low == word):
            return i
    return -1


def py_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") \
        .replace("\r", "\\r").replace("\t", "\\t") + '"'


PY_RESERVED = set(keyword.kwlist) | {"f", "str", "int", "float", "len", "range", "print", "list",
                                     "dict", "type", "id", "min", "max", "sum", "input", "open",
                                     "object", "set", "map", "iter", "next", "self", "match", "case"}


def safe(name):
    return name + "_" if name in PY_RESERVED else name


# vbcompat functions (names as in VB). Value = how many leading args the converter adds.
VB_FUNCS = {n.lower(): n for n in (
    "Val Str CStr CInt CLng CSng CDbl CCur CDec CByte CBool CVar CDate Int Fix Abs Sgn Sqr Exp Log "
    "Sin Cos Tan Atn Round Hex Oct Rnd Randomize IsNumeric IsEmpty IsNull IsArray IsDate IIf Choose "
    "Len Left Right Mid UCase LCase Trim LTrim RTrim Space String StrReverse Chr Asc ChrW AscW InStr "
    "InStrRev Replace StrComp Split Join UBound LBound Array Now Date Time Timer Year Month Day Hour "
    "Minute Second Weekday DateSerial TimeSerial DateAdd DateDiff Format MsgBox InputBox RGB QBColor "
    "Environ Command Shell FreeFile EOF LOF Dir Kill FileLen").split()}
VB_FUNCS["format"] = "Format"
NEEDS_FORM = {"msgbox", "inputbox"}
ZERO_ARG = {"now", "date", "time", "timer", "rnd", "freefile", "command", "randomize"}
STRING_FUNCS = {"cstr", "str", "left", "right", "mid", "ucase", "lcase", "trim", "ltrim", "rtrim",
                "space", "string", "chr", "chrw", "hex", "oct", "format", "replace", "join",
                "strreverse", "inputbox", "dir", "environ"}
SYS_COLOR_NAMES = ("vbScrollBars vbDesktop vbActiveTitleBar vbInactiveTitleBar vbMenuBar "
                   "vbWindowBackground vbWindowFrame vbMenuText vbWindowText vbTitleBarText "
                   "vbActiveBorder vbInactiveBorder vbApplicationWorkspace vbHighlight "
                   "vbHighlightText vbButtonFace vbButtonShadow vbGrayText vbButtonText "
                   "vbInactiveCaptionText vb3DHighlight vb3DDKShadow vb3DLight vbInfoText "
                   "vbInfoBackground")
VB_CONSTS = {n.lower(): n for n in (
    "vbCrLf vbCr vbLf vbNewLine vbTab vbBack vbNullString vbNullChar vbOKOnly vbOKCancel "
    "vbAbortRetryIgnore vbYesNoCancel vbYesNo vbRetryCancel vbCritical vbQuestion vbExclamation "
    "vbInformation vbDefaultButton1 vbDefaultButton2 vbDefaultButton3 vbApplicationModal "
    "vbSystemModal vbOK vbCancel vbAbort vbRetry vbIgnore vbYes vbNo vbModal vbModeless vbUnchecked "
    "vbChecked vbGrayed vbBlack vbRed vbGreen vbYellow vbBlue vbMagenta vbCyan vbWhite vbKeyBack "
    "vbKeyTab vbKeyReturn vbKeyEscape vbKeySpace vbKeyDelete vbKey0 vbKey9 vbKeyA vbKeyZ "
    "vbBinaryCompare vbTextCompare vbDefault vbArrow vbCrosshair vbIbeam vbHourglass "
    "vbArrowHourglass vbArrowQuestion vbSizeAll vbNormal vbMinimized vbMaximized "
    "vbKeyLeft vbKeyUp vbKeyRight vbKeyDown vbKeyF1 vbShiftMask vbCtrlMask vbAltMask "
    "vbLeftButton vbRightButton vbMiddleButton " + SYS_COLOR_NAMES).split()}
STRING_CONSTS = {"vbcrlf", "vbcr", "vblf", "vbnewline", "vbtab", "vbnullstring", "vbnullchar"}
COLOR_CONSTS = {"vbblack", "vbred", "vbgreen", "vbyellow", "vbblue", "vbmagenta", "vbcyan",
                "vbwhite"}      # already "#rrggbb"; the system colours are VB numbers -> VBColor()
TYPE_DEFAULTS = {"integer": "0", "long": "0", "byte": "0", "single": "0.0", "double": "0.0",
                 "currency": "0.0", "decimal": "0.0", "string": '""', "boolean": "False",
                 "variant": "None", "object": "None", "date": "None"}


class Proc:
    def __init__(self, name, kind, params, rettype, lines, header):
        self.name, self.kind, self.params = name, kind, params
        self.rettype, self.lines, self.header = rettype, lines, header


class Expr:
    """A translated expression: Python text, precedence, and a hint about its type."""
    __slots__ = ("text", "prec", "is_str", "is_strlit", "color_ok", "ctype", "vbcls")

    def __init__(self, text, prec=14, is_str=False, is_strlit=False, color_ok=False):
        self.text, self.prec, self.is_str = text, prec, is_str
        self.is_strlit, self.color_ok = is_strlit, color_ok
        self.ctype = self.vbcls = None


def wrap(e, need):
    return e.text if e.prec >= need else f"({e.text})"


# ====================================================================================
# Code: translation
# ====================================================================================
class Emitter:
    """Writes Python lines, tracking blocks so empty ones get `pass`."""
    def __init__(self, depth):
        self.lines, self.depth = [], depth
        self.stack = []          # [kind, has_body, info]

    def emit(self, text, code=True):
        self.lines.append("    " * self.depth + text)
        if code and self.stack:
            self.stack[-1][1] = True

    def comment(self, text):
        self.emit("# " + text if text else "#", code=False)

    def open(self, kind, header, info=None):
        self.emit(header)
        self.stack.append([kind, False, info, True])
        self.depth += 1

    def marker(self, kind, info=None):
        """A block that adds no indentation (With, Select before its first Case)."""
        self.stack.append([kind, True, info, False])

    def mid(self, kinds, header):
        if not self.stack or self.stack[-1][0] not in kinds:
            return False
        if not self.stack[-1][1]:
            self.emit("pass")
        self.depth -= 1
        self.emit(header, code=False)
        self.stack[-1][1] = False
        self.depth += 1
        return True

    def close(self, kinds):
        if not self.stack or self.stack[-1][0] not in kinds:
            return None
        if not self.stack[-1][3]:
            return self.stack.pop()
        if not self.stack[-1][1]:
            self.emit("pass")
        rec = self.stack.pop()
        self.depth -= 1
        if self.stack:
            self.stack[-1][1] = True
        return rec


class Unsure(Exception):
    pass


class Translator:
    """Translates one .frm's code (form=True) or one .bas module (form=False)."""

    def __init__(self, name, code_lines, form_info, project, annotate=False):
        self.name, self.form, self.project = name, form_info, project
        self.annotate = annotate
        self.has_f = form_info is not None
        self.todos = []
        self.module_vars = {}      # lower -> py name
        self.module_arrays = set()
        self.consts = {}
        self.procs = {}            # lower -> Proc
        self.types = {}            # lower -> name
        self.declares = {}         # lower -> name
        self.declare_libs = {}     # lower -> DLL name, lower case ("wininet.dll")
        self.declare_apis = {}     # lower -> the API function's own name (Alias, less its A)
        self.wininet_seen = set()  # procedures whose WinINet calls already have their TODO
        self.wininet_declared = False
        self.cur_notes = []
        self.statics = {}          # (proc lower, var lower) -> module var py name
        self.module_items = []     # (kind, payload) in source order
        self.logical = self.logical_lines(code_lines)
        self.scan()

    # ----------------------------------------------------------------------- reading
    @staticmethod
    def logical_lines(lines):
        out, buf = [], ""
        for raw in lines:
            s = raw.rstrip()
            if s.lstrip().lower().startswith("attribute "):
                continue
            if s.endswith(" _") or s == "_":
                buf += s[:-1].rstrip() + " "
                continue
            out.append(buf + s.strip() if buf else s.strip())
            buf = ""
        if buf:
            out.append(buf.strip())
        return out

    PROC_RE = re.compile(r"^(?:(public|private|friend)\s+)?(?:(static)\s+)?"
                         r"(sub|function|property\s+get|property\s+let|property\s+set)\s+"
                         r"(\w+)[$%&!#@]?\s*(?:\((.*)\))?\s*(?:as\s+(.+?))?\s*(?:'.*)?$", re.I)

    def scan(self):
        i, lines = 0, self.logical
        while i < len(lines):
            line = lines[i]
            m = self.PROC_RE.match(line)
            if m and not re.match(r"(public|private)?\s*declare\b", line, re.I):
                kind = re.sub(r"\s+", " ", m.group(3).lower())
                end_kw = kind.split()[0]
                body, j = [], i + 1
                while j < len(lines) and not re.match(rf"end\s+{end_kw}\b", lines[j], re.I):
                    body.append(lines[j])
                    j += 1
                name = m.group(4)
                params = self.parse_params(m.group(5) or "")
                pkey = name.lower() if kind in ("sub", "function") else f"{name.lower()}_{kind[9:]}"
                p = Proc(name, kind, params, (m.group(6) or "").strip(), body, line)
                self.procs[pkey] = p
                self.module_items.append(("proc", p))
                i = j + 1
                continue
            low = line.lower()
            m2 = re.match(r"(?:(?:public|private)\s+)?(type|enum)\s+(\w+)", low)
            if m2:
                block, j = [], i + 1
                while j < len(lines) and not re.match(rf"end\s+{m2.group(1)}\b", lines[j], re.I):
                    block.append(lines[j])
                    j += 1
                nm = re.match(r"(?:(?:public|private)\s+)?(?:type|enum)\s+(\w+)", line, re.I).group(1)
                if m2.group(1) == "type":
                    self.types[nm.lower()] = nm
                self.module_items.append((m2.group(1), (nm, block)))
                i = j + 1
                continue
            m3 = re.match(r"(?:(?:public|private)\s+)?declare\s+(?:ptrsafe\s+)?(?:sub|function)\s+(\w+)",
                          low)
            if m3:
                nm = re.search(r"declare\s+(?:ptrsafe\s+)?(?:sub|function)\s+(\w+)", line, re.I).group(1)
                self.declares[nm.lower()] = nm
                lib = re.search(r'\blib\s+"([^"]+)"', line, re.I)
                self.declare_libs[nm.lower()] = lib.group(1).lower() if lib else ""
                alias = re.search(r'\balias\s+"([^"]+)"', line, re.I)
                api = alias.group(1) if alias else nm
                if re.search(r"[a-z]A$", api):
                    api = api[:-1]
                self.declare_apis[nm.lower()] = api
                self.module_items.append(("declare", line))
                i += 1
                continue
            toks, _ = tokenize(line)
            if toks and toks[0].low in ("dim", "private", "public", "global", "const", "static") \
                    and not (len(toks) > 1 and toks[1].low in ("sub", "function", "property")):
                rest = toks[1:]
                is_const = toks[0].low == "const" or (rest and rest[0].low == "const")
                if rest and rest[0].low in ("const", "withevents"):
                    rest = rest[1:]
                for decl in self.parse_decls(rest, is_const):
                    if is_const:
                        self.consts[decl[0].lower()] = safe(decl[0])
                    else:
                        self.module_vars[decl[0].lower()] = safe(decl[0])
                        if decl[1] is not None:
                            self.module_arrays.add(decl[0].lower())
            self.module_items.append(("line", line))
            i += 1
        # Static variables become module variables named Proc_var
        for pk, p in self.procs.items():
            for line in p.lines:
                toks, _ = tokenize(line)
                if toks and toks[0].low == "static":
                    for d in self.parse_decls(toks[1:], False):
                        pyname = f"{p.name}_{d[0]}"
                        self.statics[(pk, d[0].lower())] = pyname
                        self.module_vars[pyname.lower()] = pyname
                        if d[1] is not None:
                            self.module_arrays.add(pyname.lower())

    @staticmethod
    def parse_params(text):
        out = []
        for part, _ in split_top(tokenize(text)[0], {","}):
            if not part:
                continue
            optional = paramarray = False
            words = list(part)
            while words and words[0].low in ("optional", "byval", "byref", "paramarray"):
                if words[0].low == "optional":
                    optional = True
                if words[0].low == "paramarray":
                    paramarray = True
                words.pop(0)
            if not words:
                continue
            name = words[0].text
            is_array = len(words) > 2 and words[1].text == "(" and words[2].text == ")"
            eq = next((k for k, t in enumerate(words) if t.text == "="), -1)
            default = words[eq + 1:] if eq >= 0 else None
            asi = find_top(words, "as")
            ptype = words[asi + 1].text if asi >= 0 and asi + 1 < len(words) else ""
            out.append({"name": name, "optional": optional or default is not None,
                        "default": default, "paramarray": paramarray, "array": is_array,
                        "type": ptype})
        return out

    @staticmethod
    def parse_decls(toks, is_const):
        """-> [(name, bounds tokens or None, type text, is_new, value tokens)]"""
        out = []
        for part, _ in split_top(toks, {","}):
            if not part:
                continue
            name = part[0].text
            bounds = None
            k = 1
            if k < len(part) and part[k].text == "(":
                depth, j = 0, k
                while j < len(part):
                    if part[j].text == "(":
                        depth += 1
                    elif part[j].text == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    j += 1
                bounds = part[k + 1:j]
                k = j + 1
            vtype, is_new, value = "", False, None
            rest = part[k:]
            eq = next((i for i, t in enumerate(rest) if t.text == "="), -1)
            if eq >= 0:
                value = rest[eq + 1:]
                rest = rest[:eq]
            if rest and rest[0].low == "as":
                rest = rest[1:]
                if rest and rest[0].low == "new":
                    is_new = True
                    rest = rest[1:]
                vtype = " ".join(t.text for t in rest)
            out.append((name, bounds, vtype, is_new, value))
        return out

    # ----------------------------------------------------------------------- output
    def todo(self, msg):
        self.todos.append(msg)
        self.cur_todos.append(msg)

    def note(self, msg):
        """A comment on this line that isn't a TODO (the TODO it belongs to is earlier)."""
        self.cur_notes.append(msg)

    def declare_of(self, low):
        """(API name, DLL) of a Declare'd function, here or in another module."""
        for tr in [self] + [t for m, t in self.project.module_tr.items() if m != self.name]:
            if low in tr.declares:
                return tr.declare_apis.get(low, ""), tr.declare_libs.get(low, "")
        return "", ""

    def build(self):
        out = []
        self.cur_todos = []
        self.locals = {}
        self.local_arrays = set()
        self.proc = None
        self.with_stack = []
        hdr = [f"# Converted from Visual Basic by vb2pw {__version__} on "
               f"{datetime.date.today().isoformat()}.",
               f"# Read every line marked {TODO}; the rest is a straight translation.",
               "import os", "import sys",
               "sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))",
               "from vbcompat import *  # noqa: F401,F403  VB's functions: Mid, Val, Format, MsgBox...",
               "from tkinter import messagebox, simpledialog  # noqa: F401"]
        for mod in self.project.modules:
            if mod != self.name:
                hdr.append(f"import {mod}")
        out += hdr + [""]
        # module level, in source order
        em = Emitter(0)
        for kind, payload in self.module_items:
            if kind == "line":
                self.translate_lines([payload], em, module_level=True)
            elif kind == "type":
                nm, block = payload
                em.emit(f"class {nm}:")
                em.emit(f"    \"\"\"VB Type {nm}\"\"\"")
                em.emit("    def __init__(self):")
                fields = 0
                for ln in block:
                    toks, _ = tokenize(ln)
                    for d in self.parse_decls(toks, False):
                        em.emit(f"        self.{safe(d[0])} = {self.default_for(d)}")
                        fields += 1
                if not fields:
                    em.emit("        pass")
                em.emit("")
            elif kind == "enum":
                nm, block = payload
                em.comment(f"Enum {nm}")
                n = 0
                for ln in block:
                    toks, c = tokenize(ln)
                    if not toks:
                        continue
                    member = toks[0].text
                    if len(toks) > 2 and toks[1].text == "=":
                        val = self.expr_text(toks[2:])
                        em.emit(f"{safe(member)} = {val}")
                        try:
                            n = int(eval(val, {})) + 1
                        except Exception:
                            n = None
                    else:
                        em.emit(f"{safe(member)} = {n if n is not None else 0}")
                        n = (n or 0) + 1
                    self.consts[member.lower()] = safe(member)
                em.emit("")
            elif kind == "declare":
                low = re.search(r"declare\s+(?:ptrsafe\s+)?(?:sub|function)\s+(\w+)",
                                payload, re.I).group(1).lower()
                api = self.declare_apis.get(low, "")
                if api.lower() in INI_SHIMS:
                    em.comment(f"vb2pw: {api} comes from vbcompat (INI files, on Python's "
                               f"configparser). VB: {payload}")
                elif self.declare_libs.get(low, "").startswith("wininet"):
                    if not self.wininet_declared:
                        self.wininet_declared = True
                        self.todo(f"WinINet Declares: {WININET_NOTE}, then delete them")
                        em.comment(f"{TODO}: WinINet Declares: {WININET_NOTE}, then delete "
                                   f"them. VB: {payload}")
                    else:
                        em.comment(f"vb2pw: WinINet, see the TODO above. VB: {payload}")
                else:
                    self.todo("Windows API Declare: not available outside Windows VB")
                    em.comment(f"{TODO}: Windows API, not available here. VB: {payload}")
        # Static variables
        for (pk, vl), pyname in self.statics.items():
            em.emit(f"{pyname} = None  # Static in {self.procs[pk].name}; set on first use below")
        out += em.lines
        if em.lines:
            out.append("")
        # Form_Initialize / Form_Activate fire from Form_Load in PanelWorks
        extra_load = []
        if self.has_f:
            for ev in ("initialize", "activate"):
                if f"form_{ev}" in self.procs:
                    extra_load.append(ev)
            if (extra_load or self.form.name in self.project.forms_from_modules) \
                    and "form_load" not in self.procs:
                self.procs["form_load"] = Proc("Form_Load", "sub", [], "", [], "Sub Form_Load()")
                self.module_items.append(("proc", self.procs["form_load"]))
        for kind, payload in self.module_items:
            if kind == "proc":
                out += self.build_proc(payload, extra_load) + ["", ""]
        while out and out[-1] == "":
            out.pop()
        return self.make_compilable("\n".join(out) + "\n")

    def make_compilable(self, src):
        """Last line of defence: any line Python still can't compile becomes a marked `pass`
        (keeping its indentation and the original text), so the file always loads."""
        for _ in range(200):
            try:
                compile(src, self.name + ".py", "exec")
                return src
            except SyntaxError as e:
                lines = src.split("\n")
                n = (e.lineno or 1) - 1
                if n >= len(lines):
                    return src
                bad = lines[n]
                ind = bad[:len(bad) - len(bad.lstrip())]
                if bad.strip().startswith("pass  # " + TODO):
                    return src
                lines[n] = f"{ind}pass  # {TODO}: didn't compile ({e.msg}): {bad.strip()}"
                self.todos.append(f"line didn't compile: {bad.strip()[:80]}")
                src = "\n".join(lines)
        return src

    def default_for(self, d):
        name, bounds, vtype, is_new, value = d
        t = vtype.lower().split("*")[0].strip()
        if t in self.types:
            base = f"{self.types[t]}()"
        elif is_new and t == "collection":
            base = "Collection()"
        elif is_new:
            base = f"{vtype}()"
        else:
            base = TYPE_DEFAULTS.get(t, "None")
        if value is not None:
            return self.expr_text(value)
        if bounds is None:
            return base
        if not bounds:
            return "[]"
        dims = []
        for part, _ in split_top(bounds, {","}):
            to = find_top(part, "to")
            dims.append(self.expr_text(part[to + 1:] if to >= 0 else part))
        dflt = "" if base == "0" else f", default={base}"
        return f"DimArray({', '.join(dims)}{dflt})"

    # ----------------------------------------------------------------------- procedures
    EVENT_PARAM_FIX = {"mousedown", "mouseup", "mousemove"}

    def build_proc(self, p, extra_load):
        self.cur_todos = []
        self.proc = p
        self.locals, self.local_arrays, self.assigned = {}, set(), set()
        self.with_stack, self.sel_n = [], 0
        pre = []
        params = []
        pname = p.name
        is_event, ctl, event = self.classify(p)
        if p.kind.startswith("property"):
            pname = f"{p.name}_{p.kind.split()[1]}"
            self.todo(f"Property {p.kind.split()[1].title()} {p.name}: became the function "
                      f"{pname}(); callers using {p.name} as a property need changing")
        vb_params = list(p.params)
        self.ret_expr = None                 # what a Sub returns to PanelWorks (1.0.4 events)
        new_api = PW_104
        if is_event and event and event.lower() in self.EVENT_PARAM_FIX:
            if new_api:
                # VB (Button, Shift, X, Y) -> PanelWorks 1.0.4 (x, y, button, shift), VB's names
                order = {"index": 0, "x": 1, "y": 2, "button": 3, "shift": 4}
                vb_params = sorted((q for q in vb_params if q["name"].lower() in order),
                                   key=lambda q: order[q["name"].lower()])
            else:
                # PanelWorks 1.0.3 passes only (x, y)
                keep = [q for q in vb_params if q["name"].lower() in ("index", "x", "y")]
                for q in vb_params:
                    if q["name"].lower() in ("button", "shift"):
                        pre.append(f"{safe(q['name'])} = {'1' if q['name'].lower() == 'button' else '0'}"
                                   f"  # {TODO}: PanelWorks passes only x, y")
                        self.locals[q["name"].lower()] = safe(q["name"])
                vb_params = keep
        if is_event and ctl is None and event and event.lower() in ("unload", "queryunload"):
            sets_cancel = any(re.match(r"(?:.*\bthen\s+)?\s*cancel\s*=", ln, re.I) for ln in p.lines)
            for q in vb_params:
                low = q["name"].lower()
                if new_api and low == "cancel":
                    pre.append(f"{safe(q['name'])} = 0  # True when returned keeps the form open")
                    if sets_cancel:
                        self.ret_expr = f"bool({safe(q['name'])})"
                elif new_api and low == "unloadmode":
                    pre.append(f"{safe(q['name'])} = 0  # vbFormControlMenu: PanelWorks doesn't say why")
                else:
                    pre.append(f"{safe(q['name'])} = 0  # {TODO}: setting {q['name']} doesn't "
                               f"cancel the close in PanelWorks")
                self.locals[low] = safe(q["name"])
            vb_params = []
        if is_event is True and isinstance(ctl, ControlInfo) and ctl.ptype == "Serial" \
                and event == "DataArrival":
            vb_params = [{"name": "Line", "optional": False, "default": None,
                          "paramarray": False, "array": False, "type": "String"}]
            pre.append(f"# {TODO}: was {ctl.name}_OnComm. This runs once per received line, "
                       f"which is in Line; CommEvent checks below no longer apply")
        if is_event and event == "KeyPress" and any(
                re.match(r"(?:.*\bthen\s+)?\s*keyascii\s*=", ln, re.I) for ln in p.lines):
            if new_api:
                ka = next((q["name"] for q in vb_params if q["name"].lower() == "keyascii"), "KeyAscii")
                self.ret_expr = safe(ka)           # PanelWorks 1.0.4: the returned code is typed
            else:
                pre.append(f"# {TODO}: changing KeyAscii doesn't change or cancel the key in "
                           f"PanelWorks; set the TextBox's Text in Change instead")
                self.todos.append("KeyPress changes KeyAscii")
        for q in vb_params:
            py = safe(q["name"])
            self.locals[q["name"].lower()] = py
            if q["array"]:
                self.local_arrays.add(q["name"].lower())
            if q["paramarray"]:
                params.append("*" + py)
            elif q["optional"]:
                dflt = self.expr_text(q["default"]) if q["default"] else \
                    TYPE_DEFAULTS.get(q["type"].lower(), "None")
                params.append(f"{py}={dflt}")
            else:
                params.append(py)
        if self.has_f:
            params.insert(0, "f")
        if p.kind == "function" or p.kind == "property get":
            t = p.rettype.lower()
            pre.append(f"_result = {TYPE_DEFAULTS.get(t, 'None')}")
        # body
        em = Emitter(1)
        if p.name.lower() == "form_load" and self.form.name in self.project.forms_from_modules:
            em.emit(f'RegisterForm(f, "{self.form.name}")  # so module code can reach this form')
        if p.name.lower() == "form_load" and "initialize" in extra_load:
            em.emit("Form_Initialize(f)  # VB ran this before Form_Load")
        self.translate_proc_body(p.lines, em)
        if p.name.lower() == "form_load" and "activate" in extra_load:
            em.emit("Form_Activate(f)  # VB ran this when the form first appeared")
        if p.kind in ("function", "property get"):
            em.emit("return _result")
        elif self.ret_expr:
            em.emit(f"return {self.ret_expr}")
        body = em.lines
        defname = pname
        if is_event is True and isinstance(ctl, ControlInfo):
            defname = f"{ctl.name}_{event}"
        elif is_event and ctl is None and event:
            defname = f"Form_{event}"
        lines = []
        note = None
        if is_event is None:
            pass
        elif is_event is False and ctl is not None:
            note = (f"# {TODO}: PanelWorks {ctl.ptype} has no {p.name.split('_', 1)[1]} event, "
                    f"so this never runs by itself")
            self.todos.append(note[2:])
        elif is_event == "skipped":
            note = f"# {TODO}: this control wasn't converted ({self.form.skipped.get(ctl, '')})"
            self.todos.append(note[2:])
        elif is_event == "formonly":
            note = f"# {TODO}: PanelWorks forms have no {event} event; call this from your code"
            self.todos.append(note[2:])
        if note:
            lines.append(note)
        lines.append(f"def {defname}({', '.join(params)}):")
        g = sorted({self.module_vars[a] for a in self.assigned
                    if a in self.module_vars and a not in self.locals})
        if g:
            lines.append(f"    global {', '.join(g)}")
        lines += ["    " + x for x in pre]
        lines += body
        if len(lines) == 1 + bool(note):
            lines.append("    pass")
        return lines

    def classify(self, p):
        """-> (is_event, ControlInfo or None, PanelWorks event name)"""
        if not self.has_f or "_" not in p.name or p.kind != "sub":
            return None, None, None
        obj, ev = p.name.rsplit("_", 1)
        lobj = obj.lower()
        if lobj == "form" or lobj == "mdiform":
            pe = PWL["Form"]["events"].get(ev.lower())
            if pe:
                return True, None, pe
            if ev.lower() in ("initialize", "activate"):
                return None, None, None
            if ev.lower() == "queryunload":
                return "formonly", None, "QueryUnload"
            if ev.lower() in ("resize", "deactivate", "terminate", "paint", "click", "keypress",
                              "keydown", "keyup", "mousedown", "mouseup", "mousemove", "dblclick",
                              "gotfocus", "lostfocus"):
                return "formonly", None, ev
            return None, None, None
        if lobj in self.form.menus:
            return True, None, None            # menu Click: name already right
        if lobj in self.form.controls and self.form.controls[lobj].ptype == "MenuItem":
            return True, None, None
        if lobj in self.form.skipped:
            return "skipped", lobj, ev
        c = self.form.controls.get(lobj)
        if c is None:
            return None, None, None
        if c.ptype == "Serial" and ev.lower() == "oncomm":
            return True, c, "DataArrival"
        pe = PWL[c.ptype]["events"].get(ev.lower())
        if pe:
            return True, c, pe
        return False, c, ev

    def translate_proc_body(self, lines, em):
        """Handles the On Error GoTo <label> ... <label>: pattern as try/except."""
        handler = None
        for i, ln in enumerate(lines):
            m = re.match(r"on\s+error\s+goto\s+(\w+)", ln, re.I)
            if m and m.group(1) != "0":
                label = m.group(1).lower()
                for j in range(i + 1, len(lines)):
                    if re.fullmatch(rf"{label}\s*:.*", lines[j].strip(), re.I):
                        handler = (i, j)
                        break
                break
        if handler is None:
            self.translate_lines(lines, em)
            return
        i, j = handler
        self.translate_lines(lines[:i], em)
        em.open("try", "try:")
        self.translate_lines(lines[i + 1:j], em)
        em.mid(("try",), "except Exception as _e:")
        em.emit("Err = ErrObject(_e)")
        self.locals["err"] = "Err"
        after = lines[j].split(":", 1)[1].strip()
        self.translate_lines(([after] if after else []) + lines[j + 1:], em)
        em.close(("try",))

    # ----------------------------------------------------------------------- statements
    def translate_lines(self, lines, em, module_level=False):
        for line in lines:
            if not line.strip():
                if em.lines and em.lines[-1].strip():
                    em.lines.append("")
                continue
            line = re.sub(r"^\d+\s+", "", line)          # old-style line numbers
            toks, comment = tokenize(line)
            self.cur_todos = []
            self.cur_notes = []
            mark = len(em.lines)
            if self.annotate and toks:
                em.comment("VB: " + line.strip())
            if toks:
                for stmt in self.split_statements(toks):
                    try:
                        self.statement(stmt, em, module_level)
                    except Unsure as e:
                        self.todo(str(e))
                        em.comment(f"{TODO}: {e}  VB: {line.strip()}")
                    except Exception as e:                  # never let one line stop a file
                        self.todo(f"couldn't translate ({e})")
                        em.comment(f"{TODO}: couldn't translate ({type(e).__name__}).  VB: {line.strip()}")
            if comment is not None:
                c = comment.rstrip()
                if toks and len(em.lines) > mark and not em.lines[-1].lstrip().startswith("#"):
                    em.lines[-1] += f"  # {c.strip()}"
                else:
                    em.comment(c.strip())
            if self.cur_todos and len(em.lines) > mark and \
                    not any(TODO in x for x in em.lines[mark:]):
                last = em.lines[-1]
                if TODO not in last:
                    msg = "; ".join(dict.fromkeys(self.cur_todos))
                    indent = last[:len(last) - len(last.lstrip())]
                    em.lines.insert(mark, f"{indent}# {TODO}: {msg}  VB: {line.strip()}")
            elif self.cur_notes and not self.cur_todos and len(em.lines) > mark:
                last = em.lines[-1]
                indent = last[:len(last) - len(last.lstrip())]
                em.lines.insert(mark, f"{indent}# vb2pw: {'; '.join(dict.fromkeys(self.cur_notes))}")

    def split_statements(self, toks):
        """Split at ':' statement separators (a leading 'Label:' stays one statement)."""
        out, cur = [], []
        for k, t in enumerate(toks):
            if t.kind == "op" and t.text == ":":
                if k == 1 and toks[0].kind == "id" and len(cur) == 1:   # label
                    out.append(cur + [t])
                    cur = []
                    continue
                if cur:
                    out.append(cur)
                cur = []
                continue
            cur.append(t)
        if cur:
            out.append(cur)
        # single-line If keeps everything after Then together
        merged = []
        for s in out:
            if merged and self._open_single_if(merged[-1]):
                merged[-1] = merged[-1] + [Tok("op", ":", False)] + s
            else:
                merged.append(s)
        return merged

    @staticmethod
    def _open_single_if(toks):
        if not toks or toks[0].low not in ("if",):
            return False
        th = find_top(toks, "then")
        return th >= 0 and th < len(toks) - 1

    def statement(self, t, em, module_level):
        k0 = t[0].low
        n = len(t)

        # labels
        if n == 2 and t[1].text == ":" and t[0].kind == "id":
            em.comment(f"{TODO}: label {t[0].text}: (GoTo isn't converted)")
            self.todo(f"label {t[0].text}")
            return
        if k0 in ("option", "defint", "deflng", "defstr", "defsng", "defdbl", "defbool", "defvar"):
            return

        # declarations
        if k0 in ("dim", "private", "public", "global", "static", "const"):
            rest = t[1:]
            is_const = k0 == "const" or (rest and rest[0].low == "const")
            if rest and rest[0].low in ("const", "withevents"):
                rest = rest[1:]
            for d in self.parse_decls(rest, is_const):
                if k0 == "static" and self.proc is not None:
                    key = (self.proc_key(), d[0].lower())
                    pyname = self.statics.get(key)
                    if pyname:
                        self.locals.pop(d[0].lower(), None)
                        self.assigned.add(pyname.lower())
                        em.emit(f"if {pyname} is None:")
                        em.emit(f"    {pyname} = {self.default_for(d)}")
                        continue
                py = safe(d[0])
                if self.proc is not None:
                    self.locals[d[0].lower()] = py
                    if d[1] is not None:
                        self.local_arrays.add(d[0].lower())
                em.emit(f"{py} = {self.default_for(d)}")
            return
        if k0 == "redim":
            rest = t[1:]
            preserve = bool(rest) and rest[0].low == "preserve"
            if preserve:
                rest = rest[1:]
            for d in self.parse_decls(rest, False):
                py = self.var_name(d[0])
                self.note_assign(d[0])
                dims = []
                for part, _ in split_top(d[1] or [], {","}):
                    to = find_top(part, "to")
                    dims.append(self.expr_text(part[to + 1:] if to >= 0 else part))
                if self.proc is not None and d[0].lower() not in self.locals \
                        and d[0].lower() not in self.module_vars:
                    self.locals[d[0].lower()] = py
                    self.local_arrays.add(d[0].lower())
                em.emit(f"{py} = ReDim({py if preserve else '[]'}, {', '.join(dims)}"
                        f"{', preserve=True' if preserve else ''})")
            return
        if k0 == "erase":
            for part, _ in split_top(t[1:], {","}):
                py = self.var_name(part[0].text)
                self.note_assign(part[0].text)
                em.emit(f"{py} = [0] * len({py})  # Erase")
            return

        # blocks
        if k0 == "if":
            return self.st_if(t, em)
        if k0 == "elseif":
            th = find_top(t, "then")
            cond = self.expr(t[1:th]).text
            if not em.mid(("if",), f"elif {cond}:"):
                raise Unsure("ElseIf without If")
            return
        if k0 == "else" and n == 1:
            if not em.mid(("if",), "else:"):
                raise Unsure("Else without If")
            return
        if k0 == "end" and n == 2 and t[1].low in ("if", "select", "with"):
            kind = {"if": ("if",), "select": ("select", "case"), "with": ("with",)}[t[1].low]
            rec = em.close(kind)
            if rec is None and t[1].low == "select":
                return
            if rec is None:
                raise Unsure(f"End {t[1].text} without its start")
            if t[1].low == "with":
                self.with_stack.pop()
            return
        if k0 == "endif":
            em.close(("if",))
            return
        if k0 == "select" and n > 1 and t[1].low == "case":
            subj = self.expr(t[2:])
            if re.fullmatch(r"[\w.\[\]()\"]+", subj.text) and "(" not in subj.text:
                name = subj.text
            else:
                self.sel_n += 1
                name = f"_sel{self.sel_n}"
                em.emit(f"{name} = {subj.text}")
            em.marker("select", {"subj": name, "first": True})
            return
        if k0 == "case":
            return self.st_case(t, em)
        if k0 == "for":
            return self.st_for(t, em)
        if k0 == "next":
            if em.close(("for",)) is None:
                raise Unsure("Next without For")
            if n > 1:                                      # Next i, j closes two loops
                for _ in split_top(t[1:], {","})[1:]:
                    em.close(("for",))
            return
        if k0 == "do":
            return self.st_do(t, em)
        if k0 == "loop":
            rec = em.close(("do",))
            if rec is None:
                raise Unsure("Loop without Do")
            if n > 1:
                cond = self.expr(t[2:]).text
                test = f"not ({cond})" if t[1].low == "while" else cond
                # re-open to put the test at the bottom of the loop
                em.lines.pop() if em.lines[-1].strip() == "pass" else None
                em.depth += 1
                em.emit(f"if {test}:")
                em.emit("    break")
                em.depth -= 1
            return
        if k0 == "while":
            em.open("do", f"while {self.expr(t[1:]).text}:")
            return
        if k0 == "wend":
            if em.close(("do",)) is None:
                raise Unsure("Wend without While")
            return
        if k0 == "with":
            w = self.chain(t[1:], mode="object")
            self.with_stack.append(w)
            em.marker("with")
            return
        if k0 == "exit":
            what = t[1].low if n > 1 else ""
            if what in ("sub", "property"):
                em.emit(f"return {self.ret_expr}" if getattr(self, "ret_expr", None) else "return")
            elif what == "function":
                em.emit("return _result")
            elif what in ("for", "do"):
                em.emit("break")
            else:
                raise Unsure("unknown Exit")
            return

        # error handling and jumps
        if k0 == "on" and n > 1 and t[1].low == "error":
            txt = " ".join(x.text for x in t).lower()
            if "resume next" in txt:
                self.todo("On Error Resume Next: errors used to be skipped; wrap risky "
                          "lines in try/except")
                em.comment(f"{TODO}: On Error Resume Next. Wrap risky lines in try/except")
            elif "goto 0" in txt:
                em.comment("On Error GoTo 0")
            else:
                raise Unsure("On Error GoTo without a matching label")
            return
        if k0 in ("goto", "gosub", "return", "resume", "on"):
            raise Unsure(f"{t[0].text} isn't converted; restructure with if/while/try")
        if k0 == "stop":
            em.emit(f"pass  # {TODO}: Stop (breakpoint)")
            self.todo("Stop")
            return

        # forms
        if k0 == "unload" and n > 1:
            tgt = t[1].low
            if tgt == "me":
                em.emit("f.Unload()")
            elif tgt in self.project.forms:
                fn = self.project.forms[tgt].name
                em.emit(f'if "{fn}" in f.Forms:')
                em.emit(f'    f.Forms["{fn}"].Unload()')
            else:
                raise Unsure("Unload of a control array element: use .Unload(index)")
            return
        if k0 == "load" and n > 1:
            if t[1].low in self.project.forms:
                em.comment(f"Load {t[1].text}: PanelWorks loads a form when it's shown")
                return
            c = self.chain(t[1:], mode="object")
            m = re.fullmatch(r"(f\.\w+)\((.+)\)", c.text)
            if m:
                em.emit(f"{m.group(1)}.Load({m.group(2)})")
                return
            raise Unsure("Load")
        if k0 == "end" and n == 1:
            em.emit("f.Main.Unload()" if self.has_f else "sys.exit()")
            return

        # odds and ends
        if k0 == "doevents":
            em.emit("f.root.update()" if self.has_f else "pass  # DoEvents")
            return
        if k0 == "beep":
            em.emit("f.root.bell()" if self.has_f else "print('\\a', end='')")
            return
        if k0 == "randomize":
            em.emit("Randomize()")
            return
        if k0 == "debug" and n > 2 and t[2].low == "print":
            parts, newline = self.print_list(t[3:])
            tail = "" if newline else ', end=""'
            em.emit(f"print({', '.join(parts)}{tail})")
            return
        if k0 == "call":
            t = t[1:]
            k0 = t[0].low
        if k0 == "set" or k0 == "let":
            t = t[1:]

        # file I/O
        if k0 == "open":
            return self.st_open(t, em)
        if k0 == "close":
            nums = [self.expr_text([x for x in p if x.text != "#"]) for p, _ in split_top(t[1:], {","})
                    if p]
            em.emit(f"VBClose({', '.join(nums)})")
            return
        if k0 in ("print", "write") and n > 1 and t[1].text == "#":
            parts = split_top(t[2:], {","})
            num = self.expr_text(parts[0][0])
            rest = [x for p, s in parts[1:] for x in (p + ([s] if s else []))]
            if k0 == "write":
                items = [self.expr_text(p) for p, _ in split_top(rest, {","}) if p]
                em.emit(f"VBWrite({', '.join([num] + items)})")
            else:
                items, newline = self.print_list(rest)
                em.emit(f"VBPrint({', '.join([num] + items)}{'' if newline else ', newline=False'})")
            return
        if k0 == "line" and n > 2 and t[1].low == "input" and t[2].text == "#":
            parts = split_top(t[3:], {","})
            num = self.expr_text(parts[0][0])
            target = self.chain(parts[1][0], mode="lvalue").text
            em.emit(f"{target} = VBLineInput({num})")
            return
        if k0 == "input" and n > 1 and t[1].text == "#":
            parts = split_top(t[2:], {","})
            num = self.expr_text(parts[0][0])
            targets = [self.chain(p, mode="lvalue").text for p, _ in parts[1:]]
            em.emit(f"{', '.join(targets)} = VBInput({num}, {len(targets)})")
            return
        if k0 in ("get", "put", "seek", "lock", "unlock", "kill", "mkdir", "rmdir", "chdir",
                  "filecopy", "name"):
            if k0 == "kill":
                em.emit(f"Kill({self.expr_text(t[1:])})")
                return
            if k0 in ("mkdir", "rmdir", "chdir"):
                fn = {"mkdir": "os.makedirs", "rmdir": "os.rmdir", "chdir": "os.chdir"}[k0]
                em.emit(f"{fn}({self.expr_text(t[1:])})")
                return
            if k0 == "filecopy":
                a, b = [self.expr_text(p) for p, _ in split_top(t[1:], {","})]
                em.emit(f"__import__('shutil').copyfile({a}, {b})")
                return
            raise Unsure(f"{t[0].text} (binary/random file access) isn't converted")

        if k0 in ("raiseevent", "implements", "event"):
            raise Unsure(f"{t[0].text} isn't converted")

        # assignment or call
        eq = self.assign_split(t)
        if eq >= 0:
            return self.st_assign(t[:eq], t[eq + 1:], em)
        return self.st_call(t, em)

    def proc_key(self):
        p = self.proc
        return p.name.lower() if p.kind in ("sub", "function") else f"{p.name.lower()}_{p.kind[9:]}"

    def assign_split(self, t):
        depth = 0
        for i, x in enumerate(t):
            if x.text == "(":
                depth += 1
            elif x.text == ")":
                depth -= 1
            elif depth == 0 and x.kind == "op" and x.text == "=":
                return i
        return -1

    def st_if(self, t, em):
        th = find_top(t, "then")
        if th < 0:
            raise Unsure("If without Then")
        cond = self.expr(t[1:th]).text
        rest = t[th + 1:]
        if not rest:
            em.open("if", f"if {cond}:")
            return
        # single-line If ... Then a : b Else c
        el = find_top(rest, "else")
        then_part, else_part = (rest[:el], rest[el + 1:]) if el >= 0 else (rest, None)
        em.open("if", f"if {cond}:")
        if then_part and then_part[0].kind == "num":          # If x Then 100 (GoTo line)
            raise Unsure("If ... Then <line number>")
        for s in self.split_statements(then_part):
            self.safe_statement(s, em)
        if else_part:
            em.mid(("if",), "else:")
            for s in self.split_statements(else_part):
                self.safe_statement(s, em)
        em.close(("if",))

    def safe_statement(self, s, em):
        try:
            self.statement(s, em, False)
        except Unsure as e:
            self.todo(str(e))
            em.comment(f"{TODO}: {e}  VB: {' '.join(x.text for x in s)}")

    def st_case(self, t, em):
        if not em.stack or em.stack[-1][0] not in ("select", "case"):
            raise Unsure("Case outside Select Case")
        if em.stack[-1][0] == "select":
            info = em.stack[-1][2]
        else:
            info = em.stack[-1][2]
        subj = info["subj"]
        if len(t) > 1 and t[1].low == "else":
            header = "else:"
        else:
            conds = []
            for part, _ in split_top(t[1:], {","}):
                if not part:
                    continue
                if part[0].low == "is":
                    conds.append(f"{subj} {self.cmp_op(part[1].text)} "
                                 f"{wrap(self.expr(part[2:]), 5)}")
                    continue
                to = find_top(part, "to")
                if to >= 0:
                    a, b = self.expr(part[:to]), self.expr(part[to + 1:])
                    conds.append(f"{wrap(a, 5)} <= {subj} <= {wrap(b, 5)}")
                else:
                    conds.append(f"{subj} == {wrap(self.expr(part), 5)}")
            header = ("if " if info["first"] else "elif ") + " or ".join(conds) + ":"
        if info["first"]:
            em.stack.pop()                                    # the Select record
            em.open("case", header, info)
            info["first"] = False
        else:
            em.mid(("case",), header)

    @staticmethod
    def cmp_op(op):
        return {"=": "==", "<>": "!="}.get(op, op)

    def st_for(self, t, em):
        if len(t) > 1 and t[1].low == "each":
            inn = find_top(t, "in")
            var = self.chain(t[2:inn], mode="lvalue").text
            self.note_assign(t[2].text)
            if self.proc is not None and t[2].low not in self.locals and \
                    t[2].low not in self.module_vars:
                self.locals[t[2].low] = safe(t[2].text)
            coll_t = t[inn + 1:]
            if len(coll_t) <= 3 and coll_t[-1].low == "controls":
                coll = "f.objects.values()"
            else:
                coll = self.chain(coll_t, mode="object").text if coll_t[0].kind == "id" \
                    else self.expr(coll_t).text
            em.open("for", f"for {var} in {coll}:")
            return
        eq = find_top(t, "=")
        if eq < 0:
            eq = next(i for i, x in enumerate(t) if x.text == "=")
        to = find_top(t, "to")
        st = find_top(t, "step")
        name = t[1].text
        if self.proc is not None and t[1].low not in self.locals and t[1].low not in self.module_vars:
            self.locals[t[1].low] = safe(name)
        self.note_assign(name)
        var = self.chain(t[1:eq], mode="lvalue").text
        a = self.expr(t[eq + 1:to])
        b = self.expr(t[to + 1:st if st >= 0 else len(t)])
        step = self.expr(t[st + 1:]) if st >= 0 else None
        is_float = any("." in x.text for x in t[eq + 1:] if x.kind == "num")
        if step is None and not is_float:
            em.open("for", f"for {var} in range({a.text}, {self.plus(b, 1)}):")
        elif step is not None and re.fullmatch(r"-?\d+", step.text) and not is_float:
            s = int(step.text)
            em.open("for", f"for {var} in range({a.text}, {self.plus(b, 1 if s > 0 else -1)}, {s}):")
        else:
            em.open("for", f"for {var} in VBRange({a.text}, {b.text}"
                    f"{', ' + step.text if step else ''}):")

    @staticmethod
    def plus(e, k):
        if re.fullmatch(r"-?\d+", e.text):
            return str(int(e.text) + k)
        return f"{wrap(e, 9)} {'+' if k > 0 else '-'} {abs(k)}"

    def st_do(self, t, em):
        if len(t) == 1:
            em.open("do", "while True:")
        elif t[1].low == "while":
            em.open("do", f"while {self.expr(t[2:]).text}:")
        elif t[1].low == "until":
            em.open("do", f"while not ({self.expr(t[2:]).text}):")
        else:
            raise Unsure("Do")

    def st_open(self, t, em):
        fo = find_top(t, "for")
        path = self.expr(t[1:fo]).text
        asi = find_top(t, "as")
        mode = t[fo + 1].text if fo >= 0 else "Random"
        num_t = [x for x in t[asi + 1:] if x.text != "#"]
        ln = find_top(num_t, "len")
        if ln >= 0:
            num_t = num_t[:ln]
        em.emit(f"VBOpen({self.expr_text(num_t)}, {path}, \"{mode.title()}\")")
        if mode.lower() in ("binary", "random"):
            self.todo(f"Open ... For {mode}: use Python's open(..., 'rb') instead")

    def print_list(self, toks):
        """`a; b, c;` -> (python args, newline?) for Print # and Debug.Print"""
        parts = split_top(toks, {";", ","})
        items = []
        newline = True
        for k, (p, sep) in enumerate(parts):
            if p:
                items.append(self.expr_text(p))
            if sep is not None and sep.text == ",":
                items.append("vbTab")
            if k == len(parts) - 1 and not p and k > 0:
                newline = False
        if items and items[-1] == "vbTab" and not newline:
            pass
        return items, newline

    def st_assign(self, lhs_t, rhs_t, em):
        if self.proc is not None and len(lhs_t) == 1 and lhs_t[0].low == self.proc.name.lower() \
                and self.proc.kind in ("function", "property get"):
            em.emit(f"_result = {self.expr(rhs_t).text}")
            return
        lhs = self.chain(lhs_t, mode="lvalue")
        self.note_assign(lhs_t[0].text)
        if self.proc is not None and len(lhs_t) == 1 and lhs_t[0].kind == "id":
            low = lhs_t[0].low
            if low not in self.locals and low not in self.module_vars and low not in self.consts \
                    and (self.proc_key(), low) not in self.statics \
                    and not self.is_control(low) and not self.module_sym(low) \
                    and not self.form_member(low):
                self.locals[low] = safe(lhs_t[0].text)     # implicit local (no Option Explicit)
                lhs = Expr(safe(lhs_t[0].text))
        commport = self.commport
        # Positions and sizes set in code were twips in VB. Numbers added or subtracted in such
        # an assignment (Me.ScaleWidth - 480) become pixels (/15); factors (/ 2) stay as they are.
        geom = bool(re.search(r"\.(?:Left|Top|Width|Height)$", lhs.text)) and \
            lhs.text.startswith("f") and self.form is not None and self.form.scalemode != 3
        self.twips_converted = 0
        self.twips_mode = geom
        try:
            rhs = self.expr(rhs_t)
        finally:
            self.twips_mode = False
        if geom and re.fullmatch(r"-?\d+", rhs.text):        # Text1.Width = 1215
            rhs = Expr(str(int(round(int(rhs.text) / 15))), rhs.prec)
            self.twips_converted += 1
        text = rhs.text
        if commport and lhs.text.endswith(".Port"):
            text = f'"COM" + CStr({text})'                      # MSComm1.CommPort = 3
        if re.search(r"\.(?:Fill|Back|Fore|Border|Needle|On|Off)Color$", lhs.text) and not rhs.color_ok:
            text = f"VBColor({text})"
        m = re.fullmatch(r"f\.(\w+)\.Panel\((.+)\)", lhs.text)
        if m and self.form is not None and getattr(
                self.form.controls.get(m.group(1).lower()), "ptype", None) == "StatusBar":
            # StatusBar1.Panels(2).Text = "..."
            em.emit(f"f.{m.group(1)}.SetPanel({m.group(2)}, {text})")
            return
        m = re.fullmatch(r"(.+)\.Value", lhs.text)
        if m and self.last_ctype == "CommandButton":
            em.emit(f"{m.group(1)}.Click()  # was .Value = {rhs.text}")
            return
        if lhs.text == "Err":
            raise Unsure("assigning Err")
        m2 = re.fullmatch(r"([A-Za-z_][\w.]*)\((.+)\)", lhs.text)
        if m2 and not lhs.text.startswith("f."):
            self.todo(f"{m2.group(1)} isn't declared; treated as an array")
            lhs = Expr(f"{m2.group(1)}[{m2.group(2)}]")
        if geom and self.twips_converted:
            self.twips_notes = getattr(self, "twips_notes", 0) + 1
            em.emit(f"{lhs.text} = {text}  # twips numbers converted to pixels (/15)")
            return
        if geom and not re.fullmatch(r"f\.\w+(?:\(\w+\))?\.(?:Left|Top|Width|Height)", rhs.text):
            self.todo("VB measured this in twips; PanelWorks uses pixels (divide by 15)")
        em.emit(f"{lhs.text} = {text}")

    def st_call(self, t, em):
        # PictureBox graphics methods with VB's special syntax
        dots = [i for i, x in enumerate(t) if x.text == "." and i + 1 < len(t)]
        for i in dots:
            nm = t[i + 1].low
            if nm in ("line", "circle", "pset", "print") and i + 2 <= len(t) and \
                    (i + 2 == len(t) or t[i + 2].sp or t[i + 2].text in ("(", "-")):
                return self.st_graphics(t[:i], nm, t[i + 2:], em)
        if t[0].low in ("line", "circle", "pset", "print", "cls"):
            if self.has_f:
                raise Unsure(f"{t[0].text} on the form itself: draw on a PictureBox instead")
        # Form2.Show [vbModal] / Me.Show / Form2.Hide
        if self.has_f and len(t) >= 3 and t[1].text == "." and t[2].low in ("show", "hide") and \
                (t[0].low == "me" or t[0].low in self.project.forms):
            me = t[0].low == "me" or t[0].low == self.form.name.lower()
            fname = None if me else self.project.forms[t[0].low].name
            if t[2].low == "hide":
                em.emit("f.Hide()" if me else f'f.Forms["{fname}"].Hide()')
                return
            rest = [x for x in t[3:] if x.text not in ("(", ")")]
            modal = bool(rest) and rest[0].low in ("vbmodal", "1")
            if me:
                em.emit("f.Show()")
            else:
                em.emit(f'f.Show("{fname}"{", modal=True" if modal else ""})')
            return
        # split the callee from VB's unparenthesised arguments
        callee, args = self.split_call(t)
        if args:
            args = [q[1:] if len(q) > 1 and q[0].low in ("byval", "byref") else q for q in args]
        c = self.chain(callee, mode="call", extra_args=args)
        em.emit(c.text)

    def split_call(self, t):
        """`obj.Method a, b` -> (callee tokens, [arg token lists] or None)"""
        depth = 0
        for i, x in enumerate(t):
            if x.text == "(":
                if depth == 0 and x.sp and i > 0:
                    return t[:i], [p for p, _ in split_top(t[i:], {","})]
                depth += 1
            elif x.text == ")":
                depth -= 1
            elif depth == 0 and i > 0 and x.kind in ("str", "num", "hex", "oct", "date") or \
                    (depth == 0 and i > 0 and x.kind == "id" and t[i - 1].kind in ("id",) and
                     t[i - 1].text != "."):
                return t[:i], [p for p, _ in split_top(t[i:], {","})]
            elif depth == 0 and i > 0 and x.kind == "op" and x.text == "." and x.sp:
                return t[:i], [p for p, _ in split_top(t[i:], {","})]          # .Member in With
            elif depth == 0 and i > 0 and x.kind == "op" and x.text in ("-", "+", "#") and \
                    t[i - 1].kind == "id" and x.sp:
                return t[:i], [p for p, _ in split_top(t[i:], {","})]
        return t, None

    def st_graphics(self, obj_t, method, rest, em):
        obj = self.chain(obj_t, mode="object").text if obj_t else ("f" if self.has_f else "")
        if obj == "f" or (obj_t and obj_t[0].low == "me"):
            raise Unsure(f"{method.title()} on the form: draw on a PictureBox instead")
        if method == "print":
            items, newline = self.print_list(rest)
            joined = " + ".join(x if x.startswith('"') else f"CStr({x})" for x in items) \
                if items else '""'
            em.emit(f"{obj}.Print({joined})")
            return
        if method == "cls":
            em.emit(f"{obj}.Cls()")
            return
        r = list(rest)
        step = False
        if r and r[0].low == "step":
            step = True
            r = r[1:]
        pts = []
        while r and r[0].text == "(":
            depth, j = 0, 0
            for j, x in enumerate(r):
                if x.text == "(":
                    depth += 1
                elif x.text == ")":
                    depth -= 1
                    if depth == 0:
                        break
            xy = [self.expr_text(p) for p, _ in split_top(r[1:j], {","})]
            pts.append(xy)
            r = r[j + 1:]
            if r and r[0].text == "-":
                r = r[1:]
                if r and r[0].low == "step":
                    step = True
                    r = r[1:]
            else:
                break
        tail = [p for p, _ in split_top(r[1:] if r and r[0].text == "," else r, {","})]
        tail_txt = [self.expr_text(p) if p else "None" for p in tail]
        if step:
            self.todo("Step (relative) coordinates: add CurrentX/CurrentY yourself")
        if method == "line":
            box = fill = False
            if tail and tail[-1] and tail[-1][0].low in ("b", "bf"):
                box = True
                fill = tail[-1][0].low == "bf"
                tail_txt = tail_txt[:-1]
            color = tail_txt[0] if tail_txt and tail_txt[0] != "None" else None
            if len(pts) == 1:                       # Line -(x2, y2): from the current point
                args = pts[0] + ([color] if color else [])
                em.emit(f"{obj}.LineTo({', '.join(args)})")
                return
            args = pts[0] + pts[1]
            if color:
                args.append(color)
            if box:
                args.append("box=True")
            if fill:
                args.append("fill=True")
            em.emit(f"{obj}.Line({', '.join(args)})")
        elif method == "circle":
            args = pts[0] + tail_txt[:2]
            em.emit(f"{obj}.Circle({', '.join(args)})")
            if len(tail_txt) > 2:
                self.todo("Circle start/end angles are degrees in PanelWorks, radians in VB")
        elif method == "pset":
            em.emit(f"{obj}.PSet({', '.join(pts[0] + tail_txt[:1])})")

    # ----------------------------------------------------------------------- names
    def note_assign(self, name):
        low = name.lower()
        if self.proc is None:
            return
        if (self.proc_key(), low) in self.statics:
            self.assigned.add(self.statics[(self.proc_key(), low)].lower())
        elif low in self.module_vars and low not in self.locals:
            self.assigned.add(low)

    def var_name(self, name):
        low = name.lower()
        if self.proc is not None and (self.proc_key(), low) in self.statics:
            return self.statics[(self.proc_key(), low)]
        return self.locals.get(low) or self.module_vars.get(low) or safe(name)

    def is_control(self, low):
        return self.has_f and (low in self.form.controls or low in self.form.skipped)

    def project_declare(self, low):
        """Name of the module whose Declare statement defines this API function."""
        for mname, tr in self.project.module_tr.items():
            if mname != self.name and low in tr.declares:
                return mname
        return None

    # VB code in a form can leave out "Me.": Caption = "x" sets the form's caption.
    IMPLICIT_FORM = ("caption", "backcolor", "mousepointer", "windowstate", "enabled")

    def form_member(self, low):
        """The form property a bare name means in a form's code (Caption -> f.Caption), or None.
        Only names VB programs use this way, and only when nothing local has that name."""
        if not self.has_f or low not in self.IMPLICIT_FORM or low in self.locals or \
                low in self.module_vars:
            return None
        return pw_member("Form", low)

    def module_sym(self, low):
        for mname, tr in self.project.module_tr.items():
            if mname == self.name:
                continue
            if low in tr.procs or low in tr.module_vars or low in tr.consts or low in tr.types:
                return mname, tr
        return None

    # ----------------------------------------------------------------------- expressions
    def expr_text(self, toks):
        return self.expr(toks).text

    def expr(self, toks):
        if not toks:
            raise Unsure("empty expression")
        p = ExprParser(toks, self)
        e = p.parse()
        if p.i < len(toks):
            raise Unsure(f"couldn't read the expression past '{toks[p.i].text}'")
        return e

    last_ctype = None
    commport = False

    def chain(self, toks, mode="rvalue", extra_args=None):
        p = ExprParser(toks, self)
        e = p.chain(mode=mode, extra_args=extra_args)
        if p.i < len(toks):
            raise Unsure(f"unexpected '{toks[p.i].text}'")
        return e


class ExprParser:
    """Recursive descent over VB's operator precedence, emitting Python."""

    def __init__(self, toks, tr):
        self.t, self.i, self.tr = toks, 0, tr

    def peek(self, k=0):
        j = self.i + k
        return self.t[j] if j < len(self.t) else None

    def accept_op(self, *ops):
        x = self.peek()
        if x is not None and x.kind == "op" and x.text in ops:
            self.i += 1
            return x.text
        return None

    def accept_kw(self, *words):
        x = self.peek()
        if x is not None and x.kind == "id" and x.low in words:
            self.i += 1
            return x.low
        return None

    def parse(self):
        return self.p_imp()

    def binary(self, sub, ops_fn, py, prec, right_strict=True):
        left = sub()
        while True:
            op = ops_fn()
            if op is None:
                return left
            right = sub()
            left = Expr(f"{wrap(left, prec)} {py(op)} {wrap(right, prec + (1 if right_strict else 0))}",
                        prec)

    def p_imp(self):
        return self.binary(self.p_xor, lambda: self.accept_kw("imp", "eqv"),
                           lambda op: "<=" if op == "imp" else "==", 4)

    def p_xor(self):
        left = self.p_or()
        while self.accept_kw("xor"):
            right = self.p_or()
            left = Expr(f"{wrap(left, 7)} ^ {wrap(right, 7)}", 6)
        return left

    def p_or(self):
        return self.binary(self.p_and, lambda: self.accept_kw("or", "orelse"), lambda op: "or", 1)

    def p_and(self):
        return self.binary(self.p_not, lambda: self.accept_kw("and", "andalso"), lambda op: "and", 2)

    def p_not(self):
        if self.accept_kw("not"):
            e = self.p_not()
            return Expr(f"not {wrap(e, 3)}", 3)
        if self.accept_kw("typeof"):                      # TypeOf x Is TextBox
            obj = self.chain(mode="object")
            if not self.accept_kw("is"):
                raise Unsure("TypeOf without Is")
            name = self.peek()
            if name is None or name.kind != "id":
                raise Unsure("TypeOf ... Is needs a type name")
            self.i += 1
            if self.accept_op("."):                       # TypeOf x Is VB.TextBox
                name = self.peek()
                self.i += 1
            return Expr(f"TypeOf({obj.text}, {py_str(name.text)})", 14)
        return self.p_cmp()

    def p_cmp(self):
        left = self.p_cat()
        while True:
            x = self.peek()
            if x is None:
                return left
            if x.kind == "op" and x.text in ("=", "<>", "<", ">", "<=", ">="):
                self.i += 1
                op = Translator.cmp_op(x.text)
            elif x.kind == "id" and x.low == "is":
                self.i += 1
                op = "is"
            elif x.kind == "id" and x.low == "like":
                self.i += 1
                right = self.p_cat()
                left = Expr(f"Like({left.text}, {right.text})", 14)
                continue
            else:
                return left
            right = self.p_cat()
            left = Expr(f"{wrap(left, 5)} {op} {wrap(right, 5)}", 4)

    def p_cat(self):
        parts = [self.p_add()]
        while self.accept_op("&"):
            parts.append(self.p_add())
        if len(parts) == 1:
            return parts[0]
        out = []
        for p in parts:
            out.append(wrap(p, 10) if p.is_str else f"CStr({p.text})")
        return Expr(" + ".join(out), 9, is_str=True)

    def p_add(self):
        left = self.p_mod()
        while True:
            op = self.accept_op("+", "-")
            if op is None:
                return left
            right = self.p_mod()
            if getattr(self.tr, "twips_mode", False):             # twips -> pixels, see st_assign
                for side in ("left", "right"):
                    e = left if side == "left" else right
                    if re.fullmatch(r"\d+", e.text) and int(e.text) >= 15:
                        e = Expr(str(int(round(int(e.text) / 15))), e.prec)
                        self.tr.twips_converted += 1
                        if side == "left":
                            left = e
                        else:
                            right = e
            both_str = left.is_str and right.is_str
            left = Expr(f"{wrap(left, 9)} {op} {wrap(right, 10)}", 9, is_str=both_str and op == "+")

    def p_mod(self):
        return self.binary(self.p_idiv, lambda: self.accept_kw("mod"), lambda op: "%", 10)

    def p_idiv(self):
        return self.binary(self.p_mul, lambda: self.accept_op("\\"), lambda op: "//", 10)

    def p_mul(self):
        return self.binary(self.p_unary, lambda: self.accept_op("*", "/"), lambda op: op, 10)

    def p_unary(self):
        op = self.accept_op("-", "+")
        if op:
            e = self.p_unary()
            return Expr(f"{op}{wrap(e, 11)}", 11)
        return self.p_pow()

    def p_pow(self):
        left = self.p_atom()
        while self.accept_op("^"):
            right = self.p_atom_unary()
            left = Expr(f"{wrap(left, 13)} ** {wrap(right, 12)}", 12)
        return left

    def p_atom_unary(self):
        op = self.accept_op("-", "+")
        if op:
            e = self.p_atom()
            return Expr(f"{op}{wrap(e, 11)}", 11)
        return self.p_atom()

    def p_atom(self):
        x = self.peek()
        if x is None:
            raise Unsure("expression ends too soon")
        if x.kind == "op" and x.text == "(":
            self.i += 1
            e = self.parse()
            if not self.accept_op(")"):
                raise Unsure("missing )")
            return Expr(f"({e.text})", 14, is_str=e.is_str, color_ok=e.color_ok)
        if x.kind == "str":
            self.i += 1
            s = x.text[1:-1].replace('""', '"')
            return Expr(py_str(s), 14, is_str=True, is_strlit=True, color_ok=True)
        if x.kind == "num":
            self.i += 1
            s = x.text.rstrip("%&!#@")
            if s.startswith("."):
                s = "0" + s
            if s.endswith("."):
                s = s[:-1]
            s = s.lstrip("0") or "0" if re.fullmatch(r"\d+", s) else s
            return Expr(s, 14)
        if x.kind == "hex":
            self.i += 1
            return Expr(hex(int(x.text[2:].rstrip("&"), 16)), 14)
        if x.kind == "oct":
            self.i += 1
            return Expr("0o" + x.text[2:].rstrip("&"), 14)
        if x.kind == "date":
            self.i += 1
            return Expr(f"CDate({py_str(x.text[1:-1])})", 14)
        if x.kind == "id" and x.low == "new":
            self.i += 1
            cls = self.peek()
            self.i += 1
            if cls.low == "collection":
                return Expr("Collection()", 14)
            if cls.low not in self.tr.project.forms:
                self.tr.todo(f"New {cls.text}: class modules aren't converted; "
                             f"write a Python class or use a library")
            return Expr(f"{cls.text}()", 14)
        if x.kind == "id" or (x.kind == "op" and x.text == "."):
            return self.chain()
        if x.kind == "op" and x.text == "#":                    # #1 in EOF(#1)
            self.i += 1
            return self.p_atom()
        raise Unsure(f"unexpected '{x.text}'")

    # ------------------------------------------------------------------ name chains
    def args(self):
        """After '(' : comma-separated args (empty ones allowed) up to ')'."""
        out = []
        if self.accept_op(")"):
            return out
        while True:
            x = self.peek()
            if x is not None and x.kind == "id" and x.low in ("byval", "byref") and \
                    self.peek(1) is not None and self.peek(1).text not in (",", ")"):
                self.i += 1                              # ByVal in a call: VB-only, drop it
                x = self.peek()
            if x is not None and x.kind == "op" and x.text in (",", ")"):
                out.append(None)
            else:
                # named argument  name:=value
                if x is not None and x.kind == "id" and self.peek(1) is not None and \
                        self.peek(1).text == ":=":
                    self.i += 2
                    e = self.parse()
                    out.append(Expr(f"{x.text}={e.text}", 14))
                    self.tr.todo(f"named argument {x.text}:= (check the Python name)")
                else:
                    out.append(self.parse())
            if self.accept_op(")"):
                return out
            if not self.accept_op(","):
                raise Unsure("missing , or ) in an argument list")

    @staticmethod
    def argtext(args, prefix=None):
        items = ([prefix] if prefix else []) + [a.text if a is not None else "None" for a in args]
        while items and items[-1] == "None" and len(items) > (1 if prefix else 0):
            items.pop()
        return ", ".join(items)

    def take_call(self):
        """If '(' follows directly, read the args."""
        x = self.peek()
        if x is not None and x.kind == "op" and x.text == "(":
            self.i += 1
            return self.args()
        return None

    def chain(self, mode="rvalue", extra_args=None):
        """A name with .members and (args). mode: rvalue, lvalue, call, object."""
        tr = self.tr
        tr.last_ctype = None
        tr.commport = False
        x = self.peek()
        ctype = None          # PanelWorks type of the current object, if known
        vbcls = None
        kind = None           # control, ctlarray, form, value, member, method
        form = tr.form
        is_str = False
        color_ok = False
        is_method = False

        if x.kind == "op" and x.text == ".":                          # inside With
            if not tr.with_stack:
                raise Unsure("'.' outside With")
            w = tr.with_stack[-1]
            text = w.text
            ctype, kind = getattr(w, "ctype", None), "control" if getattr(w, "ctype", None) else "value"
            vbcls = getattr(w, "vbcls", None)
        else:
            self.i += 1
            name, low = x.text, x.low
            if low == "me" and tr.has_f:
                text, ctype, kind = "f", "Form", "form"
            elif tr.has_f and low in form.controls:
                c = form.controls[low]
                text, ctype, vbcls = ctl_ref(c.name), c.ptype, c.vbclass
                kind = "ctlarray" if c.array else "control"
                if c.array:
                    a = self.take_call()
                    if a is not None:
                        text += f"({self.argtext(a)})"
                        kind = "control"
            elif tr.has_f and low in form.skipped:
                tr.todo(f"{name} wasn't converted ({form.skipped[low]})")
                text, kind = ctl_ref(name), "value"
            elif low in tr.project.forms and low != (form.name.lower() if form else ""):
                fi = tr.project.forms[low]
                text, ctype, kind, form = (f'f.Forms["{fi.name}"]' if tr.has_f else
                                           f'VBForm("{fi.name}")'), "Form", "form", fi
                if not tr.has_f:
                    tr.project.forms_from_modules.add(fi.name)
            elif form is not None and low == form.name.lower():
                text, ctype, kind = "f", "Form", "form"
            elif tr.proc is not None and (tr.proc_key(), low) in tr.statics:
                text = tr.statics[(tr.proc_key(), low)]
                kind = "array" if text.lower() in tr.module_arrays else "value"
            elif low in tr.locals:
                text = tr.locals[low]
                kind = "array" if low in tr.local_arrays else "value"
            elif tr.form_member(low) and not (self.peek() is not None and self.peek().text == "("):
                text, kind = f"f.{tr.form_member(low)}", "value"     # Caption = ... (Me. left out)
            elif low == "err" and "err" in tr.locals:
                text, kind = "Err", "value"
            elif low in tr.module_vars:
                text = tr.module_vars[low]
                kind = "array" if low in tr.module_arrays else "value"
            elif low in tr.consts:
                text, kind = tr.consts[low], "value"
            elif low in tr.procs and not tr.procs[low].kind.startswith("property"):
                p = tr.procs[low]
                a = self.take_call()
                if a is None and mode == "call" and extra_args is not None:
                    a = [tr.expr(q) if q else None for q in extra_args]
                    extra_args = None
                text = f"{p.name}({self.argtext(a or [], 'f' if tr.has_f else None)})"
                kind = "value"
            elif tr.module_sym(low):
                mname, mtr = tr.module_sym(low)
                if low in mtr.procs:
                    p = mtr.procs[low]
                    a = self.take_call()
                    if a is None and mode == "call" and extra_args is not None:
                        a = [tr.expr(q) if q else None for q in extra_args]
                        extra_args = None
                    text, kind = f"{mname}.{p.name}({self.argtext(a or [])})", "value"
                else:
                    sym = mtr.module_vars.get(low) or mtr.consts.get(low) or mtr.types.get(low)
                    text = f"{mname}.{sym}"
                    kind = "array" if low in mtr.module_arrays else "value"
            elif low in tr.declares or tr.project_declare(low):
                where = tr.project_declare(low) if low not in tr.declares else None
                api, lib = tr.declare_of(low)
                a = self.take_call() or ([tr.expr(q) if q else None for q in extra_args]
                                         if extra_args else [])
                extra_args = None
                text, kind = f"{name}({self.argtext(a)})", "value"
                if api.lower() in INI_SHIMS:
                    api = INI_SHIMS[api.lower()]
                    text = f"{api}({self.argtext(a)})"
                    k = INI_BUFFER_ARG.get(api.lower())
                    if k is not None:
                        buf = a[k].text if len(a) > k and a[k] is not None else ""
                        if re.fullmatch(r"[A-Za-z_]\w*", buf) and buf in tr.locals.values():
                            rest = a[:k] + a[k + 1:]
                            text = f"len({buf} := {api}({self.argtext(rest)}))"
                        else:
                            tr.todo(f"{api} fills in a string argument, which Python can't; "
                                    f"vbcompat's {api} returns the text instead (leave the "
                                    f"buffer argument out)")
                elif lib.startswith("wininet"):
                    pk = tr.proc_key() if tr.proc is not None else None
                    if pk not in tr.wininet_seen:
                        tr.wininet_seen.add(pk)
                        pname = f" in {tr.proc.name}" if tr.proc is not None else ""
                        tr.todo(f"a web request through WinINet{pname}: {WININET_NOTE}")
                    else:
                        tr.note("WinINet: part of the web request marked TODO above")
                else:
                    tr.todo(f"calls the Windows API function {name}"
                            + (f" (Declare in {where})" if where else ""))
            elif low in VB_FUNCS:
                fn = VB_FUNCS[low]
                a = self.take_call()
                if a is None and mode == "call" and extra_args is not None:
                    a = [tr.expr(q) if q else None for q in extra_args]
                    extra_args = None
                if a is None:
                    a = []
                    if low not in ZERO_ARG:
                        raise Unsure(f"{fn} needs arguments")
                pre = ("f" if tr.has_f else "None") if low in NEEDS_FORM else None
                text = f"{fn}({self.argtext(a, pre)})"
                kind, is_str = "value", low in STRING_FUNCS
                color_ok = low in ("rgb", "qbcolor")
            elif low in VB_CONSTS:
                text, kind = VB_CONSTS[low], "value"
                is_str = low in STRING_CONSTS
                color_ok = low in COLOR_CONSTS
            elif low in ("true", "false"):
                text, kind = name.title(), "value"
            elif low in ("nothing", "null"):
                text, kind = "None", "value"
            elif low == "empty":
                text, kind = '""', "value"
            elif low == "app":
                if self.accept_op(".") and self.peek() is not None:
                    member = self.peek().low
                    self.i += 1
                    if member == "path":
                        return Expr("f.AppPath" if tr.has_f else "App_Path()", 14, is_str=True)
                    if member in ("title", "exename", "productname"):
                        tr.todo(f"App.{member}")
                        return Expr(py_str(tr.project.title), 14, is_str=True)
                    raise Unsure(f"App.{member}")
                raise Unsure("App")
            elif low == "err":
                raise Unsure("Err used outside an On Error GoTo handler")
            elif low == "screen" and tr.has_f and pw_member("Form", "MousePointer") and \
                    self.peek() is not None and self.peek().text == "." and \
                    self.peek(1) is not None and self.peek(1).low == "mousepointer":
                self.i += 2                              # Screen.MousePointer -> the form's
                return Expr("f.MousePointer", 14)
            elif low == "controls" and self.peek() is not None and self.peek().text == "." and \
                    self.peek(1) is not None and self.peek(1).low in ("add", "remove"):
                raise Unsure("Controls.Add/Remove (controls made at run time) isn't converted")
            elif low in ("screen", "printer", "clipboard", "forms"):
                raise Unsure(f"{name} object isn't converted")
            elif low == "doevents":
                return Expr("f.root.update()" if tr.has_f else "None", 14)
            elif low in tr.types:
                text, kind = tr.types[low], "value"
            else:
                text, kind = safe(name), "value"
                if self.peek() is not None and self.peek().text == "(" and not self.peek().sp:
                    tr.todo(f"{name}(...): unknown array or function")

        # members and calls
        while True:
            x = self.peek()
            if x is None:
                break
            if x.kind == "op" and x.text == "(" and not (mode == "call" and x.sp):
                self.i += 1
                a = self.args()
                if kind == "array":
                    text += "".join(f"[{q.text}]" for q in a)
                    kind = "value"
                elif kind == "member" and not is_method:
                    text += "".join(f"[{q.text}]" for q in a)
                else:
                    text += f"({self.argtext(a)})"
                    kind = "value"
                continue
            if x.kind == "op" and x.text == "!":
                self.i += 1
                fld = self.peek()
                self.i += 1
                tr.todo(f"!{fld.text} (recordset field)")
                text += f"[{py_str(fld.text)}]"
                continue
            if not (x.kind == "op" and x.text == "."):
                break
            self.i += 1
            m = self.peek()
            if m is None:
                raise Unsure("name expected after '.'")
            self.i += 1
            mlow = m.low
            if kind == "form" and form is not None and mlow in form.controls:
                c = form.controls[mlow]
                text += f".{c.name}"
                ctype, vbcls = c.ptype, c.vbclass
                kind = "ctlarray" if c.array else "control"
                if c.array:
                    a = self.take_call()
                    if a is not None:
                        text += f"({self.argtext(a)})"
                        kind = "control"
                continue
            ftr = tr.project.form_tr.get(form.name.lower()) if kind == "form" and form else None
            if ftr is not None and (mlow in ftr.module_vars or mlow in ftr.consts):
                var = ftr.module_vars.get(mlow) or ftr.consts.get(mlow)
                if text == "f":
                    text = var
                    tr.note_assign(var)
                else:
                    text += f".code.{var}"
                kind, ctype = ("array" if mlow in ftr.module_arrays else "value"), None
                continue
            if ftr is not None and mlow in ftr.procs:
                pr = ftr.procs[mlow]
                a = self.take_call()
                if a is None and mode == "call" and extra_args is not None:
                    a = [tr.expr(q) if q else None for q in extra_args]
                    extra_args = None
                if text == "f":
                    text = f"{pr.name}({self.argtext(a or [], 'f')})"
                else:
                    text = f"{text}.code.{pr.name}({self.argtext(a or [], text)})"
                kind, ctype = "value", None
                continue
            if kind == "form" and mlow == "controls":
                text += ".objects"
                kind = "value"
                continue
            if ctype == "StatusBar" and mlow == "simpletext":     # VB's one-panel text
                text += ".Text"
                kind = "value"
                continue
            if ctype == "StatusBar" and mlow == "panels":          # .Panels(i).Text
                a = self.take_call()
                nxt, nxt2 = self.peek(), self.peek(1)
                if a and len(a) == 1 and nxt is not None and nxt.text == "." and \
                        nxt2 is not None and nxt2.low == "text":
                    self.i += 2
                    text += f".Panel({a[0].text})"
                    kind = "value"
                    tr.last_ctype = "StatusBar"
                    continue
                raise Unsure("StatusBar Panels: only .Panels(i).Text converts "
                             "(SetPanel(i, text) / Panel(i))")
            if kind == "ctlarray" and mlow in ("count", "ubound", "lbound"):
                text += "." + {"count": "Count", "ubound": "UBound", "lbound": "LBound"}[mlow]
                kind = "value"
                continue
            if ctype == "Serial" and mlow == "commport":
                text += ".Port"
                tr.commport = True
                ctype, kind, is_method = None, "member", False
                continue
            if ctype is not None:
                proper = pw_member(ctype, m.text)
                if proper is None:
                    alias = self.member_alias(ctype, mlow)
                    if alias:
                        proper = alias
                    else:
                        tr.todo(f"PanelWorks {ctype} has no '{m.text}'")
                        proper = m.text
                text += "." + proper
                is_method = pw_is_method(ctype, proper)
                tr.last_ctype = ctype
                is_str = proper in ("Text", "Caption", "SelText", "Tag")
                ctype, kind = None, ("method" if is_method else "member")
            else:
                text += "." + m.text
                is_method = False
                kind = "member"
                is_str = False
        # end of the chain
        if mode == "call":
            if extra_args is not None:
                a = [tr.expr(q) if q else None for q in extra_args]
                if kind in ("method", "member", "value") and text.endswith(")") and kind == "value" \
                        and not a:
                    return Expr(text, 14)
                return Expr(f"{text}({self.argtext(a)})", 14)
            if kind in ("method", "member") or (kind == "value" and not text.endswith(")")):
                return Expr(f"{text}()", 14)
            if kind in ("control", "ctlarray"):
                raise Unsure("a control on its own isn't a statement")
            return Expr(text, 14)
        if kind == "method" and mode != "object":
            text += "()"
        if tr.commport and mode == "rvalue" and text.endswith(".Port"):
            text = f'Val(Replace({text}, "COM", ""))'     # MSComm's CommPort was a number
        if kind == "control" and mode in ("rvalue", "lvalue") and vbcls:
            dp = DEFAULT_PROP.get(vbcls)
            proper = pw_member(ctype, dp) if dp else None
            if proper:
                text += "." + proper
                tr.last_ctype = ctype
                is_str = proper in ("Text", "Caption")
            else:
                tr.todo(f"{text} on its own: VB's default property isn't in PanelWorks")
        e = Expr(text, 14, is_str=is_str, color_ok=color_ok)
        if mode == "object":
            e.ctype = ctype
            e.vbcls = vbcls
        return e

    @staticmethod
    def member_alias(ctype, mlow):
        """VB member names with a different PanelWorks spelling."""
        if ctype == "CommandButton" and mlow == "value":
            return "Value"                      # Value = True becomes .Click() on assignment
        if ctype == "Serial":
            return {"commport": None, "input": "Input", "inbuffercount": None}.get(mlow)
        if ctype == "Form":
            return {"scalewidth": "Width", "scaleheight": "Height"}.get(mlow)
        return None




# ====================================================================================
# Project
# ====================================================================================
class Project:
    def __init__(self, title="Project1"):
        self.title = title
        self.form_tr = {}        # lower form name -> Translator (scanned before any is built)
        self.forms_from_modules = set()
        self.forms = {}          # lower -> FormInfo
        self.modules = []        # .bas module names, in order
        self.module_tr = {}      # name -> Translator


def read_text(path):
    with open(path, "rb") as fh:
        data = fh.read()
    for enc in ("utf-8", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def vb_name(lines, default):
    for ln in lines:
        m = re.match(r'\s*Attribute\s+VB_Name\s*=\s*"([^"]+)"', ln, re.I)
        if m:
            return m.group(1)
    return default


def convert(paths, outdir, annotate=False, title=None, startup=None, native_fonts=False):
    os.makedirs(outdir, exist_ok=True)
    proj = Project(title or "Project1")
    rep = Report()
    parsed_forms = []
    problems = rep.section("Files not converted")
    found = [os.path.dirname(os.path.abspath(p)) for p in paths if os.path.exists(p)]
    base = os.path.commonpath(found) if found else os.getcwd()
    for path in paths:
        if not os.path.exists(path):
            shown = os.path.relpath(os.path.abspath(path), base)   # as the project names it
            problems.append(f"`{shown}`: listed in the project but not found")
            continue
        text = read_text(path)
        ext = os.path.splitext(path)[1].lower()
        if ext == ".frm" and not text.lstrip().upper().startswith("VERSION"):
            problems.append(f"`{os.path.basename(path)}`: saved in VB's binary form format; "
                            f"open it in VB and save as text first")
            continue
        if ext == ".frm":
            root, code, objrefs = parse_frm(text)
            if root is None:
                print(f"skipped {path}: no form found", file=sys.stderr)
                continue
            name = vb_name(text.splitlines(), root.name)
            parsed_forms.append((path, name, root, code))
        elif ext == ".bas":
            lines = text.splitlines()
            name = vb_name(lines, os.path.splitext(os.path.basename(path))[0])
            proj.modules.append(name)
            proj.module_tr[name] = (path, lines)
        else:
            print(f"skipped {path}: only .frm and .bas files convert", file=sys.stderr)

    # layouts first: code needs to know every form's controls
    layouts = {}
    for path, name, root, code in parsed_forms:
        lc = LayoutConverter(root, path, rep, native_fonts=native_fonts)
        try:
            spec = lc.convert(name)
        except Exception as e:
            problems.append(f"`{os.path.basename(path)}`: layout failed ({type(e).__name__}: {e})")
            continue
        proj.forms[name.lower()] = lc.info
        layouts[name] = (lc, spec, code)
    # modules
    for name in list(proj.module_tr):
        path, lines = proj.module_tr[name]
        try:
            proj.module_tr[name] = Translator(name, lines, None, proj, annotate)
        except Exception as e:
            problems.append(f"`{os.path.basename(path)}` failed to read ({e})")
            del proj.module_tr[name]
            proj.modules.remove(name)

    summary = []
    for name, (lc, spec, code) in layouts.items():
        try:
            proj.form_tr[name.lower()] = Translator(name, code, lc.info, proj, annotate)
        except Exception:
            pass
    module_out = {}
    for name, tr in proj.module_tr.items():
        try:
            module_out[name] = tr.build()
        except Exception as e:
            problems.append(f"module `{name}` failed to convert ({type(e).__name__}: {e})")
    for name, (lc, spec, code) in layouts.items():
        try:
            tr = proj.form_tr.get(name.lower()) or Translator(name, code, lc.info, proj, annotate)
            py = tr.build()
        except Exception as e:
            problems.append(f"`{name}` code failed to convert ({type(e).__name__}: {e}); "
                            f"the layout was still written")
            tr = None
            py = (f"# {TODO}: vb2pw couldn't convert this form's code ({e}).\n"
                  f"# The original VB code is below.\n" +
                  "".join("# " + ln + "\n" for ln in code))
        with open(os.path.join(outdir, f"{name}.json"), "w", encoding="utf-8") as fh:
            json.dump(spec, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        with open(os.path.join(outdir, f"{name}.py"), "w", encoding="utf-8") as fh:
            fh.write(py)
        for fname, data in lc.pictures.items():
            with open(os.path.join(outdir, fname), "wb") as fh:
                fh.write(data)
        items = rep.section(f"Form {name}  ({name}.json, {name}.py)")
        items.append(f"{len(spec['objects'])} controls converted"
                     + (f", {len(spec.get('menu', []))} menus" if spec.get("menu") else ""))
        items += [f"Not converted: {s}" for s in lc.skipped_items]
        items += lc.notes
        if tr is not None and getattr(tr, "twips_notes", 0):
            items.append(f"{tr.twips_notes} position/size line{'s' if tr.twips_notes != 1 else ''} "
                         f"in code had their twips numbers divided by 15 (marked in {name}.py); "
                         f"check they look right")
        todos = tr.todos if tr else ["code not converted"]
        if todos:
            items.append(f"{len(todos)} code line{'s' if len(todos) != 1 else ''} marked {TODO} "
                         f"in {name}.py:")
            items += [f"  {t.replace(TODO + ': ', '')}" for t in dict.fromkeys(todos)]
        summary.append((name, len(spec["objects"]), len(lc.skipped_items), len(todos)))
    for name, tr in proj.module_tr.items():
        if name not in module_out:
            continue
        py = module_out[name]
        with open(os.path.join(outdir, f"{name}.py"), "w", encoding="utf-8") as fh:
            fh.write(py)
        items = rep.section(f"Module {name}  ({name}.py)")
        if tr.todos:
            items.append(f"{len(tr.todos)} code line{'s' if len(tr.todos) != 1 else ''} marked {TODO}:")
            items += [f"  {t.replace(TODO + ': ', '')}" for t in dict.fromkeys(tr.todos)]
        summary.append((name, 0, 0, len(tr.todos)))
    shutil.copy(os.path.join(HERE, "vbcompat.py"), os.path.join(outdir, "vbcompat.py"))

    first = startup or (parsed_forms[0][1] if parsed_forms else None)
    header = (f"# Conversion report: {proj.title}\n\nMade by vb2pw {__version__} on "
              f"{datetime.date.today().isoformat()}.")
    if first:
        header += (f"\n\nRun it:  `python -m panelworks {first}.json`  "
                   f"(or open it in the designer: `python -m panelworks --design {first}.json`)")
    with open(os.path.join(outdir, "CONVERSION_REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write(rep.markdown(header))
    return summary, first


def read_vbp(path):
    folder = os.path.dirname(os.path.abspath(path))
    files, title, startup = [], None, None
    if path.lower().endswith(".mak"):                 # VB3/VB4 project: one file per line
        for ln in read_text(path).splitlines():
            ln = ln.strip()
            if re.search(r"\.(frm|bas)$", ln, re.I) and "=" not in ln:
                files.append(os.path.join(folder, ln))
            elif ln.lower().startswith("form=") or ln.lower().startswith("module="):
                files.append(os.path.join(folder, ln.split("=", 1)[1].split(";")[-1].strip()))
        return [p.replace("\\", os.sep) for p in files], \
            os.path.splitext(os.path.basename(path))[0], None
    for ln in read_text(path).splitlines():
        if "=" not in ln:
            continue
        k, v = ln.split("=", 1)
        k = k.strip().lower()
        v = v.strip()
        if k == "form":
            files.append(os.path.join(folder, v))
        elif k == "module":
            files.append(os.path.join(folder, v.split(";")[-1].strip()))
        elif k in ("class", "usercontrol", "designer", "propertypage"):
            print(f"note: {k} {v} isn't converted", file=sys.stderr)
        elif k == "name":
            title = v.strip('"')
        elif k == "startup":
            startup = v.strip('"')
    if startup and startup.lower() == "sub main":
        print("note: the project starts in Sub Main; call it from the first form's Form_Load",
              file=sys.stderr)
        startup = None
    return [p.replace("\\", os.sep) for p in files], title, startup


def main(argv=None):
    ap = argparse.ArgumentParser(prog="vb2pw", description="Convert Visual Basic 6 forms and "
                                 "projects (.vbp, .frm, .bas) to PanelWorks.")
    ap.add_argument("inputs", nargs="+", help=".vbp or .mak project, or .frm/.bas files")
    ap.add_argument("-o", "--out", help="output folder (default: <name>_panelworks)")
    ap.add_argument("--annotate", action="store_true",
                    help="keep every VB line as a comment above its Python")
    ap.add_argument("--native-fonts", action="store_true",
                    help="leave VB's default 8pt font out, so controls use PanelWorks' own font")
    ap.add_argument("--version", action="version", version=f"vb2pw {__version__}")
    a = ap.parse_args(argv)
    paths, title, startup = [], None, None
    for p in a.inputs:
        if p.lower().endswith((".vbp", ".mak")):
            files, title, startup = read_vbp(p)
            paths += files
        else:
            paths.append(p)
    base = os.path.splitext(os.path.basename(a.inputs[0]))[0]
    out = a.out or f"{base}_panelworks"
    summary, first = convert(paths, out, a.annotate, title or base, startup, a.native_fonts)
    for name, ncontrols, nskipped, ntodo in summary:
        bits = []
        if ncontrols:
            bits.append(f"{ncontrols} controls")
        if nskipped:
            bits.append(f"{nskipped} not converted")
        bits.append(f"{ntodo} TODO" if ntodo else "no TODOs")
        print(f"  {name}: {', '.join(bits)}")
    print(f"Wrote {out}{os.sep}  (see CONVERSION_REPORT.md)")
    if first:
        print(f"Run: python -m panelworks {os.path.join(out, first + '.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
