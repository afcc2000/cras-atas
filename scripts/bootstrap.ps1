<#
.SYNOPSIS
    Bootstrap reproduzivel do Cras Atas no Windows 11 (PowerShell 5.1, sem Administrador).

.DESCRIPTION
    1. Localiza o `uv` (PATH -> WinGet Links -> ~/.local/bin -> %LOCALAPPDATA%\cras-atas\tools\uv -> .\.tools\uv).
       Se ausente: tenta `winget install --id astral-sh.uv`; se falhar, baixa o ZIP portatil oficial
       (verificado por SHA-256 publicado na release) para %LOCALAPPDATA%\cras-atas\tools\uv.
    2. Adiciona o diretorio do `uv` ao PATH da sessao atual.
    3. `uv python install 3.12` (runtime gerenciado; ignora o alias falso WindowsApps\python.exe).
    4. `uv sync --locked` (ou `uv sync` se `uv.lock` ainda nao existir).
    5. Opcional: `scripts/download-models.ps1` (pular com -SkipModels).

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1 -SkipModels
#>
[CmdletBinding()]
param(
    [switch]$SkipModels,
    [ValidateSet('tiny', 'base', 'small', 'medium', 'large-v3-turbo')]
    [string]$WhisperModel = 'small',
    [string]$ModelsDir = '',
    [switch]$NoWinget
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$RepoRoot = Split-Path -Parent $PSScriptRoot
$UvZipUrl = 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip'
$UvToolsDir = Join-Path $env:LOCALAPPDATA 'cras-atas\tools\uv'

function Write-Step([string]$Message) { Write-Host "[bootstrap] $Message" }

function Find-Uv {
    $cmd = Get-Command uv.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\uv.exe'),
        (Join-Path $env:USERPROFILE '.local\bin\uv.exe'),
        (Join-Path $UvToolsDir 'uv.exe'),
        (Join-Path $RepoRoot '.tools\uv\uv.exe')
    )
    foreach ($c in $candidates) {
        if (Test-Path -LiteralPath $c -PathType Leaf) { return $c }
    }
    return $null
}

function Install-UvWithWinget {
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $winget) { Write-Step 'winget indisponivel.'; return }
    Write-Step 'Instalando uv via winget (escopo do usuario)...'
    $wingetArgs = @(
        'install', '--id', 'astral-sh.uv', '--exact', '--source', 'winget',
        '--accept-package-agreements', '--accept-source-agreements', '--disable-interactivity'
    )
    $p = Start-Process -FilePath $winget.Source -ArgumentList $wingetArgs -NoNewWindow -PassThru
    if (-not $p.WaitForExit(300000)) {
        Write-Step 'winget excedeu 5 minutos; seguindo para o ZIP portatil.'
        try { $p.Kill() } catch { Write-Verbose 'winget ja encerrado.' }
        return
    }
    Write-Step "winget terminou com codigo $($p.ExitCode)."
}

function Install-UvPortable {
    Write-Step "Baixando uv portatil para $UvToolsDir ..."
    New-Item -ItemType Directory -Force -Path $UvToolsDir | Out-Null
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("cras-uv-" + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    try {
        $zip = Join-Path $tmp 'uv.zip'
        Invoke-WebRequest -UseBasicParsing -Uri $UvZipUrl -OutFile $zip
        $shaFile = Join-Path $tmp 'uv.zip.sha256'
        Invoke-WebRequest -UseBasicParsing -Uri ($UvZipUrl + '.sha256') -OutFile $shaFile
        $expected = ((Get-Content -LiteralPath $shaFile -Raw).Trim() -split '\s+')[0].ToUpperInvariant()
        $actual = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToUpperInvariant()
        if ($expected -ne $actual) { throw "SHA-256 do uv nao confere (esperado $expected, obtido $actual)." }
        Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $tmp 'x') -Force
        $uvExe = Get-ChildItem -LiteralPath (Join-Path $tmp 'x') -Recurse -Filter 'uv.exe' | Select-Object -First 1
        if (-not $uvExe) { throw 'uv.exe nao encontrado no ZIP.' }
        Get-ChildItem -LiteralPath $uvExe.DirectoryName -File | ForEach-Object {
            Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $UvToolsDir $_.Name) -Force
        }
    }
    finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Invoke-Uv([string[]]$UvArgs) {
    Write-Step ("uv " + ($UvArgs -join ' '))
    & $script:Uv @UvArgs
    if ($LASTEXITCODE -ne 0) { throw "Falhou: uv $($UvArgs -join ' ') (codigo $LASTEXITCODE)." }
}

# --- 1. uv -------------------------------------------------------------------
$script:Uv = Find-Uv
if (-not $script:Uv -and -not $NoWinget) {
    Install-UvWithWinget
    $script:Uv = Find-Uv
}
if (-not $script:Uv) {
    Install-UvPortable
    $script:Uv = Find-Uv
}
if (-not $script:Uv) { throw 'Nao foi possivel localizar nem instalar o uv.' }

# --- 2. PATH da sessao -------------------------------------------------------
$uvDir = Split-Path -Parent $script:Uv
if (-not (($env:PATH -split ';') -contains $uvDir)) { $env:PATH = "$uvDir;$env:PATH" }
Write-Step "uv: $script:Uv"
& $script:Uv --version

Push-Location $RepoRoot
try {
    # --- 3. Python 3.12 gerenciado ------------------------------------------
    Invoke-Uv @('python', 'install', '3.12')

    # --- 4. Dependencias -----------------------------------------------------
    if (Test-Path -LiteralPath (Join-Path $RepoRoot 'uv.lock')) {
        Invoke-Uv @('sync', '--locked', '--python', '3.12')
    }
    else {
        Write-Step 'uv.lock ausente: criando lock inicial.'
        Invoke-Uv @('sync', '--python', '3.12')
    }

    # --- 5. Modelos ----------------------------------------------------------
    if ($SkipModels) {
        Write-Step 'Modelos pulados (-SkipModels).'
    }
    else {
        $dmArgs = @{ WhisperModel = $WhisperModel }
        if ($ModelsDir) { $dmArgs.ModelsDir = $ModelsDir }
        & (Join-Path $PSScriptRoot 'download-models.ps1') @dmArgs
    }

    $pyVersion = & $script:Uv run --locked python --version
    if ($LASTEXITCODE -ne 0) { throw 'uv run python --version falhou.' }
    Write-Step "Python ativo: $pyVersion"
    Write-Step "Pronto. Nesta sessao use: `$env:PATH = '$uvDir;' + `$env:PATH"
}
finally {
    Pop-Location
}
exit 0
