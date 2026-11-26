$ErrorActionPreference = "Stop"

# Always run from the script folder (tools)
Set-Location -Path $PSScriptRoot

$FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
$FFMPEG_DIR = "ffmpeg"
$ZIP_PATH   = "ffmpeg.zip"

Write-Host "== FFmpeg setup =="

# Already installed?
if (Test-Path (Join-Path $FFMPEG_DIR "bin\ffmpeg.exe")) {
    Write-Host "FFmpeg already installed in tools\ffmpeg"
    exit 0
}

Write-Host "Downloading..."
Invoke-WebRequest -Uri $FFMPEG_URL -OutFile $ZIP_PATH

Write-Host "Extracting..."
Expand-Archive -Path $ZIP_PATH -DestinationPath "." -Force

# Find extracted folder (ffmpeg-*)
$extracted = Get-ChildItem "." -Directory | Where-Object { $_.Name -like "ffmpeg-*" } | Select-Object -First 1

if (-not $extracted) {
    throw "Extraction failed: ffmpeg folder not found"
}

# Remove existing folder if partial leftovers exist
if (Test-Path $FFMPEG_DIR) {
    Remove-Item $FFMPEG_DIR -Recurse -Force
}

Move-Item -Path $extracted.FullName -Destination $FFMPEG_DIR -Force

# Cleanup
Remove-Item $ZIP_PATH -Force

Write-Host "Done."
Write-Host ("FFmpeg path: " + (Resolve-Path (Join-Path $FFMPEG_DIR "bin\ffmpeg.exe")))