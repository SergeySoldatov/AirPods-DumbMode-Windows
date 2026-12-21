# Запуск от имени Администратора
param(
    [switch]$DisableMediaButtons
)

$ErrorActionPreference = "Stop"
$driverDir = "C:\AirPodsL2CAPDriver"

Write-Host "1. Создание папки и скачивание L2CAP-драйвера..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $driverDir | Out-Null
Set-Location $driverDir

$apiUrl = "https://github.com"
$releases = Invoke-RestMethod -Uri $apiUrl -Headers @{"User-Agent"="PowerShell"}

foreach ($file in $releases[0].assets) {
    Write-Host "   Загрузка: $($file.name)"
    Invoke-WebRequest -Uri $file.browser_download_url -OutFile $file.name
}

Write-Host "2. Установка сертификата L2CAP Bridge..." -ForegroundColor Cyan
certutil -addstore Root l2cap-bridge.cer | Out-Null
certutil -addstore TrustedPublisher l2cap-bridge.cer | Out-Null

Write-Host "3. Установка драйвера ядра (BthEchoSampleCli)..." -ForegroundColor Cyan
pnputil /add-driver BthEchoSampleCli.inf /install

Write-Host "4. Включение тестового режима Windows..." -ForegroundColor Cyan
bcdedit /set testsigning on

if ($DisableMediaButtons) {
    Write-Host "5. Отключение службы HID Input Service (блокировка кнопок на ножках)..." -ForegroundColor Cyan
    Stop-Service hidserv -Force -ErrorAction SilentlyContinue
    Set-Service hidserv -StartupType Disabled
}

Write-Host "`nГотово! Отключите Secure Boot в BIOS (если включен) и перезагрузите ПК." -ForegroundColor Green
