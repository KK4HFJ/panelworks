"""Two-way binds must not echo a device's reply back out.   python tests/twoway_echo_test.py

A TextBox follows <dev>/setpoint and writes to <dev>/setpoint/set (the manual's
publishTopic pattern). The device answers every /set by publishing the new
value on <dev>/setpoint. That answer must update the box without being sent
back to /set, or panel and device loop forever (seen on a real ESP32 node:
dozens of messages a second, the alarm threshold cycling through the values
in flight)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from panelworks.runtime import Form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")

class StubLink:
    """Stands in for MqttLink: records publishes, never touches the network."""
    connected = False
    def __init__(s): s.sent = []
    def publish(s, topic, payload, retain=False, qos=0): s.sent.append((topic, str(payload))); return True
    def subscribe(s, topic): pass
    def unsubscribe(s, topic): pass
    def start(s): pass
    def stop(s): pass

f = Form({"name": "T", "width": 300, "height": 200,
          "mqtt": {"broker": "127.0.0.1", "status": False},
          "objects": {
    "txtSet": {"type": "TextBox", "Text": "32", "Left": 10, "Top": 10, "Width": 60, "Height": 24,
               "subscribe": {"Text": {"topic": "dev/setpoint", "twoWay": True,
                                      "publishTopic": "dev/setpoint/set"}}},
    "txtSame": {"type": "TextBox", "Text": "1", "Left": 10, "Top": 40, "Width": 60, "Height": 24,
                "subscribe": {"Text": {"topic": "dev/mode", "twoWay": True}}},
    "txtWild": {"type": "TextBox", "Text": "", "Left": 10, "Top": 70, "Width": 60, "Height": 24,
                "subscribe": {"Text": {"topic": "dev/+/name", "twoWay": True,
                                       "publishTopic": "dev/name/set"}}},
    "chkArm": {"type": "CheckBox", "Caption": "Armed", "Value": 1, "Left": 100, "Top": 10, "Width": 90, "Height": 24,
               "subscribe": {"Value": {"topic": "dev/armed", "twoWay": True,
                                       "publishTopic": "dev/armed/set"}}}}})
link = f.bus.link = StubLink()
f._load()                      # run time: events fire from here on

def device_says(topic, payload):
    f.bus._message(topic, payload, False)    # as MqttLink delivers it: decoded, on the GUI thread

# 1. the user edits the box: that goes out to /set
f.txtSet.Text = "24"
check("user edit is published to publishTopic", link.sent == [("dev/setpoint/set", "24")], link.sent)

# 2. the device confirms on the state topic: box updates, nothing goes out
link.sent.clear()
device_says("dev/setpoint", "24")
check("matching echo publishes nothing", link.sent == [], link.sent)

# 3. a stale echo (an older value still in flight) lands after a newer edit
f.txtSet.Text = "30"
link.sent.clear()
device_says("dev/setpoint", "24")
check("stale echo updates the box", f.txtSet.Text == "24", f.txtSet.Text)
check("stale echo is not sent back to /set (the loop)", link.sent == [], link.sent)

# 4. the device changes the value on its own (a button on the node)
link.sent.clear()
device_says("dev/setpoint", "28")
check("device-side change shows in the box", f.txtSet.Text == "28", f.txtSet.Text)
check("device-side change publishes nothing", link.sent == [], link.sent)

# 5. without publishTopic (same topic both ways) the old guard still holds
link.sent.clear()
device_says("dev/mode", "2")
check("same-topic echo publishes nothing", f.txtSame.Text == "2" and link.sent == [], link.sent)
f.txtSame.Text = "3"
check("same-topic user edit is published", link.sent == [("dev/mode", "3")], link.sent)

# 6. a wildcard subscription: the concrete topic that arrived must still count as the source
link.sent.clear()
device_says("dev/kitchen/name", "Kitchen")
check("wildcard echo publishes nothing", f.txtWild.Text == "Kitchen" and link.sent == [], link.sent)

# 7. CheckBox: a device-side change publishes nothing, a user click does
link.sent.clear()
device_says("dev/armed", "0")
check("checkbox echo publishes nothing", f.chkArm.Value == 0 and link.sent == [], (f.chkArm.Value, link.sent))
f.chkArm.Value = 1
check("checkbox user change is published", link.sent == [("dev/armed/set", "1")], link.sent)

f.m_Unload(); f.root.update()
print("ALL PASS" if ok else "SOME CHECKS FAILED")
sys.exit(0 if ok else 1)
