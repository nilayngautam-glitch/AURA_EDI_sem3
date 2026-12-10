param(
    [Parameter(Mandatory)][string]$KafkaHome,
    [Parameter(Mandatory)][string]$JavaHome
)

$ErrorActionPreference = 'Stop'
$auraJava = Join-Path (Resolve-Path -LiteralPath $JavaHome) 'bin/java.exe'
$auraKafka = (Resolve-Path -LiteralPath $KafkaHome).Path
$auraClasspath = Join-Path $auraKafka 'libs/*'
$auraRepo = Split-Path -Parent $PSScriptRoot
$auraConfig = Join-Path $PSScriptRoot 'kafka-local.properties'
$auraLogs = Join-Path $auraRepo '.runtime/kafka/logs'
if (!(Test-Path -LiteralPath $auraJava -PathType Leaf) -or
    !(Test-Path -LiteralPath (Join-Path $auraKafka 'libs') -PathType Container)) {
    throw 'Provide extracted Java and Apache Kafka directories.'
}

Push-Location $auraRepo
try {
    New-Item -ItemType Directory -Force $auraLogs | Out-Null
    if (!(Test-Path -LiteralPath '.runtime/kafka/data/meta.properties')) {
        $auraCluster = & $auraJava -cp $auraClasspath kafka.tools.StorageTool random-uuid
        if ($LASTEXITCODE -ne 0) { throw 'Could not generate a Kafka cluster ID.' }
        & $auraJava -cp $auraClasspath kafka.tools.StorageTool format --standalone -t $auraCluster -c $auraConfig
        if ($LASTEXITCODE -ne 0) { throw 'Kafka storage format failed.' }
    }
    & $auraJava -Xms256m -Xmx512m "-Dkafka.logs.dir=$auraLogs" "-Dlog4j2.configurationFile=$auraKafka/config/log4j2.yaml" -cp $auraClasspath kafka.Kafka $auraConfig
    if ($LASTEXITCODE -ne 0) { throw "Kafka stopped with exit code $LASTEXITCODE." }
} finally {
    Pop-Location
}
