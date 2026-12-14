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
| HScrollBar, VScrollBar, Slider | Slider |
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

## What needs a person

The report and the TODO markers cover these:

- **GoTo/GoSub/Resume**, `On Error Resume Next`: restructure by hand.
- **Windows API `Declare`s**: no equivalent off Windows VB.
- **Events PanelWorks doesn't raise**: KeyDown/KeyUp, Form_Resize, QueryUnload,
  `Cancel` in Form_Unload, changing `KeyAscii`, MouseDown's Button/Shift arguments.
- **Positions set in code** are still in twips: divide by 15 (each one is flagged).
- **MSComm**: CommEvent checks; the received line arrives as the handler's argument.
- **Properties PanelWorks lacks** (SelStart, WindowState, MultiLine...): flagged by name.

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
  would (29 checks), and a stress module runs against VB6's own answers (9 checks).

## How it was tested

- The sample project above, run in PanelWorks: 29/29.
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
| `tests/` | run-a-form harness, checks, screenshot and layout-only loaders |
| `../../tests/vb2pw_test.py` | the sync test in the main suite |

MIT license, part of PanelWorks.
