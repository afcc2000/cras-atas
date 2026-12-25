# Speaks the text of a UTF-8 file into a 16 kHz mono WAV with a SAPI voice.
# Keep this file ASCII only: Windows PowerShell 5.1 reads it without a BOM.
param(
    [Parameter(Mandatory = $true)][string]$TextPath,
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [Parameter(Mandatory = $true)][string]$VoiceName
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$text = [System.IO.File]::ReadAllText($TextPath, [System.Text.Encoding]::UTF8)
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $found = $synth.GetInstalledVoices() |
        Where-Object { $_.Enabled -and $_.VoiceInfo.Name -eq $VoiceName }
    if (-not $found) { exit 3 }
    $synth.SelectVoice($VoiceName)
    $synth.Rate = 0
    $bits = [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen
    $mono = [System.Speech.AudioFormat.AudioChannel]::Mono
    $format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, $bits, $mono)
    $synth.SetOutputToWaveFile($OutputPath, $format)
    $synth.Speak($text)
    $synth.SetOutputToNull()
}
finally {
    $synth.Dispose()
}
exit 0
