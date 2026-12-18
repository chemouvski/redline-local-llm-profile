param(
    [int]$Port = 8080,
    [string]$Filename = "redline_base.bin"
)

$ErrorActionPreference = "Stop"

$SlotDir = "E:\IA\slot_cache"
$Target = Join-Path $SlotDir $Filename

$body = (@{ filename = $Filename } | ConvertTo-Json -Compress)
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$res = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/slots/0?action=save" -Method Post -ContentType "application/json" -Body $body -TimeoutSec 180
$sw.Stop()

if (-not (Test-Path $Target)) {
    throw "No se genero $Target"
}

$sizeMb = [math]::Round((Get-Item $Target).Length / 1MB, 2)
$secs = [math]::Round($sw.Elapsed.TotalSeconds, 2)
Write-Host "Partida guardada correctamente en $Target" -ForegroundColor Green
Write-Host "Tokens guardados: $($res.n_saved) | Tamano: $sizeMb MB | Tiempo: $secs s" -ForegroundColor Cyan
