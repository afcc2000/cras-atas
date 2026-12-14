<#
.SYNOPSIS
    Sobe o backend Cras Atas (Uvicorn) em 127.0.0.1:8420 e, opcionalmente, expoe via Tailscale Serve.

.DESCRIPTION
    - Padrao: loopback puro (http://127.0.0.1:8420), sem token (uso local no proprio PC).
    - -ExposeTailscale: garante CRAS_ACCESS_TOKEN (32 bytes hex) no `.env` local ignorado pelo Git,
      exibe o codigo de pareamento SOMENTE neste terminal e executa `tailscale serve --bg <porta>`
      (HTTPS valido do MagicDNS, so dentro da sua tailnet). O Uvicorn continua ouvindo apenas em loopback.
    - -BindHost diferente de loopback (fallback LAN): tambem exige token de pareamento.
    - Log de acesso do Uvicorn desligado (query strings podem conter termos de busca pessoais).

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1
.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1 -ExposeTailscale
#>
[CmdletBinding()]
param(
    [switch]$ExposeTailscale,
    [ValidateRange(1024, 65535)]
    [int]$Port = 8420,
    [string]$BindHost = '127.0.0.1'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $RepoRoot '.env'
$EnvExample = Join-Path $RepoRoot '.env.example'
$LoopbackHosts = @('127.0.0.1', 'localhost', '::1')

function Write-Step([string]$Message) { Write-Host "[start-local] $Message" }

function Find-Uv {
    $cmd = Get-Command uv.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\uv.exe'),
        (Join-Path $env:USERPROFILE '.local\bin\uv.exe'),
        (Join-Path $env:LOCALAPPDATA 'cras-atas\tools\uv\uv.exe'),
        (Join-Path $RepoRoot '.tools\uv\uv.exe')
    )
    foreach ($c in $candidates) {
        if (Test-Path -LiteralPath $c -PathType Leaf) { return $c }
    }
    return $null
}

function Find-Tailscale {
    $cmd = Get-Command tailscale.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    $default = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'
    if (Test-Path -LiteralPath $default -PathType Leaf) { return $default }
    return $null
}

function New-AccessToken {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
}

function Get-PairingToken {
    # Variavel de ambiente explicita tem prioridade; senao usa/gera no .env local (ignorado pelo Git).
    if ($env:CRAS_ACCESS_TOKEN) { return $env:CRAS_ACCESS_TOKEN }
    if (-not (Test-Path -LiteralPath $EnvFile)) {
        Copy-Item -LiteralPath $EnvExample -Destination $EnvFile
        Write-Step '.env criado a partir de .env.example.'
    }
    $lines = [Collections.Generic.List[string]]::new()
    foreach ($l in [IO.File]::ReadAllLines($EnvFile)) { $lines.Add($l) }
    $index = -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^\s*CRAS_ACCESS_TOKEN\s*=') { $index = $i; break }
    }
    $current = ''
    if ($index -ge 0) { $current = ($lines[$index] -replace '^\s*CRAS_ACCESS_TOKEN\s*=\s*', '').Trim().Trim('"').Trim("'") }
    if ($current) { return $current }

    $token = New-AccessToken
    if ($index -ge 0) { $lines[$index] = "CRAS_ACCESS_TOKEN=$token" } else { $lines.Add("CRAS_ACCESS_TOKEN=$token") }
    [IO.File]::WriteAllLines($EnvFile, $lines, (New-Object Text.UTF8Encoding($false)))
    Write-Step 'Novo CRAS_ACCESS_TOKEN gerado no .env local.'
    return $token
}

function Enable-TailscaleServe([int]$ServePort) {
    $ts = Find-Tailscale
    if (-not $ts) {
        Write-Warning 'tailscale.exe nao encontrado. Instale o Tailscale ou use http://127.0.0.1 / importacao de arquivo.'
        return
    }
    $statusJson = & $ts status --json 2>$null
    $state = $null
    $dnsName = $null
    if ($LASTEXITCODE -eq 0 -and $statusJson) {
        try {
            $status = ($statusJson -join "`n") | ConvertFrom-Json
            $state = $status.BackendState
            if ($status.Self -and $status.Self.DNSName) { $dnsName = $status.Self.DNSName.TrimEnd('.') }
        }
        catch { $state = $null }
    }
    if ($state -ne 'Running') {
        Write-Warning 'Tailscale nao esta conectado neste PC.'
        Write-Host '  1. Abra o Tailscale e faca login (ou rode: tailscale up).'
        Write-Host '  2. Rode novamente: scripts/start-local.ps1 -ExposeTailscale'
        return
    }
    & $ts serve --bg $ServePort
    if ($LASTEXITCODE -ne 0) {
        Write-Warning 'tailscale serve falhou. Passo a passo:'
        Write-Host '  1. No painel da tailnet (DNS), habilite MagicDNS e HTTPS Certificates.'
        Write-Host "  2. Rode manualmente: tailscale serve --bg $ServePort"
        Write-Host '  3. Conecte o celular a mesma tailnet (app Tailscale).'
        return
    }
    if ($dnsName) { Write-Step "Abra no celular: https://$dnsName/" }
    Write-Step 'Para desfazer: tailscale serve reset'
}

$uv = Find-Uv
if (-not $uv) { throw 'uv nao encontrado. Rode scripts/bootstrap.ps1 primeiro.' }

$mainPy = Join-Path $RepoRoot 'backend\cras_atas\main.py'
if (-not (Test-Path -LiteralPath $mainPy)) { throw 'backend/cras_atas/main.py ainda nao existe nesta branch.' }

$isLoopback = $LoopbackHosts -contains $BindHost.ToLowerInvariant()
if ($ExposeTailscale -or -not $isLoopback) {
    $env:CRAS_ACCESS_TOKEN = Get-PairingToken
    Write-Host ''
    Write-Host '  ================ CODIGO DE PAREAMENTO (nao compartilhe) ================'
    Write-Host "  $env:CRAS_ACCESS_TOKEN"
    Write-Host '  ========================================================================='
    Write-Host ''
}
if ($ExposeTailscale) {
    if (-not $isLoopback) { Write-Warning 'Com -ExposeTailscale o backend deve ouvir em loopback; usando 127.0.0.1.' }
    $BindHost = '127.0.0.1'
    Enable-TailscaleServe $Port
}
if (-not $isLoopback -and -not $ExposeTailscale) {
    Write-Warning "Expondo em $BindHost via HTTP (LAN): microfone no celular exige HTTPS; use importacao de arquivo."
}

$env:CRAS_BIND_HOST = $BindHost
$env:CRAS_PORT = [string]$Port
Write-Step "Backend local: http://$($BindHost):$Port/"

Push-Location $RepoRoot
try {
    & $uv run --locked uvicorn cras_atas.main:app --host $BindHost --port $Port --no-access-log
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
