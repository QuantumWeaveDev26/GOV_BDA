param(
    [ValidateRange(1,65535)][int] $Port = 8780,
    [string] $StateDirectory = (Join-Path $PSScriptRoot 'data/staging'),
    [switch] $Test,
    [switch] $Demo
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot '.staging-venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        python -m venv .staging-venv
        if ($LASTEXITCODE) { throw 'Could not create the staging environment.' }
    }
    & $python -m pip install -r requirements-test.txt -c verified-versions.txt
    if ($LASTEXITCODE) { throw 'Could not install the verified dependencies.' }
    npm ci --no-audit --no-fund
    if ($LASTEXITCODE) { throw 'Could not install local OCR.' }
    if ($Test) {
        & $python -B -m unittest discover -s tests
        exit $LASTEXITCODE
    }
    New-Item -ItemType Directory -Force -Path $StateDirectory | Out-Null
    if ($Demo) {
        Write-Host "Local demo for public and sample orders only. Open http://127.0.0.1:$Port/"
        & $python -B server.py --port $Port --register-db (Join-Path $StateDirectory 'demo.sqlite3')
        exit $LASTEXITCODE
    }
    & $python -B server.py --require-mfa --port $Port --pilot-db (Join-Path $StateDirectory 'pilot.sqlite3') --source-dir (Join-Path $StateDirectory 'orders')
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
