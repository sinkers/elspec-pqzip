# elspec-pqzip

Python + PowerShell tools to decode **Elspec G4500 BLACKBOX PQZip files** and generate graphs.

## What's in a BLACKBOX PQZip file?

| Data | Resolution | Access method |
|------|-----------|--------------|
| Active / reactive / apparent energy | 1 minute | `extract_energy.ps1` |
| V1, V2, V3 RMS voltage | Sub-second (~8 samples/s) | `extract_vi.ps1` |
| I1, I2, I3 RMS current | Sub-second (~8 samples/s) | `extract_vi.ps1` |
| Grid frequency | 1 minute (from cycle counts) | `extract_vi.ps1` |

> **Note:** Data is stored as H1 fundamental phasor components (X, Y) in run-length compressed form inside `BasePQZRecord → ChunkData → ChannelFormatedDataContainer → ChannelHarmonicsAverageXYFormatedData`. RMS = `sqrt(X² + Y²) / (MultFactor × √2)`.

## Requirements

- Windows machine with **PQS Sapphire v1.8.55+** installed
- DLLs path: `C:\Users\<user>\AppData\Roaming\PQS\PQS Sapphire\`
- **PowerShell 7** (`pwsh`)
- **Python 3.x** with `matplotlib` for graphing (`pip install matplotlib`)

## Sample file

`FF_38203C_20260506_050000_012_300_1.PQZip` — 5-minute BLACKBOX recording from an Elspec G4500 (AU01-1), 2026-05-06 05:00–05:05 UTC.

## Usage

### 1. Extract V/I waveform + frequency to CSV

```powershell
pwsh -File extract_vi.ps1 -InputFile "FF_38203C_20260506_050000_012_300_1.PQZip" -OutputCsv "output\vi_waveform.csv"
```

Output CSV columns: `time_offset_s, V1_V, V2_V, V3_V, I1_A, I2_A, I3_A`

### 2. Extract 1-minute energy data to CSV

```powershell
pwsh -File extract_energy.ps1 -InputFile "FF_38203C_20260506_050000_012_300_1.PQZip" -OutputCsv "output\energy.csv"
```

Output CSV columns: `timestamp_utc, active_energy_in_Wh, active_energy_out_Wh, reactive_energy_in_VARh, reactive_energy_out_VARh, apparent_energy_VAh`

### 3. Generate graphs (Python)

```bash
python plot_pqzip.py output/vi_waveform.csv output/energy.csv
```

Generates:
- `output/voltage_waveform.png` — V1/V2/V3 RMS over time
- `output/current_waveform.png` — I1/I2/I3 RMS over time
- `output/frequency.png` — Grid frequency per minute
- `output/energy.png` — Active energy per minute

## File format internals

```
PQZip file
├── FileHeaderRecord          — device ID, site name, timestamps
├── BaseConfigurationRecord   — 243 device configuration parameters
├── EventsRecord × 5          — power quality events
├── BaseDataRecord × 11       — 1-minute energy summaries
└── BasePQZRecord             — main binary record
    └── ChunkData × 6         — one per minute (+ partial)
        ├── NumOfCycles        — ~3000 cycles/min at 50 Hz
        ├── ChannelFormatedDataContainer
        │   └── ChannelHarmonicsAverageXYFormatedData × 9
        │       └── _harmonics dict: H0, H1, H4, H5, H6, H7, H9, H13, H15
        │           └── HarmonicData: Cycles[], XParamsShort[], YParamsShort[]
        │               (run-length encoded phasor components)
        └── ChannelBaseDataContainer
            └── ChannelSimpleAnalogue32 × 1  — sync/reference channel
```

### Decoding V/I RMS

```
RMS_value = GetDataWithFactor(run, 0) → (X, Y)
magnitude = sqrt(X² + Y²)
V_rms (V)  = magnitude / (MultFactor_V × √2)   # MultFactor_V ≈ 2499.93
I_rms (A)  = magnitude / (MultFactor_I × √2)   # MultFactor_I = 40000
```

### Channel layout (ChannelFormatedDataContainer)

| Index | Channel | MultFactor |
|-------|---------|-----------|
| 0 | V1 | 2499.928 |
| 1 | I1 | 40000 |
| 2 | V2 | 2499.928 |
| 3 | I2 | 40000 |
| 4 | V3 | 2499.928 |
| 5 | I3 | 40000 |
| 6 | VN | 2499.928 |
| 7 | IN | 40000 |
| 8 | F  | 500 |
| 9 | Sync | 100 |
