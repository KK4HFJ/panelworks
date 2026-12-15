"""vbcompat: Visual Basic 6 functions and constants for code converted by vb2pw.

Converted PanelWorks code does `from vbcompat import *`, so it can keep calling
Mid, Val, Format, MsgBox, Open/Print #... the way the original VB did, with VB's
rules (1-based strings, Val that stops at the first bad character, banker's
rounding in CInt). Plain Python is always fine too; use whichever reads better.

MIT license, part of vb2pw for PanelWorks.
"""
import datetime as _dt
import math as _math
import os as _os
import random as _random
import time as _time

# ---------------------------------------------------------------- constants
vbCrLf = "\r\n"
vbCr = "\r"
vbLf = "\n"
vbNewLine = "\n"
vbTab = "\t"
vbBack = "\b"
vbNullString = ""
vbNullChar = "\0"

vbOKOnly, vbOKCancel, vbAbortRetryIgnore, vbYesNoCancel, vbYesNo, vbRetryCancel = 0, 1, 2, 3, 4, 5
vbCritical, vbQuestion, vbExclamation, vbInformation = 16, 32, 48, 64
vbDefaultButton1, vbDefaultButton2, vbDefaultButton3 = 0, 256, 512
vbApplicationModal, vbSystemModal = 0, 4096
vbOK, vbCancel, vbAbort, vbRetry, vbIgnore, vbYes, vbNo = 1, 2, 3, 4, 5, 6, 7

vbModal, vbModeless = 1, 0
vbUnchecked, vbChecked, vbGrayed = 0, 1, 2

vbBlack = "#000000"
vbRed = "#ff0000"
vbGreen = "#00ff00"
vbYellow = "#ffff00"
vbBlue = "#0000ff"
vbMagenta = "#ff00ff"
vbCyan = "#00ffff"
vbWhite = "#ffffff"

vbKeyBack, vbKeyTab, vbKeyReturn, vbKeyEscape, vbKeySpace = 8, 9, 13, 27, 32
vbKeyDelete = 46
vbKey0, vbKey9, vbKeyA, vbKeyZ = 48, 57, 65, 90

vbBinaryCompare, vbTextCompare = 0, 1

vbDefault, vbArrow, vbCrosshair, vbIbeam = 0, 1, 2, 3            # MousePointer
vbHourglass, vbArrowHourglass, vbArrowQuestion, vbSizeAll = 11, 13, 14, 15
vbNormal, vbMinimized, vbMaximized = 0, 1, 2                      # WindowState
vbKeyLeft, vbKeyUp, vbKeyRight, vbKeyDown, vbKeyF1 = 37, 38, 39, 40, 112
vbShiftMask, vbCtrlMask, vbAltMask = 1, 2, 4                      # Shift argument
vbLeftButton, vbRightButton, vbMiddleButton = 1, 2, 4             # Button argument


# ---------------------------------------------------------------- conversion
def Val(s):
    """VB's Val: reads a number from the start of a string, ignoring spaces;
    stops at the first character that doesn't fit. Val("12abc") is 12, Val("x") is 0.
    Handles &H and &O. Returns an int when the value is whole."""
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return s
    s = str(s).replace(" ", "").replace("\t", "")
    if s[:2].upper() == "&H":
        digits = ""
        for ch in s[2:]:
            if ch.upper() in "0123456789ABCDEF":
                digits += ch
            else:
                break
        return int(digits, 16) if digits else 0
    if s[:2].upper() == "&O":
        digits = ""
        for ch in s[2:]:
            if ch in "01234567":
                digits += ch
            else:
                break
        return int(digits, 8) if digits else 0
    best = 0
    for i in range(len(s), 0, -1):          # longest leading piece that parses
        piece = s[:i]
        if piece[-1:] in "eE+-.":
            continue
        try:
            v = float(piece)
        except ValueError:
            continue
        best = v
        break
    return int(best) if float(best).is_integer() and abs(best) < 1e15 else best


