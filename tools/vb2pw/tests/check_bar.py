"""frmBar: a converted VScrollBar and COMCTL32 StatusBar working together."""
DURATION_MS = 1500


def test(f, ok, step, boxes):
    def go():
        f.VScroll1.Value = 7                    # fires Change, as in VB
        ok("Change wrote panel 1", f.StatusBar1.Panel(1) == "At 7", f.StatusBar1.Panel(1))
        ok("...and read it back", f.Caption == "At 7", f.Caption)
        ok("the status bar sits along the bottom", f.StatusBar1.Top + f.StatusBar1.Height ==
           f.root.winfo_height(), (f.StatusBar1.Top, f.root.winfo_height()))
    step(500, go)
