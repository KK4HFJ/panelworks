"""Screenshots of the Mastodon for Workgroups example for chapter 15 of the manual.

    xvfb-run python tools/vb2pw/tests/mastodon_shots.py

Takes three pictures into docs/manual/img/:
  vb2pw-mastodon-before-after.png   the main form as vb2pw wrote it (layout only) beside
                                    the hand-fixed one showing a timeline
  vb2pw-mastodon-toot.png           the New Toot form
(ImageMagick's import and convert take and join the pictures.)
The timeline comes from a fake server on this computer: no account, no real posts.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, ROOT)
EX = os.path.join(ROOT, "tools", "vb2pw", "examples", "mastodon-for-workgroups")
IMG = os.path.join(ROOT, "docs", "manual", "img")

TIMELINE = [
    {"account": {"acct": "kk4hfj@mastodon.social"}, "reblog": None,
     "content": "<p>This toot came from a Visual Basic 6 program, converted to Python with "
                "vb2pw and running on a Raspberry Pi.</p>"},
    {"account": {"acct": "homestead@example.social"}, "reblog": None,
     "content": "<p>Maple sap is running. Boiled 40 gallons down to a gallon of syrup "
                "&amp; the kitchen still has its wallpaper.</p>"},
    {"account": {"acct": "radio@example.social"}, "reblog": None,
     "content": "<p>Net tonight at 8 on the 2 m repeater.<br>All check-ins welcome.</p>"},
]


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps(TIMELINE).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def grab(root, name):
    root.update()
    time.sleep(0.4)
    root.update()
    x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
    subprocess.run(["import", "-window", "root", "-crop", f"{w}x{h}+{x}+{y}",
                    os.path.join(IMG, name)], check=True)
    print("wrote", os.path.join("docs", "manual", "img", name))


def main():
    import panelworks.runtime as rt
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    work = tempfile.mkdtemp(prefix="mfw-shots-")

    # 1. raw vb2pw output, layout only (its code can't run: WinINet, JsonBag)
    spec = json.load(open(os.path.join(EX, "converted", "main.json"), encoding="utf-8"))
    spec.pop("code", None)
    raw = os.path.join(work, "raw.json")
    json.dump(spec, open(raw, "w"))
    f = rt.load_form(raw)
    f.root.geometry("+40+40")
    grab(f.root, "vb2pw-mastodon-raw.png")
    f.root.destroy()

    # 2. and 3. the hand-fixed program, signed in to the fake server
    app = os.path.join(work, "app")
    shutil.copytree(os.path.join(EX, "panelworks"), app)
    with open(os.path.join(app, "mastodon.ini"), "w") as fh:
        fh.write(f"[auth]\ninstance = http://127.0.0.1:{server.server_address[1]}\n"
                 "token = not-a-real-token\n")
    f = rt.load_form(os.path.join(app, "main.json"))
    f.root.geometry("+40+40")

    def go():
        f.fire("refreshbt", "Click")
        grab(f.root, "vb2pw-mastodon-main.png")
        f.fire("addbt", "Click")
        nt = f.Forms["newToot"]
        nt.root.geometry("+40+40")
        nt.Content.Text = "Hello from a VB6 program that now runs on Linux! #VisualBasic #Python"
        grab(nt.root, "vb2pw-mastodon-toot.png")
        f.root.destroy()
    f.root.after(800, go)
    f.root.mainloop()
    server.shutdown()
    raw, done = (os.path.join(IMG, n) for n in ("vb2pw-mastodon-raw.png", "vb2pw-mastodon-main.png"))
    subprocess.run(["convert", raw, "-size", "24x1", "xc:white", done, "+append",
                    os.path.join(IMG, "vb2pw-mastodon-before-after.png")], check=True)
    os.remove(raw)
    os.remove(done)
    print("wrote", os.path.join("docs", "manual", "img", "vb2pw-mastodon-before-after.png"))
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
