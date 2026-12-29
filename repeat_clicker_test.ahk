; Prints one line per scenario, "name: events"; test_repeat_clicker.py checks them. It records the clicks, sends none.
#Requires AutoHotkey v2.0
#NoTrayIcon
#Include click_while_held.ahk

OnError((e, *) => (FileAppend(e.Message "`n", "**"), ExitApp(1)))  ; no error window: it would wait for a click

Record(name, scenario) {
    events := ""
    clicker := RepeatClicker(() => events .= "D", () => events .= "U", 30)
    scenario(clicker)
    Sleep(100)  ; anything still running would show
    FileAppend(name ": " events "`n", "*")
}

Record("tap", c => (c.Start(), c.Stop()))
Record("hold", c => (c.Start(), Sleep(500), c.Stop()))
Record("key repeat", c => (c.Start(), c.Start(), c.Start(), c.Stop()))
Record("real click", c => (c.Start(), c.HandOver()))
Record("release after real click", c => (c.Start(), c.HandOver(), c.Stop()))
Record("second hold", c => (c.Start(), c.Stop(), c.Start(), c.Stop()))
ExitApp()  ; the hotkeys of the included script would keep it running
