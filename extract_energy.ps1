# extract_energy.ps1
# Extracts 1-minute energy summaries from an Elspec G4500 BLACKBOX PQZip file.
#
# Usage:
#   pwsh -File extract_energy.ps1 -InputFile "path\to\file.PQZip" -OutputCsv "energy.csv"
#
# Requirements:
#   - PQS Sapphire installed (DLLs at $DllPath below)
#   - PowerShell 7+

param(
    [Parameter(Mandatory=$true)]
    [string]$InputFile,

    [Parameter(Mandatory=$true)]
    [string]$OutputCsv,

    [string]$DllPath = "$env:APPDATA\PQS\PQS Sapphire"
)

# Load PQS Sapphire DLLs
Write-Host "Loading PQS Sapphire DLLs from: $DllPath"
Get-ChildItem $DllPath -Filter "PQS.*.dll" | ForEach-Object {
    try { [System.Reflection.Assembly]::LoadFrom($_.FullName) | Out-Null }
    catch { Write-Warning "Could not load $($_.Name): $_" }
}

# Open file
$bytes = [System.IO.File]::ReadAllBytes($InputFile)
$stream = [System.IO.MemoryStream]::new($bytes)
$reader = [PQS.PQZIP.PQZIPReader]::new($stream)

Write-Host "Reading: $InputFile ($($bytes.Length) bytes)"

$csvLines = [System.Collections.Generic.List[string]]::new()
$csvLines.Add("timestamp_utc,end_time_utc,active_energy_in_Wh,active_energy_out_Wh,reactive_energy_in_VARh,reactive_energy_out_VARh,apparent_energy_VAh")

$rec = $null
$seen = @{}
$count = 0

for ($i = 0; $i -lt 200; $i++) {
    $st = $reader.GetNextRecord([ref]$rec)
    if ($st.ToString() -eq "EOF") { break }
    if ($rec -eq $null -or $rec.GetType().Name -ne "BaseDataRecord") { continue }

    $ts = $rec.StartTime.ToString()
    if ($seen[$ts]) { continue }
    $seen[$ts] = $true

    $mc = $rec.MeasurementContainer
    $vals = @{}
    foreach ($pav in $mc.ParameterAndValues) {
        $vals[$pav.Parameter.ParameterDescription] = $pav.Value.ToString()
    }

    $aIn  = $vals['STD_ENERGYINACT_ISN_BCYC_QSAMPLE_UP123_FEEDER_1']
    $aOut = $vals['STD_ENERGYOUTACT_ISN_BCYC_QSAMPLE_UP123_FEEDER_1']
    $rIn  = $vals['STD_ENERGYINREACT_ISN_BCYC_QSAMPLE_UP123_FEEDER_1']
    $rOut = $vals['STD_ENERGYOUTREACT_ISN_BCYC_QSAMPLE_UP123_FEEDER_1']
    $app  = $vals['STD_ENERGYAPP_ISN_BCYC_QSAMPLE_UP123_FEEDER_1']

    $endTs = $rec.EndTime.ToString()
    $csvLines.Add("$ts,$endTs,$aIn,$aOut,$rIn,$rOut,$app")
    $count++
}

[System.IO.File]::WriteAllLines($OutputCsv, $csvLines)
Write-Host "Saved $count rows to: $OutputCsv"
