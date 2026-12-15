# Conversion report: MFW

Made by vb2pw 0.2.0.dev0 on 2026-12-15.

Run it:  `python -m panelworks main.json`  (or open it in the designer: `python -m panelworks --design main.json`)

## Files not converted

- `../../../samples/techart/tech/vb/vbhttp/HTTP.Frm`: listed in the project but not found

## Form main  (main.json, main.py)

- 6 controls converted
- Not converted: `Post1` (MFW.Post): no PanelWorks equivalent
- 7 code lines marked TODO(vb2pw) in main.py:
  - a web request through WinINet in loadTimeline: use a WebRequest control and its Fetch method instead (manual chapter 19)
  - New JsonBag: class modules aren't converted; write a Python class or use a library
  - Controls.Add/Remove (controls made at run time) isn't converted
  - Post1 wasn't converted (MFW.Post: no PanelWorks equivalent)
  - StatusBar Panels: only .Panels(i).Text converts (SetPanel(i, text) / Panel(i))
  - Screen object isn't converted

## Form newToot  (newToot.json, newToot.py)

- 4 controls converted
- 1 code line marked TODO(vb2pw) in newToot.py:
  - a web request through WinINet in SendToot_Click: use a WebRequest control and its Fetch method instead (manual chapter 19)

## Form loginform  (loginform.json, loginform.py)

- 8 controls converted

## Module modWinInet  (modWinInet.py)

- 1 code line marked TODO(vb2pw):
  - WinINet Declares: use a WebRequest control and its Fetch method instead (manual chapter 19), then delete them

## Module modConfig  (modConfig.py)

- Nothing to report.

## Module Module1  (Module1.py)

- 9 code lines marked TODO(vb2pw):
  - Windows API Declare: not available outside Windows VB
  - calls the Windows API function UrlUnescape
  - Err used outside an On Error GoTo handler
  - calls the Windows API function UrlEscape
