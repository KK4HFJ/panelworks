# vb2pw: Visual Basic to PanelWorks converter

> **Under development.** vb2pw drives the PanelWorks 1.0.4 work: each feature on the
> "Visual Basic conversion" list in [ROADMAP.md](../../ROADMAP.md) removes a workaround here.
> Use it, read the report and every TODO, and expect the output to improve release by release.

Converts classic Visual Basic projects (VB3 to VB6) into PanelWorks panels: each form
becomes `Name.json` (the layout) plus `Name.py` (its event procedures), ready for
`python -m panelworks Name.json` or the designer.

```
python tools/vb2pw/vb2pw.py MyProject.vbp            # whole project: forms + .bas modules
python tools/vb2pw/vb2pw.py OLDAPP.MAK               # VB3/VB4 project
python tools/vb2pw/vb2pw.py Form1.frm Module1.bas    # individual files
python tools/vb2pw/vb2pw.py MyProject.vbp -o out --annotate   # keep each VB line as a comment
```

The output folder gets the converted forms and modules, `vbcompat.py` (VB's functions:
`Mid`, `Val`, `Format`, `MsgBox`, `Open`/`Print #`...), any pictures pulled out of the
`.frx` files, and **CONVERSION_REPORT.md**, which lists everything a person needs to check.
Lines the converter isn't sure of are marked `# TODO(vb2pw):` with the original VB beside them.

