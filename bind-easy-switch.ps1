#Requires -RunAsAdministrator
# Stops Logi Options+, adds Smart Actions "Easy-Switch to channel 1" to 3 (then any button can get one from the
# Options+ UI), optionally binds a channel straight to a button, and starts Options+ again.
# With -ClickWhileHeld it does only this instead: the button left-clicks repeatedly while held (click_while_held.ahk).
# Needs an elevated PowerShell: the Options+ updater service runs as SYSTEM and starts the agent, and the
# agent's app broker runs elevated, so a normal shell can neither stop them cleanly nor restart them.
param(
    [string]$Slot,                         # optional, e.g. mx-master-4-2b042_c416; see: python easy_switch_button.py --list
    [ValidateRange(1, 3)][int]$Channel,    # with -Slot: the channel that button switches to
    [ValidateSet('up', 'down', 'left', 'right', 'click')][string]$Gesture, # with -Slot: only this custom gesture of the button
    [switch]$ClickWhileHeld                # with -Slot, without the others
)
$ErrorActionPreference = 'Stop'
if ($ClickWhileHeld -and (-not $Slot -or $Channel -or $Gesture)) { throw "-ClickWhileHeld goes with -Slot only" }
if ($Slot -and -not $Channel -and -not $ClickWhileHeld) { throw "Give the channel too: -Slot $Slot -Channel <1-3>" }
if ($Gesture -and -not $Slot) { throw "Give the button too: -Slot <slot> -Channel <1-3> -Gesture $Gesture" }

Stop-Service OptionsPlusUpdaterService
$deadline = (Get-Date).AddSeconds(10)
while ((Get-Process logioptionsplus_agent -ErrorAction SilentlyContinue) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 300 }
Get-Process logioptionsplus*, LogiPluginService* -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 1

try {
    $binding = if ($ClickWhileHeld) { @('--slot', $Slot, '--click-while-held') } elseif ($Slot) { @('--slot', $Slot, '--channel', $Channel) } else { @() }
    if ($Gesture) { $binding += @('--gesture', $Gesture) }
    python -I "$PSScriptRoot\easy_switch_button.py" @binding
    if ($LASTEXITCODE -ne 0) { throw "easy_switch_button.py failed with exit code $LASTEXITCODE" }
}
finally {
    Start-Service OptionsPlusUpdaterService
    Write-Host 'Options+ is starting again. Open its window from the Start menu as usual (not from this elevated shell).'
}
