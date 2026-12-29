#Requires AutoHotkey v2.0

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
