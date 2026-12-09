"""1.0.3: every True/False property reads text the way TLS does since 1.0.2.
"0", "false", "off", "no" and "" are off; "1", "true", "yes", "on" are on (any case); "${VAR}" is
read. Before, most setters used bool(v), so "false" and "0" (from ${VAR}, a JSON string or code)
turned the setting ON.
   DISPLAY=:99 python tests/fixes_103_test.py"""
import os, sys, tempfile, faulthandler
faulthandler.dump_traceback_later(90, exit=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["PANELWORKS_CONFIG_DIR"] = tempfile.mkdtemp()
from panelworks.runtime import Form, CONTROL_TYPES  # noqa: E402
from panelworks.util import as_flag  # noqa: E402

ok = True


def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")


os.environ["PW_TEST_FLAG_ON"], os.environ["PW_TEST_FLAG_OFF"] = "1", "0"
OFF = ["false", "False", "0", "off", "no", "", " FALSE ", "${PW_TEST_FLAG_OFF:-1}", "${PW_TEST_UNSET:-0}"]
ON = ["true", "TRUE", "1", "yes", "on", " On ", "${PW_TEST_FLAG_ON:-0}"]

# ---- as_flag: numbers and None, as well as text -------------------------------------------
for v, want in [(None, False), (0, False), (1, True), (2, True), (0.0, False), (1.0, True), (-1, True)]:
    check(f"as_flag({v!r})", as_flag(v) is want)
from panelworks.nut import as_bool  # noqa: E402  (old name, still importable)
check("nut.as_bool is as_flag", as_bool("false") is False and as_bool("${PW_TEST_FLAG_ON}") is True)

# ---- each control's flag properties --------------------------------------------------------
# (type, extra spec, [properties]); a getter that answers True/False (CheckBox Value: 1/0)
VISUAL = {"Left": 0, "Top": 0, "Width": 120, "Height": 60}
CASES = [
    ("Label", VISUAL, ["Visible", "FontBold", "AutoSize", "Enabled"]),
    ("CommandButton", VISUAL, ["Visible", "Enabled", "FontBold"]),
    ("TextBox", VISUAL, ["Locked", "Enabled", "Visible"]),
    ("CheckBox", VISUAL, ["Value", "Enabled"]),
    ("ComboBox", VISUAL, ["Enabled"]),
    ("Frame", VISUAL, ["Enabled", "Visible"]),
    ("Timer", {}, ["Enabled"]),
    ("Chart", VISUAL, ["GridLines", "AutoScale"]),
    ("Gauge", VISUAL, ["Interactive", "Enabled"]),
    ("Slider", VISUAL, ["ShowValue"]),
    ("PictureBox", VISUAL, ["AutoSize", "Stretch"]),
    ("SegmentDisplay", VISUAL, ["LeadingZeros", "ShowOff"]),
    ("TabStrip", VISUAL, ["Enabled"]),
    ("AlarmPanel", VISUAL, ["Enabled"]),
    ("Alarms", {}, ["Enabled"]),
    ("Watchdog", {}, ["Enabled", "ShowQuiet"]),
    ("MQTT", {"AutoConnect": False}, ["AutoConnect", "WatchLink"]),
    ("Serial", {}, ["AutoOpen", "AutoReconnect", "DTR", "RTS", "WatchLink"]),
    ("Modbus", {}, ["AutoOpen", "WatchLink"]),
    ("SNMP", {}, ["AutoOpen", "WatchLink"]),
    ("NUT", {}, ["AutoOpen", "HideSerials", "WatchLink"]),
    ("WebRequest", {}, ["AutoOpen", "WatchLink"]),
    ("InfluxDB", {}, ["WatchLink"]),
]


def on(o, p):
    v = getattr(o, "get_" + p)()
    return v == 1 if p == "Value" else v


for typ, spec, props in CASES:
    if typ not in CONTROL_TYPES:
        print(f"SKIP  {typ} (its extra isn't installed)")
        continue
    f = Form({"name": "F", "width": 300, "height": 300, "objects": {"o": dict(spec, type=typ)}})
    o = f.o
    for p in props:
        setter = getattr(o, "set_" + p)
        bad_off = []
        for v in OFF:
            setter(True)
            setter(v)
            if on(o, p) not in (False, 0):
                bad_off.append(v)
        bad_on = []
        for v in ON:
            setter(False)
            setter(v)
            if on(o, p) not in (True, 1):
                bad_on.append(v)
        check(f"{typ}.{p} from text", not bad_off and not bad_on,
              f"read as on: {bad_off}" * bool(bad_off) + f" read as off: {bad_on}" * bool(bad_on))
        setter(False)
    f.root.destroy()

# ---- the same values straight from the form file -------------------------------------------
objs = {
    "lblA": dict(VISUAL, type="Label", Caption="x", Visible="false", FontBold="0"),
    "txtA": dict(VISUAL, type="TextBox", Locked="${PW_TEST_FLAG_OFF:-1}"),
    "chkA": dict(VISUAL, type="CheckBox", Value="false"),
    "chkB": dict(VISUAL, type="CheckBox", Value="yes"),
    "optA": dict(VISUAL, type="OptionButton", Value="false"),
    "tmrA": {"type": "Timer", "Enabled": "0", "Interval": 1000},
}
if "Chart" in CONTROL_TYPES:
    objs["chtA"] = dict(VISUAL, type="Chart", GridLines="false")
if "MQTT" in CONTROL_TYPES:
    objs["mqA"] = {"type": "MQTT", "AutoConnect": "false"}
if "Serial" in CONTROL_TYPES:
    objs["serA"] = {"type": "Serial", "AutoOpen": "0", "DTR": "false", "RTS": "${PW_TEST_FLAG_OFF:-1}"}
f = Form({"name": "J", "width": 300, "height": 300, "linkBanner": "false", "objects": objs,
          "menu": [{"name": "mnuView", "caption": "&View", "items": [
              {"name": "mnuViewChart", "caption": "&Chart", "checked": "false", "enabled": "0"},
              {"name": "mnuViewLog", "caption": "&Log", "checked": "true", "visible": "no"}]}]})
check('Label "Visible": "false"', f.lblA.Visible is False)
check('Label "FontBold": "0"', f.lblA.FontBold is False)
check('TextBox "Locked": ${VAR}=0', f.txtA.Locked is False)
check('CheckBox "Value": "false"', f.chkA.Value == 0, f.chkA.Value)
check('CheckBox "Value": "yes"', f.chkB.Value == 1, f.chkB.Value)
check('OptionButton "Value": "false" not selected', f.optA.Value is False)
check('Timer "Enabled": "0"', f.tmrA.Enabled is False)
check('form "linkBanner": "false"', f.LinkBanner is False)
f.LinkBanner = "true"
check("LinkBanner = \"true\" in code", f.LinkBanner is True)
f.LinkBanner = "0"
check("LinkBanner = \"0\" in code", f.LinkBanner is False)
if "Chart" in CONTROL_TYPES:
    check('Chart "GridLines": "false"', f.chtA.GridLines is False)
if "MQTT" in CONTROL_TYPES:
    check('MQTT "AutoConnect": "false"', f.mqA.AutoConnect is False)
if "Serial" in CONTROL_TYPES:
    check('Serial "AutoOpen": "0"', f.serA.AutoOpen is False)
    check('Serial "DTR": "false"', f.serA.DTR is False)
    check('Serial "RTS": ${VAR}=0', f.serA.RTS is False)
check('menu "checked": "false"', f.mnuViewChart.Checked is False)
check('menu "enabled": "0"', f.mnuViewChart.Enabled is False)
check('menu "checked": "true"', f.mnuViewLog.Checked is True)
check('menu "visible": "no"', f.mnuViewLog.Visible is False)
f.mnuViewLog.Checked = "false"
check('menu Checked = "false" in code', f.mnuViewLog.Checked is False)
f.root.destroy()

from panelworks.menus import tree_to_flat  # noqa: E402
flat = tree_to_flat([{"name": "mnuA", "caption": "A", "checked": "false", "enabled": "0", "phone": "off"}])
check("Menu Editor reads text flags", (flat[0]["checked"], flat[0]["enabled"], flat[0]["phone"]) == (False, False, False), flat[0])

# ---- the mqtt block and the web block -----------------------------------------------------
try:
    from panelworks.mqtt import Bus
    from panelworks.mqtt import MqttLink
    check("mqtt block reads mirror/status with as_flag", "as_flag" in Bus.__init__.__code__.co_names)
    # "tlsInsecure": "false" must keep certificate checks on (it turned them off before)
    for v, want in [("false", False), ("0", False), ("${PW_TEST_FLAG_OFF:-1}", False), ("true", True)]:
        link = MqttLink(None, "127.0.0.1", None, tls=True, tls_insecure=v)
        ctx = getattr(link.client, "_ssl_context", None)
        insecure = ctx is not None and not ctx.check_hostname
        check(f"mqtt tlsInsecure={v!r}", insecure is want, f"check_hostname={getattr(ctx, 'check_hostname', None)}")
except ImportError:
    print("SKIP  mqtt block (paho-mqtt not installed)")
try:
    from panelworks.webview import WebView
    check("web block reads readonly with as_flag", "as_flag" in WebView.__init__.__code__.co_names)
except ImportError as e:
    print(f"SKIP  web block ({e})")

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
