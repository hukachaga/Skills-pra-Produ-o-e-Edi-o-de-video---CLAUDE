# OCR do Windows (Windows.Media.Ocr, embutido no Windows 10/11) numa pasta de imagens.
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File tools\ocr_windows.ps1 -Pasta <pasta> -Saida <arquivo.jsonl> [-Idioma pt-BR]
# Saída: uma linha JSON por imagem: {"arquivo": "...", "linhas": [{"texto": "...", "palavras": [["txt", x, y, w, h], ...]}]}
param([Parameter(Mandatory)][string]$Pasta, [Parameter(Mandatory)][string]$Saida, [string]$Idioma = "pt-BR")

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Esperar($op, [Type]$tipo) {
    $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($op))
    $t.Wait(-1) | Out-Null
    $t.Result
}
[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime] | Out-Null

$lingua = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | Where-Object { $_.LanguageTag -eq $Idioma } | Select-Object -First 1
$motor = if ($lingua) { [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lingua) } else { $null }
if ($null -eq $motor) { throw "Idioma de OCR '$Idioma' não instalado no Windows." }
$saidaArq = [System.IO.StreamWriter]::new($Saida, $false, [System.Text.UTF8Encoding]::new($false))
$arquivos = Get-ChildItem -Path $Pasta -File | Where-Object { $_.Extension -in '.png', '.jpg', '.jpeg' } | Sort-Object Name
$n = 0
foreach ($a in $arquivos) {
    $arq = Esperar ([Windows.Storage.StorageFile]::GetFileFromPathAsync($a.FullName)) ([Windows.Storage.StorageFile])
    $fluxo = Esperar ($arq.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $dec = Esperar ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($fluxo)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bmp = Esperar ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $res = Esperar ($motor.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
    $linhas = @()
    foreach ($l in $res.Lines) {
        $ps = @()
        foreach ($w in $l.Words) {
            $r = $w.BoundingRect
            $ps += , @($w.Text, [math]::Round($r.X), [math]::Round($r.Y), [math]::Round($r.Width), [math]::Round($r.Height))
        }
        $linhas += [ordered]@{ texto = $l.Text; palavras = $ps }
    }
    $saidaArq.WriteLine((ConvertTo-Json -Compress -Depth 6 ([ordered]@{ arquivo = $a.Name; linhas = $linhas })))
    $fluxo.Dispose(); $bmp.Dispose()
    $n++
    if ($n % 100 -eq 0) { Write-Host "$n / $($arquivos.Count)" }
}
$saidaArq.Close()
Write-Host "OK: $n imagens -> $Saida"
