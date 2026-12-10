$DemoRoot = Split-Path -Parent $PSScriptRoot

function Get-DemoDirectory([string]$Name) {
    if ($Name -notmatch '^[a-zA-Z0-9-]{1,32}$') { throw 'Use 1 to 32 letters, digits, or hyphens for the demo name.' }
    Join-Path $DemoRoot ".runtime/demo/$Name"
}

function Get-DemoState([string]$Directory) {
    $path = Join-Path $Directory 'state.json'
    if (Test-Path -LiteralPath $path) { Get-Content -LiteralPath $path -Raw | ConvertFrom-Json }
}

function Test-DemoHttp([string]$Url) {
    try { (Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 }
    catch { $false }
}

function Get-DemoPython([string]$Requested) {
    if ($Requested) { return (Resolve-Path -LiteralPath $Requested -ErrorAction Stop).Path }
    $candidates = @((Join-Path $DemoRoot '.venv-win/Scripts/python.exe'),
                    (Join-Path $DemoRoot '.venv/Scripts/python.exe'))
    $candidates += @(Get-ChildItem $env:TEMP -Directory -Filter 'aura-win-audit-*' |
        Sort-Object LastWriteTime -Descending | ForEach-Object { Join-Path $_.FullName 'Scripts/python.exe' })
    $found = $candidates | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } | Select-Object -First 1
    if (!$found) { throw 'No native Python virtual environment found. See DEMO_GUIDE.md or pass -Python.' }
    $found
}
