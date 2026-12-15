# Converted from Visual Basic by vb2pw 0.2.0.dev0 on 2026-12-15.
# Read every line marked TODO(vb2pw); the rest is a straight translation.
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vbcompat import *  # noqa: F401,F403  VB's functions: Mid, Val, Format, MsgBox...
from tkinter import messagebox, simpledialog  # noqa: F401
import modWinInet
import Module1

# --------for INI file read/write
# TODO(vb2pw): Windows API, not available here. VB: Private Declare Function GetPrivateProfileSection Lib "kernel32" Alias "GetPrivateProfileSectionA" (ByVal lpAppName As String, ByVal lpReturnedString As String, ByVal nSize As Long, ByVal lpFileName As String) As Long
# TODO(vb2pw): Windows API, not available here. VB: Private Declare Function GetPrivateProfileString Lib "kernel32" Alias "GetPrivateProfileStringA" (ByVal lpApplicationName As String, ByVal lpKeyName As Any, ByVal lpDefault As String, ByVal lpReturnedString As String, ByVal nSize As Long, ByVal lpFileName As String) As Long
# TODO(vb2pw): Windows API, not available here. VB: Private Declare Function WritePrivateProfileSection Lib "kernel32" Alias "WritePrivateProfileSectionA" (ByVal lpAppName As String, ByVal lpString As String, ByVal lpFileName As String) As Long
# TODO(vb2pw): Windows API, not available here. VB: Private Declare Function WritePrivateProfileString Lib "kernel32" Alias "WritePrivateProfileStringA" (ByVal lpApplicationName As String, ByVal lpKeyName As Any, ByVal lpString As Any, ByVal lpFileName As String) As Long
# -------------------

# reads ini string

# reads ini section

# writes ini

# writes ini section


def GetPath():
    _result = ""
    path = ""

    path = App_Path()
    if Right(path, 1) == "\\":  # fix for A:\ path
        path = Left(path, Len(path) - 1)

    _result = CStr(path) + "\\mastodon.ini"
    return _result


def ReadIni(Section, Key):
    _result = ""
    RetVal = ""
    v = 0
    # TODO(vb2pw): calls the Windows API function GetPrivateProfileString  VB: v = GetPrivateProfileString(Section, Key, "", RetVal, 255, GetPath())
    v = GetPrivateProfileString(Section, Key, "", RetVal, 255, GetPath())
    _result = Left(RetVal, v)
    return _result


def ReadIniSection(Section):
    _result = ""
    RetVal = ""
    v = 0
    # TODO(vb2pw): calls the Windows API function GetPrivateProfileSection  VB: v = GetPrivateProfileSection(Section, RetVal, 255, GetPath())
    v = GetPrivateProfileSection(Section, RetVal, 255, GetPath())
    _result = Left(RetVal, v - 1)
    return _result


def WriteIni(Section, Key, Value):
    # TODO(vb2pw): calls the Windows API function WritePrivateProfileString  VB: WritePrivateProfileString Section, Key, Value, GetPath()
    WritePrivateProfileString(Section, Key, Value, GetPath())


def WriteIniSection(Section, Value):
    # TODO(vb2pw): calls the Windows API function WritePrivateProfileSection  VB: WritePrivateProfileSection Section, Value, GetPath()
    WritePrivateProfileSection(Section, Value, GetPath())


def GetInstance():
    _result = ""
    _result = ReadIni("auth", "instance")
    return _result


def GetToken():
    _result = ""
    _result = ReadIni("auth", "token")
    return _result
