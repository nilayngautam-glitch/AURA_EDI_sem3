# Local Apache Kafka on Windows

Run the commands from the AURA repository root in PowerShell. The demo uses Apache Kafka 4.1.2 in single-node KRaft mode and a Windows x64 Java 21 runtime. Both can be extracted into a temporary directory. [Apache Kafka Quick Start](https://kafka.apache.org/41/getting-started/quickstart/)

## Prepare Java and Kafka

If you already have a Java 17 or newer installation, assign its directory to `$auraJavaHome` and skip the Temurin download below. This example downloads and verifies the portable Temurin Java 21 runtime and the Apache binary archive. [Eclipse Adoptium](https://adoptium.net/) · [Apache Kafka downloads](https://kafka.apache.org/downloads/)

```powershell
$auraTools = Join-Path $env:TEMP 'aura-kafka-tools'
New-Item -ItemType Directory -Force $auraTools | Out-Null
$auraAssets = Invoke-RestMethod 'https://api.adoptium.net/v3/assets/latest/21/hotspot?architecture=x64&image_type=jre&os=windows'
$auraJava = $auraAssets[0].binary.package
curl.exe --fail --location $auraJava.link -o "$auraTools/java.zip"
if ($LASTEXITCODE -ne 0 -or (Get-FileHash "$auraTools/java.zip").Hash -ne $auraJava.checksum) { throw 'Java archive verification failed' }
Expand-Archive "$auraTools/java.zip" "$auraTools/java"
$auraJavaHome = (Get-ChildItem "$auraTools/java" -Directory | Select-Object -First 1).FullName
& "$auraJavaHome/bin/java.exe" -version

$auraKafkaBase = 'https://archive.apache.org/dist/kafka/4.1.2/kafka_2.13-4.1.2.tgz'
curl.exe --fail --location $auraKafkaBase -o "$auraTools/kafka.tgz"
if ($LASTEXITCODE -ne 0) { throw 'Kafka download failed' }
curl.exe --fail --location "$auraKafkaBase.sha512" -o "$auraTools/kafka.sha512"
if ($LASTEXITCODE -ne 0) { throw 'Kafka checksum download failed' }
$auraExpected = ((Get-Content "$auraTools/kafka.sha512" -Raw) -split ':', 2)[1] -replace '\s', ''
if ((Get-FileHash "$auraTools/kafka.tgz" -Algorithm SHA512).Hash -ne $auraExpected) { throw 'Kafka archive verification failed' }
tar.exe -xzf "$auraTools/kafka.tgz" -C $auraTools
if ($LASTEXITCODE -ne 0) { throw 'Kafka extraction failed' }
$auraKafkaHome = Join-Path $auraTools 'kafka_2.13-4.1.2'
```

## Start the broker and verify the topics

In the first terminal, run the broker in the foreground. It binds to loopback on port 19092 and uses port 19093 for the controller. Storage is initialized once in the ignored `.runtime/kafka/data` directory. Use Ctrl+C to stop the broker.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/start-kafka.ps1 -KafkaHome $auraKafkaHome -JavaHome $auraJavaHome
```

In a second terminal, use the verified Windows Python 3.14.2 environment. For a fresh environment, run `py -3.14 -m venv .venv-win` and install `requirements-windows.lock.txt` with its interpreter first. The Kafka client is installed separately. [Confluent Kafka Python 2.15.1 Windows wheels](https://pypi.org/project/confluent-kafka/2.15.1/#files)

```powershell
.\.venv-win\Scripts\python.exe -m pip install -r requirements-kafka.txt
.\.venv-win\Scripts\python.exe scripts/kafka_smoke.py
```

The smoke command ensures `aura.events.raw`, `aura.events.validated`, and `aura.events.dlq` exist. It produces and consumes one uniquely keyed record on `aura.kafka.smoke`, leaving the application topics available for demo data. Run it again after restarting the broker to check that the same storage is usable.
