<#
.SYNOPSIS
    Baixa os modelos publicos do Cras Atas para o cache compartilhado (uma vez por maquina).

.DESCRIPTION
    - sherpa-onnx (diarizacao, GitHub Releases publicos, sem HF_TOKEN):
        * sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx (extraido do .tar.bz2)
        * nemo_en_titanet_small.onnx
      Cada arquivo e baixado como `.part`, verificado por SHA-256 fixado neste script e so entao
      renomeado atomicamente (seguro com varios worktrees consultando o mesmo cache).
    - faster-whisper: pre-aquecimento do modelo escolhido em <models>\whisper (via `uv run`).
    - Cohere Transcribe 2.0 nano (opcional, -IncludeCohere, ~340 MB, Apache 2.0): delegado ao
      CLI `python -m cras_atas.services.models` (manifesto de 15 arquivos com SHA-256 duplo e
      restauracao `.bsgz` fixados em `backend/cras_atas/services/models.py`; nada duplicado aqui).

    Diretorio de destino: -ModelsDir > $env:CRAS_MODELS_DIR > %LOCALAPPDATA%\cras-atas\models.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/download-models.ps1 -WhisperModel tiny -IncludeCohere
#>
[CmdletBinding()]
param(
    [ValidateSet('tiny', 'base', 'small', 'medium', 'large-v3-turbo')]
    [string]$WhisperModel = 'small',
    [string]$ModelsDir = '',
    [switch]$SkipWhisper,
    [switch]$SkipDiarization,
    [switch]$IncludeCohere
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$RepoRoot = Split-Path -Parent $PSScriptRoot

# SHA-256 fixados (releases publicas do k2-fsa/sherpa-onnx).
$SegmentationArchiveUrl = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2'
$SegmentationArchiveSha256 = '24615EE884C897D9D2BA09BB4D30DA6BB1B15E685065962DB5B02E76E4996488'
$SegmentationDirName = 'sherpa-onnx-pyannote-segmentation-3-0'
$SegmentationModelSha256 = 'D582F4B4C6B48205DE7E0643C57DF0DF5615A3C176189BE3FC461E9D18827B5D'
# Atencao: a grafia "recongition" e a da tag historica da release.
$EmbeddingUrl = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/nemo_en_titanet_small.onnx'
$EmbeddingFileName = 'nemo_en_titanet_small.onnx'
$EmbeddingSha256 = 'AD4A1802485D8B34C722D2A9D04249662F2ECE5D28A7A039063CA22F515A789E'

function Write-Step([string]$Message) { Write-Host "[models] $Message" }

function Resolve-ModelsDir {
    if ($ModelsDir) { return [IO.Path]::GetFullPath($ModelsDir) }
    if ($env:CRAS_MODELS_DIR) { return [IO.Path]::GetFullPath($env:CRAS_MODELS_DIR) }
    return (Join-Path $env:LOCALAPPDATA 'cras-atas\models')
}

function Test-Sha256([string]$Path, [string]$Expected) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
    return ($actual.ToUpperInvariant() -eq $Expected.ToUpperInvariant())
}

function Get-VerifiedDownload([string]$Url, [string]$Expected, [string]$PartPath) {
    Write-Step "Baixando $Url"
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $PartPath
    if (-not (Test-Sha256 $PartPath $Expected)) {
        Remove-Item -LiteralPath $PartPath -Force -ErrorAction SilentlyContinue
        throw "SHA-256 invalido para $Url"
    }
}

function Move-Atomic([string]$Source, [string]$Destination) {
    # Rename no mesmo volume (atomico no NTFS). Se outro processo ja gravou o destino, mantem o dele.
    try {
        [IO.File]::Move($Source, $Destination)
    }
    catch {
        Remove-Item -LiteralPath $Source -Force -ErrorAction SilentlyContinue
        if (-not (Test-Path -LiteralPath $Destination -PathType Leaf)) { throw }
    }
}

