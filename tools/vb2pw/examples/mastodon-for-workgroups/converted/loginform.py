# Converted from Visual Basic by vb2pw 0.2.0.dev0 on 2026-12-15.
# Read every line marked TODO(vb2pw); the rest is a straight translation.
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vbcompat import *  # noqa: F401,F403  VB's functions: Mid, Val, Format, MsgBox...
from tkinter import messagebox, simpledialog  # noqa: F401
import modWinInet
import modConfig
import Module1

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
