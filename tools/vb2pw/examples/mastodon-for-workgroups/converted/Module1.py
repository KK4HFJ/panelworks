# Converted from Visual Basic by vb2pw 0.2.0.dev0 on 2026-12-15.
# Read every line marked TODO(vb2pw); the rest is a straight translation.
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vbcompat import *  # noqa: F401,F403  VB's functions: Mid, Val, Format, MsgBox...
from tkinter import messagebox, simpledialog  # noqa: F401
import modWinInet
import modConfig

# ==========
# URLUtility
# ==========
#
# Adding the URLUtility class to a VB6 project produces a predeclared
# global object named URLUtility to your program.  You can call methods
# on this object to URLDecode and URLEncode String values.
#
#
# Note the hack implemented here for "+ encoding" of spaces in the query
# portion of a URL.  By rights everything following the ? or # in a URL
# should be passed literally.  Encoding/decoding this string is NOT part
# of the URL encode/decode process, but is part of building and parsing
# the parameter string.
#
# As a result, the API calls used here do not process the query portion
# of the URL, assuming this has already been done/will be done later as
# required.  The hack used here implements a common substitution of
# spaces by "+" characters after converting any "+" characters to "%2B"
# sequences.
#

E_POINTER = 0x80004003
S_OK = 0
INTERNET_MAX_URL_LENGTH = 2048
URL_ESCAPE_PERCENT = 0x1000

# TODO(vb2pw): Windows API, not available here. VB: Private Declare Function UrlEscape Lib "shlwapi" Alias "UrlEscapeA" (     ByVal pszURL As String,     ByVal pszEscaped As String,     ByRef pcchEscaped As Long, ByVal dwFlags As Long) As Long

# TODO(vb2pw): Windows API, not available here. VB: Private Declare Function UrlUnescape Lib "shlwapi" Alias "UrlUnescapeA" (     ByVal pszURL As String,     ByVal pszUnescaped As String,     ByRef pcchUnescaped As Long, ByVal dwFlags As Long) As Long


def URLDecode(URL, PlusSpace=True):
    _result = ""
    cchUnescaped = 0
    HRESULT = 0

    if PlusSpace:
        URL = Replace(URL, "+", " ")
    cchUnescaped = Len(URL)
    _result = String(cchUnescaped, 0)
    # TODO(vb2pw): calls the Windows API function UrlUnescape  VB: HRESULT = UrlUnescape(URL, URLDecode, cchUnescaped, 0)
    HRESULT = UrlUnescape(URL, URLDecode(), cchUnescaped, 0)
    if HRESULT == E_POINTER:
        _result = String(cchUnescaped, 0)
        # TODO(vb2pw): calls the Windows API function UrlUnescape  VB: HRESULT = UrlUnescape(URL, URLDecode, cchUnescaped, 0)
        HRESULT = UrlUnescape(URL, URLDecode(), cchUnescaped, 0)

    if HRESULT != S_OK:
        # TODO(vb2pw): Err used outside an On Error GoTo handler  VB: Err.Raise Err.LastDllError, "URLUtility.URLDecode", "System error"
        pass

    _result = Left(URLDecode(), cchUnescaped)
    return _result


def URLEncode(URL, SpacePlus=True):
    _result = ""
    cchEscaped = 0
    HRESULT = 0

    if Len(URL) > INTERNET_MAX_URL_LENGTH:
        # TODO(vb2pw): Err used outside an On Error GoTo handler  VB: Err.Raise &H8004D700, "URLUtility.URLEncode", "URL parameter too long"
        pass

    cchEscaped = Len(URL) * 1.5
    _result = String(cchEscaped, 0)
    # TODO(vb2pw): calls the Windows API function UrlEscape  VB: HRESULT = UrlEscape(URL, URLEncode, cchEscaped, URL_ESCAPE_PERCENT)
    HRESULT = UrlEscape(URL, URLEncode(), cchEscaped, URL_ESCAPE_PERCENT)
    if HRESULT == E_POINTER:
        _result = String(cchEscaped, 0)
        # TODO(vb2pw): calls the Windows API function UrlEscape  VB: HRESULT = UrlEscape(URL, URLEncode, cchEscaped, URL_ESCAPE_PERCENT)
        HRESULT = UrlEscape(URL, URLEncode(), cchEscaped, URL_ESCAPE_PERCENT)

    if HRESULT != S_OK:
        # TODO(vb2pw): Err used outside an On Error GoTo handler  VB: Err.Raise Err.LastDllError, "URLUtility.URLEncode", "System error"
        pass

    _result = Left(URLEncode(), cchEscaped)
    if SpacePlus:
        _result = Replace(URLEncode(), "+", "%2B")
        _result = Replace(URLEncode(), " ", "+")
    return _result