Needs Python 3.9+. No packages for the converter itself; PanelWorks to run the result.
Forms must be saved as text (VB's default since VB4; VB3 offered "Save As Text").

## What converts

**Layout.** Twips become pixels (÷15, or the form's ScaleMode). Frame, PictureBox and
SSTab children are placed in form coordinates; SSTab pages become TabStrip `TabPage`s
(including VB's trick of parking hidden-tab controls at Left −75000). Control arrays keep
their `Name(0)` names. Fonts (VB4–6 Font blocks and VB3 FontName/FontSize), colors (BGR
and system colors), `&` access keys, list items and long captions stored in the `.frx`,
and menus with shortcuts all carry over. Only properties PanelWorks really has are
written: `pw_types.json` is exported from PanelWorks itself (`make_pw_types.py` refreshes it).

| VB | PanelWorks |
|---|---|
| Label, CommandButton, TextBox, CheckBox, OptionButton, ListBox, ComboBox, Frame, Timer, PictureBox, Shape | same |
| Image | PictureBox, no border |
| Line | thin Shape (horizontal/vertical) |
| HScrollBar, VScrollBar | HScrollBar, VScrollBar (a Slider before PanelWorks 1.0.4) |
| Slider | Slider |
| StatusBar (COMCTL32/MSCOMCTL), its panels; `Panels(i).Text`, `SimpleText` | StatusBar (1.0.4); `SetPanel(i, ...)`, `Panel(i)`, `Text` |
| Graphical CommandButton, CheckBox, OptionButton (Style 1, Picture) | Picture (1.0.4), the image saved beside the form |
| ProgressBar | ProgressBar |
| MSComm | Serial (DataArrival per line instead of OnComm) |
| SSTab, TabStrip | TabStrip |
| MSFlexGrid, DBGrid, DataGrid | Grid (columns only) |
| VB3 Gauge.vbx | Gauge |
| RichTextBox | TextBox |
| CommonDialog, Winsock, Inet, Data, Drive/Dir/FileListBox, SpinButton, MCI | reported, not converted |

**Code.** Statement by statement: Sub/Function (with Optional, ByVal, ParamArray),
If/ElseIf (block and single-line), Select Case (`Is`, `To`, lists), For/Next with Step,
For Each, Do/Loop While/Until, While/Wend, With, Exit, Static variables, form and module
variables (with `global` added where assigned), arrays (`DimArray`, `ReDim Preserve`, 2-D),
user Types (classes) and Enums, `On Error GoTo label` (becomes try/except with `Err`),
VB's operators and precedence (`&`, `\`, `Mod`, `^`, `Like`, `Xor`), file I/O (`Open`,
`Print #`, `Line Input #`, `Write #`, `Close`), `MsgBox`/`InputBox`, `Form.Show vbModal`,
`Unload Me`, PictureBox `Line (x,y)-(x,y),c,BF`, `Circle`, `PSet`, `Print`, VB's default
properties (`Text1 = "x"`), `.bas` modules (shared variables stay shared), and module
code that reaches into forms (`VBForm("Form1")`).

Converted code keeps VB's names and VB's rules: `Mid` is 1-based, `Val("12abc")` is 12,
`CInt(2.5)` is 2, `Format(x, "#,##0.00")` works. Every generated file is compiled before
it's written; anything that still won't compile becomes a marked `pass` keeping the
original line, so a converted panel always loads.

## PanelWorks 1.0.4 and the converter

vb2pw works with PanelWorks 1.0.3 and gets better on 1.0.4, which added what VB programs lean
on. It reads which version it's converting for from `pw_types.json`. On 1.0.4:

- Labels wrap (`WordWrap`), multi-line TextBoxes keep their lines and scroll bars, and
  `Default`/`Cancel` buttons, `MaxLength`, `ToolTipText`, `Sorted` and `MultiSelect` carry over.
- KeyDown, KeyUp, Form_Resize and Form_QueryUnload procedures run.
- `KeyAscii = ...` in KeyPress works: the procedure ends `return KeyAscii` (0 cancels the key).
- `Cancel = 1` in Form_Unload/QueryUnload works: the procedure ends `return bool(Cancel)`.
- MouseDown/Up/Move keep VB's Button and Shift, as `(x, y, Button, Shift)`.
- `Screen.MousePointer = vbHourglass` sets the form's pointer.

In a form's code, `Caption = "..."` and the like (VB's implicit `Me.`) set the form's own
Caption, BackColor, MousePointer, WindowState or Enabled.

## What needs a person

The report and the TODO markers cover these:

- **GoTo/GoSub/Resume**, `On Error Resume Next`: restructure by hand.
- **Windows API `Declare`s**: no equivalent off Windows VB.
- **Positions set in code**: numbers added or subtracted in a Left/Top/Width/Height assignment
  are converted from twips to pixels (/15) and marked; others are flagged. Check them.
- **MSComm**: CommEvent checks; the received line arrives as the handler's argument.
- **Properties PanelWorks lacks** (ItemData, a ComboBox's Style...): flagged by name.
- **On PanelWorks 1.0.3**: the events and properties in the section above are flagged instead.
- **Class modules (.cls) and UserControls (.ctl)**: not converted; `New` on a class and
  `Controls.Add` are flagged. Write a Python class, or use a PanelWorks control or Python
  library that does the same job (JsonBag -> `json`).
- **Controls PanelWorks lacks** (StatusBar, UserControls; scroll bars become Sliders): the
  report lists each.

For a real project worked all the way through, with what converted, what needed a person and
the warts it found, see `examples/mastodon-for-workgroups` and chapter 15 of the manual.

## Staying in step with PanelWorks

`pw_types.json` is the contract: for every type vb2pw writes, the properties, methods and
events PanelWorks really has, read from its classes by `make_pw_types.py`. The converter
writes nothing outside it and flags code that uses anything outside it.

`tests/vb2pw_test.py` (in the main suite, `python tools/run_tests.py vb2pw`) checks both ways:

- **Removed or renamed** in PanelWorks: fails, naming the member. Converted panels would
  break, so fix `vb2pw.py` before regenerating.
- **Added** in PanelWorks: fails until `python tools/vb2pw/make_pw_types.py` is run. Once it
  is, the converter uses the new feature by itself where it can: a VB property with the same
  name is carried over instead of reported, Label `WordWrap` replaces pre-wrapped captions,
  TextBox `MultiLine` keeps line breaks, and new events (KeyDown, Form Resize) get their
  handlers wired instead of marked "never runs".
- **Behaviour**: the sample project is converted and run in PanelWorks, driven like a user
  would (39 checks), and a stress module runs against VB6's own answers (9 checks).

## How it was tested

- The sample project above, run in PanelWorks: 39 checks (29 on the main form, 10 on Settings).
- `samples/Torture`, a VB syntax stress module, against VB6's results.
- Three public GitHub projects (VB3 and VB6, 48 forms, about 10,000 lines): every generated
  `.py` compiles and every layout loads in PanelWorks.

```
xvfb-run python tools/vb2pw/tests/harness.py out/frmScale.json tools/vb2pw/tests/check_scale.py
xvfb-run python tools/vb2pw/tests/layout_only.py out/*.json     # layouts only, no code run
```

## Files

| File | |
|---|---|
| `vb2pw.py` | the converter |
| `vbcompat.py` | VB functions for converted code (copied next to it) |
| `pw_types.json` | PanelWorks' controls, properties, methods, events |
| `make_pw_types.py` | regenerates `pw_types.json` from this checkout's PanelWorks |
| `samples/` | VB test projects |
| `examples/mastodon-for-workgroups/` | a real VB6 program converted and finished by hand (Apache-2.0, see its NOTICE) |
| `tests/` | run-a-form harness, checks, screenshot and layout-only loaders |
| `../../tests/vb2pw_test.py` | the sync test in the main suite |

MIT license, part of PanelWorks, except `examples/mastodon-for-workgroups`, which keeps its
author's Apache License 2.0.
