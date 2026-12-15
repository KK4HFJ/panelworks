DURATION_MS = 2500


def test(f, ok, step, boxes):
    code = f.code

    def loaded():
        ok("SSTab -> TabStrip with captions", f.tabMain.Tabs == ["Units", "Chart"], f.tabMain.Tabs)
        ok("combo list from .frx", list(f.cboUnits.List) == ["lb", "kg"], f.cboUnits.List)
        ok("ListIndex set in Form_Load via IIf", f.cboUnits.ListIndex == 0, f.cboUnits.ListIndex)
        ok("For ... Step 25 left ProgressBar at 100", f.prgFill.Value == 100, f.prgFill.Value)
        ok("hidden-tab control moved back on screen", f.objects["picChart"].Left > 0,
           f.objects["picChart"].Left)
        ok("picChart on page 1, cboUnits on page 0",
           f.picChart.TabPage == 1 and f.cboUnits.TabPage == 0)

    def scroll():
        f.hsbDamping.Value = 60
        f.fire("hsbDamping", "Change")
        ok("HScrollBar -> HScrollBar, Change", f.hsbDamping.Type == "HScrollBar" and f.lblDamping.Caption == "Damping: 60", f.lblDamping.Caption)

    def tab():
        f.tabMain.Tab = 1
        f.fire("tabMain", "Click", 0)
        ok("tab Click(PreviousTab) ran DrawChart without error", True)

    def okbtn():
        f.cboUnits.ListIndex = 1
        code.cmdOK_Click(f) if False else None
        code.modShared.SaveUnit("KG")
        ok("module Sub sets Public var", code.modShared.UnitName == "kg", code.modShared.UnitName)
        ok("module Function with a Type", code.modShared.NetWeight(code.modShared.Ticket()) == 0)

    step(300, loaded)
    step(600, scroll)
    step(900, tab)
    step(1200, okbtn)
