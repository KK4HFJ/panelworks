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

def Form_Load(f):
    f.Visibility.AddItem("public")
    f.Visibility.AddItem("unlisted")
    f.Visibility.AddItem("private")
    f.Visibility.Text = f.Visibility.List[0]  # Display first item.



def SendToot_Click(f):
    hInternetSession = 0
    hInternetConnect = 0
    hHttpOpenRequest = 0
    sBuffer = ""
    sReadBuffer = ""
    lNumberOfBytesRead = 0
    scUserAgent = ""
    bDoLoop = False

    f.SendToot.Enabled = False
    f.MousePointer = vbHourglass

    # TODO(vb2pw): a web request through WinINet in SendToot_Click: use a WebRequest control and its Fetch method instead (manual chapter 19)  VB: hInternetSession = InternetOpen(scUserAgent,                             INTERNET_OPEN_TYPE_PRECONFIG,                             vbNullString,                             vbNullString, 0)
    hInternetSession = InternetOpen(scUserAgent, modWinInet.INTERNET_OPEN_TYPE_PRECONFIG, vbNullString, vbNullString, 0)
    # vb2pw: WinINet: part of the web request marked TODO above
    hInternetConnect = InternetConnect(hInternetSession, modConfig.GetInstance(), modWinInet.INTERNET_DEFAULT_HTTP_PORT, vbNullString, vbNullString, modWinInet.INTERNET_SERVICE_HTTP, 0, 0)

    # vb2pw: WinINet: part of the web request marked TODO above
    hHttpOpenRequest = HttpOpenRequest(hInternetConnect, "POST", "/api/v1/statuses", "HTTP/1.1", vbNullString, 0, modWinInet.INTERNET_FLAG_RELOAD, 0)
    authHeader = ""
    authHeader = "Authorization: Bearer " + CStr(modConfig.GetToken()) + vbCrLf
    # vb2pw: WinINet: part of the web request marked TODO above
    HttpAddRequestHeaders(hHttpOpenRequest, authHeader, Len(authHeader), modWinInet.HTTP_ADDREQ_FLAG_ADD)

    contentType = ""
    contentType = "Content-Type: application/x-www-form-urlencoded"
    # vb2pw: WinINet: part of the web request marked TODO above
    HttpAddRequestHeaders(hHttpOpenRequest, contentType, Len(contentType), modWinInet.HTTP_ADDREQ_FLAG_ADD)

    formData = ""
    formData = "status=" + CStr(Module1.URLEncode(f.Content.Text)) + "&visibility=" + f.Visibility.Text

    # vb2pw: WinINet: part of the web request marked TODO above
    HttpSendRequest(hHttpOpenRequest, vbNullString, 0, formData, Len(formData))

    bDoLoop = True
    while bDoLoop:
        sReadBuffer = vbNullString
        # vb2pw: WinINet: part of the web request marked TODO above
        bDoLoop = InternetReadFile(hHttpOpenRequest, sReadBuffer, Len(sReadBuffer), lNumberOfBytesRead)
        sBuffer = CStr(sBuffer) + Left(sReadBuffer, lNumberOfBytesRead)
        if not CBool(lNumberOfBytesRead):
            bDoLoop = False

    # vb2pw: WinINet: part of the web request marked TODO above
    InternetCloseHandle((hInternetSession))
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