def _num(x):
    if isinstance(x, bool):
        return -1 if x else 0                 # VB's True is -1
    if isinstance(x, (int, float)):
        return x
    if x is None or x == "":
        return 0
    s = str(x).strip()
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            raise ValueError(f"Type mismatch: {x!r} is not a number")


def CInt(x): return int(round(_num(x)))         # Python's round is banker's rounding, like VB
CLng = CInt
CByte = CInt
def CSng(x): return float(_num(x))
CDbl = CSng
CCur = CSng
def CDec(x): return float(_num(x))
def CBool(x):
    if isinstance(x, str):
        if x.strip().lower() in ("true", "yes"):
            return True
        if x.strip().lower() in ("false", "no", ""):
            return False
    return _num(x) != 0
def CStr(x):
    if isinstance(x, bool):
        return "True" if x else "False"
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return "" if x is None else str(x)
def Str(x):
    s = CStr(x)
    return s if s.startswith("-") else " " + s
def CVar(x): return x
def Int(x): return _math.floor(_num(x))
def Fix(x): return int(_num(x))
def Abs(x): return abs(_num(x))
def Sgn(x):
    x = _num(x)
    return (x > 0) - (x < 0)
def Sqr(x): return _math.sqrt(_num(x))
def Exp(x): return _math.exp(_num(x))
def Log(x): return _math.log(_num(x))
def Sin(x): return _math.sin(_num(x))
def Cos(x): return _math.cos(_num(x))
def Tan(x): return _math.tan(_num(x))
def Atn(x): return _math.atan(_num(x))
def Round(x, digits=0):
    r = round(_num(x), int(digits))
    return int(r) if digits == 0 else r
def Hex(x): return format(int(_num(x)), "X")
def Oct(x): return format(int(_num(x)), "o")


def Rnd(x=1):
    return _random.random()


def Randomize(seed=None):
    _random.seed(seed)


def IsNumeric(x):
    if isinstance(x, bool):
        return True
    if isinstance(x, (int, float)):
        return True
    try:
        float(str(x).strip())
        return True
    except ValueError:
        return False


def IsEmpty(x): return x is None or x == ""
def IsNull(x): return x is None
def IsArray(x): return isinstance(x, list)
def IsDate(x):
    try:
        CDate(x)
        return True
    except Exception:
        return False


def IIf(cond, a, b): return a if cond else b


_VB_TYPES = {"hscrollbar": "Slider", "vscrollbar": "Slider", "image": "PictureBox",
             "line": "Shape", "mscomm": "Serial", "sstab": "TabStrip", "msflexgrid": "Grid",
             "richtextbox": "TextBox"}


def TypeOf(obj, type_name):
    """VB's TypeOf obj Is TypeName, for PanelWorks controls (and Collection, Form...).
    'Control' and 'Object' match any control."""
    t = str(type_name).lower()
    if t in ("object", "variant"):
        return obj is not None
    kind = getattr(obj, "TYPE", None) or type(obj).__name__
    if t == "control":
        return getattr(obj, "TYPE", None) not in (None, "Form")
    want = _VB_TYPES.get(t, type_name)
    return str(kind).lower() == str(want).lower()


def Choose(index, *choices):
    i = int(_num(index))
    return choices[i - 1] if 1 <= i <= len(choices) else None


# ---------------------------------------------------------------- strings
def Len(s):
    return 0 if s is None else len(CStr(s))
def Left(s, n): return CStr(s)[:max(0, int(n))]
def Right(s, n):
    s, n = CStr(s), int(n)
    return s[-n:] if n > 0 else ""
def Mid(s, start, length=None):
    s, start = CStr(s), int(start)
    if start < 1:
        raise ValueError("Mid: start must be 1 or more")
    return s[start - 1:] if length is None else s[start - 1:start - 1 + int(length)]
