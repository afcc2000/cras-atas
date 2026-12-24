[CmdletBinding()]
param(
    [string]$Root = ""
)

$ErrorActionPreference = "Stop"
$failureCount = 0
if ([string]::IsNullOrWhiteSpace($Root)) {
    $Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}
$rootPath = [System.IO.Path]::GetFullPath($Root)

function Write-Check {
    param(
        [string]$Name,
        [bool]$Passed,
        [string]$Detail = ""
    )

    if ($Passed) {
        Write-Host "[PASS] $Name"
    }
    else {
        $script:failureCount++
        if ($Detail) {
            Write-Host "[FAIL] $Name - $Detail"
        }
        else {
            Write-Host "[FAIL] $Name"
        }
    }
}

$gitRootOutput = & git -C $rootPath rev-parse --show-toplevel 2>$null
$gitRootExitCode = $LASTEXITCODE
$isGitRoot = $gitRootExitCode -eq 0 -and
    [System.IO.Path]::GetFullPath(($gitRootOutput | Select-Object -First 1)) -eq $rootPath
Write-Check "root is a Git repository" $isGitRoot
if (-not $isGitRoot) {
    Write-Host "[FAIL] Hygiene audit stopped because the supplied root is not the Git root."
    exit 1
}

$trackedPaths = @(& git -C $rootPath ls-files 2>$null)
$listExitCode = $LASTEXITCODE
Write-Check "tracked file list is available" ($listExitCode -eq 0)
if ($listExitCode -ne 0) {
    exit 1
}

$forbiddenPaths = @(
    @{ Name = "environment file"; Pattern = "(?i)(^|/)\.env(?:\..*)?$"; Allow = "(?i)(^|/)\.env\.example$" },
    @{ Name = "user data directory"; Pattern = "(?i)(^|/)data(?:/|$)"; Allow = "" },
    @{ Name = "database file"; Pattern = "(?i)(^|/)[^/]*\.(?:sqlite|sqlite3|db)[^/]*(?:$|/)"; Allow = "" },
    @{ Name = "recording or model binary"; Pattern = "(?i)\.(?:wav|mp3|m4a|webm|ogg|oga|opus|flac|aac|3gp|mp4|onnx|onnx\.data|bsgz|f32|safetensors|tar\.bz2|part)$"; Allow = "" },
    @{ Name = "private key or certificate"; Pattern = "(?i)\.(?:pem|key|p12|pfx)$"; Allow = "" },
    @{ Name = "local environment or logs"; Pattern = "(?i)(^|/)(?:\.venv|\.tools|logs|__pycache__)(?:/|$)"; Allow = "" }
)

