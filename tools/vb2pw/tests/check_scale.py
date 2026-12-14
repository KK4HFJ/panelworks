import os

DURATION_MS = 4500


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

    step(300, loaded)
    step(600, weight)
    step(900, weigh)
    step(1200, empty_plate)
    step(1500, dblclick)
    step(1800, option_click)
    step(2100, clear)
    step(4000, timer)
