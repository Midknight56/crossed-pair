# Read the text of page pictures with Windows' own reader. Local, $0. One JSON line per picture: words with their boxes.
# powershell -File tools\papers\ocr.ps1 -In <folder with png> -Out <file.jsonl> [-Part 0 -Of 3]
param([string]$In, [string]$Out, [int]$Part = 0, [int]$Of = 1)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.SoftwareBitmap, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $null = $t.Wait(-1); $t.Result }
function Q([string]$s) { '"' + ($s.Replace('\', '\\').Replace('"', '\"') -replace '[\x00-\x1f]', ' ') + '"' }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))
$w = New-Object System.IO.StreamWriter($Out, $false, (New-Object System.Text.UTF8Encoding($false)))
$files = Get-ChildItem -LiteralPath $In -Filter *.png | Sort-Object Name
if (-not $engine) { throw "no text reader" }
$i = -1; $n = 0; $sw = [Diagnostics.Stopwatch]::StartNew()
foreach ($f in $files) {
  $i++; if ($i % $Of -ne $Part) { continue }
  $sf = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
  $st = Wait-Op ($sf.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $dec = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($st)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $bmp = Wait-Op ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $r = Wait-Op ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
  $lines = foreach ($l in $r.Lines) { '[' + (($l.Words | ForEach-Object { $b = $_.BoundingRect; '[' + (Q $_.Text) + ',' + [int]$b.X + ',' + [int]$b.Y + ',' + [int]$b.Width + ',' + [int]$b.Height + ']' }) -join ',') + ']' }
  $w.WriteLine('{"file":' + (Q $f.BaseName) + ',"w":' + $dec.PixelWidth + ',"h":' + $dec.PixelHeight + ',"lines":[' + ($lines -join ',') + ']}')
  $bmp.Dispose(); $st.Dispose(); $n++
  if ($n % 50 -eq 0) { $w.Flush(); Write-Output ("{0} pages, {1:n0} s" -f $n, $sw.Elapsed.TotalSeconds) }
}
$w.Close(); Write-Output ("DONE {0} pages, {1:n0} s" -f $n, $sw.Elapsed.TotalSeconds)
