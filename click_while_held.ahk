; Left-clicks repeatedly while F20 is down. Options+ holds F20 down while a mouse button bound with
; `easy_switch_button.py --click-while-held` is held. Installed by install-click-while-held.ps1.
#Requires AutoHotkey v2.0
#SingleInstance Force
#NoTrayIcon
#Include repeat_clicker.ahk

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
