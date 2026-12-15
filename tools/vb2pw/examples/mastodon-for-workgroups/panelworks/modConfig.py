# Converted from Visual Basic by vb2pw, then fixed by hand.
# HAND-FIXED: VB read and wrote mastodon.ini through four kernel32 Declares
# (GetPrivateProfileString and friends). Python's configparser reads and writes the same
# file, in the same place: the program's folder (VB's App.Path).
import configparser
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vbcompat import App_Path  # noqa: E402


def GetPath():
    # VB: GetPath = App.Path & "\mastodon.ini" (with a fix for A:\). os.path.join needs neither.
    return os.path.join(App_Path(), "mastodon.ini")


def _load():
    ini = configparser.ConfigParser(interpolation=None)
    ini.read(GetPath(), encoding="utf-8")
    return ini


def ReadIni(Section, Key):
    return _load().get(Section, Key, fallback="")


def WriteIni(Section, Key, Value):
    ini = _load()
    if not ini.has_section(Section):
        ini.add_section(Section)
    ini.set(Section, Key, Value)
    with open(GetPath(), "w", encoding="utf-8") as fh:
        ini.write(fh)
    try:                     # HAND-FIXED: the file holds an access token; keep it private
        os.chmod(GetPath(), 0o600)
    except OSError:
        pass


def GetInstance():
    return ReadIni("auth", "instance")


def GetToken():
    return ReadIni("auth", "token")


def ServerUrl(path):
    """HAND-FIXED (new): the instance as typed on the sign-in form plus an API path. VB
    connected to port 80 through a local HTTPS-to-HTTP proxy; this asks the server over
    HTTPS itself. A full address (http://localhost:8080) also works, for testing."""
    instance = GetInstance().strip().rstrip("/")
    if "://" not in instance:
        instance = "https://" + instance
    return instance + path
