param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8767,
    [switch]$CheckApi,
    [switch]$VerifyApi,
    [string]$PairedDir
)

$ErrorActionPreference = 'Stop'
if ($PairedDir -and -not $CheckApi) {
    throw 'Use -CheckApi together with -PairedDir to run the bilingual study.'
}
if ($CheckApi -and $VerifyApi) {
    throw 'Use -CheckApi for a standalone check or -VerifyApi to check and start the server.'
}
if ($PairedDir) {
    $PairedDir = (Resolve-Path -LiteralPath $PairedDir).ProviderPath
}

$runtime = Get-ChildItem -LiteralPath (Join-Path $env:ProgramFiles 'WindowsApps') -Directory `
    -Filter 'OpenAI.CodexPrimaryRuntime*' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending |
    Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'dependencies/python/python.exe') } |
    Select-Object -First 1

if ($runtime) {
    $python = Join-Path $runtime.FullName 'dependencies/python/python.exe'
} else {
    $python = Get-Command python.exe -CommandType Application |
        Select-Object -First 1 -ExpandProperty Source
}

$previousKey = $env:OPENAI_API_KEY
try {
    if ([string]::IsNullOrWhiteSpace($previousKey)) {
        $key = Read-Host 'OpenAI API key (input hidden)' -AsSecureString
        try {
            if ($key.Length -eq 0) {
                throw 'Enter an OpenAI API key to enable AI review.'
            }
            $env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $key).Password
        } finally {
            $key.Dispose()
        }
    }

    if ($CheckApi) {
        & $python -B (Join-Path $PSScriptRoot 'ai_extraction.py')
        if ($LASTEXITCODE -eq 0 -and $PairedDir) {
            & $python -B (Join-Path $PSScriptRoot 'evaluate.py') --paired-dir $PairedDir --ai-model
        }
    } else {
        $serverArgs = @('-B', (Join-Path $PSScriptRoot 'server.py'), '--port', $Port, '--ai-model')
        if ($VerifyApi) {
            $serverArgs += '--check-openai'
        }
        & $python @serverArgs
        if ($LASTEXITCODE -ne 0) {
            throw "BDA review server stopped with exit code $LASTEXITCODE."
        }
    }
} finally {
    [Environment]::SetEnvironmentVariable('OPENAI_API_KEY', $previousKey, 'Process')
}
