param(
    [string]$PythonExe = "",
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot)
)
$ErrorActionPreference = "Stop"
if (-not $PythonExe) {
    $python = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if (-not $python) { $python = Get-Command python.exe -ErrorAction SilentlyContinue }
    if (-not $python) { throw "Python 3.11+ was not found. Supply -PythonExe with the full interpreter path." }
    $PythonExe = $python.Source
}
$worker = Join-Path $ProjectRoot "scripts\arcana_background.py"
if (-not (Test-Path $worker)) { throw "Arcana background worker was not found: $worker" }
$action = New-ScheduledTaskAction -Execute $PythonExe -Argument ('-u "' + $worker + '"') -WorkingDirectory $ProjectRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Days 0) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "Arcana Background Assistant" -Action $action -Trigger $trigger -Settings $settings -Description "Runs Arcana's local reminders, safe routines and queued task execution after sign-in." -Force | Out-Null
Write-Host "Arcana Background Assistant is installed for the current Windows user."
Write-Host "It uses the same per-user Arcana data folder. Remove it with scripts\uninstall_background_task.ps1."
