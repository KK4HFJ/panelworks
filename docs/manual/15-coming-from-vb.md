# 15. Coming from Visual Basic

If you wrote VB3 to VB6, most of what you know carries straight over. This
chapter translates the rest.

## The language, side by side

| VB6 | PanelWorks (Python) |
|---|---|
| `Private Sub Command1_Click()` … `End Sub` | `def Command1_Click(f):` and an indented body |
| `Me.Label1.Caption = "Hi"` | `f.Label1.Caption = "Hi"` |
| `Label1.Caption = "Hi"` (no Me) | Always use `f.`: `f.Label1.Caption` |
| `Dim count As Integer` (form level) | `count = 0` at the top of the file, plus `global count` in procedures that change it |
| `Dim s As String` (local) | Just assign: `s = ""` |
| `If x > 5 Then` … `ElseIf` … `Else` … `End If` | `if x > 5:` … `elif` … `else:` |
| `For i = 1 To 10` … `Next` | `for i in range(1, 11):` |
| `For Each c In Controls` | `for name, c in f.objects.items():` |
| `Do While x < 10` … `Loop` | `while x < 10:` |
| `Select Case v` | `if`/`elif`, or `match v:` |
| `s = "Level: " & lvl & " %"` | `s = f"Level: {lvl} %"` |
| `Val(Text1.Text)`, `CInt(...)` | `float(f.Text1.Text)`, `int(...)` |
| `CStr(x)`, `Format(x, "0.0")` | `str(x)`, `f"{x:.1f}"` |
| `Len(s)`, `Left(s, 3)`, `Mid(s, 2, 3)`, `UCase(s)` | `len(s)`, `s[:3]`, `s[1:4]`, `s.upper()` |
| `InStr(s, "x")` | `s.find("x")` (−1 if absent), or `"x" in s` |
| `MsgBox "Done"` | `f.MsgBox("Done")` |
| `If MsgBox("Sure?", vbYesNo) = vbYes Then` | `if messagebox.askyesno("Title", "Sure?", parent=f.root):` |
| `InputBox("Name?")` | `simpledialog.askstring("Title", "Name?", parent=f.root)` |
| `Unload Me` / `End` | `f.Unload()` |
| `App.Path` | `f.AppPath` (the form's folder; the program's folder in a Make EXE build) |
| `frmSettings.Show vbModal` | `f.Show("Settings", modal=True)` |
| `Form2.Text1.Text` | `f.Forms["Form2"].Text1.Text`, or `f.Owner.Text1.Text` from a dialog |
| `On Error GoTo Handler` | `try:` … `except Exception as e:` |
| `Debug.Print x` | `print(x)`, shown in the Immediate window (Ctrl+G) |
| `DoEvents` | Not needed; use a Timer or a thread (chapter 6) |
| `vbRed`, `RGB(255, 0, 0)`, `&HFF&` | `"red"`, `"#ff0000"` |
| `True` / `False` | `True` / `False` (capitals, as in VB) |
| `' comment` | `# comment` |
| `_` line continuation | Any open bracket continues the line |

## Controls

