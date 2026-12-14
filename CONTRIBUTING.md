# Contributing to PanelWorks

Thanks for helping. PanelWorks aims to keep the old Visual Basic promise:
draw a form, double-click a button, write what happens. Contributions that
keep it **simple for the person building a panel** are the most welcome.

## Ways to help

- **Report a bug** or **suggest a feature** with the issue templates
  (Issues → New issue). Include your PanelWorks version (Help → About),
  Windows/macOS/Linux, and the form if you can share it.
- **Share a panel** you built. Real-world examples (scales, pumps, solar, radios,
  test benches) are the best documentation there is.
- **Improve the manual** (`docs/manual/*.md`). If something confused you, it
  will confuse the next person too.

## Working on the code

```
git clone https://github.com/KK4HFJ/panelworks.git
cd panelworks
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[mqtt]"      # macOS/Linux: .venv/bin/python
```

- The tests are plain scripts in `tests/`; GUI ones need a display
  (on Linux, `Xvfb :99 &` and `DISPLAY=:99`, or `xvfb-run`). Each prints `ALL PASS`.
  `python tools/run_tests.py` runs them all (or `run_tests.py modbus snmp` for some)
  and exits non-zero if any fail. GitHub Actions runs them on every push and pull
  request, on Python 3.10 and 3.12. Install the extras first: `pip install -e ".[all]"
  pyinstaller snmpsim pysmi`.
- `tools/vb2pw` (the Visual Basic converter) writes PanelWorks forms, so it depends on
  controls' property, method and event names. Changing a control it converts to? Run
  `python tools/vb2pw/make_pw_types.py`; `tests/vb2pw_test.py` fails until you do, and fails
  by name if something the converter uses was removed or renamed (see ROADMAP.md, 1.1.0).
- Chapter 12 of the manual is generated: change descriptions in
  `tools/gen_reference.py` and run it. `tools/build_manual.py` builds the PDF.
- Keep controls' names, properties and events in the VB style (`Caption`,
  `Value`, `Click`), and make every new property usable from the designer,
  MQTT/Serial connections and MCP, not just from code.
- Keep a new feature's errors readable: say what went wrong and what to do.

## Pull requests

Small and focused is best. Describe what changed and how you tested it; the
pull request template has a checklist. By contributing you agree that your
contribution is licensed under the project's MIT license.

## Releases (maintainer)

1. Set the version in `pyproject.toml` and `panelworks/__init__.py`, and turn the
   changelog's `## Unreleased` into `## X.Y.Z (date)`.
2. `python tools/build_manual.py`, `python tools/run_tests.py`, push to main.
3. Create the GitHub release `vX.Y.Z` at that commit with the changelog section as
   notes and the PDF attached (the maintainer's n8n release form does this).
4. Publishing the release starts `.github/workflows/publish.yml`, which bundles the
   examples (`tools/prepare_dist.py`), builds, and uploads to PyPI by trusted
   publishing. It refuses to publish if the tag and `pyproject.toml` disagree.

## Conduct

Be decent: see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
