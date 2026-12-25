# Speaks the text of a UTF-8 file into a WAV with a OneCore (WinRT) voice.
# Keep this file ASCII only: Windows PowerShell 5.1 reads it without a BOM.
param(
    [Parameter(Mandatory = $true)][string]$TextPath,
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [Parameter(Mandatory = $true)][string]$VoiceName
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]

$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() |
    Where-Object {
        $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } |
    Select-Object -First 1

$voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices |
    Where-Object { $_.DisplayName -eq $VoiceName } |
    Select-Object -First 1
if (-not $voice) { exit 3 }

$text = [System.IO.File]::ReadAllText($TextPath, [System.Text.Encoding]::UTF8)
$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
try {
    $synth.Voice = $voice
    $type = [Windows.Media.SpeechSynthesis.SpeechSynthesisStream]
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($synth.SynthesizeTextToStreamAsync($text)))
    $speech = $task.GetAwaiter().GetResult()
    $source = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($speech.GetInputStreamAt(0))
    $target = [System.IO.File]::Create($OutputPath)
    try {
        $source.CopyTo($target)
    }
    finally {
        $target.Dispose()
        $source.Dispose()
        $speech.Dispose()
    }
}
finally {
    $synth.Dispose()
}
exit 0