$pathViolations = 0
foreach ($trackedPath in $trackedPaths) {
    $normalizedPath = $trackedPath.Replace("\", "/")
    foreach ($rule in $forbiddenPaths) {
        if ($normalizedPath -match $rule.Pattern -and
            (-not $rule.Allow -or $normalizedPath -notmatch $rule.Allow)) {
            Write-Check ("tracked path is not a {0}" -f $rule.Name) $false $normalizedPath
            $pathViolations++
            break
        }
    }
}
Write-Check "no prohibited user-data or secret files are tracked" ($pathViolations -eq 0)

$gitignorePath = Join-Path $rootPath ".gitignore"
$gitignoreValid = $false
if (Test-Path -LiteralPath $gitignorePath -PathType Leaf) {
    $ignoreLines = [System.IO.File]::ReadAllText(
        $gitignorePath,
        [System.Text.Encoding]::UTF8
    ).Split(@("`r`n", "`n"), [System.StringSplitOptions]::None) |
        ForEach-Object { $_.Trim() }
    $requiredIgnoreRules = @(
        "data/",
        ".env",
        ".env.*",
        "!.env.example",
        "*.sqlite",
        "*.sqlite3",
        "*.db",
        "*.wav",
        "*.mp3",
        "*.m4a",
        "*.webm",
        "*.ogg",
        "*.onnx",
        "*.onnx.data",
        "*.bsgz",
        "*.f32",
        ".venv/",
        ".tools/",
        "logs/"
    )
    $gitignoreValid = $true
    foreach ($requiredRule in $requiredIgnoreRules) {
        if ($ignoreLines -notcontains $requiredRule) {
            $gitignoreValid = $false
            break
        }
    }
}
Write-Check ".gitignore blocks required private and generated data" $gitignoreValid

$contentPatterns = @(
    @{
        Name = "private key material"
        Pattern = "-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    },
    @{
        Name = "cloud access key"
        Pattern = "\bAKIA[0-9A-Z]{16}\b"
    },
    @{
        Name = "GitHub credential"
        Pattern = "\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}\b"
    },
    @{
        Name = "API credential"
        Pattern = "\bsk-[A-Za-z0-9]{20,}\b"
    },
    @{
        Name = "bearer credential"
        Pattern = "(?i)\bBearer\s+[A-Za-z0-9._~+/-]{20,}={0,2}\b"
    },
    @{
        Name = "credential assignment"
        Pattern = "(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token)\s*[:=]\s*['""]?[A-Za-z0-9_./+=-]{24,}['""]?(?!\s*\()"
    },
    @{
        Name = "private IPv4 address"
        Pattern = "(?<![\d.])(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})(?![\d.])"
    },
    @{
        Name = "private tailnet hostname"
        Pattern = "(?i)\b(?:[a-z0-9-]+\.){2,}ts\.net\b"
    },
    @{
        Name = "personal email address"
        Pattern = "(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.(?:com|net|org|io|br)\b"
    }
)
$binaryExtensions = @(
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".svgz", ".pdf",
    ".zip", ".gz", ".bz2", ".7z", ".exe", ".dll", ".so", ".dylib", ".woff",
    ".woff2", ".ttf", ".otf"
)
# The Cinzel Decorative license must keep its copyright notice, which carries
# the author's published contact. Only that one address, identified by the
# SHA-256 of its exact UTF-8 text, is accepted, and only in that license file.
# Any other address in the file, or the same address elsewhere, still fails.
$emailExceptionRule = "personal email address"
$emailExceptionPath = "frontend/fonts/OFL-CinzelDecorative.txt"
$emailExceptionSha256 = "3b6ab71a091f26379cc13688cda85e6025b25504e2c0154ae892b0755dba6b7f"

function Get-Utf8Sha256 {
    param([string]$Text)

    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    try {
        $digest = $sha256.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($Text))
    }
    finally {
        $sha256.Dispose()
    }
    return -join ($digest | ForEach-Object { $_.ToString("x2") })
}

$contentViolations = 0
foreach ($trackedPath in $trackedPaths) {
    $absolutePath = Join-Path $rootPath ($trackedPath.Replace("/", [System.IO.Path]::DirectorySeparatorChar))
    if (-not (Test-Path -LiteralPath $absolutePath -PathType Leaf)) {
        continue
    }
    $extension = [System.IO.Path]::GetExtension($absolutePath).ToLowerInvariant()
    if ($binaryExtensions -contains $extension) {
        continue
    }

    try {
        $fileInfo = Get-Item -LiteralPath $absolutePath
        if ($fileInfo.Length -gt 2097152) {
            Write-Check "tracked text file is small enough to audit" $false $trackedPath
            $contentViolations++
            continue
        }
        $bytes = [System.IO.File]::ReadAllBytes($absolutePath)
        if ($bytes -contains 0) {
            continue
        }
        $text = [System.IO.File]::ReadAllText($absolutePath, [System.Text.Encoding]::UTF8)
    }
    catch {
        Write-Check "tracked file can be audited" $false $trackedPath
        $contentViolations++
        continue
    }

    foreach ($rule in $contentPatterns) {
        $found = @([regex]::Matches($text, $rule.Pattern) | ForEach-Object { $_.Value })
        if ($rule.Name -ceq $emailExceptionRule -and
            $trackedPath.Replace("\", "/") -ceq $emailExceptionPath) {
            $found = @($found | Where-Object { (Get-Utf8Sha256 $_) -cne $emailExceptionSha256 })
        }
        if ($found.Count -gt 0) {
            Write-Check ("source has no {0}" -f $rule.Name) $false $trackedPath
            $contentViolations++
        }
    }
}
Write-Check "tracked text contains no credential, private network, or personal email patterns" (
    $contentViolations -eq 0
)

if ($failureCount -gt 0) {
    Write-Host "[FAIL] $failureCount hygiene check(s) failed."
    exit 1
}

Write-Host "[PASS] Repository hygiene audit passed."
exit 0
