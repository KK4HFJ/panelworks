# Worked example: Mastodon 3.11 for Workgroups

[Mastodon 3.11 for Workgroups](https://github.com/meyskens/mastodon-for-workgroups) is a
Mastodon client written in Visual Basic 6 by Maartje Eyskens, for Windows 95 and up. It
reads your home timeline and posts toots. This folder takes it through vb2pw and then by hand
to a PanelWorks program that runs on Windows, macOS, Linux and a Raspberry Pi.

It's Apache-2.0 licensed; see LICENSE and NOTICE. Thank you, Maartje.

| Folder | What's in it |
|---|---|
| `vb6/` | The original VB6 project, unchanged |
| `converted/` | What vb2pw wrote, untouched (`vbcompat.py` left out), with its `CONVERSION_REPORT.md` |
| `panelworks/` | The working program: vb2pw's output, fixed by hand. Every change says `HAND-FIXED` |

Compare the last two to see exactly what a person had to do:

```
diff -ru converted panelworks
```

## Run it

You need a Mastodon account and an access token for it:

1. Sign in to your server's website (mastodon.social, say) in a browser.
2. **Account** > **Settings** > **Development** > **New application**.
3. Name it `PanelWorks demo`, leave the Redirect URI alone, keep only the **read** and
   **write** scopes ticked, and click **Submit**.
4. Click the application's name and copy **Your access token**.

Then:

```
cd tools/vb2pw/examples/mastodon-for-workgroups/panelworks
python -m panelworks main.json
```

Click **Refresh**. The first time, it asks for your server (`mastodon.social`) and the
token, and saves them in `mastodon.ini` beside the program, readable only by you. Treat that
file like a password; it's in `.gitignore`. Click **Refresh** again to read your timeline and
**New Toot** to post.

The VB program needed a local HTTPS-to-HTTP proxy (WebOne), because Windows 95 can't speak
modern HTTPS. This one talks to the server directly.

## What converted by itself

- All three forms' layouts: positions, sizes, fonts, frames, the multi-line text box, the
  Default button on the sign-in form, the Toot! button's tooltip, the combo box, and (with
  PanelWorks 1.0.4) the StatusBar and the VScrollBar.
- All the event code that didn't touch Windows: the 500-character counter that turns red
  and disables Toot!, the visibility list, the hourglass pointer, showing and unloading
  forms, the sign-in form's Save and Cancel. `loginform.py` needed no changes except its
  imports.
- The INI-file module's logic, and `App.Path`.

## What a person had to do, and why

| VB | Why vb2pw couldn't | What it became |
|---|---|---|
| `modWinInet.bas`: 8 WinINet calls per request | Windows API (`Declare ... Lib "wininet.dll"`); one TODO per request, at its first call | A WebRequest control (`Inet1`) and `Fetch` |
| `modURLUtils.bas`: `UrlEscape` from shlwapi.dll | Windows API | Not needed: the toot goes as JSON |
| `JsonBag.cls`: 1,191-line JSON class | Class modules aren't converted | Python's `json`, which WebRequest already uses: `JB.Item(1).Item("account").Item("acct")` is `posts[0]["account"]["acct"]` |
| `modConfig.bas`: `GetPrivateProfileString` | Converts now (vbcompat has the INI calls); at first it was a Windows API TODO | `configparser` directly, so `mastodon.ini` can be made readable only by you |
| `Post.ctl` UserControl, one per toot, made at run time with `Controls.Add`, moved by a VScrollBar | PanelWorks has no UserControls or `Controls.Add` | One read-only, scrolling multi-line TextBox; the (converted) VScrollBar removed |
| `StatusBar.Panels.Clear` / `Panels.Add()`, then the Panel's `.Text` | The StatusBar converts (1.0.4), but not its `Panels` collection | `f.StatusBar.Text = status` |
| HTTP Debug button | Its form (`HTTP.Frm`) was a Microsoft sample outside the repository | Removed |

## Fixed while we were in there

These aren't conversion problems: they're things the original didn't do yet ("very early
stages", its README says), done because the demo needed them.

- **HTML in toots.** VB removed `<p>` and `</p>` only. Links, mentions, `<br>` and `&amp;`
  now come out as text.
- **Boosts** show who boosted whom; VB showed an empty toot.
- **Errors.** VB ignored them: a bad token gave an empty timeline, and a failed toot closed
  the window and lost the text. Now a message box says what the server answered, and the
  toot stays put.
- **The token** is hidden as you type it (`PasswordChar`), and `mastodon.ini` is private.

## Warts found along the way

The example's job was to find these. Fixed now in vb2pw:

- Calls to Windows API functions declared in **another** module weren't flagged; they would
  fail with NameError when run. They are TODOs now.
- `ByVal` written in a call (`HttpSendRequest h, vbNullString, 0, ByVal formData, ...`)
  stopped the line from converting.
- `Controls.Add(...)` came out as nonsense (`Controls.Add["MFW.Post"][...]`) with no TODO.
- `New JsonBag` (a class module) wasn't flagged.
- `App.Path` in a module meant the current folder, not the program's.
- A missing `Caption` (VB leaves empty captions out of the .frm) showed the control's name:
  "buttonframe" on the frame, "loginform" on the window.
- `vbWindowText` and VB's other system colours weren't defined.
- The Toot! button has a Picture and a MouseIcon in the .frm, but its Style is 0 and its
  MousePointer isn't 99, so VB never showed either. vb2pw now leaves them out quietly, as VB
  did, and carries pictures over for graphical (Style 1) buttons.
- A control named like one of the form's own attributes (`code`, `path`, `main`, `web`...)
  would have been unreachable as `f.name`; the converter writes `f["name"]` for those.
- The report showed a missing file by its full path on the converting computer.
- The report made the job look bigger than it was: 47 marked lines, most of them single
  WinINet and INI calls. Each web request now gets one TODO at its first call, and vbcompat
  provides the INI calls, so the same project shows 18.

Found in PanelWorks (see ROADMAP.md). Most went into **1.0.4**:

- **No scroll bar control.** VB's HScrollBar and VScrollBar became a Slider, and a vertical
  Slider 17 pixels wide (a scroll bar's width) shows only its number, no trough. 1.0.4 added
  HScrollBar and VScrollBar, and vb2pw converts to them.
- **No StatusBar**, one of the most-used VB common controls. 1.0.4 added it, and vb2pw
  converts it with its panels. Its `Panels` collection (`Panels.Add()`) is still a hand fix.
- **No pictures on buttons.** 1.0.4 added Picture to CommandButton, CheckBox and OptionButton.
- **No UserControls, and no `Controls.Add`** for controls made at run time (control arrays'
  `Load` does work). Still open: bigger design work, for 1.1 or later.
- **A WebRequest `Body` fills in `${NAME}` from the environment**, even text set from code.
  A toot that said `${HOME}` would have gone out with a folder name in it. Fixed in
  PanelWorks 1.0.4, additively so the book's examples keep working: `Fetch(url, body)` sends
  the body exactly as given, and `newToot.py` uses it.
- **A control named `web`** (the first name tried for the WebRequest) can't be reached as `f.web`,
  because the form uses that name. PanelWorks prints a warning, but only in the console.

## Tests

`tests/vb2pw_test.py` checks that `converted/` is still exactly what vb2pw writes, and runs
`panelworks/` against a fake Mastodon server (`tools/vb2pw/tests/check_mastodon.py`): sign
in, timeline, a boost, HTML, a toot with `${...}` in it, a server error and a bad token.
`tools/vb2pw/tests/mastodon_shots.py` takes the manual's screenshots the same way.
