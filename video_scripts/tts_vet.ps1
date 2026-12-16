# Two-voice narration with the Windows OneCore voices (WinRT): each line is SSML, written to wav\II_JJ.wav
param([string]$Dir, [string]$Only = '', [string]$Who = 'Hazel', [string]$As = 'George', [string]$Out = 'wav_vet')
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $task.Wait() | Out-Null; $task.Result }
$syn = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$syn.Options.SpeakingRate = 1.05
$voices = @{}
foreach ($v in [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices) { $voices[$v.DisplayName] = $v }
function Say([string]$ssml, [string]$file) {
  $st = Await ($syn.SynthesizeSsmlToStreamAsync($ssml)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
  $n = [uint32]$st.Size
  $rd = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0))
  Await ($rd.LoadAsync($n)) ([uint32]) | Out-Null
  $b = New-Object byte[] $n; $rd.ReadBytes($b)
  [IO.File]::WriteAllBytes($file, $b)
}
$script = Get-Content -Raw -Encoding UTF8 (Join-Path $Dir 'script.json') | ConvertFrom-Json
New-Item -ItemType Directory -Force (Join-Path $Dir $Out) | Out-Null
$i = 0
foreach ($sc in $script) {
  $j = 0
  foreach ($ln in $sc.lines) {
    $id = '{0:D2}_{1:D2}' -f $i, $j
    if ((-not $Only -or $Only -eq $id) -and $ln[2] -eq $Who) {
      $syn.Voice = $voices["Microsoft $As"]
      $body = $ln[1]
      $ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='en-GB'>$body</speak>"
      Say $ssml (Join-Path $Dir "$Out\$id.wav")
    }
    $j++
  }
  $i++
}
"done"
