# Converted from Visual Basic by vb2pw 0.2.0.dev0 on 2026-12-15.
# Fixed by hand where marked HAND-FIXED; everything else is vb2pw's output, unchanged.
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vbcompat import *  # noqa: F401,F403  VB's functions: Mid, Val, Format, MsgBox...
from tkinter import messagebox, simpledialog  # noqa: F401
import modConfig
# HAND-FIXED: imports of modWinInet and Module1 removed; both were replaced.


def Form_Load(f):
    f.Visibility.AddItem("public")
    f.Visibility.AddItem("unlisted")
    f.Visibility.AddItem("private")
    f.Visibility.Text = f.Visibility.List[0]  # Display first item.


def SendToot_Click(f):
    f.SendToot.Enabled = False
    f.MousePointer = vbHourglass

    # HAND-FIXED: VB's WinINet calls, two HttpAddRequestHeaders and a URL-encoded form body
    # become one WebRequest with a JSON body. Mastodon takes either.
    # PanelWorks fills ${NAME} in a WebRequest Body from the environment, so a toot that
    # says "${HOME}" would go out with your home folder in it. Writing every $ as \u0024
    # (the same character, spelled the JSON way) keeps the toot exactly as typed.
    body = json.dumps({"status": f.Content.Text, "visibility": f.Visibility.Text})
    f.Inet1.Body = body.replace("$", "\\u0024")
    f.Inet1.Headers = ["Authorization: Bearer " + modConfig.GetToken().strip()]
    try:
        f.Inet1.Fetch(modConfig.ServerUrl("/api/v1/statuses"))
    except RuntimeError as e:
        # HAND-FIXED: VB closed the window whatever happened, losing the toot on an error.
        # Here the text stays put so it can be sent again.
        f.MousePointer = vbDefault
        f.SendToot.Enabled = True
        MsgBox(f, str(e), vbExclamation, "New Toot")
        return

    f.MousePointer = vbDefault
    f.Unload()


def Content_Change(f):
    f.CharsLeft.Caption = CStr(Len(f.Content.Text)) + " / 500"

    if Len(f.Content.Text) > 500:
        f.CharsLeft.ForeColor = VBColor(0xff)
        f.SendToot.Enabled = False
    else:
        f.CharsLeft.ForeColor = VBColor(vbWindowText)
        if Len(f.Content.Text) > 0:
            f.SendToot.Enabled = True
        else:
            f.SendToot.Enabled = False
