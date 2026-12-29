# Starts click_while_held.ahk now and at every logon (a shortcut in the Startup folder). No elevation needed.
# Run it from the folder it should keep using (the main checkout, not a worktree). -Uninstall undoes it.
param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$shortcutPath = Join-Path ([Environment]::GetFolderPath('Startup')) 'Click while held.lnk'
$script = Join-Path $PSScriptRoot 'click_while_held.ahk'

if ($Uninstall) {
    Remove-Item $shortcutPath -ErrorAction SilentlyContinue
    Get-CimInstance Win32_Process -Filter "Name = 'AutoHotkey64.exe'" |
        Where-Object { $_.CommandLine -like '*click_while_held.ahk*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId }
    Write-Host 'Click while held is stopped and no longer starts at logon.'
    return
}

$autoHotkey = Join-Path $env:ProgramFiles 'AutoHotkey\v2\AutoHotkey64.exe'
if (-not (Test-Path $autoHotkey)) { throw "AutoHotkey v2 is not installed ($autoHotkey)." }
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcutPath)
$shortcut.TargetPath = $autoHotkey
$shortcut.Arguments = "`"$script`""
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Save()
# Through Explorer, so that it runs without elevation even when this shell is elevated, as it will at logon.
explorer.exe $shortcutPath
Write-Host "Click while held is running and starts at logon: $shortcutPath"
