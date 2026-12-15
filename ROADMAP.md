# Roadmap

Ideas for future versions, roughly in priority order within each group. ★ = next up.
Nothing here is promised; suggestions and pull requests are welcome (see CONTRIBUTING.md).

## Release schedule

- **Feature freeze until the book is published.** Until then, bug fixes only. New ideas go
  on this list and wait.
- **Bug fixes: weekly, on Tuesdays,** as a patch release (x.y.Z), and only when there's
  something to fix. A week with nothing to fix has no release.
- **Features: monthly, on the first Tuesday of the month,** as a minor release (x.Y.0), with
  whatever was finished and tested that month. A month with nothing ready has no release.
- **1.0.0 (24 Nov 2026)** is the version the book is written for. Bug fixes go out as 1.0.x;
  the first feature release after the book is 1.1.0.
- **Next bug-fix release: 1.0.1 on Tuesday 1 December,** with every fix made from 24 Nov on.
  No release before then, even for a fix found today.

## 1.1.0: Export for review (OfficeNex Academy)

- File → Export for review… and `panelworks --export-review FORM [-o OUT]` write one text file,
  `NAME.pwreview.json`: format/version, PanelWorks version, entry form, each reachable form with
  its `describe_form` output plus a `review` block (counts and types, handlers, MQTT subscribe/
  publish, Fill and DataSource links, Data LogFields/LogEvery, parsed alarm rules, name prefixes),
  every form/code/text-companion file (.py, .json, .ino, .workflow.json, .md, flows.json, .yaml,
  .yml, .csv, .txt), sha256 per file, binaries by
  name and hash only, a `redacted` list and `warnings`. 1 MB cap; UTF-8, LF, sorted keys.
- Secret scrub from a table kept in PanelWorks (MQTT/NUT Password, not Username; SNMP Community,
  WriteCommunity, TrapCommunity, AuthKey, PrivKey; InfluxDB Token; Alarms TelegramToken);
  `${VAR}` placeholders kept. `.env`, `panelworks-setx.cmd` and `secrets.h` never included. Code
  is scanned for literal secrets and warned about, never edited. A test fails if a control adds an
  unlisted secret-looking property.
- JSON Schema at `docs/pwreview.schema.json`. Agreed with academy in Slack, 26 Nov 2026; waiting
  academy's Foundation/Practitioner draft rules are all covered by `review` (it parses Python
  syntax and try/except itself). Sample files when academy starts the PanelWorks track.

## 1.0.4 (22 Dec 2026): Visual Basic conversion (tools/vb2pw)

**Exception to the release schedule, agreed 15 Dec 2026:** the book is published, so the
feature freeze is over, but features normally wait for the first-Tuesday minor release. These
ship in the 1.0.4 patch instead so the converter can be released before Christmas. Every item is
additive and off by default: new properties default to 1.0.3's behaviour (Label WordWrap off;
vb2pw turns it on), new events are only logged when a handler exists, the designer saves new
properties only when set, and only an int from KeyPress or exactly True from Unload acts. Book
panels look and behave exactly as before. Built on a
branch on 17 Dec, reviewed, released Tuesday 22 Dec as usual. Rounded/hatched Shapes and a
Line control are left for 1.1.0. **Done** (✅ below): built 15 Dec, PR for review.

API decisions (15 Dec): MouseDown/Up/Move pass `(x, y, button, shift)`; KeyPress may return a
new key code (0 cancels the key); Form_Unload and Form_QueryUnload returning True keep the
form open. PanelWorks passes only as many arguments as a handler declares, and ignores a
return value of None, so existing handlers keep working unchanged.

`tools/vb2pw` converts VB3–VB6 projects to PanelWorks (under development). Each item below is
something VB programs lean on that PanelWorks lacks; today the converter works around it or
leaves a TODO. **Auto** = vb2pw starts using it as soon as it's in `tools/vb2pw/pw_types.json`
(`python tools/vb2pw/make_pw_types.py`), as long as the name matches VB's. **Converter change** =
the API isn't settled, so vb2pw needs a matching edit in the same release.

