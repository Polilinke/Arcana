$ErrorActionPreference = "Stop"
$task = Get-ScheduledTask -TaskName "Arcana Background Assistant" -ErrorAction SilentlyContinue
if ($task) {
    Stop-ScheduledTask -TaskName "Arcana Background Assistant" -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName "Arcana Background Assistant" -Confirm:$false
    Write-Host "Arcana Background Assistant was removed."
} else {
    Write-Host "No Arcana background task is installed."
}
