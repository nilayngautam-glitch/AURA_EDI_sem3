param(
    [string]$Name = 'college',
    [string]$Python,
    [string]$JavaHome,
    [string]$KafkaHome,
    [int]$ApiPort = 8000,
    [int]$UiPort = 8501,
    [int]$KafkaPort = 19092,
    [int]$ControllerPort = 19093,
    [switch]$ManualOnly,
    [switch]$OpenBrowser
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/demo_common.ps1"
$directory = Get-DemoDirectory $Name
$interpreter = Get-DemoPython $Python
$ports = @($ApiPort, $UiPort, $KafkaPort, $ControllerPort)
if (@($ports | Select-Object -Unique).Count -ne 4 -or ($ports | Where-Object { $_ -lt 1 -or $_ -gt 65535 })) {
    throw 'Use four distinct ports in the range 1-65535.'
}
New-Item -ItemType Directory -Force $directory | Out-Null
$expectedApi = "http://127.0.0.1:$ApiPort"
$expectedUi = "http://127.0.0.1:$UiPort"
$state = Get-DemoState $directory
$previousLaunch = if ($state) { $state.launch } else { $null }
$launcher = $null
$live = $state -and $state.status -in @('starting', 'ready') -and (Get-Process -Id $state.pid -ErrorAction SilentlyContinue)
if ($live) {
    if ($state.api_url -ne $expectedApi -or $state.ui_url -ne $expectedUi -or $state.manual_only -ne [bool]$ManualOnly -or
        $state.bootstrap -ne "127.0.0.1:$KafkaPort") { throw 'This demo profile is already running with different options. Stop it first.' }
    Write-Host 'Reusing the existing demo supervisor.'
} else {
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $env:AURA_DEMO_JAVA_HOME = if ($JavaHome) { (Resolve-Path -LiteralPath $JavaHome).Path } else {
        (Get-ChildItem "$env:TEMP/aura-java-review" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1).FullName
    }
    $env:AURA_DEMO_KAFKA_HOME = if ($KafkaHome) { (Resolve-Path -LiteralPath $KafkaHome).Path } else {
        Join-Path $env:TEMP 'aura-kafka-review/kafka_2.13-4.1.2'
    }
    if (!$env:AURA_DEMO_JAVA_HOME -and $env:JAVA_HOME) { $env:AURA_DEMO_JAVA_HOME = $env:JAVA_HOME }
    $stamp = [guid]::NewGuid().ToString('N')
    $outLog = Join-Path $directory "supervisor-$stamp.stdout.log"
    $errLog = Join-Path $directory "supervisor-$stamp.log"
    $arguments = @('-m', 'scripts.demo_supervisor', '--name', $Name, '--api-port', $ApiPort,
                   '--ui-port', $UiPort, '--kafka-port', $KafkaPort, '--controller-port', $ControllerPort)
    if ($ManualOnly) { $arguments += '--manual-only' }
    $launcher = Start-Process -FilePath $interpreter -ArgumentList $arguments -WorkingDirectory $DemoRoot -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog -PassThru
    Write-Host "Supervisor log: $errLog"
}

$deadline = [DateTime]::UtcNow.AddSeconds(200)
do {
    $state = Get-DemoState $directory
    if ($state -and (!$launcher -or $state.launch -ne $previousLaunch) -and $state.status -eq 'ready' -and
        (Test-DemoHttp "$expectedApi/api/health") -and (Test-DemoHttp "$expectedUi/_stcore/health")) { break }
    if ($launcher -and $launcher.HasExited) { throw "Supervisor exited. Inspect $errLog. $($state.error)" }
    if ($state -and $state.status -eq 'failed' -and !$launcher) { throw $state.error }
    Start-Sleep -Milliseconds 300
} while ([DateTime]::UtcNow -lt $deadline)
if (!$state -or ($launcher -and $state.launch -eq $previousLaunch) -or $state.status -ne 'ready' -or
    !(Test-DemoHttp "$expectedApi/api/health") -or !(Test-DemoHttp "$expectedUi/_stcore/health")) {
    throw "Demo readiness timed out. Inspect $directory and $($state.log_directory)."
}

$credentialFile = Join-Path $directory 'owner.credential.xml'
if (!(Test-Path -LiteralPath $credentialFile)) {
    $password = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
    $credential = [PSCredential]::new("aura-$Name@example.test", (ConvertTo-SecureString $password -AsPlainText -Force))
    $credential | Export-Clixml -LiteralPath $credentialFile
} else {
    $credential = Import-Clixml -LiteralPath $credentialFile
}
$body = @{email=$credential.UserName; password=$credential.GetNetworkCredential().Password}
try {
    $login = Invoke-RestMethod "$expectedApi/api/auth/login" -Method Post -ContentType 'application/json' -Body ($body | ConvertTo-Json)
} catch {
    if (!$_.Exception.Response -or [int]$_.Exception.Response.StatusCode -ne 401) { throw }
    $body.full_name = 'AURA Demo Owner'
    $body.organization_name = "AURA Review $Name"
    $login = Invoke-RestMethod "$expectedApi/api/auth/signup" -Method Post -ContentType 'application/json' -Body ($body | ConvertTo-Json)
}
$headers = @{Authorization="Bearer $($login.access_token)"}
$model = Invoke-RestMethod "$expectedApi/api/reports/threshold" -Headers $headers
if ($null -eq $model.backend_active_threshold) { throw "Model readiness failed. Inspect $($state.log_directory)." }
if (!$ManualOnly) {
    $pipeline = Invoke-RestMethod "$expectedApi/api/dashboard/events" -Headers $headers
    if ($pipeline.broker -ne 'reachable') { throw "Kafka metadata check failed. Inspect $($state.log_directory)." }
}
$datasets = Invoke-RestMethod "$expectedApi/api/datasets" -Headers $headers
if (!$datasets.items) {
    $import = Invoke-RestMethod "$expectedApi/api/datasets/demo" -Headers $headers -Method Post -TimeoutSec 95
    Write-Host "Imported $($import.row_count) synthetic customers."
}
@{id=$login.tenant.id; name=$login.tenant.name} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $directory 'tenant.json') -Encoding ascii
Write-Host "Demo ready: $expectedUi"
Write-Host "Owner login: $($credential.UserName)"
Write-Host "Encrypted credential: $credentialFile"
Write-Host "Service logs: $($state.log_directory)"
if ($ManualOnly) { Write-Host 'Manual analysis mode. Kafka workers are disabled.' }
if ($OpenBrowser) { Start-Process $expectedUi }
