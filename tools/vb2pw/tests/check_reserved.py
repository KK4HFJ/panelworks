"""frmRes: a TextBox named "code" (also the form's code module) and system colours."""
DURATION_MS = 1200


def test(f, ok, step, boxes):
    def loaded():
        box = f["code"]
        ok("Form_Load reached the TextBox, not the form's code", box.Text == "typed", box.Text)
        ok("vbWindowText -> black", str(box.ForeColor).lower() in ("#000000", "black"), box.ForeColor)
        ok("vbInfoBackground -> tooltip yellow", str(box.BackColor).lower() == "#ffffe1", box.BackColor)
    step(400, loaded)
