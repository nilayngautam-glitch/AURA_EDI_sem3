param(
    [string]$Name = 'college',
    [string]$Customer = 'CUST_04562',
    [int]$Days = 35,
    [int]$Timeout = 90,
    [switch]$Replay
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/demo_common.ps1"
$directory = Get-DemoDirectory $Name
$state = Get-DemoState $directory
if (!$state -or !(Get-Process -Id $state.pid -ErrorAction SilentlyContinue)) { throw 'Start the demo before publishing.' }
$argsForDemo = @('-m', 'scripts.demo_workload', '--name', $Name, '--customer', $Customer, '--days', $Days, '--timeout', $Timeout)
if ($Replay) { $argsForDemo += '--replay' }
$env:PYTHONDONTWRITEBYTECODE = '1'
Push-Location $DemoRoot
try {
    & $state.python @argsForDemo
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally { Pop-Location }
