; Left-clicks repeatedly while F20 is down. Options+ holds F20 down while a mouse button bound with
; `easy_switch_button.py --click-while-held` is held.
#Requires AutoHotkey v2.0
#SingleInstance Force
#NoTrayIcon

*F20:: {
    global held := true
    while held {
        Click("Down"), Sleep(30)  ; some games miss a shorter press
        Click("Up"), Sleep(30)
    }
}

*F20 Up::
~*LButton::global held := false  ; a real click also stops it, if Options+ loses the release
