"""1.0.4 adds VB features (see ROADMAP.md). The book is written for 1.0 and published, so every
example panel must save, look and log events exactly as it did in 1.0.3.

For every examples/*.json this compares, with tests/data/book_compat_103.json (captured from
1.0.3 before any 1.0.4 change, with --capture):
  - what the designer saves (build_spec),
  - the events logged after load, a window resize, key presses in every TextBox and on the form,
    and mouse movement over every control (devices, links and timers excluded: they depend on
    what's running on this machine),
  - each control's Tk widget class and cursor, each Label's wrap length, the form's cursor.

  xvfb-run python tests/book_compat_104_test.py            # compare
  xvfb-run python tests/book_compat_104_test.py --capture  # write the baseline (1.0.3 only)
"""
import glob
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["PANELWORKS_NO_UPDATE_CHECK"] = "1"
os.environ.pop("PANELWORKS_EDITOR", None)
from panelworks.designer import Designer  # noqa: E402
from panelworks.runtime import load_form  # noqa: E402

BASELINE = os.path.join(ROOT, "tests", "data", "book_compat_103.json")
# events whose timing depends on devices, brokers, the network or the clock, not on PanelWorks
NOISY = {"Timer", "DataArrival", "Error", "Connected", "Disconnected", "LinkDown", "LinkUp",
         "Written", "Logged", "MessageArrived", "StatusChange", "DeviceLost", "DeviceLate",
         "DeviceBack", "Alarm", "Clear", "Change", "Trap", "WebhookResponse", "WebhookError"}

ok = True


def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")


def designer_save(path):
    d = Designer(path)
    d.root.withdraw()
    spec = d.build_spec()
    d.dirty = False
    d.root.destroy()
    return spec


def run_form(path):
    f = load_form(path)
    facts = {}

    def poke():
        r = f.root
        r.update()
        r.geometry(f"{r.winfo_width() + 37}x{r.winfo_height() + 23}")       # a resize
        r.update()
        for name, o in list(f.objects.items()):
            w = getattr(o, "widget", None)
            if w is None:
                continue
            try:
                w.event_generate("<Motion>", x=3, y=3)
                if o.TYPE == "TextBox":
                    w.focus_force()
                    r.update()
                    for key in ("a", "Return", "Escape"):
                        w.event_generate("<KeyPress>", keysym=key)
                        w.event_generate("<KeyRelease>", keysym=key)
            except Exception:
                pass
        r.event_generate("<KeyPress>", keysym="F5")
        r.event_generate("<KeyRelease>", keysym="F5")
        r.update()
        for name, o in sorted(f.objects.items()):
            w = getattr(o, "widget", None)
            if w is None:
                continue
            item = {"class": w.winfo_class()}
            try:
                item["cursor"] = str(w.cget("cursor"))
            except Exception:
                pass
            if o.TYPE == "Label":
                item["wraplength"] = str(w.cget("wraplength"))
            facts[name] = item
        facts["(form)"] = {"cursor": str(f.root.cget("cursor"))}
        r.after(700, finish)

    def finish():
        evs = sorted({f"{e['object']}.{e['event']}" for e in f.events_since(0, include_timer=True)
                      if e["event"] not in NOISY})
        facts["(events)"] = evs
        f.m_Unload()

    f.root.after(400, poke)
    f.root.mainloop()
    return facts


def capture_all():
    out = {}
    work = tempfile.mkdtemp(prefix="bookcompat-")
    for src in sorted(glob.glob(os.path.join(ROOT, "examples", "*.json"))):
        name = os.path.basename(src)
        dst = os.path.join(work, name.replace(".json", ""))
        shutil.copytree(os.path.dirname(src), dst, ignore=shutil.ignore_patterns("*.db", "*.log"))
        path = os.path.join(dst, name)
        out[name] = {"saved": designer_save(path), "run": run_form(path)}
    shutil.rmtree(work, ignore_errors=True)
    return out


if __name__ == "__main__":
    got = capture_all()
    if "--capture" in sys.argv:
        os.makedirs(os.path.dirname(BASELINE), exist_ok=True)
        with open(BASELINE, "w", encoding="utf-8") as fh:
            json.dump(got, fh, indent=1, sort_keys=True)
            fh.write("\n")
        print(f"wrote {os.path.relpath(BASELINE, ROOT)}: {len(got)} examples")
        print("ALL PASS")
        sys.exit(0)
    with open(BASELINE, encoding="utf-8") as fh:
        base = json.load(fh)
    check("every example still present", sorted(got) == sorted(base),
          f"{sorted(set(base) ^ set(got))}")
    for name in sorted(base):
        if name not in got:
            continue
        b, g = base[name], got[name]
        check(f"{name}: designer saves the same form", b["saved"] == g["saved"],
              json.dumps({k: g["saved"]["objects"].get(k) for k in g["saved"].get("objects", {})
                          if b["saved"]["objects"].get(k) != g["saved"]["objects"].get(k)})[:400])
        check(f"{name}: same events logged", b["run"]["(events)"] == g["run"]["(events)"],
              f"new: {sorted(set(g['run']['(events)']) - set(b['run']['(events)']))} "
              f"gone: {sorted(set(b['run']['(events)']) - set(g['run']['(events)']))}")
        diffs = [k for k in b["run"] if k != "(events)" and b["run"][k] != g["run"].get(k)]
        check(f"{name}: widgets, cursors and label wrapping unchanged", not diffs,
              "; ".join(f"{k}: {b['run'][k]} -> {g['run'].get(k)}" for k in diffs[:5]))
    print("ALL PASS" if ok else "SOME CHECKS FAILED")
    sys.exit(0 if ok else 1)