def UCase(s): return CStr(s).upper()
def LCase(s): return CStr(s).lower()
def Trim(s): return CStr(s).strip(" ")
def LTrim(s): return CStr(s).lstrip(" ")
def RTrim(s): return CStr(s).rstrip(" ")
def Space(n): return " " * int(n)
def String(n, ch): return (chr(ch) if isinstance(ch, int) else CStr(ch)[:1]) * int(n)
def StrReverse(s): return CStr(s)[::-1]
def Chr(n): return chr(int(n))
def Asc(s): return ord(CStr(s)[0])
ChrW, AscW = Chr, Asc


def InStr(*args):
    """InStr([start,] s1, s2 [, compare]): 1-based position, 0 if not found."""
    if len(args) >= 3 and isinstance(args[0], (int, float)) and not isinstance(args[0], bool):
        start, s1, s2 = int(args[0]), CStr(args[1]), CStr(args[2])
        compare = args[3] if len(args) > 3 else 0
    else:
        start, s1, s2 = 1, CStr(args[0]), CStr(args[1])
        compare = args[2] if len(args) > 2 else 0
    if compare == vbTextCompare:
        s1, s2 = s1.lower(), s2.lower()
    return s1.find(s2, start - 1) + 1


def InStrRev(s1, s2, start=-1, compare=0):
    s1, s2 = CStr(s1), CStr(s2)
    if compare == vbTextCompare:
        s1, s2 = s1.lower(), s2.lower()
    end = len(s1) if start == -1 else int(start)
    return s1.rfind(s2, 0, end) + 1


def Replace(s, find, repl, start=1, count=-1, compare=0):
    s = CStr(s)[int(start) - 1:]
    return s.replace(CStr(find), CStr(repl), int(count))


def StrComp(a, b, compare=0):
    a, b = CStr(a), CStr(b)
    if compare == vbTextCompare:
        a, b = a.lower(), b.lower()
    return (a > b) - (a < b)


def Split(s, delim=" ", limit=-1, compare=0):
    s = CStr(s)
    if s == "":
        return []
    return s.split(CStr(delim), int(limit) if limit != -1 else -1)


def Join(items, delim=" "):
    return CStr(delim).join(CStr(x) for x in items)


# ---------------------------------------------------------------- arrays
def UBound(a, dim=1):
    for _ in range(int(dim) - 1):
        a = a[0]
    return len(a) - 1


def LBound(a, dim=1):
    return 0


def Array(*items):
    return list(items)


def DimArray(*bounds, default=0):
    """Dim a(10) -> DimArray(10): 11 elements, 0..10, like VB.
    Dim a(3, 4) -> DimArray(3, 4): a nested list, used as a[i][j]."""
    if not bounds:
        return []
    n = int(bounds[0]) + 1
    if len(bounds) == 1:
        return [default] * n
    return [DimArray(*bounds[1:], default=default) for _ in range(n)]


def ReDim(old, *bounds, preserve=False, default=0):
    """ReDim [Preserve] a(n): a new array, keeping the old values if preserve."""
    new = DimArray(*bounds, default=default)
    if preserve and old:
        for i in range(min(len(old), len(new))):
            new[i] = old[i]
    return new


class Collection:
    """VB's Collection: 1-based, optional string keys."""
    def __init__(self):
        self._items, self._keys = [], []

    def Add(self, item, key=None, before=None, after=None):
        if key is not None and str(key).lower() in self._keys:
            raise KeyError(f"Collection: key {key!r} already used")
        k = None if key is None else str(key).lower()
        if before is not None:
            i = self._index(before)
            self._items.insert(i, item); self._keys.insert(i, k)
        elif after is not None:
            i = self._index(after) + 1
            self._items.insert(i, item); self._keys.insert(i, k)
        else:
            self._items.append(item); self._keys.append(k)

    def _index(self, which):
        if isinstance(which, str):
            return self._keys.index(which.lower())
        return int(which) - 1

    def Item(self, which): return self._items[self._index(which)]
    __call__ = Item

    def Remove(self, which):
        i = self._index(which)
        del self._items[i]; del self._keys[i]

    @property
    def Count(self): return len(self._items)

    def __iter__(self): return iter(list(self._items))
    def __len__(self): return len(self._items)


