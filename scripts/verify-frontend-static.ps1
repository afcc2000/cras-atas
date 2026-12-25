[CmdletBinding()]
param(
    [ValidateSet("shell", "glass", "all")]
    [string]$Stage = "shell",
    [string]$FrontendRoot = ""
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$repoRoot = Split-Path -Parent $PSScriptRoot
# PowerShell não diferencia maiúsculas: $frontendRoot é o próprio parâmetro -FrontendRoot.
if ([string]::IsNullOrWhiteSpace($frontendRoot)) {
    $frontendRoot = Join-Path $repoRoot "frontend"
}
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

# --- Regra do vidro (DC-01): G1 a G13. Até a V4, só no estágio glass. ---

$glassPalette = @(
    "#07080A", "#E4E8EB", "#F2F5F7", "#0F1113", "#2A2F34", "#43494F",
    "#BFC6CC", "#9E2F1B", "#E86A54", "#FFFFFF", "#000000"
)
$glassRedKeys = @("158,47,27", "232,106,84")
$glassColorProps = '(?i)color|background|border|outline|fill|stroke|shadow|caret|accent|decoration|column-rule|^--'
$glassSystemColors = '(?i)\b(canvas|canvastext|linktext|visitedtext|activetext|buttonface|buttontext|buttonborder|field|fieldtext|highlight|highlighttext|selecteditem|selecteditemtext|mark|marktext|graytext|accentcolor|accentcolortext)\b'
$glassNamedColors = '(?i)\b(aliceblue|antiquewhite|aqua|aquamarine|azure|beige|bisque|blanchedalmond|blue|blueviolet|brown|burlywood|cadetblue|chartreuse|chocolate|coral|cornflowerblue|cornsilk|crimson|cyan|darkblue|darkcyan|darkgoldenrod|darkgray|darkgreen|darkgrey|darkkhaki|darkmagenta|darkolivegreen|darkorange|darkorchid|darkred|darksalmon|darkseagreen|darkslateblue|darkslategray|darkslategrey|darkturquoise|darkviolet|deeppink|deepskyblue|dimgray|dimgrey|dodgerblue|firebrick|floralwhite|forestgreen|fuchsia|gainsboro|ghostwhite|gold|goldenrod|gray|green|greenyellow|grey|honeydew|hotpink|indianred|indigo|ivory|khaki|lavender|lavenderblush|lawngreen|lemonchiffon|lightblue|lightcoral|lightcyan|lightgoldenrodyellow|lightgray|lightgreen|lightgrey|lightpink|lightsalmon|lightseagreen|lightskyblue|lightslategray|lightslategrey|lightsteelblue|lightyellow|lime|limegreen|linen|magenta|maroon|mediumaquamarine|mediumblue|mediumorchid|mediumpurple|mediumseagreen|mediumslateblue|mediumspringgreen|mediumturquoise|mediumvioletred|midnightblue|mintcream|mistyrose|moccasin|navajowhite|navy|oldlace|olive|olivedrab|orange|orangered|orchid|palegoldenrod|palegreen|paleturquoise|palevioletred|papayawhip|peachpuff|peru|pink|plum|powderblue|purple|rebeccapurple|red|rosybrown|royalblue|saddlebrown|salmon|sandybrown|seagreen|seashell|sienna|silver|skyblue|slateblue|slategray|slategrey|snow|springgreen|steelblue|tan|teal|thistle|tomato|turquoise|violet|wheat|whitesmoke|yellow|yellowgreen)\b'

function Get-FrontendRelativePath {
    param([Parameter(Mandatory = $true)][string]$Path)

    $base = [System.IO.Path]::GetFullPath($frontendRoot).TrimEnd('\', '/')
    $full = [System.IO.Path]::GetFullPath($Path)
    return $full.Substring($base.Length + 1).Replace('\', '/')
}

function Remove-CssComment {
    param([AllowEmptyString()][string]$Text)

    $blank = [System.Text.RegularExpressions.MatchEvaluator] { param($match) ' ' * $match.Value.Length }
    return [regex]::Replace($Text, '/\*[\s\S]*?\*/', $blank)
}

# Comentário de JS vira espaço; texto entre aspas ou crases fica, porque pode ir para a tela.
function Remove-JsComment {
    param([AllowEmptyString()][string]$Text)

    $keep = [System.Text.RegularExpressions.MatchEvaluator] {
        param($match)
        if ($match.Value.StartsWith("/")) { return ' ' * $match.Value.Length }
        return $match.Value
    }
    return [regex]::Replace($Text, '"(?:[^"\\\r\n]|\\.)*"|''(?:[^''\\\r\n]|\\.)*''|`(?:[^`\\]|\\.)*`|/\*[\s\S]*?\*/|//[^\r\n]*', $keep)
}

function ConvertTo-CssLine {
    param([AllowEmptyString()][string]$Text)

    return (($Text -replace '\s+', ' ').Trim())
}

function ConvertTo-CssKey {
    param([AllowEmptyString()][string]$Text)

    return ($Text -replace '\s+', '').ToLowerInvariant()
}

# Corta o seletor só fora de parênteses, colchetes e aspas: ":is(.a, .b)" é um seletor, não dois.
function Split-CssSelector {
    param([AllowEmptyString()][string]$Selector, [Parameter(Mandatory = $true)][string]$Separators)

    $pieces = New-Object System.Collections.Generic.List[string]
    $piece = New-Object System.Text.StringBuilder
    $depth = 0
    $quote = $null
    $escaped = $false
    foreach ($char in $Selector.ToCharArray()) {
        $text = [string]$char
        if ($escaped) { $escaped = $false }
        elseif ($text -eq '\') { $escaped = $true }
        elseif ($quote) {
            if ($text -eq $quote) { $quote = $null }
        }
        elseif ($text -eq '"' -or $text -eq "'") { $quote = $text }
        elseif ($text -eq "(" -or $text -eq "[") { $depth++ }
        elseif ($text -eq ")" -or $text -eq "]") { $depth-- }
        elseif ($depth -eq 0 -and $text -match $Separators) {
            $pieces.Add($piece.ToString())
            [void]$piece.Clear()
            continue
        }
        [void]$piece.Append($char)
    }
    $pieces.Add($piece.ToString())
    return @($pieces | Where-Object { $_.Trim() })
}

function Get-SelectorPart {
    param([AllowEmptyString()][string]$Selector)

    return @(Split-CssSelector $Selector ',' | ForEach-Object { ConvertTo-CssLine $_ })
}

# Diz se o último composto do seletor cita a classe sem ser só ela (.x.y, .y.x, .x[a], :is(.x, .y)).
# O que está em :not(), em atributo ou em aspas não conta.
function Test-CompoundSelector {
    param([AllowEmptyString()][string]$Selector, [Parameter(Mandatory = $true)][string]$ClassName)

    $compound = [string](@(Split-CssSelector $Selector '[\s>+~]') | Select-Object -Last 1)
    if ($compound -ceq ".$ClassName") {
        return $false
    }
    $named = $compound -replace '"(?:\\[\s\S]|[^"\\])*"|''(?:\\[\s\S]|[^''\\])*''', '' -replace '\[[^\]]*\]', ''
    $named = $named -replace ':not\((?>[^()]+|\((?<d>)|\)(?<-d>))*(?(d)(?!))\)', ''
    return $named -cmatch ('\.' + [regex]::Escape($ClassName) + '(?![\w-])')
}

# Lê o CSS por chaves: cada declaração guarda arquivo, seletor, pilha de blocos (@supports,
# @media, @keyframes) e posição. Comentários saem antes; regex solta no arquivo não serve.
function Read-CssDeclaration {
    param([AllowEmptyString()][string]$Text, [Parameter(Mandatory = $true)][string]$File)

    $clean = Remove-CssComment $Text
    $declarations = New-Object System.Collections.Generic.List[object]
    $blocks = New-Object System.Collections.Generic.List[object]
    $stack = New-Object System.Collections.Generic.List[object]
    $buffer = ""
    $bufferAt = 0
    foreach ($token in [regex]::Matches($clean, '(?:"(?:\\[\s\S]|[^"\\])*"|''(?:\\[\s\S]|[^''\\])*''|\\[\s\S]|[^{};"''\\])+|[{};]')) {
        $value = $token.Value
        if ($value -eq "{") {
            $prelude = ConvertTo-CssLine $buffer
            $frame = [pscustomobject]@{
                File = $File
                Prelude = $prelude
                IsAt = $prelude.StartsWith("@")
                Start = $token.Index
                End = $clean.Length
            }
            $stack.Add($frame)
            if ($frame.IsAt) {
                $blocks.Add($frame)
            }
            $buffer = ""
            continue
        }
        if ($value -eq ";" -or $value -eq "}") {
            if ($stack.Count -gt 0 -and $buffer.Contains(":")) {
                $colon = $buffer.IndexOf(":")
                $raw = ConvertTo-CssLine $buffer.Substring($colon + 1)
                $declarations.Add([pscustomobject]@{
                    File = $File
                    Prop = (ConvertTo-CssLine $buffer.Substring(0, $colon)).ToLowerInvariant()
                    Value = ($raw -replace '(?i)\s*!\s*important$', '')
                    Important = $raw -match '(?i)!\s*important$'
                    Selector = $stack[$stack.Count - 1].Prelude
                    At = @($stack | Where-Object { $_.IsAt } | ForEach-Object { $_.Prelude })
                    Position = $bufferAt
                })
            }
            $buffer = ""
            if ($value -eq "}" -and $stack.Count -gt 0) {
                $stack[$stack.Count - 1].End = $token.Index
                $stack.RemoveAt($stack.Count - 1)
            }
            continue
        }
        $buffer = $value
        $bufferAt = $token.Index
    }
    return [pscustomobject]@{ Declarations = $declarations; Blocks = $blocks }
}

# Especificidade (a, b, c) de um seletor simples, como número a*10000 + b*100 + c.
# :where() vale zero; :is(), :not() e :has() valem o argumento (aproximação: soma plana).
function Get-CssSpecificity {
    param([AllowEmptyString()][string]$Selector)

    $s = [regex]::Replace($Selector, '(?i):where\([^()]*\)', '')
    $s = [regex]::Replace($s, '(?i):(is|not|has)\(', ' ')
    $s = $s -replace '\)', ' '
    $s = [regex]::Replace($s, '"[^"]*"|''[^'']*''', '""')
    $ids = [regex]::Matches($s, '#[\w-]+').Count
    $attributes = [regex]::Matches($s, '\[[^\]]*\]').Count
    $s = [regex]::Replace($s, '\[[^\]]*\]', ' ')
    $elements = [regex]::Matches($s, '::[\w-]+').Count
    $s = [regex]::Replace($s, '::[\w-]+', ' ')
    $classes = [regex]::Matches($s, '\.[\w-]+').Count + [regex]::Matches($s, ':[\w-]+').Count
    $s = [regex]::Replace($s, '[#.:][\w-]+', ' ')
    $elements += [regex]::Matches($s, '(?<![\w-])[a-zA-Z][\w-]*').Count
    return $ids * 10000 + ($attributes + $classes) * 100 + $elements
}

function ConvertTo-ColorNumber {
    param([Parameter(Mandatory = $true)][string]$Text, [double]$Scale = 1)

    $invariant = [System.Globalization.CultureInfo]::InvariantCulture
    if ($Text.EndsWith("%")) {
        return [double]::Parse($Text.TrimEnd("%"), $invariant) * $Scale / 100
    }
    return [double]::Parse($Text, $invariant)
}

# Devolve as cores literais de um valor: Key "r,g,b" e Alpha. Key vazia = não dá para conferir.
function Get-CssColor {
    param([AllowEmptyString()][string]$Value)

    $colors = New-Object System.Collections.Generic.List[object]
    foreach ($match in [regex]::Matches($Value, '#([0-9a-fA-F]{3,8})(?![\w-])')) {
        $hex = $match.Groups[1].Value
        if ($hex.Length -in @(3, 4)) {
            $hex = -join ($hex.ToCharArray() | ForEach-Object { "$_$_" })
        }
        if ($hex.Length -notin @(6, 8)) {
            $colors.Add([pscustomobject]@{ Text = $match.Value; Key = ""; Alpha = 1.0 })
            continue
        }
        $alpha = 1.0
        if ($hex.Length -eq 8) {
            $alpha = [Convert]::ToInt32($hex.Substring(6, 2), 16) / 255
        }
        $key = "{0},{1},{2}" -f [Convert]::ToInt32($hex.Substring(0, 2), 16), [Convert]::ToInt32($hex.Substring(2, 2), 16), [Convert]::ToInt32($hex.Substring(4, 2), 16)
        $colors.Add([pscustomobject]@{ Text = $match.Value; Key = $key; Alpha = $alpha })
    }
    foreach ($match in [regex]::Matches($Value, '(?i)\brgba?\(([^)]*)\)')) {
        $parts = @($match.Groups[1].Value -split '[\s,/]+' | Where-Object { $_ })
        try {
            if ($parts.Count -lt 3) {
                throw "incompleta"
            }
            $rgb = @(0..2 | ForEach-Object { [int][math]::Round((ConvertTo-ColorNumber $parts[$_] 255)) })
            $alpha = 1.0
            if ($parts.Count -ge 4) {
                $alpha = ConvertTo-ColorNumber $parts[3] 1
            }
            $colors.Add([pscustomobject]@{ Text = $match.Value; Key = ($rgb -join ","); Alpha = $alpha })
        }
        catch {
            $colors.Add([pscustomobject]@{ Text = $match.Value; Key = ""; Alpha = 1.0 })
        }
    }
    return , $colors
}

function Add-GlassResult {
    param(
        [Parameter(Mandatory = $true)][string]$Rule,
        [AllowEmptyCollection()][string[]]$Problems = @()
    )

    $unique = @($Problems | Where-Object { $_ } | Select-Object -Unique)
    if ($unique.Count -eq 0) {
        Assert-Check $true $Rule
        return
    }
    foreach ($problem in $unique) {
        Assert-Check $false ("{0}: {1}" -f $Rule, $problem)
    }
}

function Invoke-GlassRule {
    $glassFile = "css/glass.css"
    $permission = ':root[data-glass="on"] .'
    $selectorPattern = '^:root\[data-glass="on"\] \.(glass|glass-dark|glass-sheet)$'
    $opaque = [ordered]@{ "glass" = "var(--bg-snow)"; "glass-dark" = "var(--bg-void)"; "glass-sheet" = "var(--bg-snow)" }
    $material = @{ "glass" = "var(--glass-light)"; "glass-dark" = "var(--glass-dark)"; "glass-sheet" = "var(--glass-sheet)" }
    $supportsKey = ConvertTo-CssKey '@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px)))'
    $backdropProps = @("backdrop-filter", "-webkit-backdrop-filter")
    $paletteKeys = @($glassPalette | ForEach-Object { (Get-CssColor $_)[0].Key })

    $texts = @{}
    $decls = New-Object System.Collections.Generic.List[object]
    $attributeColors = New-Object System.Collections.Generic.List[object]
    $glassBlocks = @()
    $glassDecls = @()
    foreach ($file in @(Get-ChildItem -LiteralPath $frontendRoot -Recurse -File)) {
        $extension = $file.Extension.ToLowerInvariant()
        if ($extension -notin @(".css", ".html", ".js", ".svg")) {
            continue
        }
        $relative = Get-FrontendRelativePath $file.FullName
        $text = Read-Utf8Text $file.FullName
        $texts[$relative] = $text
        $parsedList = @()
        if ($extension -eq ".css") {
            $parsed = Read-CssDeclaration $text $relative
            $parsedList += $parsed
            if ($relative -eq $glassFile) {
                $glassBlocks = $parsed.Blocks.ToArray()
                $glassDecls = $parsed.Declarations.ToArray()
            }
        }
        elseif ($extension -in @(".html", ".svg")) {
            foreach ($match in [regex]::Matches($text, '(?is)<style\b[^>]*>(.*?)</style>')) {
                $parsedList += Read-CssDeclaration $match.Groups[1].Value "$relative <style>"
            }
            foreach ($match in [regex]::Matches($text, '(?i)\sstyle\s*=\s*(?:"([^"]*)"|''([^'']*)''|([^\s"''<>=`]+))')) {
                $parsedList += Read-CssDeclaration ("[style]{" + $match.Groups[1].Value + $match.Groups[2].Value + $match.Groups[3].Value + "}") "$relative [style]"
            }
            foreach ($match in [regex]::Matches($text, '(?i)\s(fill|stroke|stop-color|flood-color|lighting-color|color)\s*=\s*"([^"]*)"')) {
                $attributeColors.Add([pscustomobject]@{ File = $relative; Prop = $match.Groups[1].Value.ToLowerInvariant(); Value = $match.Groups[2].Value })
            }
            foreach ($match in [regex]::Matches($text, '(?i)<meta\b[^>]*name="theme-color"[^>]*content="([^"]*)"')) {
                $attributeColors.Add([pscustomobject]@{ File = $relative; Prop = "theme-color"; Value = $match.Groups[1].Value })
            }
        }
        foreach ($parsed in $parsedList) {
            foreach ($declaration in $parsed.Declarations) {
                $decls.Add($declaration)
            }
        }
    }
    $hasGlass = $texts.ContainsKey($glassFile)
    $missingGlass = "${glassFile}: arquivo ausente"

    # G1 Lugar
    $problems = New-Object System.Collections.Generic.List[string]
    foreach ($d in $decls) {
        if ($d.Prop -notin $backdropProps -or $d.File -eq $glassFile) {
            continue
        }
        if ($d.File -eq "css/print.css" -and $d.Value -eq "none") {
            continue
        }
        $problems.Add("$($d.File): $($d.Prop) fora de $glassFile")
    }
    foreach ($relative in $texts.Keys) {
        if ($relative -like "*.js" -and $texts[$relative] -match '(?i)backdrop-?filter') {
            $problems.Add("${relative}: desfoque de fundo escrito em JavaScript")
        }
    }
    Add-GlassResult "G1" @($problems)

    # G2 Condição
    $problems = New-Object System.Collections.Generic.List[string]
    $supports = @($glassBlocks | Where-Object { $_.Prelude -like "@supports*" -and (ConvertTo-CssKey $_.Prelude) -eq $supportsKey })
    if (-not $hasGlass) {
        $problems.Add($missingGlass)
    }
    elseif ($supports.Count -ne 1) {
        $problems.Add("${glassFile}: precisa de um unico @supports com a condicao exigida")
    }
    foreach ($d in $glassDecls) {
        if ($d.Prop -notin $backdropProps -or $d.Value -eq "none") {
            continue
        }
        $at = @($d.At)
        if ($at.Count -ne 1 -or (ConvertTo-CssKey $at[0]) -ne $supportsKey) {
            $problems.Add("${glassFile}: $($d.Prop) em '$($d.Selector)' fora do @supports exigido")
        }
    }
    Add-GlassResult "G2" @($problems)
    $supportsStart = [int]::MaxValue
    $supportsEnd = -1
    if ($supports.Count -ge 1) {
        $supportsStart = $supports[0].Start
        $supportsEnd = $supports[0].End
    }

    # G3 Seletor
    $problems = New-Object System.Collections.Generic.List[string]
    if (-not $hasGlass) {
        $problems.Add($missingGlass)
    }
    foreach ($d in $glassDecls) {
        $inSupports = @($d.At | Where-Object { $_ -like "@supports*" }).Count -gt 0
        $isGlass = $d.Prop -in $backdropProps -and $d.Value -ne "none"
        if (-not ($inSupports -or $isGlass)) {
            continue
        }
        foreach ($part in (Get-SelectorPart $d.Selector)) {
            if ($part -cnotmatch $selectorPattern) {
                $problems.Add("${glassFile}: seletor '$part' sem a permissao ou fora de .glass, .glass-dark e .glass-sheet")
            }
        }
    }
    # Material de vidro (tokens --glass-* e --shadow-float) só dentro do @supports.
    foreach ($d in $glassDecls) {
        if (@($d.At | Where-Object { $_ -like "@supports*" }).Count -gt 0) {
            continue
        }
        if ($d.Value -match '(?i)var\(\s*--(glass-[\w-]+|shadow-float)\s*[,)]') {
            $problems.Add("${glassFile}: $($Matches[1]) em '$($d.Selector)' fora do @supports")
        }
    }
    Add-GlassResult "G3" @($problems)

    # G4 Base opaca
    $problems = New-Object System.Collections.Generic.List[string]
    if (-not $hasGlass) {
        $problems.Add($missingGlass)
    }
    foreach ($name in $opaque.Keys) {
        if (-not $hasGlass) {
            break
        }
        $base = @($glassDecls | Where-Object {
            @($_.At).Count -eq 0 -and $_.Prop -in @("background", "background-color") -and (Get-SelectorPart $_.Selector) -ccontains ".$name"
        })
        if ($base.Count -eq 0) {
            $problems.Add("${glassFile}: .$name sem base opaca fora de bloco")
            continue
        }
        foreach ($d in $base) {
            if ((ConvertTo-CssKey $d.Value) -ne $opaque[$name]) {
                $problems.Add("${glassFile}: base de .$name deve ser $($opaque[$name])")
            }
            if ($d.Position -gt $supportsStart) {
                $problems.Add("${glassFile}: base de .$name declarada depois do @supports")
            }
        }
    }
    Add-GlassResult "G4" @($problems)

    # G5 Preferências
    $problems = New-Object System.Collections.Generic.List[string]
    # O bloco é o @media que cita duas ou mais das três preferências; cada condição dele precisa
    # ser exatamente uma das três, sem negação nem outra condição.
    $preferenceTerms = @("(prefers-reduced-transparency:reduce)", "(prefers-contrast:more)", "(forced-colors:active)")
    $preferences = @($glassBlocks | Where-Object {
        $key = ConvertTo-CssKey $_.Prelude
        $named = @(@("prefers-reduced-transparency", "prefers-contrast", "forced-colors") | Where-Object { $key.Contains($_) }).Count
        $key.StartsWith("@media") -and $named -ge 2
    })
    if (-not $hasGlass) {
        $problems.Add($missingGlass)
    }
    elseif ($preferences.Count -eq 0) {
        $problems.Add("${glassFile}: falta o @media com prefers-reduced-transparency, prefers-contrast e forced-colors")
    }
    else {
        $media = $preferences[0]
        $terms = @(($media.Prelude -replace '(?i)^@media\s*', '') -split '(?i)\s*,\s*|\s+or\s+' | ForEach-Object { ConvertTo-CssKey $_ } | Where-Object { $_ })
        foreach ($term in $terms) {
            if ($term -notin $preferenceTerms) {
                $problems.Add("${glassFile}: condicao '$term' no @media de preferencias nao e uma das tres")
            }
        }
        foreach ($term in $preferenceTerms) {
            if ($term -notin $terms) {
                $problems.Add("${glassFile}: @media de preferencias sem $term")
            }
        }
        if ($media.Start -lt $supportsEnd) {
            $problems.Add("${glassFile}: bloco de preferencias antes do @supports")
        }
        # Nada aninhado no bloco: um @media interno pode nunca valer.
        foreach ($inner in @($glassBlocks | Where-Object { $_.Start -gt $media.Start -and $_.Start -lt $media.End })) {
            $problems.Add("${glassFile}: bloco '$($inner.Prelude)' aninhado no @media de preferencias")
        }
        # Depois das preferências, nada volta a mexer em fundo, desfoque ou sombra das três classes.
        $watched = @("background", "background-color", "-webkit-backdrop-filter", "backdrop-filter", "box-shadow")
        foreach ($d in @($glassDecls | Where-Object { $_.Position -gt $media.End -and $_.Prop -in $watched })) {
            foreach ($part in (Get-SelectorPart $d.Selector)) {
                if ($part -cmatch '\.(glass|glass-dark|glass-sheet)(?![\w-])') {
                    $problems.Add("${glassFile}: $($d.Prop) de '$part' depois do @media de preferencias")
                }
            }
        }
        foreach ($name in $opaque.Keys) {
            $selector = $permission + $name
            $inside = @($glassDecls | Where-Object {
                $_.Position -gt $media.Start -and $_.Position -lt $media.End -and @($_.At).Count -eq 1 -and (Get-SelectorPart $_.Selector) -ccontains $selector
            })
            $needed = [ordered]@{
                "background" = $opaque[$name]
                "-webkit-backdrop-filter" = "none"
                "backdrop-filter" = "none"
                "box-shadow" = "none"
            }
            foreach ($prop in $needed.Keys) {
                $ok = @($inside | Where-Object { $_.Prop -eq $prop -and (ConvertTo-CssKey $_.Value) -eq $needed[$prop] }).Count -gt 0
                if (-not $ok) {
                    $problems.Add("${glassFile}: preferencias nao devolvem $prop de .$name ao opaco")
                }
            }
        }
    }
    Add-GlassResult "G5" @($problems)

    # G6 Impressão
    # Só valem declarações de print.css fora de bloco ou em @media print, que vençam a cascata do
    # vidro (:root[data-glass="on"] .x, especificidade 0,3,0): !important, especificidade maior, ou
    # igual com print.css carregado depois de glass.css no index.html. Fundo só opaco.
    # Especificidade só decide entre seletores que casam com o elemento: o seletor precisa cobrir
    # .x com o vidro ligado (.x, [html][:root][[data-glass="on"]] .x, com "body" opcional antes).
    $problems = New-Object System.Collections.Generic.List[string]
    $glassSpecificity = Get-CssSpecificity ':root[data-glass="on"] .glass'
    $printAfterGlass = $false
    if ($texts.ContainsKey("index.html")) {
        $glassLink = $texts["index.html"].IndexOf("css/glass.css")
        $printLink = $texts["index.html"].IndexOf("css/print.css")
        $printAfterGlass = $glassLink -ge 0 -and $printLink -gt $glassLink
    }
    $printBackgrounds = @("var(--bg-snow)", "var(--bg-void)", "#ffffff", "#fff", "white", "rgb(255,255,255)")
    $printDecls = @($decls | Where-Object { $_.File -eq "css/print.css" })
    $printProps = @("background", "background-color", "-webkit-backdrop-filter", "backdrop-filter", "box-shadow")
    foreach ($name in $opaque.Keys) {
        $classPattern = '(^|[\s>+~])\.' + [regex]::Escape($name) + '$'
        $coverPattern = '^(?:(?=[h:\[])(?:html)?(?::root)?(?:\[data-glass="on"\])?\s+)?(?:body\s+)?\.' + [regex]::Escape($name) + '$'
        $mine = @()
        $outOfPrint = $false
        $losing = $false
        $notCovering = $false
        $compoundGlass = $false
        foreach ($d in $printDecls) {
            # Seletor composto só pode escrever valor de papel, e nunca conta como o reset.
            if ($d.Prop -in $printProps -and @(Get-SelectorPart $d.Selector | Where-Object { Test-CompoundSelector $_ $name }).Count -gt 0) {
                $paper = if ($d.Prop -in @("background", "background-color")) { (ConvertTo-CssKey $d.Value) -in $printBackgrounds } else { $d.Value -eq "none" }
                if (-not $paper) {
                    $compoundGlass = $true
                }
            }
            $matching = @(Get-SelectorPart $d.Selector | Where-Object { $_ -cmatch $classPattern })
            if ($matching.Count -eq 0) {
                continue
            }
            $parts = @($matching | Where-Object {
                ($_ -replace '\[data-glass=(?:''on''|on)\]', '[data-glass="on"]') -cmatch $coverPattern
            })
            if ($parts.Count -eq 0) {
                if ($d.Prop -in $printProps) {
                    $notCovering = $true
                }
                continue
            }
            $printOnly = @(@($d.At) | Where-Object { (ConvertTo-CssKey $_) -ne "@mediaprint" }).Count -eq 0
            if (-not $printOnly) {
                $outOfPrint = $true
                continue
            }
            $best = ($parts | ForEach-Object { Get-CssSpecificity $_ } | Measure-Object -Maximum).Maximum
            $wins = $d.Important -or $best -gt $glassSpecificity -or ($best -eq $glassSpecificity -and $printAfterGlass)
            if (-not $wins) {
                $losing = $true
                continue
            }
            $mine += $d
        }
        if ($compoundGlass) {
            $problems.Add("css/print.css: seletor composto de .$name devolve vidro ou sombra na impressao")
        }
        if ($outOfPrint) {
            $problems.Add("css/print.css: regra de .$name em bloco que nao e @media print")
        }
        if ($notCovering) {
            $problems.Add("css/print.css: seletor de .$name que nao cobre a classe com o vidro ligado")
        }
        if ($losing) {
            $problems.Add("css/print.css: regra de .$name sem !important nem especificidade para vencer o vidro")
        }
        $backgrounds = @($mine | Where-Object { $_.Prop -in @("background", "background-color") })
        if ($backgrounds.Count -eq 0) {
            $problems.Add("css/print.css: .$name sem fundo anulado")
        }
        foreach ($d in $backgrounds) {
            if ((ConvertTo-CssKey $d.Value) -notin $printBackgrounds) {
                $problems.Add("css/print.css: fundo de .$name na impressao precisa ser opaco (#FFFFFF, var(--bg-snow) ou var(--bg-void))")
            }
        }
        foreach ($prop in @("-webkit-backdrop-filter", "backdrop-filter", "box-shadow")) {
            if (@($mine | Where-Object { $_.Prop -eq $prop -and $_.Value -eq "none" }).Count -eq 0) {
                $problems.Add("css/print.css: .$name sem $prop none")
            }
        }
    }
    Add-GlassResult "G6" @($problems)

    # G7 Limites
    $problems = New-Object System.Collections.Generic.List[string]
    $limited = @("--glass-light", "--glass-dark", "--glass-sheet", "--glass-blur")
    foreach ($d in $decls) {
        if ($d.Prop -in $limited -and $d.File -ne "css/tokens.css") {
            $problems.Add("$($d.File): $($d.Prop) redefinido fora de css/tokens.css")
        }
    }
    $tokenDecls = @($decls | Where-Object { $_.File -eq "css/tokens.css" })
    foreach ($limit in @(@("--glass-light", 0.80), @("--glass-dark", 0.80), @("--glass-sheet", 0.92))) {
        $found = @($tokenDecls | Where-Object { $_.Prop -eq $limit[0] })
        if ($found.Count -eq 0) {
            $problems.Add("css/tokens.css: $($limit[0]) ausente")
        }
        foreach ($d in $found) {
            # O plano V1 fixa o valor do token: alfa exato, nem menos (vidro demais) nem mais.
            $colors = @(Get-CssColor $d.Value)
            if ($colors.Count -ne 1 -or [math]::Abs($colors[0].Alpha - $limit[1]) -gt 0.0001) {
                $problems.Add("css/tokens.css: $($limit[0]) precisa de alfa $($limit[1])")
            }
        }
    }
    # Desfoque: 14 px fora de bloco e 20 px só em @media (min-width: 769px), nada além disso.
    $desktopKey = ConvertTo-CssKey "@media (min-width: 769px)"
    $blurs = @($tokenDecls | Where-Object { $_.Prop -eq "--glass-blur" })
    $blurPlaces = @{ "padrao" = 0; "desktop" = 0 }
    foreach ($d in $blurs) {
        $at = @($d.At)
        $place = ""
        $expected = 0
        if ($at.Count -eq 0) {
            $place = "padrao"
            $expected = 14
        }
        elseif ($at.Count -eq 1 -and (ConvertTo-CssKey $at[0]) -eq $desktopKey) {
            $place = "desktop"
            $expected = 20
        }
        else {
            $problems.Add("css/tokens.css: --glass-blur em '$($at -join ' > ')', fora do padrao e de @media (min-width: 769px)")
            continue
        }
        $blurPlaces[$place] += 1
        $match = [regex]::Match($d.Value, '(?i)blur\(\s*([\d.]+)px\s*\)')
        if (-not $match.Success) {
            $problems.Add("css/tokens.css: --glass-blur sem desfoque em px")
            continue
        }
        $pixels = [double]::Parse($match.Groups[1].Value, [System.Globalization.CultureInfo]::InvariantCulture)
        if ($pixels -ne $expected) {
            $problems.Add("css/tokens.css: --glass-blur de ${pixels}px no $place; o plano pede ${expected}px")
        }
    }
    if ($blurPlaces["padrao"] -ne 1) {
        $problems.Add("css/tokens.css: precisa de um --glass-blur padrao (14px)")
    }
    if ($blurPlaces["desktop"] -ne 1) {
        $problems.Add("css/tokens.css: precisa de um --glass-blur de 20px em @media (min-width: 769px)")
    }
    foreach ($d in $glassDecls) {
        if (@($d.At | Where-Object { (ConvertTo-CssKey $_) -eq $supportsKey }).Count -eq 0) {
            continue
        }
        foreach ($part in (Get-SelectorPart $d.Selector)) {
            if ($part -cnotmatch $selectorPattern) {
                continue
            }
            $name = $Matches[1]
            if ($d.Prop -in @("background", "background-color") -and (ConvertTo-CssKey $d.Value) -ne $material[$name]) {
                $problems.Add("${glassFile}: fundo de .$name escrito direto em vez de $($material[$name])")
            }
            if ($d.Prop -in $backdropProps -and (ConvertTo-CssKey $d.Value) -ne "var(--glass-blur)") {
                $problems.Add("${glassFile}: desfoque de .$name escrito direto em vez de var(--glass-blur)")
            }
        }
    }
    Add-GlassResult "G7" @($problems)

    # G8 Quem usa a classe
    $problems = New-Object System.Collections.Generic.List[string]
    foreach ($relative in @($texts.Keys | Where-Object { $_ -like "*.html" })) {
        $markup = [regex]::Replace($texts[$relative], '(?is)<(style|script)\b[^>]*>.*?</\1>', '')
        foreach ($tag in [regex]::Matches($markup, '<([a-zA-Z][\w-]*)\b([^>]*)>')) {
            $element = $tag.Groups[1].Value.ToLowerInvariant()
            $attributes = $tag.Groups[2].Value
            # Atributo com aspas duplas, simples ou sem aspas: o navegador aceita os três.
            $classes = @(foreach ($class in [regex]::Matches($attributes, '(?i)\sclass\s*=\s*(?:"([^"]*)"|''([^'']*)''|([^\s"''>]+))')) {
                ($class.Groups[1].Value + $class.Groups[2].Value + $class.Groups[3].Value) -split '\s+' | Where-Object { $_ }
            })
            $idMatch = [regex]::Match($attributes, '(?i)\sid\s*=\s*(?:"([^"]*)"|''([^'']*)''|([^\s"''>]+))')
            $id = $idMatch.Groups[1].Value + $idMatch.Groups[2].Value + $idMatch.Groups[3].Value
            $label = "<$element" + $(if ($id) { "#$id" } else { "" }) + ">"
            $isTabBar = $element -eq "nav" -and $classes -ccontains "tab-bar"
            if ($element -eq "dialog" -and $classes -cnotcontains "glass-sheet") {
                $problems.Add("${relative}: $label sem glass-sheet")
            }
            if ($element -ne "dialog" -and $classes -ccontains "glass-sheet") {
                $problems.Add("${relative}: glass-sheet fora de <dialog> em $label")
            }
            if ($classes -ccontains "glass-dark" -and -not $isTabBar) {
                $problems.Add("${relative}: glass-dark fora de nav.tab-bar em $label")
            }
            if ($isTabBar -and $classes -cnotcontains "glass-dark") {
                $problems.Add("${relative}: nav.tab-bar sem glass-dark")
            }
            if ($classes -ccontains "glass" -and $classes -cnotcontains "editor-sticky-bar" -and $classes -cnotcontains "audio-player") {
                $problems.Add("${relative}: glass fora da barra do editor e do player em $label")
            }
        }
    }
    foreach ($relative in @($texts.Keys | Where-Object { $_ -like "*.js" })) {
        foreach ($literal in [regex]::Matches($texts[$relative], '"(?:[^"\\\r\n]|\\.)*"|''(?:[^''\\\r\n]|\\.)*''|`(?:[^`\\]|\\.)*`')) {
            $body = $literal.Value.Substring(1, $literal.Value.Length - 2)
            $tokens = @($body -split '\s+' | Where-Object { $_ })
            if ($tokens -ccontains "glass" -and $tokens -cnotcontains "editor-sticky-bar" -and $tokens -cnotcontains "audio-player") {
                $problems.Add("${relative}: classe glass solta em $($literal.Value)")
            }
            if ($tokens -ccontains "glass-dark" -and $tokens -cnotcontains "tab-bar") {
                $problems.Add("${relative}: glass-dark fora de nav.tab-bar em $($literal.Value)")
            }
            if ($tokens -ccontains "glass-sheet") {
                $problems.Add("${relative}: glass-sheet posta por JavaScript em $($literal.Value)")
            }
        }
    }
    Add-GlassResult "G8" @($problems)

    # G9 Movimento
    $problems = New-Object System.Collections.Generic.List[string]
    $filterProps = @("filter") + $backdropProps
    foreach ($d in $decls) {
        if ($d.Prop -in @("transition", "transition-property", "-webkit-transition") -and $d.Value -match '(?i)(^|[\s,])(all|(-webkit-)?backdrop-filter|filter)(?=$|[\s,])') {
            $problems.Add("$($d.File): transition com all ou filtro em '$($d.Selector)'")
        }
        $inKeyframes = @($d.At | Where-Object { $_ -match '(?i)^@(-webkit-)?keyframes\b' }).Count -gt 0
        if ($inKeyframes -and ($d.Prop -in $filterProps -or $d.Value -match '(?i)blur\(')) {
            $problems.Add("$($d.File): desfoque animado em @keyframes")
        }
    }
    Add-GlassResult "G9" @($problems)

    # G10 Gradiente
    $problems = New-Object System.Collections.Generic.List[string]
    foreach ($relative in $texts.Keys) {
        $subject = $texts[$relative]
        if ($relative -like "*.css") {
            $subject = Remove-CssComment $subject
        }
        elseif ($relative -like "*.js") {
            $subject = Remove-JsComment $subject
        }
        if ($subject -match '(?i)(?:-(?:webkit|moz|ms|o)-)?(?:repeating-)?(?:linear|radial|conic)-gradient\s*\(') {
            $problems.Add("${relative}: gradiente")
        }
        if ($relative -notlike "*.css" -and $subject -match '(?i)\b(?:linear|radial)Gradient\b') {
            $problems.Add("${relative}: elemento de gradiente")
        }
    }
    Add-GlassResult "G10" @($problems)

    # G11 Paleta e G12 Vermelho
    $paletteProblems = New-Object System.Collections.Generic.List[string]
    $redProblems = New-Object System.Collections.Generic.List[string]
    $sources = $decls.ToArray() + $attributeColors.ToArray()
    foreach ($source in $sources) {
        $value = [regex]::Replace($source.Value, '(?i)url\([^)]*\)', ' ')
        $atList = @()
        if ($source.PSObject.Properties.Match("At").Count -gt 0) {
            $atList = @($source.At)
        }
        if ($value -match '(?i)\b(?:hsla?|hwb|lab|lch|oklab|oklch|color|color-mix)\(') {
            $paletteProblems.Add("$($source.File): funcao de cor proibida em $($source.Prop)")
        }
        foreach ($color in (Get-CssColor $value)) {
            if (-not $color.Key -or $color.Key -notin $paletteKeys) {
                $paletteProblems.Add("$($source.File): cor fora da paleta $($color.Text)")
            }
            elseif ($color.Key -in $glassRedKeys -and $source.File -ne "css/tokens.css") {
                $redProblems.Add("$($source.File): vermelho literal $($color.Text) fora de css/tokens.css")
            }
        }
        if ($source.Prop -match $glassColorProps) {
            $words = [regex]::Replace($value, '--[\w-]+|"[^"]*"|''[^'']*''', ' ')
            if ($words -match $glassNamedColors) {
                $paletteProblems.Add("$($source.File): cor por nome fora da paleta em $($source.Prop)")
            }
            $inForced = @($atList | Where-Object { $_ -match '(?i)forced-colors\s*:\s*active' }).Count -gt 0
            if ($words -match $glassSystemColors -and -not $inForced) {
                $paletteProblems.Add("$($source.File): cor de sistema fora de forced-colors em $($source.Prop)")
            }
        }
        if ($source.File -eq $glassFile -and $source.Value -match '(?i)--state-recording') {
            $redProblems.Add("${glassFile}: vermelho em regra de vidro")
        }
    }
    Add-GlassResult "G11" @($paletteProblems)
    Add-GlassResult "G12" @($redProblems)

    # G13 Sombra
    $problems = New-Object System.Collections.Generic.List[string]
    $glassLayers = @("var(--shadow-float)", "var(--glass-shine)", "var(--glass-shine-dark)")
    # "Como hoje" (spec G13): o valor atual do app.css, não qualquer sombra no seletor.
    $captureTileShadow = ConvertTo-CssKey "0 0.3rem 1rem rgba(0, 0, 0, 0.24)"
    foreach ($d in $decls) {
        if ($d.Prop -notin @("box-shadow", "-webkit-box-shadow") -or $d.Value -eq "none") {
            continue
        }
        $parts = Get-SelectorPart $d.Selector
        if ($d.File -eq $glassFile) {
            $layers = @($d.Value -split ',' | ForEach-Object { ConvertTo-CssKey $_ })
            if (@($layers | Where-Object { $_ -notin $glassLayers }).Count -eq 0) {
                continue
            }
        }
        elseif ($d.File -eq "css/app.css" -and @($parts | Where-Object { $_ -cnotmatch '\.capture-tile$' }).Count -eq 0 -and (ConvertTo-CssKey $d.Value) -eq $captureTileShadow) {
            continue
        }
        elseif (@($parts | Where-Object { $_ -cnotmatch '\.card$' }).Count -eq 0 -and (ConvertTo-CssKey $d.Value) -eq "var(--shadow-card)") {
            continue
        }
        $problems.Add("$($d.File): box-shadow fora do permitido em '$($d.Selector)'")
    }
    Add-GlassResult "G13" @($problems)
}

if ($Stage -eq "glass") {
    try {
        Invoke-GlassRule
    }
    catch {
        Assert-Check $false ("G0: falha ao ler o frontend (linha {0}): {1}" -f $_.InvocationInfo.ScriptLineNumber, $_.Exception.Message)
    }
    if ($failures.Count -gt 0) {
        foreach ($failure in $failures) {
            Write-Output $failure
        }
        Write-Error ("Falha: {0} de {1} verificações. {2}" -f $failures.Count, $checks, ($failures -join " | "))
        exit 1
    }
    Write-Output ("PASS: {0} checks completed (Stage: glass). Regras G1 a G13 ok." -f $checks)
    exit 0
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

# Regra de vidro da ADR-0014 (G1 a G13): vale em shell e em all desde a V4.
try {
    Invoke-GlassRule
}
catch {
    Assert-Check $false ("G0: falha ao ler o frontend (linha {0}): {1}" -f $_.InvocationInfo.ScriptLineNumber, $_.Exception.Message)
}

if ($failures.Count -gt 0) {
    Write-Error ("Falha: {0} de {1} verificações. {2}" -f $failures.Count, $checks, ($failures -join " | "))
    exit 1
}

Write-Output ("PASS: {0} checks completed (Stage: {1})." -f $checks, $Stage)
exit 0
