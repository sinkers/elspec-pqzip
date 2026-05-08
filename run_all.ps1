# run_all.ps1
# One-shot: extract V/I + energy from a PQZip file, then generate PNG charts.
#
# Usage:
#   pwsh -File run_all.ps1 -InputFile "FF_38203C_20260506_050000_012_300_1.PQZip"
#
# Output (in .\output\):
#   vi_waveform.csv, energy.csv
#   voltage_waveform.png, current_waveform.png, frequency.png, energy.png

param(
    [Parameter(Mandatory=$true)]
    [string]$InputFile,

    [string]$OutputDir = "output",
    [string]$DllPath   = "$env:APPDATA\PQS\PQS Sapphire"
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

$base = [System.IO.Path]::GetFileNameWithoutExtension($InputFile)
$viCsv     = "$OutputDir\${base}_vi_waveform.csv"
$energyCsv = "$OutputDir\${base}_energy.csv"

Write-Host "=== Elspec PQZip Extractor ===" -ForegroundColor Cyan
Write-Host "Input: $InputFile"
Write-Host "Output directory: $OutputDir"
Write-Host ""

# --- Extract V/I ---
Write-Host "Extracting V/I waveform..." -ForegroundColor Green
& pwsh -File "$here\extract_vi.ps1" -InputFile $InputFile -OutputCsv $viCsv -DllPath $DllPath
Write-Host ""

# --- Extract energy ---
Write-Host "Extracting energy data..." -ForegroundColor Green
& pwsh -File "$here\extract_energy.ps1" -InputFile $InputFile -OutputCsv $energyCsv -DllPath $DllPath
Write-Host ""

# --- Plot ---
Write-Host "Generating charts..." -ForegroundColor Green
py "$here\plot_pqzip.py" $viCsv $energyCsv --output-dir $OutputDir
Write-Host ""

Write-Host "=== Done ===" -ForegroundColor Cyan
Write-Host "Files in $OutputDir:"
Get-ChildItem $OutputDir | ForEach-Object { Write-Host "  $($_.Name)" }
