param([Parameter(Mandatory=$true)][string]$Saida)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]
$streamType = [Windows.Media.SpeechSynthesis.SpeechSynthesisStream, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1

$voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices |
    Where-Object Language -eq 'pt-BR' | Select-Object -First 1
if (-not $voice) { throw 'Instale uma voz pt-BR para o ensaio.' }
$null = New-Item -ItemType Directory -Force -Path $Saida
$cases = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'ta10-corpus.json') -Encoding UTF8 -Raw | ConvertFrom-Json
$speaker = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$speaker.Voice = $voice
try {
    foreach ($case in $cases) {
        $task = $asTask.MakeGenericMethod($streamType).Invoke($null, @($speaker.SynthesizeTextToStreamAsync($case.text)))
        $task.Wait()
        $inputStream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($task.Result)
        $output = [System.IO.File]::Create((Join-Path $Saida ($case.id + '.wav')))
        try { $inputStream.CopyTo($output) }
        finally { $output.Dispose(); $inputStream.Dispose() }
    }
} finally { $speaker.Dispose() }
Write-Output $voice.DisplayName