function Install-SegmentationModel([string]$Root) {
    $targetDir = Join-Path $Root $SegmentationDirName
    $target = Join-Path $targetDir 'model.int8.onnx'
    if (Test-Sha256 $target $SegmentationModelSha256) { Write-Step "OK (cache): $target"; return }
    if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Force }
    New-Item -ItemType Directory -Force -Path $targetDir | Out-Null

    $work = Join-Path $Root (".extract-" + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    try {
        $archive = Join-Path $work 'segmentation.tar.bz2.part'
        Get-VerifiedDownload $SegmentationArchiveUrl $SegmentationArchiveSha256 $archive
        & tar.exe -xjf $archive -C $work
        if ($LASTEXITCODE -ne 0) { throw "tar.exe falhou ao extrair o modelo de segmentacao ($LASTEXITCODE)." }
        $extracted = Join-Path $work (Join-Path $SegmentationDirName 'model.int8.onnx')
        if (-not (Test-Sha256 $extracted $SegmentationModelSha256)) { throw 'SHA-256 invalido para model.int8.onnx extraido.' }
        $license = Join-Path $work (Join-Path $SegmentationDirName 'LICENSE')
        if (Test-Path -LiteralPath $license) {
            Copy-Item -LiteralPath $license -Destination (Join-Path $targetDir 'LICENSE') -Force
        }
        $part = "$target.$PID.part"
        Move-Item -LiteralPath $extracted -Destination $part -Force
        Move-Atomic $part $target
        Write-Step "OK: $target"
    }
    finally {
        Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Install-EmbeddingModel([string]$Root) {
    $target = Join-Path $Root $EmbeddingFileName
    if (Test-Sha256 $target $EmbeddingSha256) { Write-Step "OK (cache): $target"; return }
    if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Force }
    $part = "$target.$PID.part"
    Get-VerifiedDownload $EmbeddingUrl $EmbeddingSha256 $part
    Move-Atomic $part $target
    Write-Step "OK: $target"
}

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

function Install-WhisperModel([string]$Root) {
    $uv = Find-Uv
    if (-not $uv) { throw 'uv nao encontrado. Rode scripts/bootstrap.ps1 primeiro.' }
    $whisperDir = Join-Path $Root 'whisper'
    New-Item -ItemType Directory -Force -Path $whisperDir | Out-Null
    Write-Step "Pre-aquecendo faster-whisper '$WhisperModel' em $whisperDir"
    $env:CRAS_PREWARM_MODEL = $WhisperModel
    $env:CRAS_PREWARM_DIR = $whisperDir
    $env:HF_HUB_DISABLE_SYMLINKS_WARNING = '1'
    $env:HF_HUB_VERBOSITY = 'error'
    # Carrega apenas faster_whisper/utils.py (mesmo mapa oficial de modelos) sem executar o
    # __init__ do pacote, que importa PyAV: o download nao depende de DLLs de audio.
    $code = "import os, pathlib, importlib.util as iu; " +
            "spec = iu.find_spec('faster_whisper'); " +
            "path = pathlib.Path(list(spec.submodule_search_locations)[0], 'utils.py'); " +
            "mspec = iu.spec_from_file_location('cras_fw_utils', path); " +
            "mod = iu.module_from_spec(mspec); mspec.loader.exec_module(mod); " +
            "print(mod.download_model(os.environ['CRAS_PREWARM_MODEL'], cache_dir=os.environ['CRAS_PREWARM_DIR']))"
    Push-Location $RepoRoot
    try {
        & $uv run --locked python -c $code
        if ($LASTEXITCODE -ne 0) { throw "Falha ao baixar o modelo faster-whisper '$WhisperModel'." }
    }
    finally {
        Pop-Location
        Remove-Item Env:\CRAS_PREWARM_MODEL, Env:\CRAS_PREWARM_DIR, Env:\HF_HUB_DISABLE_SYMLINKS_WARNING, Env:\HF_HUB_VERBOSITY -ErrorAction SilentlyContinue
    }
}

function Install-CohereModel([string]$Root) {
    $uv = Find-Uv
    if (-not $uv) { throw 'uv nao encontrado. Rode scripts/bootstrap.ps1 primeiro.' }
    Write-Step 'Cohere Transcribe 2.0 nano (~340 MB): download + SHA-256 duplo via cras_atas.services.models'
    Push-Location $RepoRoot
    try {
        & $uv run --locked python -m cras_atas.services.models download --models-dir $Root --skip-diarization --skip-whisper --include-cohere
        if ($LASTEXITCODE -ne 0) { throw 'Falha ao baixar/validar o modelo Cohere Transcribe 2.0 nano.' }
    }
    finally {
        Pop-Location
    }
}

$root = Resolve-ModelsDir
New-Item -ItemType Directory -Force -Path $root | Out-Null
Write-Step "Cache de modelos: $root"

if ($SkipDiarization) {
    Write-Step 'Diarizacao pulada (-SkipDiarization).'
}
else {
    Install-SegmentationModel $root
    Install-EmbeddingModel $root
}
if ($SkipWhisper) { Write-Step 'faster-whisper pulado (-SkipWhisper).' } else { Install-WhisperModel $root }
if ($IncludeCohere) { Install-CohereModel $root }

Write-Step 'Modelos prontos.'
exit 0
