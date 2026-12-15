# Conversion report: MFW

Made by vb2pw 0.2.0.dev0 on 2026-12-15.

Run it:  `python -m panelworks main.json`  (or open it in the designer: `python -m panelworks --design main.json`)

## Files not converted

- `../../../samples/techart/tech/vb/vbhttp/HTTP.Frm`: listed in the project but not found

## Form main  (main.json, main.py)

- 5 controls converted
- Not converted: `Post1` (MFW.Post): no PanelWorks equivalent
- Not converted: `StatusBar` (ComctlLib.StatusBar): no PanelWorks equivalent
- 13 code lines marked TODO(vb2pw) in main.py:
  - calls the Windows API function InternetOpen (Declare in modWinInet)
  - calls the Windows API function InternetConnect (Declare in modWinInet)
  - calls the Windows API function HttpOpenRequest (Declare in modWinInet)
  - calls the Windows API function HttpAddRequestHeaders (Declare in modWinInet)
  - calls the Windows API function HttpSendRequest (Declare in modWinInet)
  - calls the Windows API function InternetReadFile (Declare in modWinInet)
  - New JsonBag: class modules aren't converted; write a Python class or use a library
  - calls the Windows API function InternetCloseHandle (Declare in modWinInet)
  - Controls.Add/Remove (controls made at run time) isn't converted
  - Post1 wasn't converted (MFW.Post: no PanelWorks equivalent)
  - StatusBar wasn't converted (ComctlLib.StatusBar: no PanelWorks equivalent)
  - Screen object isn't converted

## Form newToot  (newToot.json, newToot.py)

- 4 controls converted
- `SendToot`: MouseIcon (a custom mouse pointer image) isn't carried over
- `SendToot`: Picture (an image on a button or check box) isn't carried over
- 8 code lines marked TODO(vb2pw) in newToot.py:
  - calls the Windows API function InternetOpen (Declare in modWinInet)
  - calls the Windows API function InternetConnect (Declare in modWinInet)
  - calls the Windows API function HttpOpenRequest (Declare in modWinInet)
  - calls the Windows API function HttpAddRequestHeaders (Declare in modWinInet)
  - calls the Windows API function HttpSendRequest (Declare in modWinInet)
  - calls the Windows API function InternetReadFile (Declare in modWinInet)
  - calls the Windows API function InternetCloseHandle (Declare in modWinInet)

## Form loginform  (loginform.json, loginform.py)

- 8 controls converted

## Module modWinInet  (modWinInet.py)

- 9 code lines marked TODO(vb2pw):
  - Windows API Declare: not available outside Windows VB

## Module modConfig  (modConfig.py)

- 8 code lines marked TODO(vb2pw):
  - Windows API Declare: not available outside Windows VB
  - calls the Windows API function GetPrivateProfileString
  - calls the Windows API function GetPrivateProfileSection
  - calls the Windows API function WritePrivateProfileString
  - calls the Windows API function WritePrivateProfileSection

## Module Module1  (Module1.py)

- 9 code lines marked TODO(vb2pw):
  - Windows API Declare: not available outside Windows VB
  - calls the Windows API function UrlUnescape
  - Err used outside an On Error GoTo handler
  - calls the Windows API function UrlEscape
