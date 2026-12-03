# AGENTS.md: building panels with PanelWorks

You are helping someone build a PanelWorks panel: a Visual Basic-style desktop form,
written as JSON plus Python event procedures, that runs as a Tkinter window.

## Building a panel

1. **Read before you write.** Read README.md sections "The form file", "Event procedures"
   and "Controls", and the chapters in docs/manual/ for whatever the panel needs (MQTT,
   serial, n8n/webhooks, Modbus/SNMP, alarms, web APIs, InfluxDB). Use only documented
   controls, properties, methods and events; never invent one. With a panel running, the
   MCP tool `control_types` is the authoritative list.
2. **Start from the closest example.** `python -m panelworks --example` lists them;
   `--example NAME` copies one to the user's PanelWorks folder and runs it. Examples marked
   `[has --simulator]` have a pretend device: `python -m panelworks --simulator NAME` lets
   them run with no hardware.
3. **A panel is two files:** `Name.json` (the form) and `Name.py` (event procedures named
   `Object_Event(f, ...)`, where `f` is the form, VB's "Me").
4. **Test before you hand it over.** `python -m panelworks Name.json` runs it with an MCP
   server on http://127.0.0.1:8765/mcp. Drive it with `describe_form`, `list_objects`,
   `get_property`, `set_property`, `call_method`, `fire_event` and `wait_for_event`, and check
   what changed. `--mcp none` just runs it; `--mcp stdio` is for MCP clients such as Claude.
5. **No Python on the user's PC?** `python -m panelworks.make_exe Name.json --name Name`
   builds one program in dist/. It runs only on the kind of computer it was built on (build on
   Windows for Windows), it isn't code-signed (SmartScreen may warn), and it has no MCP server.
6. **No hardware, accounts or network services unless asked.** Keep secrets out of the form
   and the code. Connection settings take `${VAR}` or `${VAR:-default}`: the form's `mqtt`,
   `webhooks` and `web` blocks, and the MQTT, Serial Port, Modbus, SNMP, NUT, InfluxDB,
   WebRequest and Alarms (Telegram) controls' addresses, ports, logins, keys, URLs and
   headers (docs/manual/07-form-file.md has the full list). In event code read `os.environ`.

## Changing PanelWorks itself

Read CONTRIBUTING.md. Every change comes with a test in tests/, and
`python tools/run_tests.py` must report every suite passed. On Linux, run it under `xvfb-run`.
Until the book catches up, releases are bug fixes only (see ROADMAP.md).
