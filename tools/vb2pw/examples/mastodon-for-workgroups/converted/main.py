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

# Mastodon 3.11 for Workgroups the Windows 9x Mastodon Client
# Copyright 2022 Maartje Eyskens
# inspired by awsom, the vb6 mastodon client: reds, 2018

statusPanel = None  # status panel
posts = []  # list of rendered posts
oldScrollValue = 0  # make scrolling work


def SetStatus(f, status):
    global statusPanel
    statusPanel.Text = status


def addbt_Click(f):
    f.Show("newToot")


def cleanStatus(f, Content):
    _result = ""
    Content = Replace(Content, "<p>", "")
    Content = Replace(Content, "</p>", "")
    _result = Content
    return _result


def loadTimeline(f):
    global posts
    _result = None
    hInternetSession = 0
    hInternetConnect = 0
    hHttpOpenRequest = 0
    sBuffer = ""
    sReadBuffer = ""
    lNumberOfBytesRead = 0
    scUserAgent = ""
    bDoLoop = False

    SetStatus(f, "Opening connection...")

    # TODO(vb2pw): calls the Windows API function InternetOpen (Declare in modWinInet)  VB: hInternetSession = InternetOpen(scUserAgent,                             INTERNET_OPEN_TYPE_PRECONFIG,                             vbNullString,                             vbNullString, 0)
    hInternetSession = InternetOpen(scUserAgent, modWinInet.INTERNET_OPEN_TYPE_PRECONFIG, vbNullString, vbNullString, 0)
    # TODO(vb2pw): calls the Windows API function InternetConnect (Declare in modWinInet)  VB: hInternetConnect = InternetConnect(hInternetSession,                             GetInstance(),                             INTERNET_DEFAULT_HTTP_PORT,                             vbNullString,                             vbNullString,                             INTERNET_SERVICE_HTTP,                             0, 0)
    hInternetConnect = InternetConnect(hInternetSession, modConfig.GetInstance(), modWinInet.INTERNET_DEFAULT_HTTP_PORT, vbNullString, vbNullString, modWinInet.INTERNET_SERVICE_HTTP, 0, 0)
    SetStatus(f, "Sending request...")
    # TODO(vb2pw): calls the Windows API function HttpOpenRequest (Declare in modWinInet)  VB: hHttpOpenRequest = HttpOpenRequest(hInternetConnect,                                         "GET",                                         "/api/v1/timelines/home",                                         "HTTP/1.1",                                         vbNullString,                                         0,                                         INTERNET_FLAG_RELOAD, 0)
    hHttpOpenRequest = HttpOpenRequest(hInternetConnect, "GET", "/api/v1/timelines/home", "HTTP/1.1", vbNullString, 0, modWinInet.INTERNET_FLAG_RELOAD, 0)
    authHeader = ""
    authHeader = "Authorization: Bearer " + CStr(modConfig.GetToken()) + vbCrLf

    # TODO(vb2pw): calls the Windows API function HttpAddRequestHeaders (Declare in modWinInet)  VB: HttpAddRequestHeaders hHttpOpenRequest,                             authHeader,                             Len(authHeader), HTTP_ADDREQ_FLAG_ADD
    HttpAddRequestHeaders(hHttpOpenRequest, authHeader, Len(authHeader), modWinInet.HTTP_ADDREQ_FLAG_ADD)
    # TODO(vb2pw): calls the Windows API function HttpSendRequest (Declare in modWinInet)  VB: HttpSendRequest hHttpOpenRequest, vbNullString, 0, 0, 0
    HttpSendRequest(hHttpOpenRequest, vbNullString, 0, 0, 0)

    SetStatus(f, "Reading data...")
    bDoLoop = True
    while bDoLoop:
        sReadBuffer = vbNullString
        # TODO(vb2pw): calls the Windows API function InternetReadFile (Declare in modWinInet)  VB: bDoLoop = InternetReadFile(hHttpOpenRequest, sReadBuffer, Len(sReadBuffer), lNumberOfBytesRead)
        bDoLoop = InternetReadFile(hHttpOpenRequest, sReadBuffer, Len(sReadBuffer), lNumberOfBytesRead)
        sBuffer = CStr(sBuffer) + Left(sReadBuffer, lNumberOfBytesRead)
        if not CBool(lNumberOfBytesRead):
            bDoLoop = False

    SetStatus(f, "Parsing data...")

    JB = None
    # TODO(vb2pw): New JsonBag: class modules aren't converted; write a Python class or use a library  VB: Set JB = New JsonBag
    JB = JsonBag()
    JB.JSON = sBuffer
    # TODO(vb2pw): calls the Windows API function InternetCloseHandle (Declare in modWinInet)  VB: InternetCloseHandle (hInternetSession)
    InternetCloseHandle((hInternetSession))

    SetStatus(f, "Rendering...")

    counter = 0
    counter = 1
    while JB.Count >= counter and counter <= 20:
        # MsgBox JB.Item(counter).Item("content"), vbInformation, "Mastodon 3.11 for Workgroups"
        posts = ReDim(posts, counter, preserve=True)
        # TODO(vb2pw): Controls.Add/Remove (controls made at run time) isn't converted  VB: Set posts(counter) = Controls.Add("MFW.Post", "dynpost" & counter)
        posts[counter].Width = 4215
        posts[counter].Top = 1800 + 1455 * (counter - 1)
        posts[counter].Left = 120
        posts[counter].Height = 1455
        posts[counter].Visible = True
        posts[counter].Username = JB.Item[counter].Item["account"].Item["acct"]
        posts[counter].Content = cleanStatus(f, JB.Item[counter].Item["content"])

        counter = counter + 1

    SetStatus(f, "Cuddle a Blahaj")

    return _result


def debug_Click(f):
    frmHttpQuery.Show()


def refreshbt_Click(f):
    f.MousePointer = vbHourglass
    f.VScroll1.Value = 0

    if modConfig.GetInstance() != "":
        loadTimeline(f)
    else:
        f.Show("loginform")
        f.Hide()

    f.MousePointer = vbDefault


def Form_Load(f):
    global statusPanel
    # TODO(vb2pw): Post1 wasn't converted (MFW.Post: no PanelWorks equivalent)  VB: Post1.Visible = False ' post1 is used to demo in the form editor
    f.Post1.Visible = False  # post1 is used to demo in the form editor
    # TODO(vb2pw): StatusBar wasn't converted (ComctlLib.StatusBar: no PanelWorks equivalent)  VB: StatusBar.Panels.Clear ' clear default panels
    f.StatusBar.Panels.Clear()  # clear default panels
    # TODO(vb2pw): StatusBar wasn't converted (ComctlLib.StatusBar: no PanelWorks equivalent)  VB: Set statusPanel = StatusBar.Panels.Add()
    statusPanel = f.StatusBar.Panels.Add

    # set up scrollbad TODO: make math better
    f.VScroll1.Min = 0
    f.VScroll1.Max = 20000
    # TODO(vb2pw): Screen object isn't converted  VB: .SmallChange = Screen.TwipsPerPixelY * 10
    f.VScroll1.LargeChange = f.VScroll1.SmallChange


def VScroll1_Change(f):
    global oldScrollValue
    eachctl = None
    for eachctl in f.objects.values():
        if TypeOf(eachctl, "Post"):
            eachctl.Top = eachctl.Top + oldScrollValue - f.VScroll1.Value
    oldScrollValue = f.VScroll1.Value
