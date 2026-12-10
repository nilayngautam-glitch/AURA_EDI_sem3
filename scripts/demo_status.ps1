param([string]$Name = 'college')
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/demo_common.ps1"
$directory = Get-DemoDirectory $Name
$state = Get-DemoState $directory
if (!$state) { Write-Host 'No demo profile is registered.'; return }
Write-Host "Supervisor process exists: $([bool](Get-Process -Id $state.pid -ErrorAction SilentlyContinue))"
$env:PYTHONDONTWRITEBYTECODE = '1'
Push-Location $DemoRoot
try {
    & $state.python -m scripts.demo_workload --name $Name --status
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally { Pop-Location }