| VB | PanelWorks |
|---|---|
| Label, CommandButton, TextBox, CheckBox, OptionButton, ListBox, ComboBox, Shape, Timer | Same names, same main properties and events |
| ProgressBar (Common Controls) | ProgressBar |
| Data control + DBGrid | **Data** (SQLite, logs rows with no code) + **Grid**; **InfluxDB** for Grafana (chapter 20) |
| MSChart | **Chart** (live trend lines) |
| MSComm | **Serial**: whole lines, ports by name, auto-reconnect (chapter 9) |
| Slider (Common Controls), HScroll/VScroll | **Slider** |
| Third-party gauge and Modbus/SNMP OCXs | **Gauge**, **Modbus**, **SNMP** and **NUT**, built in (chapter 17) |
| Winsock | **MQTT** for devices, **webhooks** for web services (chapters 8, 10) |
| Inet (`OpenURL`) | **WebRequest**: reads a web API on a timer into your controls; `Fetch(url)` for one-off calls (chapter 19) |
| Frame | **Frame**: controls drawn inside it move, hide and disable with it |
| OptionButtons grouped by Frame | The same: each Frame is its own group (or set **Group** yourself) |
| SSTab / TabStrip, `SSTab1.Tab = 2` | **TabStrip**: draw on each page; `f.tabMain.Tab = 2`; each control's **TabPage** says its page (chapter 4) |
| Control arrays: `Lamp(3).FillColor`, `Sub Lamp_Click(Index As Integer)` | The same: `f.Lamp(3).FillColor`, `def Lamp_Click(f, index):` (chapter 6) |
| `Load Lamp(8)` / `Unload Lamp(8)` | `f.Lamp.Load(8)` / `f.Lamp.Unload(8)` |
| `Lamp.UBound`, `Lamp.Count` | `f.Lamp.UBound`, `f.Lamp.Count`, `len(f.Lamp)` |
| Menu Editor, `mnuFile_Click` | The same: Tools → Menu Editor (Ctrl+E) |
| File → Make Project.exe | File → Make EXE (one file, no runtime to install) |
| PictureBox (Picture, Line, Circle, PSet, Print, Cls, Scale) | **PictureBox**: the same methods, plus Polygon and PaintPicture |
| Image control | A PictureBox with BorderStyle 0 and Picture set |
| Line control, MDI forms | Not built (draw lines in a PictureBox) |

## Differences worth knowing

- **Positions are pixels**, not twips.
- **`Value` of a CheckBox is 0/1**, as in VB. An OptionButton's is True/False.
- **Setting a property can fire an event**, as in VB: `Text` fires Change and
  CheckBox `Value` fires Click.
- **Indentation is the block structure.** There is no `End If`; the indented
  lines are the body. The Code window handles most of it.
- **Names are case-sensitive.** `f.lblLevel` and `f.lbllevel` are different,
  and the second is an error.
- **One form per file.** A program's forms sit side by side in a folder, and
  `f.Show("Settings")` opens one. Separate programs can also talk to each other over MQTT.
- **PictureBox drawing takes arguments, not VB's special syntax.** `Line (0,0)-(50,50), vbRed, BF`
  is `Line(0, 0, 50, 50, "red", box=True, fill=True)`; `Line -(x, y)` is `LineTo(x, y)`;
  `Print "Hi"` is `Print("Hi")`. Circle angles are **degrees**, not radians. Drawings are
  kept and redrawn automatically, as if AutoRedraw were always on.
- **An error doesn't end the program.** The failing procedure stops, the error
  is shown, and the panel carries on.

## New in 1.0.4: closer to VB

PanelWorks 1.0.4 added what VB programs use most that 1.0 didn't have. All of it is off
until you use it, so panels built for 1.0 behave exactly as before.

| VB | PanelWorks 1.0.4 |
|---|---|
| `KeyAscii = Asc(UCase(Chr(KeyAscii)))`, `KeyAscii = 0` | KeyPress returns the code: `return ord(...)`, or `return 0` to cancel |
| `Sub Text1_KeyDown(KeyCode, Shift)` | `def Text1_KeyDown(f, key_code, shift):`, also `Form_KeyDown` (like KeyPreview) |
| `Cancel = 1` in Form_Unload / Form_QueryUnload | `return True` |
| `Form_Resize` | `Form_Resize(f)` |
| `Picture1_MouseDown(Button, Shift, X, Y)` | `def Picture1_MouseDown(f, x, y, button, shift):` |
| Label WordWrap, TextBox MultiLine and ScrollBars, MaxLength, SelStart, SelLength | The same properties |
| CommandButton Default and Cancel | The same: Enter and Esc press them |
| ListBox Sorted, NewIndex, MultiSelect, `Selected(i)` | The same; `f.List1.Selected[i]` |
| Tabs in ListBox items line up in columns | The same |
| ToolTipText | The same, on every visible control |
| Form Left, Top, WindowState, Enabled, MousePointer; `Screen.MousePointer = vbHourglass` | The same on the form: `f.MousePointer = 11` |
| HScrollBar, VScrollBar | **HScrollBar**, **VScrollBar**: VB's own, with Min, Max, Value, SmallChange, LargeChange, Change and Scroll (the Slider is still there for setpoints) |
| StatusBar (Common Controls), `StatusBar1.Panels(2).Text = "..."` | **StatusBar**, docked along the bottom: `f.StatusBar1.SetPanel(2, "...")`, `f.StatusBar1.Text` for the first panel; `[Time]`, `[Date]`, `[Caps]`, `[Num]` panels |
| Graphical CommandButton, CheckBox, OptionButton (Style = 1, Picture) | **Picture** on all three |

