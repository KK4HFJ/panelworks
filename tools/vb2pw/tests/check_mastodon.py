"""Drives the hand-fixed Mastodon for Workgroups example against a fake Mastodon server.

Run by tests/vb2pw_test.py on a copy of examples/mastodon-for-workgroups/panelworks, so
the mastodon.ini it writes never lands in the repository. The fake server answers the two
API calls the app makes, the way mastodon.social does, and records what it was sent.
"""
import json
import os
import stat
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DURATION_MS = 6000

TIMELINE = [
    {"account": {"acct": "maartje@blahaj.social"},
     "content": "<p>Tom &amp; Jerry<br>second line</p><p>New <a href=\"x\">#paragraph</a></p>",
     "reblog": None},
    {"account": {"acct": "kk4hfj"}, "content": "",
     "reblog": {"account": {"acct": "gargron"}, "content": "<p>Boosted toot</p>"}},
]
seen = {"get": [], "post": []}


class FakeMastodon(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, doc):
        body = json.dumps(doc).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        seen["get"].append((self.path, self.headers.get("Authorization")))
        if self.headers.get("Authorization") != "Bearer tok123":
            return self.reply(401, {"error": "The access token is invalid"})
        if self.path == "/api/v1/timelines/home":
            return self.reply(200, TIMELINE)
        self.reply(404, {"error": "Record not found"})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        doc = json.loads(raw.decode("utf-8"))
        seen["post"].append((self.path, self.headers.get("Authorization"),
                             self.headers.get("Content-Type"), doc))
        if doc.get("status") == "fail me":
            return self.reply(422, {"error": "Validation failed: Text can't be blank"})
        self.reply(200, {"id": "1", "content": doc.get("status")})


server = ThreadingHTTPServer(("127.0.0.1", 0), FakeMastodon)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_address[1]}"


def test(f, ok, step, boxes):
    folder = os.path.dirname(os.path.abspath(f.path))
    ini = os.path.join(folder, "mastodon.ini")
    os.environ["SECRET_FOR_TEST"] = "hunter2"
    st = {}

    def loaded():
        ok("starts with no settings file", not os.path.exists(ini))
        ok("the converted StatusBar shows the status", f.StatusBar.Type == "StatusBar" and "Refresh" in f.StatusBar.Text,
           f.StatusBar.Text)
        f.fire("refreshbt", "Click")                 # no instance yet -> the sign-in form
        ok("Refresh with no settings opens the sign-in form", "loginform" in f.Forms)

    def sign_in():
        lf = f.Forms["loginform"]
        ok("token box hides what is typed", lf.token.PasswordChar == "*")
        lf.instance.Text = URL
        lf.token.Text = "tok123"
        lf.fire("Command1", "Click")
        ok("settings saved to mastodon.ini beside the program", os.path.exists(ini))
        if os.name == "posix" and os.path.exists(ini):
            ok("mastodon.ini readable by its owner only",
               stat.S_IMODE(os.stat(ini).st_mode) == 0o600, oct(os.stat(ini).st_mode))
        ok("sign-in form closed", "loginform" not in f.Forms)

    def refresh():
        f.fire("refreshbt", "Click")
        text = f.timeline.Text
        ok("timeline asked for with the token",
           seen["get"] and seen["get"][-1] == ("/api/v1/timelines/home", "Bearer tok123"),
           seen["get"][-1:])
        ok("toot shown with its author", "@maartje@blahaj.social" in text, text[:80])
        ok("HTML cleaned: &amp; decoded, <br> is a new line, tags gone",
           "Tom & Jerry\nsecond line" in text and "<" not in text and "#paragraph" in text, text)
        ok("a boost shows who boosted and the boosted toot",
           "@kk4hfj boosted @gargron\nBoosted toot" in text, text)
        ok("status ends as in VB", f.StatusBar.Text == "Cuddle a Blahaj",
           f.StatusBar.Text)
        ok("timeline is read-only", f.timeline.Locked)

    def compose():
        f.fire("addbt", "Click")
        nt = f.Forms["newToot"]
        st["nt"] = nt
        ok("visibility list filled in Form_Load",
           list(nt.Visibility.List) == ["public", "unlisted", "private"] and
           nt.Visibility.Text == "public")
        ok("Toot! starts disabled", not nt.SendToot.Enabled)
        nt.Content.Text = "x" * 501
        ok("over 500 characters: counter red, Toot! disabled",
           nt.CharsLeft.Caption == "501 / 500" and not nt.SendToot.Enabled,
           nt.CharsLeft.Caption)
        nt.Content.Text = "fail me"
        ok("Change event re-enables Toot!", nt.SendToot.Enabled)
        n = len(boxes)
        nt.fire("SendToot", "Click")
        ok("server error: message box, form stays open, Toot! enabled again",
           len(boxes) == n + 1 and "422" in str(boxes[-1]) and "newToot" in f.Forms and
           nt.SendToot.Enabled, boxes[-1:])

    def send():
        nt = st["nt"]
        nt.Content.Text = "Hello from PanelWorks: ${SECRET_FOR_TEST} costs $5"
        nt.Visibility.Text = "unlisted"
        nt.fire("SendToot", "Click")
        path, auth, ctype, doc = seen["post"][-1]
        ok("toot POSTed to /api/v1/statuses with the token",
           path == "/api/v1/statuses" and auth == "Bearer tok123", (path, auth))
        ok("sent as JSON", (ctype or "").startswith("application/json"), ctype)
        ok("toot text sent exactly as typed (no ${} filled in)",
           doc == {"status": "Hello from PanelWorks: ${SECRET_FOR_TEST} costs $5",
                   "visibility": "unlisted"}, doc)
        ok("New Toot closes after sending", "newToot" not in f.Forms)

    def bad_token():
        with open(ini, encoding="utf-8") as fh:
            text = fh.read()
        with open(ini, "w", encoding="utf-8") as fh:
            fh.write(text.replace("tok123", "wrong"))
        n = len(boxes)
        f.fire("refreshbt", "Click")
        ok("bad token: message box explains the 401",
           len(boxes) == n + 1 and "401" in str(boxes[-1]), boxes[-1:])
        ok("bad token: status says so", "Couldn't" in f.StatusBar.Text,
           f.StatusBar.Text)
        server.shutdown()

    step(300, loaded)
    step(900, sign_in)
    step(1500, refresh)
    step(2400, compose)
    step(3300, send)
    step(4200, bad_token)
