[CmdletBinding()]
param(
    [ValidateSet("shell", "all")]
    [string]$Stage = "shell"
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$repoRoot = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $repoRoot "frontend"
$failures = New-Object System.Collections.Generic.List[string]
$checks = 0

function Assert-Check {
    param(
        [Parameter(Mandatory = $true)][bool]$Condition,
        [Parameter(Mandatory = $true)][string]$Message
    )

    $script:checks++
    if (-not $Condition) {
        $script:failures.Add($Message)
    }
}

function Read-Utf8Text {
    param([Parameter(Mandatory = $true)][string]$Path)

    $encoding = New-Object System.Text.UTF8Encoding($false, $true)
    return [System.IO.File]::ReadAllText($Path, $encoding)
}

function Read-PngDimensions {
    param([Parameter(Mandatory = $true)][string]$Path)

    $image = $null
    try {
        $image = [System.Drawing.Image]::FromFile($Path)
        return @{ Width = $image.Width; Height = $image.Height }
    }
    finally {
        if ($null -ne $image) {
            $image.Dispose()
        }
    }
}

Add-Type -AssemblyName System.Drawing

$manifestPath = Join-Path $frontendRoot "manifest.webmanifest"
$swPath = Join-Path $frontendRoot "sw.js"
$faviconPath = Join-Path $frontendRoot "icons/favicon.svg"
$tokensPath = Join-Path $frontendRoot "css/tokens.css"
$appCssPath = Join-Path $frontendRoot "css/app.css"
$printCssPath = Join-Path $frontendRoot "css/print.css"

foreach ($requiredPath in @($manifestPath, $swPath, $faviconPath, $tokensPath, $appCssPath, $printCssPath)) {
    Assert-Check (Test-Path -LiteralPath $requiredPath -PathType Leaf) "Arquivo obrigatório ausente: $requiredPath"
}

try {
    $manifestText = Read-Utf8Text $manifestPath
    $manifest = $manifestText | ConvertFrom-Json
    Assert-Check ($manifest.display -eq "standalone") "Manifesto deve usar display standalone."
    Assert-Check ($manifest.orientation -eq "portrait") "Manifesto deve usar orientação portrait."
    Assert-Check ($manifest.start_url -eq "/" -and $manifest.scope -eq "/") "Manifesto deve iniciar e limitar escopo em /."
    Assert-Check ($manifest.theme_color -eq "#07080A" -and $manifest.background_color -eq "#07080A") "Cores do manifesto divergentes dos tokens Cras."
    Assert-Check ($manifest.lang -eq "pt-BR") "Manifesto deve declarar idioma pt-BR."

    foreach ($iconSpec in @(
        @{ Src = "/icons/icon-192.png"; Size = "192x192"; Width = 192; Purpose = "any" },
        @{ Src = "/icons/icon-512.png"; Size = "512x512"; Width = 512; Purpose = "any" },
        @{ Src = "/icons/icon-maskable-512.png"; Size = "512x512"; Width = 512; Purpose = "maskable" }
    )) {
        $icon = @($manifest.icons | Where-Object { $_.src -eq $iconSpec.Src }) | Select-Object -First 1
        Assert-Check ($null -ne $icon) "Ícone ausente no manifesto: $($iconSpec.Src)"
        if ($null -ne $icon) {
            Assert-Check ($icon.sizes -eq $iconSpec.Size -and $icon.type -eq "image/png") "Metadados inválidos para $($iconSpec.Src)."
            Assert-Check ($icon.purpose -eq $iconSpec.Purpose) "Purpose inválido para $($iconSpec.Src)."
        }
    }
}
catch {
    Assert-Check $false "Manifesto inválido: $($_.Exception.Message)"
}

foreach ($pngSpec in @(
    @{ Path = (Join-Path $frontendRoot "icons/icon-192.png"); Width = 192 },
    @{ Path = (Join-Path $frontendRoot "icons/icon-512.png"); Width = 512 },
    @{ Path = (Join-Path $frontendRoot "icons/icon-maskable-512.png"); Width = 512 }
)) {
    if (Test-Path -LiteralPath $pngSpec.Path -PathType Leaf) {
        $dimensions = Read-PngDimensions $pngSpec.Path
        Assert-Check ($null -ne $dimensions) "PNG inválido: $($pngSpec.Path)"
        if ($null -ne $dimensions) {
            Assert-Check ($dimensions.Width -eq $pngSpec.Width -and $dimensions.Height -eq $pngSpec.Width) "Dimensão PNG incorreta: $($pngSpec.Path)"
        }
    }
    else {
        Assert-Check $false "PNG obrigatório ausente: $($pngSpec.Path)"
    }
}

try {
    $svgText = Read-Utf8Text $faviconPath
    Assert-Check ($svgText -match '(?i)<svg\b' -and $svgText -match '(?i)viewBox=') "Favicon deve ser SVG válido com viewBox."
    Assert-Check ($svgText -notmatch '(?i)<script\b|on\w+\s*=|javascript:') "Favicon contém conteúdo executável."

    $swText = Read-Utf8Text $swPath
    Assert-Check ($swText -match 'url\.pathname\.startsWith\(["'']\/api\/["'']\)') "Service Worker deve ignorar toda a API antes de consultar cache."
    Assert-Check ($swText -match 'request\.method\s*!==?\s*["'']GET["'']') "Service Worker deve ignorar métodos diferentes de GET."
    Assert-Check ($swText -match 'const\s+APP_SHELL\s*=\s*\[') "Service Worker deve declarar uma lista fechada do App Shell."
    Assert-Check ($swText -match 'SHELL_PATHS\.has\(url\.pathname\)') "Service Worker deve limitar cache aos caminhos do App Shell."
    Assert-Check ($swText -notmatch 'caches\.(match|put)\([^)]*\/api\/') "Service Worker não pode armazenar respostas de API."

    $tokensText = Read-Utf8Text $tokensPath
    $requiredTokens = @{
        "--bg-void" = "#07080A"
        "--bg-ice" = "#E4E8EB"
        "--bg-snow" = "#F2F5F7"
        "--ink-dark" = "#0F1113"
        "--ink-body" = "#2A2F34"
        "--ink-muted-light" = "#43494F"
        "--ink-on-dark" = "#F2F5F7"
        "--ink-muted-dark" = "#BFC6CC"
        "--border-light" = "rgba(15, 17, 19, 0.16)"
        "--border-dark" = "rgba(242, 245, 247, 0.18)"
        "--state-recording-light" = "#9E2F1B"
        "--state-recording-dark" = "#E86A54"
    }
    foreach ($tokenName in $requiredTokens.Keys) {
        $pattern = [regex]::Escape($tokenName) + "\s*:\s*" + [regex]::Escape($requiredTokens[$tokenName]) + "\s*;"
        Assert-Check ($tokensText -match $pattern) "Token Cras ausente ou divergente: $tokenName."
    }

    $appCssText = Read-Utf8Text $appCssPath
    $printCssText = Read-Utf8Text $printCssPath
    $combinedCssText = $tokensText + "`n" + $appCssText
    Assert-Check ($appCssText -match '(?i)prefers-reduced-motion\s*:\s*reduce') "CSS deve respeitar prefers-reduced-motion."
    Assert-Check ($appCssText -match 'outline:\s*2px solid currentColor;\s*outline-offset:\s*4px') "CSS deve manter foco visível acessível."
    Assert-Check ($combinedCssText -match '--target-min:\s*44px' -and $combinedCssText -match '--target-primary:\s*56px') "Alvos de toque de 44px/56px ausentes."
    Assert-Check ($appCssText -match '\.capture-tile[\s\S]*?box-shadow:') "Elevação deve ficar restrita à superfície .capture-tile."
    Assert-Check ($printCssText -match '@media\s+print') "Folha de impressão deve declarar @media print."
    Assert-Check ($appCssText -notmatch '(?i)#(?:EDE8DD|F3EEE4)\b|linear-gradient\s*\(|radial-gradient\s*\(|backdrop-filter\s*:') "CSS contém cor quente, gradiente ou glassmorphism proibido."
}
catch {
    Assert-Check $false "Falha na leitura/auditoria dos arquivos frontend: $($_.Exception.Message)"
}

if ($Stage -eq "all") {
    $domFiles = Get-ChildItem -LiteralPath $frontendRoot -Recurse -File |
        Where-Object { $_.Extension -in @(".js", ".html") }
    foreach ($file in $domFiles) {
        $source = Read-Utf8Text $file.FullName
        Assert-Check ($source -notmatch '(?i)\binnerHTML\b|\bouterHTML\b|insertAdjacentHTML\s*\(|document\.write\s*\(|\beval\s*\(') "API DOM insegura em $($file.FullName)."
    }
}

if ($failures.Count -gt 0) {
    Write-Error ("Falha: {0} de {1} verificações. {2}" -f $failures.Count, $checks, ($failures -join " | "))
    exit 1
}

Write-Output ("PASS: {0} checks completed (Stage: {1})." -f $checks, $Stage)
exit 0
