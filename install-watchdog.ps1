#Requires -RunAsAdministrator
# Registers options_plus_watchdog.py as a scheduled task that starts at logon, elevated and without a window,
# and starts it now. Run it from the folder the task should keep using (the main checkout, not a worktree).
# -Uninstall stops the task and removes it.
param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$name = 'Options+ watchdog'

if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) {
    Stop-ScheduledTask -TaskName $name
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
}
if ($Uninstall) { Write-Host "Removed the task '$name'."; return }

$pythonw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source
if (-not $pythonw) { throw 'pythonw.exe is not on PATH.' }
$script = Join-Path $PSScriptRoot 'options_plus_watchdog.py'
$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name

$action = New-ScheduledTaskAction -Execute $pythonw -Argument "-I `"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
# Elevated, in the user's session: restarting needs the SYSTEM updater service, the probe needs the user's agent log.
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings | Out-Null
Start-ScheduledTask -TaskName $name
Write-Host "Task '$name' registered and started. Its log: $env:LOCALAPPDATA\LogiOptionsPlusWatchdog\watchdog.log"
