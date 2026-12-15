# Converted from Visual Basic by vb2pw 0.2.0.dev0 on 2026-12-15.
# Read every line marked TODO(vb2pw); the rest is a straight translation.
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vbcompat import *  # noqa: F401,F403  VB's functions: Mid, Val, Format, MsgBox...
from tkinter import messagebox, simpledialog  # noqa: F401
import modConfig
import Module1

# Initializes an application's use of the Win32 Internet functions
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function InternetOpen Lib "wininet.dll" Alias "InternetOpenA" (ByVal sAgent As String, ByVal lAccessType As Long, ByVal sProxyName As String, ByVal sProxyBypass As String, ByVal lFlags As Long) As Long

# User agent constant.
scUserAgent = "Mastodon for Workgroups/1.0"

# Use registry access settings.
INTERNET_OPEN_TYPE_PRECONFIG = 0

# Opens a HTTP session for a given site.
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function InternetConnect Lib "wininet.dll" Alias "InternetConnectA" (ByVal hInternetSession As Long, ByVal sServerName As String, ByVal nServerPort As Integer, ByVal sUsername As String, ByVal sPassword As String, ByVal lService As Long, ByVal lFlags As Long, ByVal lContext As Long) As Long

# Number of the TCP/IP port on the server to connect to.
INTERNET_DEFAULT_FTP_PORT = 21
INTERNET_DEFAULT_GOPHER_PORT = 70
INTERNET_DEFAULT_HTTP_PORT = 80
INTERNET_DEFAULT_HTTPS_PORT = 443
INTERNET_DEFAULT_SOCKS_PORT = 1080

# Type of service to access.
INTERNET_SERVICE_FTP = 1
INTERNET_SERVICE_GOPHER = 2
INTERNET_SERVICE_HTTP = 3

# Opens an HTTP request handle.
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function HttpOpenRequest Lib "wininet.dll" Alias "HttpOpenRequestA" (ByVal hHttpSession As Long, ByVal sVerb As String, ByVal sObjectName As String, ByVal sVersion As String, ByVal sReferer As String, ByVal something As Long, ByVal lFlags As Long, ByVal lContext As Long) As Long

# Brings the data across the wire even if it locally cached.
INTERNET_FLAG_RELOAD = 0x80000000

# Sends the specified request to the HTTP server.
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function HttpSendRequest Lib "wininet.dll" Alias "HttpSendRequestA" (ByVal hHttpRequest As Long, ByVal sHeaders As String, ByVal lHeadersLength As Long, sOptional As Any, ByVal lOptionalLength As Long) As Integer

# Queries for information about an HTTP request.
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function HttpQueryInfo Lib "wininet.dll" Alias "HttpQueryInfoA" (ByVal hHttpRequest As Long, ByVal lInfoLevel As Long, ByRef sBuffer As Any, ByRef lBufferLength As Long, ByRef lIndex As Long) As Integer

# The possible values for the lInfoLevel parameter include:
HTTP_QUERY_CONTENT_TYPE = 1
HTTP_QUERY_CONTENT_LENGTH = 5
HTTP_QUERY_EXPIRES = 10
HTTP_QUERY_LAST_MODIFIED = 11
HTTP_QUERY_PRAGMA = 17
HTTP_QUERY_VERSION = 18
HTTP_QUERY_STATUS_CODE = 19
HTTP_QUERY_STATUS_TEXT = 20
HTTP_QUERY_RAW_HEADERS = 21
HTTP_QUERY_RAW_HEADERS_CRLF = 22
HTTP_QUERY_FORWARDED = 30
HTTP_QUERY_SERVER = 37
HTTP_QUERY_USER_AGENT = 39
HTTP_QUERY_SET_COOKIE = 43
HTTP_QUERY_REQUEST_METHOD = 45

# Add this flag to the about flags to get request header.
HTTP_QUERY_FLAG_REQUEST_HEADERS = 0x80000000

# Reads data from a handle opened by the HttpOpenRequest function.
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function InternetReadFile Lib "wininet.dll" (ByVal hFile As Long, ByVal sBuffer As String, ByVal lNumBytesToRead As Long, lNumberOfBytesRead As Long) As Integer

# Closes a single Internet handle or a subtree of Internet handles.
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function InternetCloseHandle Lib "wininet.dll" (ByVal hInet As Long) As Integer

# Queries an Internet option on the specified handle
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function InternetQueryOption Lib "wininet.dll" Alias "InternetQueryOptionA" (ByVal hInternet As Long, ByVal lOption As Long, ByRef sBuffer As Any, ByRef lBufferLength As Long) As Integer

# Returns the version number of Wininet.dll.
INTERNET_OPTION_VERSION = 40

# Contains the version number of the DLL that contains the Windows Internet
# functions (Wininet.dll). This structure is used when passing the
# INTERNET_OPTION_VERSION flag to the InternetQueryOption function.
class tWinInetDLLVersion:
    """VB Type tWinInetDLLVersion"""
    def __init__(self):
        self.lMajorVersion = 0
        self.lMinorVersion = 0

# Adds one or more HTTP request headers to the HTTP request handle.
# TODO(vb2pw): Windows API, not available here. VB: Public Declare Function HttpAddRequestHeaders Lib "wininet.dll" Alias "HttpAddRequestHeadersA" (ByVal hHttpRequest As Long, ByVal sHeaders As String, ByVal lHeadersLength As Long, ByVal lModifiers As Long) As Integer

# Flags to modify the semantics of this function. Can be a combination of these values:

# Adds the header only if it does not already exist; otherwise, an error is returned.
HTTP_ADDREQ_FLAG_ADD_IF_NEW = 0x10000000

# Adds the header if it does not exist. Used with REPLACE.
HTTP_ADDREQ_FLAG_ADD = 0x20000000

# Replaces or removes a header. If the header value is empty and the header is found,
# it is removed. If not empty, the header value is replaced
HTTP_ADDREQ_FLAG_REPLACE = 0x80000000
