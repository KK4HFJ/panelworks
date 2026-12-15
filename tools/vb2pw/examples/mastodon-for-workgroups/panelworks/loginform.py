# Converted from Visual Basic by vb2pw 0.2.0.dev0 on 2026-12-15.
# Fixed by hand where marked HAND-FIXED; everything else is vb2pw's output, unchanged.
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vbcompat import *  # noqa: F401,F403  VB's functions: Mid, Val, Format, MsgBox...
from tkinter import messagebox, simpledialog  # noqa: F401
import modConfig
# HAND-FIXED: imports of modWinInet and Module1 removed; both were replaced.

file_token = 0
file_instance = 0
path = None
token_path = ""
instance_path = ""


def cancelbt_Click(f):
    f.Show("main")
    if "loginform" in f.Forms:
        f.Forms["loginform"].Unload()


def Command1_Click(f):
    modConfig.WriteIni("auth", "instance", f.instance.Text)
    modConfig.WriteIni("auth", "token", f.token.Text)

    f.Show("main")
    if "loginform" in f.Forms:
        f.Forms["loginform"].Unload()
