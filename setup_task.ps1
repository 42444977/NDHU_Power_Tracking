# Register a Windows Task Scheduler job: run run.bat every day at 22:00
$TaskName = "NDHU_Power_Check"
$Bat = Join-Path $PSScriptRoot "run.bat"

$Action   = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$Bat`"" -WorkingDirectory $PSScriptRoot
$Trigger  = New-ScheduledTaskTrigger -Daily -At "22:00"
# StartWhenAvailable: if the PC was off/asleep at 22:00, run as soon as it is back
# WakeToRun: try to wake the PC from sleep at 22:00
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 5)

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "NDHU dorm electricity balance -> Discord" -Force | Out-Null

Write-Host ""
Write-Host "Task '$TaskName' registered: runs every day at 22:00." -ForegroundColor Green
Write-Host "Test it now with:  Start-ScheduledTask -TaskName $TaskName"
Write-Host "Remove it with:    Unregister-ScheduledTask -TaskName $TaskName"
