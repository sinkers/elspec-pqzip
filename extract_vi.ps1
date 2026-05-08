# extract_vi.ps1
# Extracts per-sub-second V1/V2/V3 RMS voltage and I1/I2/I3 RMS current
# from an Elspec G4500 BLACKBOX PQZip file using PQS Sapphire DLLs.
#
# Usage:
#   pwsh -File extract_vi.ps1 -InputFile "path\to\file.PQZip" -OutputCsv "output.csv"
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

# Find BasePQZRecord
$rec = $null
$basePQZ = $null
for ($i = 0; $i -lt 200; $i++) {
    $st = $reader.GetNextRecord([ref]$rec)
    if ($st.ToString() -eq "EOF") { break }
    if ($rec -ne $null -and $rec.GetType().Name -eq "BasePQZRecord") {
        $basePQZ = $rec
        break
    }
}

if ($basePQZ -eq $null) {
    Write-Error "No BasePQZRecord found in file"
    exit 1
}

Write-Host "Found BasePQZRecord: $($basePQZ.Chunks.Count) chunks, $($basePQZ.StartTime) to $($basePQZ.EndTime)"

# Channel layout in ChannelFormatedDataContainer:
# Index: 0=V1, 1=I1, 2=V2, 3=I2, 4=V3, 5=I3, 6=VN, 7=IN, 8=F, 9=Sync
$CHAN_V1 = 0; $CHAN_I1 = 1; $CHAN_V2 = 2; $CHAN_I2 = 3
$CHAN_V3 = 4; $CHAN_I3 = 5

$sqrt2 = [Math]::Sqrt(2.0)
$harmField = $null

$csvLines = [System.Collections.Generic.List[string]]::new()
$csvLines.Add("time_offset_s,V1_V,V2_V,V3_V,I1_A,I2_A,I3_A")

# Per-chunk frequency summary
Write-Host ""
Write-Host "Per-minute frequency (from cycle counts):"
$timeNs = 0L

for ($ci = 0; $ci -lt $basePQZ.Chunks.Count; $ci++) {
    $chunk = $basePQZ.Chunks[$ci]
    $nCyc = $chunk.NumOfCycles
    $durNs = $chunk.Duration
    if ($durNs -le 0 -or $nCyc -le 0) { $timeNs += $durNs; continue }

    $durSec = $durNs / 1e9
    $freqHz = [Math]::Round($nCyc / $durSec, 4)
    Write-Host "  Chunk $ci ($($chunk.StartTime)): $nCyc cycles / ${durSec}s = ${freqHz} Hz"

    $cfc = $chunk.ChannelFormatedDataContainer
    $channels = $cfc.GetChannels()

    # Get H1 phasor data for each channel
    $chData = @{}
    for ($chi = 0; $chi -lt $channels.Count; $chi++) {
        $ch = $channels[$chi]
        if ($ch.GetType().Name -ne "ChannelHarmonicsAverageXYFormatedData") { continue }
        $mf = $ch.MultFactor
        if ($harmField -eq $null) {
            $harmField = $ch.GetType().GetField("_harmonics", [System.Reflection.BindingFlags]"NonPublic,Instance")
        }
        $harms = $harmField.GetValue($ch)
        if ($harms.ContainsKey(1)) {
            $chData[$chi] = @{ H1 = $harms[1]; MF = $mf }
        }
    }

    # Check we have the channels we need
    if (-not ($chData.ContainsKey($CHAN_V1) -and $chData.ContainsKey($CHAN_I1))) {
        Write-Warning "  Chunk $ci: missing V1 or I1 channel, skipping"
        $timeNs += $durNs
        continue
    }

    $h1v1 = $chData[$CHAN_V1].H1; $mfV1 = $chData[$CHAN_V1].MF
    $h1i1 = $chData[$CHAN_I1].H1; $mfI1 = $chData[$CHAN_I1].MF
    $h1v2 = $chData[$CHAN_V2].H1; $mfV2 = $chData[$CHAN_V2].MF
    $h1i2 = $chData[$CHAN_I2].H1; $mfI2 = $chData[$CHAN_I2].MF
    $h1v3 = $chData[$CHAN_V3].H1; $mfV3 = $chData[$CHAN_V3].MF
    $h1i3 = $chData[$CHAN_I3].H1; $mfI3 = $chData[$CHAN_I3].MF

    $nsPerCycle = $durNs / $nCyc
    $xO = 0; $yO = 0
    $v1runs = $h1v1.Cycles.Count
    $step = [Math]::Max(1, [int]($v1runs / 120))  # ~2 points per second max
    $cycleOff = 0

    for ($r = 0; $r -lt $v1runs; $r++) {
        $cnt = $h1v1.Cycles[$r]
        if ($r % $step -eq 0) {
            $tSec = [Math]::Round(($timeNs + $cycleOff * $nsPerCycle) / 1e9, 3)

            $h1v1.GetDataWithFactor($r, 0, [ref]$xO, [ref]$yO)
            $v1 = [Math]::Round([Math]::Sqrt($xO*$xO + $yO*$yO) / ($mfV1 * $sqrt2), 2)
            $h1v2.GetDataWithFactor([Math]::Min($r, $h1v2.Cycles.Count-1), 0, [ref]$xO, [ref]$yO)
            $v2 = [Math]::Round([Math]::Sqrt($xO*$xO + $yO*$yO) / ($mfV2 * $sqrt2), 2)
            $h1v3.GetDataWithFactor([Math]::Min($r, $h1v3.Cycles.Count-1), 0, [ref]$xO, [ref]$yO)
            $v3 = [Math]::Round([Math]::Sqrt($xO*$xO + $yO*$yO) / ($mfV3 * $sqrt2), 2)
            $h1i1.GetDataWithFactor([Math]::Min($r, $h1i1.Cycles.Count-1), 0, [ref]$xO, [ref]$yO)
            $i1 = [Math]::Round([Math]::Sqrt($xO*$xO + $yO*$yO) / ($mfI1 * $sqrt2), 4)
            $h1i2.GetDataWithFactor([Math]::Min($r, $h1i2.Cycles.Count-1), 0, [ref]$xO, [ref]$yO)
            $i2 = [Math]::Round([Math]::Sqrt($xO*$xO + $yO*$yO) / ($mfI2 * $sqrt2), 4)
            $h1i3.GetDataWithFactor([Math]::Min($r, $h1i3.Cycles.Count-1), 0, [ref]$xO, [ref]$yO)
            $i3 = [Math]::Round([Math]::Sqrt($xO*$xO + $yO*$yO) / ($mfI3 * $sqrt2), 4)

            $csvLines.Add("$tSec,$v1,$v2,$v3,$i1,$i2,$i3")
        }
        $cycleOff += $cnt
    }

    $timeNs += $durNs
}

[System.IO.File]::WriteAllLines($OutputCsv, $csvLines)
Write-Host ""
Write-Host "Saved $($csvLines.Count - 1) rows to: $OutputCsv"
