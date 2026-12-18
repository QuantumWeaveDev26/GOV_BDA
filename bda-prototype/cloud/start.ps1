param([switch]$InstallOnly)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-CheckedProgram {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Failed to execute $Program" }
}
if (-not $InstallOnly) {
    $base = 'http://169.254.169.254/latest'
    $token = Invoke-RestMethod -Method PUT -Uri "$base/api/token" -Headers @{'X-aws-ec2-metadata-token-ttl-seconds'='60'} -TimeoutSec 4
    $region = Invoke-RestMethod -Uri "$base/meta-data/placement/region" -Headers @{'X-aws-ec2-metadata-token'=$token} -TimeoutSec 4
    if ($region -ne 'ap-south-1') { throw 'Staging requires AWS Mumbai.' }
}
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path $python)) {
    Invoke-CheckedProgram 'python' @('-m','venv','.venv')
}
Invoke-CheckedProgram $python @('-m','pip','install','--no-index','--find-links=wheels','--only-binary=:all:','-r','requirements.txt','-c','verified-versions.txt')
Invoke-CheckedProgram $python @('-B','-c','import win32crypt, pyotp, duckdb, server, kannada_model; kannada_model.model()')
Invoke-CheckedProgram 'node' @('-e',"require('tesseract.js'); for(const lang of ['kan','eng']) require.resolve('@tesseract.js-data/'+lang+'/4.0.0/'+lang+'.traineddata.gz')")
if ($InstallOnly) { return }
$state = Join-Path $env:LOCALAPPDATA 'BDA-Staging'
New-Item -ItemType Directory -Path $state -Force | Out-Null
$db = Join-Path $state 'pilot.sqlite3'
Invoke-CheckedProgram $python @('-B','pilot_access.py','--db',$db,'setup-roles')
Invoke-CheckedProgram $python @('-B','server.py','--pilot-db',$db,'--require-mfa','--source-dir',(Join-Path $state 'orders'),'--port','8780')
