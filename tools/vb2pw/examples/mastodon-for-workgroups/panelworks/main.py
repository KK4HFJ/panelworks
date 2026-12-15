# Converted from Visual Basic by vb2pw 0.2.0.dev0 on 2026-12-15.
# Fixed by hand where marked HAND-FIXED; everything else is vb2pw's output, unchanged.
import html
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vbcompat import *  # noqa: F401,F403  VB's functions: Mid, Val, Format, MsgBox...
from tkinter import messagebox, simpledialog  # noqa: F401
import modConfig
# HAND-FIXED: imports of modWinInet and Module1 removed; the WebRequest control Inet1
# does their work, and Python's json module does JsonBag's.

# Mastodon 3.11 for Workgroups the Windows 9x Mastodon Client
# Copyright 2022 Maartje Eyskens
# inspired by awsom, the vb6 mastodon client: reds, 2018

TITLE = "Mastodon 3.11 for Workgroups"


def SetStatus(f, status):
    # HAND-FIXED: VB kept the Panel that StatusBar.Panels.Add() returned and set its Text.
    # PanelWorks' StatusBar has no Panels collection; its first panel is its Text.
    # update_idletasks repaints it while the request below keeps the form busy.
    f.StatusBar.Text = status
    f.root.update_idletasks()


def addbt_Click(f):
    f.Show("newToot")


def cleanStatus(f, Content):
    _result = ""
    # HAND-FIXED: VB removed only <p> and </p>. Mastodon sends HTML, so line breaks become
    # new lines, the other tags (links, mentions, hashtags) go, and &amp; and friends decode.
    Content = re.sub(r"<br\s*/?>|</p>", "\n", Content)
    Content = re.sub(r"<[^>]+>", "", Content)
    _result = html.unescape(Content).strip()
    return _result


def loadTimeline(f):
    _result = None
    # HAND-FIXED: VB's 40 lines of WinINet calls and its read loop become one WebRequest.
    # The token goes in a header set here, never in main.json.
    SetStatus(f, "Sending request...")
    f.Inet1.Method = "GET"
    f.Inet1.Headers = ["Authorization: Bearer " + modConfig.GetToken().strip()]
    try:
        posts = f.Inet1.Fetch(modConfig.ServerUrl("/api/v1/timelines/home"))
    except RuntimeError as e:
        SetStatus(f, "Couldn't load the timeline")
        MsgBox(f, str(e), vbExclamation, TITLE)
        return _result
    if not isinstance(posts, list):
        SetStatus(f, "Unexpected reply")
        MsgBox(f, "The server didn't send a timeline:\n" + str(posts)[:200], vbExclamation, TITLE)
        return _result

    SetStatus(f, "Rendering...")

    # HAND-FIXED: VB made one Post UserControl per toot at run time (Controls.Add) and moved
    # them all with VScroll1. PanelWorks has neither UserControls nor Controls.Add, so every
    # toot goes into one read-only, scrolling TextBox instead, and VScroll1 went.
    # JsonBag's JB.Item(counter).Item("account").Item("acct") is posts[i]["account"]["acct"].
    lines = []
    for post in posts[:20]:
        if post.get("reblog"):           # HAND-FIXED: a boost carries the toot inside it
            lines.append("@" + post["account"]["acct"] + " boosted @"
                         + post["reblog"]["account"]["acct"])
            post = post["reblog"]
        else:
            lines.append("@" + post["account"]["acct"])
        lines.append(cleanStatus(f, post["content"]))
        lines.append("")
    f.timeline.Text = "\n".join(lines) if lines else "(nothing on your home timeline yet)"

    SetStatus(f, "Cuddle a Blahaj")

    return _result


# HAND-FIXED: debug_Click removed. Its HTTP Debug form (frmHttpQuery) came from a Microsoft
# sample outside the repository, so there was nothing to convert.


def refreshbt_Click(f):
    f.MousePointer = vbHourglass
    # HAND-FIXED: VScroll1.Value = 0 became scrolling the timeline back to the top
    f.timeline.SelStart = 0

    if modConfig.GetInstance() != "":
        loadTimeline(f)
    else:
        f.Show("loginform")
        f.Hide()

    f.MousePointer = vbDefault


def Form_Load(f):
    # HAND-FIXED: the Post1 demo control and the scroll bar set-up are gone with the
    # controls they set up; the StatusBar converted with one panel, so it needs no set-up.
    SetStatus(f, "Press Refresh to read your home timeline")


# HAND-FIXED: VScroll1_Change removed; the TextBox scrolls itself.
