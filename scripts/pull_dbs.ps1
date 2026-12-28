param(
    [string]$VpsHost = $(if ($env:VPS_HOST) { $env:VPS_HOST } else { "quant-vps" }),
    [string]$RemoteDataDir = "/opt/quant-mvp/data",
    [string]$LocalOutDir = "$HOME\Downloads\quant-mvp-data"
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $LocalOutDir | Out-Null

Write-Host "Скачиваю базы и дашборд с $VpsHost -> $LocalOutDir"
scp "$VpsHost`:$RemoteDataDir/quant_mvp.db" "$VpsHost`:$RemoteDataDir/okx_demo.db" "$LocalOutDir\"

foreach ($extra in @("global_ref.db", "analytics_latest.json", "dashboard.html")) {
    try {
        scp "$VpsHost`:$RemoteDataDir/$extra" "$LocalOutDir\" 2>$null
    } catch {
        # Необязательный или ещё не созданный файл
    }
}

Get-ChildItem $LocalOutDir | Format-Table Name, Length, LastWriteTime
Write-Host "Готово! Загрузите *.db в Google Colab или откройте $LocalOutDir\dashboard.html в браузере."
