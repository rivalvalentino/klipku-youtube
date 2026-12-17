# KlipKu versi PC Windows - satu klik.
# Jalan pertama: mengunduh Python, Flask, yt-dlp, dan FFmpeg ke folder ini saja
# (tidak memasang apa pun ke sistem, tidak butuh hak administrator).
# Jalan berikutnya langsung membuka aplikasi di browser.

param([switch]$SetupOnly)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$Tools = Join-Path $Root ".tools"
$UvDir = Join-Path $Tools "uv"
$Uv = Join-Path $UvDir "uv.exe"
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$FfmpegDir = Join-Path $Tools "ffmpeg\bin"
$Ffmpeg = Join-Path $FfmpegDir "ffmpeg.exe"

function Write-Step($Text) {
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Get-File($Url, $Destination) {
    Write-Host "Mengunduh $Url"
    $Curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    if ($Curl) {
        & curl.exe -L --retry 3 --retry-delay 2 --retry-max-time 60 -o $Destination $Url
        if ($LASTEXITCODE -eq 0 -and (Test-Path $Destination)) { return }
        Write-Host "Unduhan lewat curl gagal, mencoba cara lain..."
    }
    Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
}

try {
    try { Start-Transcript -Path (Join-Path $Root "klipku-log.txt") -Force | Out-Null } catch { }
    New-Item -ItemType Directory -Force -Path $Tools | Out-Null

    if (-not (Test-Path $Uv)) {
        Write-Step "Menyiapkan pengelola Python (sekali saja)"
        $UvZip = Join-Path $Tools "uv.zip"
        Get-File "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" $UvZip
        Expand-Archive -Path $UvZip -DestinationPath $UvDir -Force
        Remove-Item $UvZip -Force
    }

    $env:UV_PYTHON_INSTALL_DIR = Join-Path $Tools "python"
    $env:UV_CACHE_DIR = Join-Path $Tools "uv-cache"

    if (-not (Test-Path $VenvPython)) {
        Write-Step "Mengunduh Python 3.12 (sekali saja, beberapa puluh MB)"
        & $Uv venv --python 3.12 (Join-Path $Root ".venv")
        if ($LASTEXITCODE -ne 0) { throw "Gagal menyiapkan Python." }
    }

    $ImportOk = $false
    try {
        & $VenvPython -c "import flask, yt_dlp" 2>$null
        $ImportOk = ($LASTEXITCODE -eq 0)
    } catch { $ImportOk = $false }
    if (-not $ImportOk) {
        Write-Step "Memasang Flask dan yt-dlp (sekali saja)"
        & $Uv pip install --python $VenvPython "Flask==3.1.3" "yt-dlp"
        if ($LASTEXITCODE -ne 0) { throw "Gagal memasang Flask/yt-dlp." }
    }

    # FFmpeg lama yang rusak/tidak lengkap dibuang dan diunduh ulang.
    if (Test-Path $Ffmpeg) {
        try {
            $Ver = (& $Ffmpeg -version 2>$null | Select-Object -First 1)
            # Build master (versi N-...) diganti rilis stabil.
            $FfmpegOk = ($LASTEXITCODE -eq 0) -and ($Ver -notmatch "version N-")
        }
        catch { $FfmpegOk = $false }
        if (-not $FfmpegOk) {
            Write-Step "FFmpeg lama tidak bisa jalan, mengunduh ulang"
            Remove-Item (Split-Path $FfmpegDir -Parent) -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    $SystemFfmpeg = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if (-not (Test-Path $Ffmpeg) -and -not $SystemFfmpeg) {
        Write-Step "Mengunduh FFmpeg (sekali saja, sekitar 80 MB)"
        $FfmpegZip = Join-Path $Tools "ffmpeg.zip"
        $FfmpegExtract = Join-Path $Tools "ffmpeg-extract"
        Get-File "https://github.com/BtbN/FFmpeg-Builds/releases/download/autobuild-2026-07-31-14-10/ffmpeg-n7.1.5-12-g1fdbca85aa-win64-gpl-7.1.zip" $FfmpegZip
        Expand-Archive -Path $FfmpegZip -DestinationPath $FfmpegExtract -Force
        $Found = Get-ChildItem -Path $FfmpegExtract -Recurse -Filter "ffmpeg.exe" | Select-Object -First 1
        if (-not $Found) { throw "ffmpeg.exe tidak ditemukan di paket unduhan." }
        New-Item -ItemType Directory -Force -Path $FfmpegDir | Out-Null
        Copy-Item (Join-Path $Found.DirectoryName "*") $FfmpegDir -Force
        Remove-Item $FfmpegZip -Force
        Remove-Item $FfmpegExtract -Recurse -Force
    }
    if (Test-Path $Ffmpeg) {
        $env:PATH = "$FfmpegDir;$env:PATH"
    }

    if ($SetupOnly) {
        Write-Step "Penyiapan selesai. KlipKu siap dibuka dari pintasan Desktop atau menu Start."
        try { Stop-Transcript | Out-Null } catch { }
        exit 0
    }

    # Pilih port bebas mulai dari 5000.
    $Port = 5000
    while (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
        $Port++
    }
    $Url = "http://127.0.0.1:$Port"
    $env:HOST = "127.0.0.1"
    $env:PORT = "$Port"

    Write-Step "Menjalankan KlipKu di $Url"
    Write-Host "Browser akan terbuka otomatis. Biarkan jendela ini terbuka selama memakai KlipKu."
    Write-Host "Untuk berhenti: tutup jendela ini atau tekan Ctrl+C."

    $Process = Start-Process -FilePath $VenvPython -ArgumentList "app.py" `
        -WorkingDirectory $Root -NoNewWindow -PassThru

    $Ready = $false
    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 1
        if ($Process.HasExited) { break }
        try {
            $Health = Invoke-RestMethod -Uri "$Url/api/health" -TimeoutSec 2
            if ($Health.ok) { $Ready = $true; break }
        } catch { }
    }

    if ($Ready) {
        Start-Process $Url
        Write-Host ""
        Write-Host "KlipKu siap di $Url" -ForegroundColor Green
    } else {
        Write-Host "Aplikasi belum merespons. Periksa pesan error di atas." -ForegroundColor Yellow
    }

    Wait-Process -Id $Process.Id
}
catch {
    Write-Host ""
    Write-Host "Gagal menjalankan KlipKu: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Periksa koneksi internet, lalu coba lagi. Bila masih gagal, kirim tangkapan layar jendela ini."
    Write-Host "Detail error tersimpan di file klipku-log.txt di folder KlipKu."
    try { Stop-Transcript | Out-Null } catch { }
    exit 1
}