## Converting a VB project: vb2pw (under development)

`tools/vb2pw` in the PanelWorks repository converts VB3 to VB6 projects (`.vbp`, `.mak`,
`.frm`, `.bas`) into PanelWorks forms and code:

```
python tools/vb2pw/vb2pw.py MyProject.vbp -o MyProject_panelworks
python -m panelworks MyProject_panelworks/frmMain.json
```

Layouts convert completely for the standard controls (twips to pixels, frames, SSTabs,
control arrays, menus, fonts, colors, lists from the `.frx`). Code is translated statement
by statement, keeping VB's names, with `vbcompat.py` supplying VB's functions (`Mid`,
`Val`, `Format`, `MsgBox`, `Open`/`Print #`...). Anything it isn't sure of is marked
`TODO(vb2pw)` in the code and listed in `CONVERSION_REPORT.md`. It is still under
development: read the report and every TODO before you rely on a converted panel.

### A worked example: Mastodon 3.11 for Workgroups

[Mastodon 3.11 for Workgroups](https://github.com/meyskens/mastodon-for-workgroups) is a
Mastodon client Maartje Eyskens wrote in VB6 for Windows 95: three forms, three modules, a
class and a UserControl, Apache-2.0 licensed. It reads your home timeline and posts toots.
`tools/vb2pw/examples/mastodon-for-workgroups` has the VB original (`vb6/`), vb2pw's
untouched output (`converted/`) and the working program (`panelworks/`). Every hand change
in the last one is marked `HAND-FIXED`, so `diff -ru converted panelworks` shows exactly
what a person did.

```
python tools/vb2pw/vb2pw.py vb6/msw.fbp.vbp -o converted
```

```
note: class JsonBag; JsonBag.cls isn't converted
note: usercontrol Post.ctl isn't converted
  main: 6 controls, 1 not converted, 7 TODO
  newToot: 4 controls, 1 TODO
  loginform: 8 controls, no TODOs
  modWinInet: 1 TODO
  modConfig: no TODOs
  Module1: 9 TODO
```

**What converted by itself.** Every layout, including the StatusBar and the scroll bar. The sign-in form, code and all, needed only
its imports changed. In New Toot, the 500-character counter that turns red and disables
the button, the visibility list, the hourglass pointer and closing the form all ran as
converted.

**What didn't, and why.** Nearly every TODO is the same thing: the Windows API. VB
programs of that era talked to the network, INI files and much else through `Declare`
statements, and those DLLs don't exist on Linux or a Pi. vb2pw marks each call a person has
to replace. A web request through WinINet gets one TODO, at its first call, because the
whole sequence becomes one `Fetch`; the calls after it are marked `vb2pw: WinINet` and go
with it. The first version of this conversion marked every WinINet and INI call separately,
47 lines in all; the same project now shows 18, for the same work. Here, eight WinINet calls
per request became a WebRequest control (chapter 19), PanelWorks' version of VB's Inet
control:

```vb
hInternetSession = InternetOpen(scUserAgent, INTERNET_OPEN_TYPE_PRECONFIG, ...)
hInternetConnect = InternetConnect(hInternetSession, GetInstance(), ...)
hHttpOpenRequest = HttpOpenRequest(hInternetConnect, "GET", "/api/v1/timelines/home", ...)
HttpAddRequestHeaders hHttpOpenRequest, authHeader, Len(authHeader), HTTP_ADDREQ_FLAG_ADD
HttpSendRequest hHttpOpenRequest, vbNullString, 0, 0, 0
While bDoLoop ... InternetReadFile ... Wend
Set JB = New JsonBag
JB.JSON = sBuffer
```

```python
f.Inet1.Headers = ["Authorization: Bearer " + modConfig.GetToken().strip()]
posts = f.Inet1.Fetch(modConfig.ServerUrl("/api/v1/timelines/home"))
```

`Fetch` returns the JSON already decoded, so the 1,191-line JsonBag class went too:
`JB.Item(1).Item("account").Item("acct")` is `posts[0]["account"]["acct"]`. The INI module
converts with no TODOs: vbcompat has `GetPrivateProfileString`, `WritePrivateProfileString`
and their relatives, on Python's `configparser`. Python can't fill in a string argument the
way VB's buffer was filled in, so a read comes out as
`v = len(RetVal := GetPrivateProfileString(Section, Key, "", 255, GetPath()))`, which leaves
`Left(RetVal, v)` on the next line working as before. (The hand-fixed program uses
`configparser` directly, to keep the token file readable only by you.)

The rest of the hand work was the `Post` UserControl. The VB program made one per toot at
run time (`Controls.Add`) and moved them all with a VScrollBar; PanelWorks has no
UserControls, so every toot goes into one read-only, scrolling, multi-line TextBox and the
scroll bar went. The StatusBar converted with its panel; only VB's `Panels.Add()` code
became `f.StatusBar.Text = status` by hand.

![vb2pw's main form as converted (left) and after the hand fixes](img/vb2pw-mastodon-before-after.png)

**The warts.** Converted (left), the form has its buttons, scroll bar and status bar, and
nowhere to show toots. Working through it found ten converter bugs, fixed in vb2pw since:
calls to Windows API functions declared in another module went unflagged, `ByVal` in a call
stopped a line converting, empty captions showed the control's name, `vbWindowText` was
undefined, and more. It also found what PanelWorks lacked, and 1.0.4 added most of it:
**HScrollBar** and **VScrollBar** (vb2pw had made them Sliders, too narrow to draw),
**StatusBar**, **Picture** on buttons, and `Fetch(url, body)`. That last one matters: a
WebRequest's **Body** fills in `${NAME}` from the environment, so a toot a user typed could
have picked up a setting's value. `Fetch(url, body)` sends the body exactly as given; New
Toot uses it (chapter 19, "In code"). Still missing: UserControls and `Controls.Add`. The
example's README lists all of it.

![New Toot, converted](img/vb2pw-mastodon-toot.png)

To run it, make an access token on your Mastodon server (**Account** > **Settings** > **Development** >
**New application**, scopes **read** and **write**), then run `python -m panelworks main.json`
in the `panelworks` folder and click **Refresh**. It asks for the server and token once.

## Things VB never did

- **Renaming a control renames its code** (chapter 5).
- **The Format menu is still here**: align, make same size, equal spacing, center in form.
- **The Immediate window keeps working while the program runs**, and an error doesn't put you in break mode.
- **Syntax errors are caught when you save**, with the line marked.
- **Properties follow devices with no code**: MQTT `subscribe`, Serial `Fill`.
- **n8n workflows can be event procedures.**
- **Claude can drive, inspect and extend a running panel.**
- **It runs on Windows, macOS, Linux and the Raspberry Pi**, and it's free.
- **Both files are plain text**, so git shows exactly what changed.
