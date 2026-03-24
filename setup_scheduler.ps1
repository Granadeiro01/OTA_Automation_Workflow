# setup_scheduler.ps1
# Run this once as Administrator to register the weekly task.
# Right-click PowerShell -> "Run as administrator", then:
#   cd "c:\Users\Andre Granadeiro\OneDrive - IESEG\Property sync"
#   .\setup_scheduler.ps1

$ProjectDir = "c:\Users\Andre Granadeiro\OneDrive - IESEG\Property sync"
$Python     = "$ProjectDir\.venv\Scripts\python.exe"
$Script     = "$ProjectDir\run_once.py"
$TaskName   = "AirbnbHostBot"

$action = New-ScheduledTaskAction `
    -Execute    $Python `
    -Argument   "`"$Script`"" `
    -WorkingDirectory $ProjectDir

$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At "12:00PM"

$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit    (New-TimeSpan -Minutes 10) `
    -RunOnlyIfNetworkAvailable `
    -StartWhenAvailable

$principal = New-ScheduledTaskPrincipal `
    -UserId   $env:USERNAME `
    -LogonType Interactive `
    -RunLevel Highest

Register-ScheduledTask `
    -TaskName  $TaskName `
    -Action    $action `
    -Trigger   $trigger `
    -Settings  $settings `
    -Principal $principal `
    -Force | Out-Null

Write-Host ""
Write-Host "Task '$TaskName' registered successfully." -ForegroundColor Green
Write-Host "Runs every Sunday at 12:00 PM."
Write-Host ""
Write-Host "Verify with: Get-ScheduledTask -TaskName '$TaskName' | Get-ScheduledTaskInfo"
Write-Host "Run manually:  Start-ScheduledTask -TaskName '$TaskName'"
Write-Host "Remove:        Unregister-ScheduledTask -TaskName '$TaskName' -Confirm:`$false"
