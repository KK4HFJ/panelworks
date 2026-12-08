"""1.0.2 fixes found while building the contest entries: Label Alignment in any case,
multi-line Label lines follow Alignment, MQTT TLS from text ("0"/"false" are off).
   DISPLAY=:99 python tests/fixes_102_test.py"""
import os, sys, tempfile, faulthandler
faulthandler.dump_traceback_later(60, exit=True)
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


# ---- Label Alignment: any case loads, and justify follows anchor -------------------------
objs = {f"lbl{i}": {"type": "Label", "Left": 0, "Top": i * 40, "Width": 200, "Height": 40,
                    "Caption": "one\nlonger line two", "Alignment": a}
        for i, a in enumerate(["right", "RIGHT", "Left", "center", " Center "])}
try:
    f = Form({"name": "L", "width": 220, "height": 220, "objects": objs})
    loaded = True
except Exception as e:   # 1.0.1: KeyError 'right' in set_Alignment
    loaded, f = False, None
    print("   ", type(e).__name__, e)
check("form with lowercase Alignment loads", loaded)
if f:
    want = {"lbl0": ("Right", "e", "right"), "lbl1": ("Right", "e", "right"),
            "lbl2": ("Left", "w", "left"), "lbl3": ("Center", "center", "center"),
            "lbl4": ("Center", "center", "center")}
    for n, (a, anchor, justify) in want.items():
        c = getattr(f, n)
        got = (c.Alignment, str(c.widget.cget("anchor")), str(c.widget.cget("justify")))
        check(f"{n} Alignment/anchor/justify", got == (a, anchor, justify), got)
    f.lbl2.Alignment = "right"
    check("set in code, lowercase", str(f.lbl2.widget.cget("justify")) == "right")
    try:
        f.lbl2.Alignment = "middle"
        check("unknown Alignment refused", False)
    except ValueError as e:
        check("unknown Alignment refused with a clear message", "Left, Center or Right" in str(e), e)
    f.root.destroy()

# ---- MQTT TLS from text --------------------------------------------------------------------
for v, want in [(True, True), (False, False), ("1", True), ("0", False), ("true", True),
                ("false", False), ("False", False), ("TRUE", True), ("yes", True), ("on", True),
                ("", False), ("off", False), (1, True), (0, False)]:
    check(f"as_flag({v!r})", as_flag(v) is want)
os.environ["PW_TEST_TLS_ON"], os.environ["PW_TEST_TLS_OFF"] = "1", "0"
check("as_flag(${VAR}) on", as_flag("${PW_TEST_TLS_ON:-0}") is True)
check("as_flag(${VAR}) off", as_flag("${PW_TEST_TLS_OFF:-1}") is False)
check("as_flag(${UNSET:-0})", as_flag("${PW_TEST_TLS_UNSET:-0}") is False)

if "MQTT" in CONTROL_TYPES:
    from panelworks.mqtt import MqttLink
    f = Form({"name": "M", "width": 100, "height": 100, "objects": {
        "m0": {"type": "MQTT", "AutoConnect": False, "TLS": "0"},
        "m1": {"type": "MQTT", "AutoConnect": False, "TLS": "false"},
        "m2": {"type": "MQTT", "AutoConnect": False, "TLS": "true"},
        "m3": {"type": "MQTT", "AutoConnect": False, "TLS": "${PW_TEST_TLS_OFF:-1}"}}})
    check('TLS "0" is off', f.m0.TLS is False, f.m0.TLS)
    check('TLS "false" is off', f.m1.TLS is False, f.m1.TLS)
    check('TLS "true" is on', f.m2.TLS is True, f.m2.TLS)
    check("TLS ${VAR} kept until connect", f.m3.TLS == "${PW_TEST_TLS_OFF:-1}", f.m3.TLS)
    for tls, want_tls, want_port in [("0", False, 1883), ("false", False, 1883),
                                     ("1", True, 8883), ("${PW_TEST_TLS_OFF:-1}", False, 1883)]:
        link = MqttLink(f, "127.0.0.1", None, tls=tls)
        check(f"MqttLink tls={tls!r}", (link.tls, link.port) == (want_tls, want_port), (link.tls, link.port))
    f.root.destroy()
else:
    print("SKIP  MQTT (paho-mqtt not installed)")

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