- ✅ Label **WordWrap** (VB Labels wrap inside their box; vb2pw pre-wraps captions). Auto.
- ✅ TextBox **MultiLine** and **ScrollBars** (multi-line text is flattened to one line). Auto.
- ✅ **KeyDown/KeyUp** events with `(key_code, shift)` on TextBox and the form. Auto.
- ✅ Form **Resize** event. Auto. Activate moves to 1.1.0: Tk has no activate event that works the same on Windows, macOS and Linux (vb2pw calls Form_Activate from Form_Load meanwhile).
- ✅ Changing **KeyAscii** in KeyPress to alter or cancel the key: return the new code, 0 cancels. Converter change.
- ✅ **Cancel** in Form_Unload / QueryUnload: return True to stay open. Converter change.
- ✅ **MouseDown/Up/Move** (PictureBox) with Button and Shift after x, y: `(x, y, button, shift)`. Converter change.
- ✅ CommandButton **Default** and **Cancel** (Enter and Esc). Auto.
- ✅ TextBox **MaxLength**, **SelStart**, **SelLength**; ListBox/ComboBox **Sorted**, **NewIndex**,
  ListBox **MultiSelect** and **Selected(i)** (as `Selected[i]`, plus SelCount). Auto.
- ✅ **ToolTipText** on every visible control. Auto.
- ✅ ListBox **tab stops**: VB expanded tabs in items; Tk shows a glyph. No converter change.
- ✅ Form **Left**, **Top**, **WindowState**, **Enabled**, **MousePointer**. Auto (and vb2pw maps `Screen.MousePointer`).
- ✅ **HScrollBar** and **VScrollBar** (vb2pw mapped them to a Slider, which can't be drawn at a
  scroll bar's width), **StatusBar** with panels, and **Picture** on CommandButton, CheckBox and
  OptionButton. Added 15 Dec at Steve's call after the Mastodon example: new controls last in the
  toolbox and in chapter 12, Picture off by default. Converter change (map to them).
- ✅ WebRequest **`Fetch(url, body)`**: sends body as given, no `${VAR}` filled in (Body still
  fills it in, as the book says). Added 15 Dec after the Mastodon example showed typed text
  picking up environment values. Additive.
- Shape rounded corners and hatch fills; a **Line** control (diagonal lines). Converter change. **1.1.0.**

Rule while this is open: a change to any control vb2pw converts to runs `tests/vb2pw_test.py`
like everything else. Removing or renaming a property it uses fails the test by name.

### Found converting the Mastodon for Workgroups example (15 Dec 2026)

`tools/vb2pw/examples/mastodon-for-workgroups`, a real VB6 program, worked through by hand.
Converter bugs it found are fixed in vb2pw (its README lists them). These are the PanelWorks gaps
it found; the ✅ ones went into 1.0.4 on 15 Dec at Steve's call (see the 1.0.4 list above):

- ✅ **HScrollBar / VScrollBar** (vb2pw had mapped them to a Slider, which shows no trough at a
  scroll bar's 17 px).
- ✅ **StatusBar** with panels (COMCTL32's, in most VB6 programs).
- ✅ **WebRequest Body and typed text**: `Fetch(url, body)`.
- ✅ **Pictures on CommandButton, CheckBox and OptionButton** (VB's Style = Graphical).
- **StatusBar `Panels` collection** (`Panels.Add()`, `Panels.Clear`, a Panel object with
  `.Text`): VB code that builds panels at run time still needs a hand fix. 1.1.0 candidate.
- **UserControls** (a form used as a control) **and `Controls.Add`** (controls made at run time).
  Bigger design work; control arrays' Load covers part of it. Later.
- **A control named like the form's own attributes** (`web`, `code`, `path`...) is only reported
  on the console. The designer refuses such names; a hand-edited or converted form should get the
  same message where the user sees it (vb2pw now writes `f["name"]` for them). Small.

## Firmata: direct ESP32 I/O from a panel (a teaching tool)

Flash the board once with ConfigurableFirmata; from then on the panel drives the pins, with no
sketch per project. Meant for teaching (Academy Foundation, the books), bench work and prototypes.
- **`Firmata` control:** a Firmata client written into PanelWorks (stdlib, like NUT; no
  third-party library or license), over USB serial (pyserial) or Wi-Fi. Pins named in lines
  (`pump = 25 out`, `tank = 34 analog every 200ms`, `fan = 26 pwm`, `door = 27 in pullup`);
  inputs feed controls through `Fill`; pin-change events; link banner; `--simulator firmata`.
- **Documented limit:** the board has no logic of its own, so when the PC or link drops the
  outputs just hold. Not for anything that must fail safe; use a sketch over MQTT for that.
- Check ConfigurableFirmata's ESP32-S3 support (and servo, which it doesn't offer on ESP32) first.
- After the PanelWorks book; release to be decided (1.1.0 or later).

## DCC model railroad accessories (DCC-EX first, JMRI later)

- **`DCC` control:** USB serial or Wi-Fi to a DCC-EX command station (native `<...>` protocol,
  `<O>`/`<X>` replies), in the link banner like MQTT and NUT. Named turnouts, accessories and
  sensors (`yard_lead = 12`); Throw, Close, Accessory methods; TurnoutChanged and SensorChanged
  events; start EXRAIL routes. `--simulator dcc` for tests and books.
- **Turnout control:** a track-diagram piece that shows its route and throws when clicked; with
  block-occupancy lamps it makes a CTC/dispatcher panel.
- **Later:** a JMRI JSON backend for Digitrax, NCE and other systems.
- Until then, the Serial control with Terminator `>` already talks to DCC-EX.
- After the PanelWorks book; release to be decided (1.1.0 or later).

## Bench instruments (for a possible book, "The Electronics Workbench")

ESP32 does the timing; the panel is the front panel, over the Serial control (USB, no network).
- **Trace control:** a scope-style display that draws a block of samples at once, with timebase
  and trigger level on the panel (the Chart is a strip chart). Enables an audio-range scope and
  a curve tracer.
- **Examples, sketch + panel each:** function generator (AD9833 DDS for sine/triangle/square to
  several MHz; LEDC PWM for square; the classic ESP32's DAC for audio, as the S3 has no DAC),
  frequency counter (PCNT), voltmeter/logger (ADS1115), electronic load and battery tester
  (MOSFET + INA226), servo/PWM tester, continuity/diode tester, relay cycler.
- After the PanelWorks book; release to be decided (1.1.0 or later).

## WiZ smart bulbs and plugs (local, no cloud)

WiZ devices (Philips WiZ and other WiZ Connected brands) take JSON over UDP port 38899 on the
local network. Today a panel can already drive them from event code with a plain socket; a
control makes it drag-and-drop.
- **`WiZ` control:** stdlib UDP, no third-party library. Devices named in lines
  (`porch = 192.168.1.50`, or by MAC so a new DHCP address doesn't break the panel). Properties
  State, Brightness, Color, ColorTemp, Scene; On, Off, Toggle methods; Changed event; plugs on/off
  only. Polls `getPilot` (and optionally registers for the bulbs' push updates on port 38900), so the
  panel shows the real state even when the WiZ app or a wall switch changes it. In the link banner.
- **Discover** button in the designer: a UDP broadcast lists the devices on the network.
- **Documented requirement:** "Allow local communication" must be on in the WiZ app
  (Settings → Security; on by default), or the devices ignore local commands.
- `--simulator wiz` (a pretend bulb and plug on localhost) for tests, tutorials and the books.
- Fits the home automation book and a no-ESP32 weekly tutorial.
- After the PanelWorks book; release to be decided (1.1.0 or later).

## LoRa mesh: Meshtastic and MeshCore (off-grid, no internet)

Panels that read and send over a LoRa mesh: sensors across a property, messages between
cabins, a status board that keeps working with no internet or cell service. The two meshes
use the same boards (Heltec V3, RAK4631, T-Beam) but can't talk to each other.
- **Works today, no new code (Meshtastic):** a Wi-Fi node with MQTT and "JSON output enabled"
  publishes `msh/<region>/2/json/...`; the MQTT control and `Fill` read text, position and
  telemetry. Sending back uses the node's downlink topic (`sendtext` JSON). Limits to document:
  JSON output is ESP32 nodes only (not nRF52, such as the RAK4631), and an encrypted channel
  needs its key on the gateway node.
- **`Mesh` control:** one control, two back ends, chosen by a `Backend` property:
  `meshtastic` (the `meshtastic` Python library, over serial, TCP or BLE to a node) and
  `meshcore` (the `meshcore` Python library, to a companion radio over serial, TCP or BLE;
  MeshCore has no MQTT in its firmware). Both are optional extras (`panelworks[mesh]`), with the
  clear missing-library message. In the link banner.
- **Same events for both back ends,** so a form doesn't care which mesh it's on: `TextReceived`
  (from, channel, text), `Telemetry` (node, values), `NodeSeen` (node, name, SNR, hops),
  `Position`; methods `SendText(to, text)` and `SendChannel(channel, text)`; a `Nodes` list for
  a Grid. Poll lines like other controls (`batt = node:!a1b2c3d4 telemetry.voltage`) with `Fill`.
- **Optional republish to MQTT** (a `Publish` prefix), so n8n, Node-RED and InfluxDB/Grafana
  see MeshCore traffic too.
- **Two operating modes, one `License` setting** (Steve, 3 Dec):
  - `Unlicensed` (the default): encryption available and on by default (`Encryption` property:
    channel key, private DMs), power within the region's unlicensed limit, any display name.
  - `Amateur`: higher power allowed (up to what the node's hardware and firmware permit), for a
    licensed operator. Encryption is forced off and the control refuses an encrypted channel. A
    `Callsign` is required: the control won't switch to Amateur without one, and it sets the node's
    name to it. Meshtastic: sets the node's `is_licensed` flag. MeshCore: check whether it has an
    equivalent; if not, the control enforces the same rules itself.
  - Switching modes is a deliberate act: never automatic, never from an incoming message, shown in
    the link banner ("LoRa: Amateur KK4HFJ"), and the docs say why. Amateur-mode nodes can't talk
    to encrypted (unlicensed) nodes, so a mesh picks one mode.
- **US settings are in flux (checked 3 Dec 2026):** 15.247 asks for at least 500 kHz bandwidth
  for digital modulation; Meshtastic's LongFast is 250 kHz and its newer defaults move to 500 kHz,
  which old radios can't hear. The control exposes the modem preset and the docs give the date
  they were checked, rather than promising either one is compliant.
- **Documented limits:** LoRa is slow and shared airtime; a panel polls nothing over the air
  and only shows what arrives. No transmit loops or fast timers.
- **`--simulator mesh`** (a pretend node with a few remote nodes sending text and telemetry,
  both protocols) for tests, tutorials and the books. Before writing it, check whether a native
  Meshtastic build (meshtasticd with a simulated radio) can stand in for real nodes in CI.
- **Virtual testing first (week of 7 Dec 2026):** prototype in event code against a simulated
  Meshtastic node and a mock MeshCore companion, to settle the event names before the control
  is written. Real-radio test when Steve has two boards to hand.
- Fits the home automation book (off-grid sensors), the ham radio book and a homestead
  tutorial. After the PanelWorks book; release to be decided (1.1.0 or later).

## Home automation and security (for the next two books)

The books use PanelWorks as the fixed console: a keypad by the door, a zone map, a NOC screen,
talking straight to MQTT. The alarm path never depends on PanelWorks either; the panel shows,
arms and acknowledges, and the rules run in Node-RED. Order depends on the book outlines.

- **Keypad**: an arm/disarm keypad control: PIN entry (masked, never logged or published),
  modes (Disarmed, Home, Away), exit and entry delay countdowns, a Disarm event with which user.
- **Zone map template**: a floor-plan Picture with live zone lights (closed, open, alarm, trouble,
  bypassed) from MQTT, a zone list beside it, click a zone for its history.
- **Alarm acknowledge**: Acknowledge and Silence on the Alarms control publish back over MQTT, so
  a rule can stop escalating, with who and when.
- **Supervised input display**: show a smoke detector loop as Normal / Alarm / Open / Short from
  an end-of-line resistor reading.

## Controls

- **Line**: VB's simple drawn line.

## Hardware and protocols

- **Modbus**: test with pymodbus 4 when it ships (the extra pins pymodbus<4 until then).
- **SNMP**: load MIB files so any vendor's OID names work, not just the built-in ones.
- **BLE**: read and write characteristics directly (ESP32, sensors) without MQTT in between.

## Designer

- **Tab order** editor.
- **Alignment guides** while dragging.
- **Dark theme** for the designer and panels.

## Runtime and MCP

- **MCP for every open form**, not only the main one.
- **Phone view**: lighter chart updates; optional HTTPS for use away from home without Tailscale.
- **Accessibility**: Tk has no screen-reader support; the phone view may be the accessible route.

## Distribution

- **Signed Windows builds** so Smart App Control accepts `panelworks.exe` and built programs.
- **Docs site** on GitHub Pages: the manual, searchable.

## Examples

- Modbus VFD control panel.

## Done

- 1.0.1: bug fixes: MQTT two-way echo loop, OptionButton in a Frame, Watchdog Wills on a broker stop and tag placement, AlarmPanel at narrow widths, MCP annotations and no-screen start; listed in the MCP Registry.
- 1.0.0: first stable release (the code of 0.11.2); feature freeze until the book is out.
- 0.11.2: example copies follow upgrades (`--fresh`); nut example label without the host.
- 0.11.1: NUT HideSerials and trimmed values; test server: MQTT over TLS on 8883, per-board logins, quiet setup summary.
- 0.11.0: Watchdog control ("last heard": WAITING/OK/LATE/LOST, quiet tags, pauses while the broker is down).
- 0.10.0: NUT control (a UPS through Network UPS Tools), nut example and simulator.
- 0.9.1: Serial ${VAR} ports, custom terminators and bytes mode (CAT, KISS); truck_scale example shares through controls.
- 0.9.0: link banner (a red bar when a link is down) and kiosk mode; test server profiles for the automation and security books.
- 0.8.2: SegmentDisplay upright by default, segments shaped like real display glass.
- 0.8.1: fixes from the book (SNMP OID values, TrapPort ${VAR}, Telegram title, Disconnected at start); test server.
- 0.8.0: TabStrip, New from Template, InfluxDB logging for Grafana.
- 0.7.0: WebRequest (web APIs) and the weather example; clearer missing-library errors.
- 0.6.0: SegmentDisplay (LED / LCD seven-segment readouts); control arrays (`Lamp(0)`..., `Lamp_Click(f, index)`, copy/paste, Load/Unload).
- 0.5.0: Alarms and AlarmPanel; solar_battery example (Victron GX over Modbus); --example and --simulator; f.AppPath.
- 0.4.2: on PyPI (`pip install panelworks`), published automatically on release.
- 0.4.1: scrollable toolbox.
- 0.4.0: Slider, Gauge (also a knob), Modbus TCP/RTU, SNMP with traps; power_meter and rack_status examples;
  GitHub Actions CI (all suites on Python 3.10 and 3.12, PDF manual built as an artifact).
- 0.3.0: PictureBox.
