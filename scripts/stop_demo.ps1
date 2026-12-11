param([string]$Name = 'college')
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/demo_common.ps1"
$directory = Get-DemoDirectory $Name
$state = Get-DemoState $directory
if (!$state -or $state.status -eq 'stopped' -or !(Get-Process -Id $state.pid -ErrorAction SilentlyContinue)) {
    Write-Host 'No running demo supervisor for this profile.'
    return
}
if ($state.launch -notmatch '^[0-9a-f]{32}$') { throw 'Invalid demo process ownership record.' }
$marker = Join-Path $directory "stop-$($state.launch)"
New-Item -ItemType File -Force $marker | Out-Null
$deadline = [DateTime]::UtcNow.AddSeconds(90)
do {
    Start-Sleep -Milliseconds 300
    $final = Get-DemoState $directory
} while (($final.status -notin @('stopped', 'failed') -or !$final.shutdown) -and ([DateTime]::UtcNow -lt $deadline))
if (!$final.shutdown -or !$final.workers_stopped) { throw "Shutdown not confirmed. Inspect $directory for logs." }
Write-Host 'Demo workers stopped. Database, checkpoint, broker records and logs were preserved.'
if (!$state.owned_kafka) { Write-Host 'The existing Kafka broker was left running.' }
$final.shutdown | ConvertTo-Json -Compress | Write-Host
