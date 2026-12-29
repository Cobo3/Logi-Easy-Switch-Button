# Starts click_while_held.ahk now and at every logon (a shortcut in the Startup folder). No elevation needed.
# -Folder keeps the script that runs there, as "Click While Held.ahk"; without it, the one in this folder runs (so
# run it from the main checkout, not a worktree). Run it again after changing the script. -Uninstall undoes it.
param([string]$Folder, [switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$shortcutPath = Join-Path ([Environment]::GetFolderPath('Startup')) 'Click while held.lnk'
$script = Join-Path $PSScriptRoot 'click_while_held.ahk'

# Two copies running would both click, so any earlier one stops first, wherever it runs from.
function Stop-Helper {
    Get-CimInstance Win32_Process -Filter "Name = 'AutoHotkey64.exe'" |
        Where-Object { $_.CommandLine -like '*\click?while?held.ahk*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId }
}

if ($Uninstall) {
    Remove-Item $shortcutPath -ErrorAction SilentlyContinue
    Stop-Helper
    Write-Host 'Click while held is stopped and no longer starts at logon.'
    return
}

$autoHotkey = Join-Path $env:ProgramFiles 'AutoHotkey\v2\AutoHotkey64.exe'
if (-not (Test-Path $autoHotkey)) { throw "AutoHotkey v2 is not installed ($autoHotkey)." }
if ($Folder) {
    $source = $script
    $script = Join-Path (Resolve-Path $Folder) 'Click While Held.ahk'
    Copy-Item $source $script
}
Stop-Helper
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcutPath)
$shortcut.TargetPath = $autoHotkey
$shortcut.Arguments = "`"$script`""
$shortcut.WorkingDirectory = Split-Path $script
$shortcut.Save()
# Through Explorer, so that it runs without elevation even when this shell is elevated, as it will at logon.
explorer.exe $shortcutPath
Write-Host "$script is running and starts at logon: $shortcutPath"
