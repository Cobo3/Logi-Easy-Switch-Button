; Left-clicks repeatedly while F20 is down. Options+ holds F20 down while a mouse button bound with
; `easy_switch_button.py --click-while-held` is held. Installed by install-click-while-held.ps1.
#Requires AutoHotkey v2.0
#SingleInstance Force
#NoTrayIcon

HALF_PERIOD_MS := 30  ; about 16 clicks a second

clicker := RepeatClicker(() => Click("Down"), () => Click("Up"), HALF_PERIOD_MS)

; A real left click also stops it: Options+ can lose or delay the button's release, which would leave it clicking.
; The hotkey is on only meanwhile, so the mouse goes through this script's hook only while it clicks.
Hotkey("~*LButton", (*) => End(true), "Off")

*F20:: {
    Hotkey("~*LButton", "On")
    clicker.Start()
}
*F20 Up::End(false)

End(realClick) {
    Hotkey("~*LButton", "Off")
    realClick ? clicker.HandOver() : clicker.Stop()
}

; Presses and releases a mouse button over and over between Start and Stop.
class RepeatClicker {
    ; press, release: functions that send each half of a click. halfPeriodMs: how long each half lasts; games that
    ; read the mouse once per frame miss a press that is shorter than a frame.
    __New(press, release, halfPeriodMs) {
        this.press := press
        this.release := release
        this.halfPeriodMs := halfPeriodMs
        this.running := false
        this.pressed := false
        this.tick := () => this.Toggle()
    }

    Start() {
        if this.running  ; a held key repeats
            return
        this.running := true
        this.Toggle()
        SetTimer(this.tick, this.halfPeriodMs)
    }

    Stop() {
        this.running := false
        SetTimer(this.tick, 0)
        if this.pressed
            this.Toggle()
    }

    ; Stops because the user pressed the real button: that press now owns the button, so its own release ends it.
    HandOver() {
        this.pressed := false
        this.Stop()
    }

    Toggle() {
        this.pressed := !this.pressed
        (this.pressed ? this.press : this.release)()
    }
}
