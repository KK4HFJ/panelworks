"""The contract between PanelWorks and vb2pw.

pw_types.json lists, for every PanelWorks type vb2pw converts to, its settable and readable
properties, methods and events, read from the PanelWorks classes themselves. vb2pw writes
only what's listed, flags code that uses anything else, and starts using a new property or
event as soon as it appears here (Label WordWrap, TextBox MultiLine, KeyDown...).

After changing a control PanelWorks converts to, regenerate it:

    python tools/vb2pw/make_pw_types.py

tests/vb2pw_test.py fails until you do, and says which change would break the converter.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
PATH = os.path.join(HERE, "pw_types.json")


def contract_types():
    """The PanelWorks types vb2pw converts to, plus Form and MenuItem."""
    sys.path.insert(0, HERE)
    import vb2pw
    return sorted(set(vb2pw.CONTROL_MAP.values()) | {"Form", "MenuItem"})


def current_types():
    """The contract as the PanelWorks in this checkout defines it."""
    import importlib
    import panelworks.runtime as rt
    from panelworks.menus import MenuItem
    for mod in ("chart", "data", "gauge", "picture", "serialport", "slider", "tabstrip"):
        importlib.import_module("panelworks." + mod)      # each registers its control
    classes = dict(rt.CONTROL_TYPES, Form=rt.Form, MenuItem=MenuItem)
    out = {}
    for name in contract_types():
        cls = classes.get(name)
        if cls is None:
            out[name] = None                           # gone: the test reports it
            continue
        d = dir(cls)
        out[name] = {"set": sorted({a[4:] for a in d if a.startswith("set_")}),
                     "get": sorted({a[4:] for a in d if a.startswith("get_")}),
                     "methods": sorted({a[2:] for a in d if a.startswith("m_")}),
                     "events": list(getattr(cls, "EVENTS", ("Click",) if cls is MenuItem else ()))}
        if cls is rt.Form:     # names the form keeps for itself: f.code is the form's, not a control's
            out[name]["reserved"] = sorted(set(rt._FORM_ATTRS) | {
                a for a in d if not a.startswith(("_", "get_", "set_", "m_"))})
    return out


def main():
    types = current_types()
    missing = [t for t, v in types.items() if v is None]
    if missing:
        sys.exit(f"PanelWorks has no {', '.join(missing)} any more; vb2pw maps to it. "
                 f"Change CONTROL_MAP in vb2pw.py first.")
    with open(PATH, "w", encoding="utf-8") as fh:
        json.dump(types, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"wrote {os.path.relpath(PATH, ROOT)}: {len(types)} types")


if __name__ == "__main__":
    main()
