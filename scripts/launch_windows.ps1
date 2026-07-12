$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $projectRoot ".env"
$logDirectory = Join-Path $projectRoot "logs"
$logFile = Join-Path $logDirectory "invoice-ocr.log"
$errorLogFile = Join-Path $logDirectory "invoice-ocr.error.log"
$port = if ($env:INVOICE_OCR_PORT) { $env:INVOICE_OCR_PORT } else { "8099" }
$appUrl = "http://127.0.0.1:$port"

if (-not (Test-Path $envFile)) {
    throw "No .env was found. Run setup.ps1 from the project folder first."
}

$uvCommand = Get-Command uv -ErrorAction SilentlyContinue
if ($null -eq $uvCommand) {
    $candidate = Join-Path $HOME ".local\bin\uv.exe"
    if (-not (Test-Path $candidate)) {
        throw "uv was not found. Run setup.ps1 from the project folder first."
    }
    $uvPath = $candidate
} else {
    $uvPath = $uvCommand.Source
}

New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
try {
    Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "$appUrl/health" | Out-Null
} catch {
    Start-Process -FilePath $uvPath `
        -ArgumentList @("run", "--no-sync", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "$port") `
        -WorkingDirectory $projectRoot `
        -WindowStyle Hidden `
        -RedirectStandardOutput $logFile `
        -RedirectStandardError $errorLogFile
    $ready = $false
    for ($attempt = 0; $attempt -lt 15; $attempt++) {
        Start-Sleep -Seconds 1
        try {
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "$appUrl/health" | Out-Null
            $ready = $true
            break
        } catch {}
    }
    if (-not $ready) {
        throw "The local app did not start. Read the log at $logFile"
    }
}

Start-Process $appUrl
