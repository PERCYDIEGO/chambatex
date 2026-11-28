param([string]$Lista, [string]$Salida)
# OCR de Windows con cajas por palabra (coordenadas en pixeles de la imagen original).
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, [Type]$tipo) { $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($op)); $t.Wait(-1) | Out-Null; $t.Result }
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$motor = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$esc = 3
$sw = [System.IO.StreamWriter]::new($Salida, $false, [System.Text.UTF8Encoding]::new($false))
foreach ($ruta in (Get-Content -LiteralPath $Lista)) {
  if (-not $ruta) { continue }
  $archivo = Esperar ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ruta)) ([Windows.Storage.StorageFile])
  $flujo = Esperar ($archivo.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $deco = Esperar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($flujo)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $tr = New-Object Windows.Graphics.Imaging.BitmapTransform
  $tr.ScaledWidth = $deco.PixelWidth * $esc; $tr.ScaledHeight = $deco.PixelHeight * $esc
  $tr.InterpolationMode = [Windows.Graphics.Imaging.BitmapInterpolationMode]::Fant
  $bmp = Esperar ($deco.GetSoftwareBitmapAsync([Windows.Graphics.Imaging.BitmapPixelFormat]::Bgra8, [Windows.Graphics.Imaging.BitmapAlphaMode]::Premultiplied, $tr, [Windows.Graphics.Imaging.ExifOrientationMode]::IgnoreExifOrientation, [Windows.Graphics.Imaging.ColorManagementMode]::DoNotColorManage)) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $res = Esperar ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
  $lineas = @()
  foreach ($l in $res.Lines) {
    $pal = @(); foreach ($w in $l.Words) { $r = $w.BoundingRect
      $pal += ,@($w.Text, [int]($r.X / $esc), [int]($r.Y / $esc), [int][Math]::Ceiling($r.Width / $esc), [int][Math]::Ceiling($r.Height / $esc)) }
    $lineas += ,$pal
  }
  $sw.WriteLine((@{ f = [IO.Path]::GetFileName($ruta); l = $lineas } | ConvertTo-Json -Compress -Depth 6))
  $flujo.Dispose()
}
$sw.Close()
