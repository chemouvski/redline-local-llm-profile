param(
    [ValidateSet("40K", "128K")]
    [string]$Perfil = "40K",
    [int]$Port = 8080,
    [switch]$ModoNoche
)

$ErrorActionPreference = "Stop"

$SlotDir = "E:\IA\slot_cache"
New-Item -ItemType Directory -Force -Path $SlotDir | Out-Null

if ($ModoNoche) {
    Write-Host "Activando ModoNoche: DisplaySwitch /internal y cerrando Opera/Discord..." -ForegroundColor Yellow
    Start-Process -FilePath "DisplaySwitch.exe" -ArgumentList "/internal" -ErrorAction SilentlyContinue
    Stop-Process -Name "opera", "discord" -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 1
}

Stop-Process -Name "llama-server" -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2

$Model = "E:\IA\models\Swift-Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf"

if ($Perfil -eq "40K") {
    $Exe = "E:\IA\tandem.cpp\build\bin\Release\llama-server.exe"
    $MtpDraft = "E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q3_K_M.gguf"
    $env:LLAMA_MTP_DRAFT_VOCAB = "100000"
    $ArgList = @(
        "-m", "`"$Model`"",
        "--alias", "qwen4-local",
        "--host", "127.0.0.1",
        "--port", "$Port",
        "-c", "40960",
        "-fit", "off",
        "-ngl", "99",
        "-cmoe",
        "--moe-cache-mib", "1850",
        "-ot", "`"per_layer_token_embd=CPU`"",
        "-fa", "on",
        "-ctk", "q8_0",
        "-ctv", "q4_0",
        "-b", "2048",
        "-ub", "256",
        "-t", "8",
        "-tb", "12",
        "-np", "1",
        "--cache-ram", "0",
        "--no-mmproj",
        "--no-reasoning-preserve",
        "--slot-save-path", "`"$SlotDir`"",
        "--spec-type", "draft-mtp",
        "-md", "`"$MtpDraft`"",
        "--spec-draft-ngl", "999",
        "--spec-draft-p-min", "0.75",
        "--spec-draft-n-max", "6"
    )
    $Desc = "40K Ganador tandem.cpp FA_ALL_QUANTS=ON + Q3_K_M (1.850 MiB cache, -t 8)"
} else {
    $Exe = "E:\IA\llama.cpp\llama-server.exe"
    $MtpDraft = "E:\IA\models\MTP\mtp-Qwen4-35B-A3B-Q4_K.gguf"
    Remove-Item Env:LLAMA_MTP_DRAFT_VOCAB -ErrorAction SilentlyContinue
    $ArgList = @(
        "-m", "`"$Model`"",
        "--alias", "qwen4-local",
        "--host", "127.0.0.1",
        "--port", "$Port",
        "-c", "131072",
        "-fit", "off",
        "-ngl", "99",
        "-cmoe",
        "--moe-cache-mib", "950",
        "--moe-cache-cpu-share", "0.85",
        "-ot", "`"per_layer_token_embd=CPU`"",
        "-fa", "on",
        "-ctk", "q8_0",
        "-ctv", "q4_0",
        "-b", "2048",
        "-ub", "256",
        "-t", "8",
        "-tb", "12",
        "-np", "1",
        "--cache-reuse", "256",
        "--cache-ram", "0",
        "--no-mmproj",
        "--no-reasoning-preserve",
        "--slot-save-path", "`"$SlotDir`"",
        "--spec-type", "draft-mtp",
        "-md", "`"$MtpDraft`"",
        "--spec-draft-ngl", "999",
        "--spec-draft-p-min", "0.75",
        "--spec-draft-n-max", "2"
    )
    $Desc = "128K Auditorias llama.cpp + Q4_K (950 MiB cache, n-max 2)"
}

if (-not (Test-Path $Exe)) { throw "No se encuentra $Exe" }
if (-not (Test-Path $Model)) { throw "No se encuentra $Model" }
if (-not (Test-Path $MtpDraft)) { throw "No se encuentra $MtpDraft" }

$OutLog = Join-Path $SlotDir "server_stdout.log"
$ErrLog = Join-Path $SlotDir "server_stderr.log"

Write-Host "Arrancando [$Perfil] -> $Desc" -ForegroundColor Cyan
$proc = Start-Process -FilePath $Exe -ArgumentList ($ArgList -join " ") -PassThru -WindowStyle Minimized -RedirectStandardOutput $OutLog -RedirectStandardError $ErrLog
Start-Sleep -Milliseconds 500
if (-not $proc.HasExited) {
    $proc.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::High
    Write-Host "PID $($proc.Id) | PriorityClass = $($proc.PriorityClass)" -ForegroundColor Green
}

$HealthUrl = "http://127.0.0.1:$Port/health"
$Ready = $false
for ($i = 0; $i -lt 90; $i++) {
    if ($proc.HasExited) {
        throw "llama-server termino prematuramente (ExitCode=$($proc.ExitCode)). Revisa $ErrLog"
    }
    try {
        $resp = Invoke-RestMethod -Uri $HealthUrl -TimeoutSec 2 -ErrorAction Stop
        if ($resp.status -eq "ok") {
            $Ready = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 1
    }
}

if (-not $Ready) {
    throw "Timeout esperando a $HealthUrl"
}
Write-Host "Servidor listo en http://127.0.0.1:$Port/v1 (status=ok, alias=qwen4-local)" -ForegroundColor Green

$SlotFile = Join-Path $SlotDir "redline_base.bin"
if (Test-Path $SlotFile) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $body = '{"filename":"redline_base.bin"}'
    $res = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/slots/0?action=restore" -Method Post -ContentType "application/json" -Body $body -TimeoutSec 120
    $sw.Stop()
    $secs = [math]::Round($sw.Elapsed.TotalSeconds, 2)
    Write-Host "Slot restaurado desde redline_base.bin: n_restored=$($res.n_restored) en $secs s" -ForegroundColor Cyan
} else {
    Write-Host "Aviso: aun no existe $SlotFile (usa guardar_partida.ps1 tras calentar la base)." -ForegroundColor Yellow
}
