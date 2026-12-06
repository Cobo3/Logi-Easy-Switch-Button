#Requires -RunAsAdministrator
# Stops Logi Options+, binds an Easy-Switch channel to a mouse button, and starts Options+ again.
# Needs an elevated PowerShell: the Options+ updater service runs as SYSTEM and starts the agent, and the
# agent's app broker runs elevated, so a normal shell can neither stop them cleanly nor restart them.
param(
    [string]$Slot = 'mx-master-4-2b042_c416',  # MX Master 4 thumb button; see: python easy_switch_button.py --list
    [ValidateRange(1, 3)][int]$Channel = 2      # channel 2 = the MacBook
)
$ErrorActionPreference = 'Stop'

Stop-Service OptionsPlusUpdaterService
$deadline = (Get-Date).AddSeconds(10)
while ((Get-Process logioptionsplus_agent -ErrorAction SilentlyContinue) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 300 }
Get-Process logioptionsplus*, LogiPluginService* -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 1

try {
    python -I "$PSScriptRoot\easy_switch_button.py" --slot $Slot --channel $Channel
    if ($LASTEXITCODE -ne 0) { throw "easy_switch_button.py failed with exit code $LASTEXITCODE" }
}
finally {
    Start-Service OptionsPlusUpdaterService
    Write-Host 'Options+ is starting again. Open its window from the Start menu as usual (not from this elevated shell).'
}
