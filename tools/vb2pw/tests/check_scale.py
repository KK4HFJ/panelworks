import os

DURATION_MS = 5500


def test(f, ok, step, boxes):
    code = f.code

    def loaded():
        ok("Form_Load ran: lamps red", f.shpLamp(0).FillColor == "#ff0000", f.shpLamp(0).FillColor)
        ok("Form_Load ran: status shows the port", "Port COM" in f.lblStatus.Caption or
           "Units" in f.lblStatus.Caption, f.lblStatus.Caption)
        ok("frx list items loaded", f.lstTickets.ListCount == 2, f.lstTickets.ListCount)
        ok("option array Steel selected", f.optMat(0).Value is True or f.optMat(0).Value == 1)

    def weight():
        code.ParseWeight(f, "ST,GS,+041250 lb")
        ok("ParseWeight: Format #,##0", f.lblWeight.Caption == "41,250", f.lblWeight.Caption)
        ok("ParseWeight: stable lamp green", f.shpLamp(0).FillColor == "#00ff00", f.shpLamp(0).FillColor)
        code.ParseWeight(f, "US,GS,+041300 lb")
        ok("unstable lamp yellow (&HFFFF& -> VBColor)", f.shpLamp(0).FillColor == "#ffff00",
           f.shpLamp(0).FillColor)

    def weigh():
        f.txtPlate.Text = "abc123"
        f.optMat(1).Value = True
        n0 = f.lstTickets.ListCount
        f.cmdWeigh.Click()
        ok("Weigh adds a ticket at the top", f.lstTickets.ListCount == n0 + 1)
        ok("ticket text", f.lstTickets.List[0] == "ABC123\tCopper\t41300 lb", repr(f.lstTickets.List[0]))
        ok("plate cleared", f.txtPlate.Text == "")
        ok("module variable updated", code.modShared.TicketCount == 1, code.modShared.TicketCount)
        ok("Select Case totals", code.mTotals[1] == 41300, code.mTotals)
        log = os.path.join(f.AppPath, "scale.log")
        ok("log file written via Open/Print #", os.path.exists(log) and "ABC123" in open(log).read())

    def empty_plate():
        n = len(boxes)
        f.cmdWeigh.Click()
        ok("empty plate -> MsgBox warning", len(boxes) == n + 1 and boxes[-1][0] == "showwarning",
           boxes[-1:])

    def dblclick():
        f.lstTickets.ListIndex = 0
        n = len(boxes)
        f.fire("lstTickets", "DblClick")
        ok("With block + MsgBox shows ticket", len(boxes) == n + 1 and "ABC123" in str(boxes[-1][2]),
           boxes[-1:])

    def option_click():
        f.optMat(2).Value = True
        ok("control array Click(Index)", f.lblStatus.Caption == "Material: Aluminum", f.lblStatus.Caption)

    def clear():
        f.cmdClear.Click()
        ok("Clear: Step -1 loop removed all", f.lstTickets.ListCount == 0, f.lstTickets.ListCount)
        ok("Erase reset totals", code.mTotals == [0, 0, 0], code.mTotals)

    def timer():
        ok("Static counter in timer advanced", (code.tmrPoll_Timer_ticks or 0) >= 2,
           code.tmrPoll_Timer_ticks)

    def type_into(name, text):
        w = f.objects[name].widget
        w.focus_force()
        f.root.update()
        for ch in text:
            ks = {"\n": "Return", "\x1b": "Escape"}.get(ch, ch)
            w.event_generate("<KeyPress>", keysym=ks)
            w.event_generate("<KeyRelease>", keysym=ks)
        f.root.update()

    def vb_104():
        """PanelWorks 1.0.4 features the converter now maps (skipped on older PanelWorks)."""
        if not hasattr(type(f.txtNotes), "get_MultiLine"):
            print("SKIP  1.0.4 checks: this PanelWorks is older than 1.0.4")
            return
        ok("Form_Resize ran with twips turned into pixels (weight display spans the form)",
           f.lblWeight.Width == f.Width - 32 and f.lblWeight.Width > 200, f.lblWeight.Width)
        ok("MultiLine TextBox with a vertical scroll bar",
           f.txtNotes.widget.winfo_class() == "Text" and f.txtNotes.Text == "Driver notes"
           and f.txtNotes.ScrollBars == 2)
        ok("ToolTipText carried over", f.txtNotes.ToolTipText.startswith("Anything"))
        ok("Label wraps like VB's (WordWrap)", int(f.lblNote.widget.cget("wraplength")) > 0)
        f.txtPlate.Text = ""
        type_into("txtPlate", "abc")
        ok("KeyPress upper-cases the key (return KeyAscii)", f.txtPlate.Text == "ABC", f.txtPlate.Text)
        type_into("txtPlate", "\x1b")
        ok("KeyDown: Escape clears the plate", f.txtPlate.Text == "", f.txtPlate.Text)
        type_into("txtPlate", "abcdefghijkl")
        ok("MaxLength 10 from the .frm", f.txtPlate.Text == "ABCDEFGHIJ", f.txtPlate.Text)
        n0 = f.lstTickets.ListCount
        type_into("txtPlate", "\n")
        ok("Enter presses the Default button (Weigh)", f.lstTickets.ListCount == n0 + 1,
           (n0, f.lstTickets.ListCount))
        ok("Screen.MousePointer is back to the default after weighing", f.MousePointer == 0)
        import tkinter.messagebox as mb
        keep = mb.askyesno
        mb.askyesno = lambda *a, **k: False              # answer "No" to "Quit?"
        try:
            f.m_Unload()
        finally:
            mb.askyesno = keep
        ok("Form_Unload with Cancel = 1 keeps the form open", not f._closing and f.root.winfo_exists())

    step(300, loaded)
    step(600, weight)
    step(900, weigh)
    step(1200, empty_plate)
    step(1500, dblclick)
    step(1800, option_click)
    step(2100, clear)
    step(4000, timer)
    step(4300, vb_104)