# ---------------------------------------------------------------- dates and times
def Now(): return _dt.datetime.now()
def Date(): return _dt.date.today()
def Time(): return _dt.datetime.now().time().replace(microsecond=0)
def Timer():
    n = _dt.datetime.now()
    return n.hour * 3600 + n.minute * 60 + n.second + n.microsecond / 1e6
def Year(d): return CDate(d).year
def Month(d): return CDate(d).month
def Day(d): return CDate(d).day
def Hour(d): return CDate(d).hour
def Minute(d): return CDate(d).minute
def Second(d): return CDate(d).second
def Weekday(d): return (CDate(d).weekday() + 1) % 7 + 1     # Sunday = 1
def DateSerial(y, m, d): return _dt.datetime(int(y), int(m), int(d))
def TimeSerial(h, m, s): return _dt.datetime(1899, 12, 30, int(h), int(m), int(s))


def CDate(x):
    if isinstance(x, _dt.datetime):
        return x
    if isinstance(x, _dt.date):
        return _dt.datetime(x.year, x.month, x.day)
    if isinstance(x, _dt.time):
        return _dt.datetime.combine(_dt.date(1899, 12, 30), x)
    s = CStr(x).strip()
    for fmt in ("%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d", "%H:%M:%S", "%I:%M:%S %p", "%H:%M", "%d-%b-%Y"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    raise ValueError(f"Type mismatch: {x!r} is not a date")


def DateAdd(interval, n, d):
    d, n = CDate(d), _num(n)
    unit = {"s": "seconds", "n": "minutes", "h": "hours", "d": "days", "y": "days",
            "w": "days", "ww": "weeks"}.get(interval.lower())
    if unit:
        return d + _dt.timedelta(**{unit: n})
    if interval.lower() in ("m", "q", "yyyy"):
        months = int(n) * {"m": 1, "q": 3, "yyyy": 12}[interval.lower()]
        y, m = divmod(d.month - 1 + months, 12)
        return d.replace(year=d.year + y, month=m + 1)
    raise ValueError(f"DateAdd: unknown interval {interval!r}")


def DateDiff(interval, d1, d2):
    d1, d2 = CDate(d1), CDate(d2)
    secs = (d2 - d1).total_seconds()
    i = interval.lower()
    if i == "yyyy":
        return d2.year - d1.year
    if i == "m":
        return (d2.year - d1.year) * 12 + d2.month - d1.month
    per = {"s": 1, "n": 60, "h": 3600, "d": 86400, "y": 86400, "w": 604800, "ww": 604800}
    return int(secs // per[i])


# ---------------------------------------------------------------- Format
_NAMED = {"general number": "", "standard": "#,##0.00", "fixed": "0.00", "percent": "0.00%",
          "currency": "$#,##0.00"}
_NAMED_DATES = {"general date": "%m/%d/%Y %I:%M:%S %p", "long date": "%A, %B %d, %Y",
                "short date": "%m/%d/%Y", "long time": "%I:%M:%S %p", "medium time": "%I:%M %p",
                "short time": "%H:%M"}


def Format(x, fmt=""):
    """The common VB Format strings: "0.00", "#,##0", "0%", "000", "Currency", "Fixed",
    "Standard", "Percent", and dates ("yyyy-mm-dd hh:nn:ss", "Short Date", "Long Time"...).
    Anything else falls back to str()."""
    if fmt is None or fmt == "":
        return CStr(x)
    low = fmt.lower()
    if isinstance(x, (_dt.date, _dt.time)) or low in _NAMED_DATES or any(
            t in low for t in ("yy", "dd", "hh", "nn", "ss")):
        d = CDate(x)
        if low in _NAMED_DATES:
            return d.strftime(_NAMED_DATES[low])
        return _format_date(d, fmt)
    fmt = _NAMED.get(low, fmt)
    if fmt == "":
        return CStr(x)
    v = _num(x)
    prefix = ""
    if fmt.startswith("$"):
        prefix, fmt = "$", fmt[1:]
    pct = fmt.endswith("%")
    if pct:
        v, fmt = v * 100, fmt[:-1]
    whole, _, frac = fmt.partition(".")
    decimals = len(frac)
    min_int = whole.replace(",", "").count("0")
    s = f"{abs(v):,.{decimals}f}" if "," in whole else f"{abs(v):.{decimals}f}"
    if decimals and frac.count("#") == len(frac):     # "#.##": optional decimals
        s = s.rstrip("0").rstrip(".")
    ip, dot, fp = s.partition(".")
    digits = ip.replace(",", "")
    if len(digits) < min_int:
        digits = digits.zfill(min_int)
        ip = f"{int(digits):,}".zfill(min_int) if "," in whole else digits
    if min_int == 0 and ip == "0":
        ip = ""
    s = ip + dot + fp
    return ("-" if v < 0 and float(s or 0) != 0 else "") + prefix + s + ("%" if pct else "")


def _format_date(d, fmt):
    out, i, low = "", 0, fmt.lower()
    while i < len(fmt):
        for tok, val in (("yyyy", f"{d.year:04d}"), ("yy", f"{d.year % 100:02d}"),
                         ("mmmm", d.strftime("%B")), ("mmm", d.strftime("%b")),
                         ("dddd", d.strftime("%A")), ("ddd", d.strftime("%a")),
                         ("dd", f"{d.day:02d}"), ("hh", None), ("nn", f"{d.minute:02d}"),
                         ("ss", f"{d.second:02d}"), ("am/pm", d.strftime("%p")),
                         ("mm", None), ("d", str(d.day)), ("h", str(d.hour)),
                         ("m", str(d.month)), ("n", str(d.minute)), ("s", str(d.second))):
            if low.startswith(tok, i):
                if tok == "hh":
                    h = d.hour % 12 or 12 if "am/pm" in low else d.hour
                    val = f"{h:02d}"
                elif tok == "mm":                 # minutes right after hours, else month
                    val = f"{d.minute:02d}" if out.rstrip().endswith(":") else f"{d.month:02d}"
                out += val
                i += len(tok)
                break
        else:
            out += fmt[i]
            i += 1
    return out


# ---------------------------------------------------------------- dialogs
def MsgBox(f, prompt, buttons=0, title=None):
    """VB's MsgBox, returning vbYes, vbNo, vbOK... f is the form (the converter adds it)."""
    from tkinter import messagebox
    title = title or (f.Caption if f is not None else "")
    parent = getattr(f, "root", None)
    kind = buttons & 7
    icon = buttons & 0x70
    if kind == vbYesNo:
        return vbYes if messagebox.askyesno(title, CStr(prompt), parent=parent) else vbNo
    if kind == vbYesNoCancel:
        r = messagebox.askyesnocancel(title, CStr(prompt), parent=parent)
        return vbCancel if r is None else (vbYes if r else vbNo)
    if kind == vbOKCancel:
        return vbOK if messagebox.askokcancel(title, CStr(prompt), parent=parent) else vbCancel
    if kind == vbRetryCancel:
        return vbRetry if messagebox.askretrycancel(title, CStr(prompt), parent=parent) else vbCancel
    if icon == vbCritical:
        messagebox.showerror(title, CStr(prompt), parent=parent)
    elif icon == vbExclamation:
        messagebox.showwarning(title, CStr(prompt), parent=parent)
    else:
        messagebox.showinfo(title, CStr(prompt), parent=parent)
    return vbOK


def InputBox(f, prompt, title=None, default=""):
    """VB's InputBox: returns "" if cancelled, as VB does."""
    from tkinter import simpledialog
    r = simpledialog.askstring(title or (f.Caption if f is not None else ""), CStr(prompt),
                               initialvalue=CStr(default), parent=getattr(f, "root", None))
    return "" if r is None else r


def RGB(r, g, b):
    """A PanelWorks color string: RGB(255, 0, 0) is "#ff0000"."""
    return "#%02x%02x%02x" % (int(r) & 255, int(g) & 255, int(b) & 255)


def QBColor(n):
    # QuickBASIC's 16 colors: 1 is dark blue, 4 is dark red, 15 is white
    return ["#000000", "#000080", "#008000", "#008080", "#800000", "#800080", "#808000", "#c0c0c0",
            "#808080", "#0000ff", "#00ff00", "#00ffff", "#ff0000", "#ff00ff", "#ffff00",
            "#ffffff"][int(n) & 15]


# VB's system colours, in the order of Windows' GetSysColor (0x80000000 + index), and the
# classic Windows colour each one draws as here.
(vbScrollBars, vbDesktop, vbActiveTitleBar, vbInactiveTitleBar, vbMenuBar, vbWindowBackground,
 vbWindowFrame, vbMenuText, vbWindowText, vbTitleBarText, vbActiveBorder, vbInactiveBorder,
 vbApplicationWorkspace, vbHighlight, vbHighlightText, vbButtonFace, vbButtonShadow,
 vbGrayText, vbButtonText, vbInactiveCaptionText, vb3DHighlight, vb3DDKShadow, vb3DLight,
 vbInfoText, vbInfoBackground) = range(0x80000000, 0x80000000 + 25)
_SYSCOLORS = dict(zip(range(0x80000000, 0x80000000 + 25), (
    "#c8c8c8", "#000000", "#99b4d1", "#bfcddb", "#f0f0f0", "#ffffff", "#646464", "#000000",
    "#000000", "#000000", "#b4b4b4", "#f4f7fc", "#ababab", "#0078d7", "#ffffff", "#f0f0f0",
    "#a0a0a0", "#6d6d6d", "#000000", "#000000", "#ffffff", "#696969", "#e3e3e3", "#000000",
    "#ffffe1")))


def VBColor(c):
    """A VB color number (&H00BBGGRR&, or a system color) -> "#rrggbb". Strings pass through."""
    if isinstance(c, str) or c is None:
        return c
    c = int(c) & 0xFFFFFFFF
    if c & 0x80000000:
        return _SYSCOLORS.get(c, "#f0f0f0")
    return "#%02x%02x%02x" % (c & 255, (c >> 8) & 255, (c >> 16) & 255)


def VBRange(start, stop, step=1):
    """VB's For loop for non-integer bounds or a variable Step (stop is included)."""
    if step == 0:
        raise ValueError("For ... Step 0 never ends")
    i = start
    while (step > 0 and i <= stop + 1e-9) or (step < 0 and i >= stop - 1e-9):
        yield i
        i += step


def Like(s, pattern):
    """VB's Like: * ? # [a-z] [!a-z]"""
    import re as _re
    rx, i, p = "", 0, CStr(pattern)
    while i < len(p):
        ch = p[i]
        if ch == "*":
            rx += ".*"
        elif ch == "?":
            rx += "."
        elif ch == "#":
            rx += r"\d"
        elif ch == "[":
            j = p.index("]", i)
            body = p[i + 1:j]
            rx += "[" + ("^" + body[1:] if body.startswith("!") else body) + "]"
            i = j
        else:
            rx += _re.escape(ch)
        i += 1
    return _re.fullmatch(rx, CStr(s), _re.S) is not None


class ErrObject:
    """What Err looks like inside a converted On Error GoTo handler."""
    def __init__(self, exc=None):
        self.exception = exc
        self.Number = getattr(exc, "errno", None) or (0 if exc is None else 1)
        self.Description = "" if exc is None else (str(exc) or type(exc).__name__)
        self.Source = type(exc).__name__ if exc is not None else ""

    def Clear(self):
        self.__init__(None)

    def Raise(self, number, source="", description=""):
        raise RuntimeError(description or f"Error {number}")


_forms = {}


def RegisterForm(f, name):
    """Converted forms call this in Form_Load so module code can reach them by name."""
    _forms[name.lower()] = f


def VBForm(name):
    """A form by name, for module code that wrote Form1.Label1.Caption in VB."""
    f = _forms.get(name.lower())
    if f is not None and not getattr(f, "_closing", False):
        return f
    for g in list(_forms.values()):
        try:
            return g.Forms[name]
        except Exception:
            pass
    raise RuntimeError(f"Form {name} isn't open. In VB, naming a form loaded it; "
                       f"in PanelWorks, show it first: f.Show(\"{name}\")")


def Environ(name): return _os.environ.get(CStr(name), "")
def Command(): return " ".join(__import__("sys").argv[1:])
def Shell(cmd, style=1):
    import subprocess
    return subprocess.Popen(cmd, shell=True).pid
def Sleep(ms): _time.sleep(_num(ms) / 1000)


# ---------------------------------------------------------------- files (Open/Print #/Line Input #)
_files = {}


def FreeFile():
    n = 1
    while n in _files:
        n += 1
    return n


def VBOpen(num, path, mode="Input"):
    """Open path For Input|Output|Append|Binary|Random As #num"""
    m = {"input": "r", "output": "w", "append": "a"}.get(mode.lower())
    if m is None:
        raise NotImplementedError(f"Open ... For {mode}: not converted; use Python's open()")
    path = CStr(path)
    if _os.sep == "/":
        path = path.replace("\\", "/")          # App.Path & "\file.txt" on Linux/macOS
    _files[int(num)] = open(path, m, encoding="cp1252", newline="")


def VBClose(*nums):
    for n in (nums or list(_files)):
        fh = _files.pop(int(n), None)
        if fh:
            fh.close()


def VBPrint(num, *parts, newline=True):
    """Print #n, a; b   ->  VBPrint(n, a, b). A trailing ; becomes newline=False."""
    _files[int(num)].write("".join(CStr(p) for p in parts) + ("\r\n" if newline else ""))


def VBWrite(num, *items):
    """Write #n, a, b: strings quoted, comma separated."""
    out = ",".join('"' + x + '"' if isinstance(x, str) else CStr(x) for x in items)
    _files[int(num)].write(out + "\r\n")


def VBLineInput(num):
    line = _files[int(num)].readline()
    if line == "":
        raise EOFError("Input past end of file")
    return line.rstrip("\r\n")


def VBInput(num, count):
    """Input #n, a, b -> a, b = VBInput(n, 2): reads comma-separated fields."""
    import csv
    fh = _files[int(num)]
    out = []
    while len(out) < count:
        line = fh.readline()
        if line == "":
            raise EOFError("Input past end of file")
        for field in next(csv.reader([line.rstrip("\r\n")])):
            out.append(Val(field) if IsNumeric(field) else field)
    vals = out[:count]
    return vals[0] if count == 1 else vals


def EOF(num):
    fh = _files[int(num)]
    pos = fh.tell()
    more = fh.read(1)
    fh.seek(pos)
    return more == ""


def LOF(num):
    return _os.fstat(_files[int(num)].fileno()).st_size


def Dir(path=""):
    import glob
    hits = glob.glob(CStr(path))
    return _os.path.basename(hits[0]) if hits else ""


def Kill(path):
    _os.remove(CStr(path))


def FileLen(path):
    return _os.path.getsize(CStr(path))


def App_Path(f=None):
    """VB's App.Path. With a form, the form's AppPath; from a module, the folder the
    converted program lives in (this file sits beside it), or the .exe's folder when built."""
    if f is not None and hasattr(f, "AppPath"):
        return f.AppPath
    import sys as _sys
    if getattr(_sys, "frozen", False):
        return _os.path.dirname(_os.path.abspath(_sys.executable))
    return _os.path.dirname(_os.path.abspath(__file__))


# ---------------------------------------------------------------- INI files
# The Windows API's private-profile calls, on Python's configparser, so a VB program's
# Declare Function GetPrivateProfileString ... Lib "kernel32" works anywhere. Sections and
# keys match ignoring case, as on Windows. vb2pw writes the reading calls as
#     v = len(RetVal := GetPrivateProfileString(Section, Key, "", 255, path))
# because Python can't fill in a string argument the way VB's buffer was filled in.
# Differences: writing rewrites the file, so comments in it are lost, and vbNullString is
# "" in Python, so WritePrivateProfileString(sec, key, vbNullString, path) writes an empty
# value instead of deleting the key. Pass None to delete.

def _ini_path(path):
    path = CStr(path)
    if _os.sep != "\\":
        path = path.replace("\\", _os.sep)
    return path


def _ini_read(path):
    import configparser
    cp = configparser.ConfigParser(interpolation=None, strict=False, allow_no_value=True,
                                   delimiters=("=",), comment_prefixes=(";", "#"))
    cp.optionxform = str
    try:
        with open(_ini_path(path), encoding="utf-8", errors="replace") as fh:
            cp.read_file(fh)
    except (OSError, configparser.Error):
        pass
    return cp


def _ini_section(cp, section):
    for name in cp.sections():
        if name.lower() == CStr(section).lower():
            return name
    return None


def _ini_key(cp, sec, key):
    for name in cp[sec]:
        if name.lower() == CStr(key).lower():
            return name
    return None


def _ini_write(cp, path):
    path = _ini_path(path)
    folder = _os.path.dirname(path)
    if folder:
        _os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        cp.write(fh, space_around_delimiters=False)
    return 1


def GetPrivateProfileString(section, key, default, size, path):
    """The value of key in [section] (default if it's missing), cut to size - 1 characters."""
    cp = _ini_read(path)
    sec = _ini_section(cp, section)
    val = None
    if sec is not None:
        if key is None or key == "":
            val = "\0".join(cp[sec]) + "\0" if len(cp[sec]) else ""
        else:
            k = _ini_key(cp, sec, key)
            if k is not None:
                val = cp[sec][k] or ""
    if val is None:
        val = CStr(default)
    if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
        val = val[1:-1]
    return val[:max(int(size) - 1, 0)]


def GetPrivateProfileSection(section, size, path):
    """[section] as key=value pairs, each ending in Chr(0), as Windows returns it."""
    cp = _ini_read(path)
    sec = _ini_section(cp, section)
    if sec is None:
        return ""
    out = "".join(f"{k}={v if v is not None else ''}\0" for k, v in cp[sec].items())
    return out[:max(int(size) - 2, 0)]


def GetPrivateProfileInt(section, key, default, path):
    """The value of key in [section] as a whole number (default if missing)."""
    v = GetPrivateProfileString(section, key, "", 256, path).strip()
    digits = ""
    for ch in v:
        if ch.isdigit() or (ch == "-" and not digits):
            digits += ch
        else:
            break
    try:
        return int(digits)
    except ValueError:
        return int(default) if not v else 0


def WritePrivateProfileString(section, key, value, path):
    """Set key in [section]. key None or "" deletes the section; value None deletes the key."""
    cp = _ini_read(path)
    sec = _ini_section(cp, section)
    if key is None or key == "":
        if sec is not None:
            cp.remove_section(sec)
        return _ini_write(cp, path)
    if sec is None:
        if value is None:
            return 1
        sec = CStr(section)
        cp.add_section(sec)
    k = _ini_key(cp, sec, key) or CStr(key)
    if value is None:
        cp.remove_option(sec, k)
    else:
        cp[sec][k] = CStr(value)
    return _ini_write(cp, path)


def WritePrivateProfileSection(section, pairs, path):
    """Replace [section] with pairs: "key=value" entries separated by Chr(0)."""
    cp = _ini_read(path)
    sec = _ini_section(cp, section)
    if sec is not None:
        cp.remove_section(sec)
    sec = CStr(section)
    cp.add_section(sec)
    for item in CStr(pairs).split("\0"):
        if "=" in item:
            k, v = item.split("=", 1)
            cp[sec][k.strip()] = v.strip()
    return _ini_write(cp, path)


__all__ = [n for n in dir() if not n.startswith("_")]
