# elspec-pqzip

Python + PowerShell tools to decode **Elspec G4500 BLACKBOX PQZip files** and generate graphs.

## What's in a BLACKBOX PQZip file?

| Data | Resolution | Access method |
|------|-----------|--------------|
| Active / reactive / apparent energy | 1 minute | `extract_energy.ps1` |
| V1, V2, V3 RMS voltage | ~50 Hz (per power cycle) | `extract_vi.ps1` |
| I1, I2, I3 RMS current | ~50 Hz (per power cycle) | `extract_vi.ps1` |
| Grid frequency | 1 minute (from cycle counts) | `extract_vi.ps1` |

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
- `output/energy.png` — Active energy per minute

### 4. One-shot pipeline

```powershell
pwsh -File run_all.ps1 -InputFile "FF_38203C_20260506_050000_012_300_1.PQZip"
```

---

## Data format internals

### File structure

```
PQZip file (binary, .PQZip)
├── FileHeaderRecord          — device ID, site name, timestamps
├── BaseConfigurationRecord   — 243 device configuration parameters
├── EventsRecord × 5          — power quality events
├── BaseDataRecord × 11       — 1-minute energy summaries (5 channels each)
└── BasePQZRecord             — main binary record
    └── ChunkData × 6         — one chunk per minute (+ small partial at end)
        ├── NumOfCycles        — ~3,000 cycles/minute at 50 Hz
        ├── ChannelFormatedDataContainer
        │   └── ChannelHarmonicsAverageXYFormatedData × 9
        │       └── _harmonics dict: H0, H1, H4, H5, H6, H7, H9, H13, H15
        │           └── HarmonicData
        │               ├── Cycles[]       — run-length counts
        │               ├── XParamsShort[] — real (cosine) component
        │               └── YParamsShort[] — imaginary (sine) component
        └── ChannelBaseDataContainer
            └── ChannelSimpleAnalogue32 × 1  — sync / frequency reference channel
```

### Compression scheme

The V/I data is **not** DCT or wavelet compressed. Elspec uses a custom scheme built around the fact that grid voltage and current are sinusoidal:

#### 1. Per-cycle phasor decomposition

Rather than storing raw sample values, each power cycle is reduced to its **H1 fundamental phasor** — a complex number (X + jY) representing the amplitude and phase of the 50 Hz component. This is effectively a single-bin DFT per cycle.

For a stable grid signal, the phasor magnitude `sqrt(X² + Y²)` is nearly constant cycle-to-cycle (it IS the RMS amplitude). The phase rotates continuously but that carries no power-quality information. So consecutive cycles will have almost identical magnitudes — which the next stage exploits.

#### 2. Scalar quantisation

The phasor components are stored as **signed 16-bit integers** scaled by a per-channel `CyclleFactor` (a power of 2). For example, `CyclleFactor = 5` means values are stored divided by 2⁵ = 32, sacrificing ~5 bits of precision to keep everything in 16-bit range. This gives roughly 10–11 bits of effective resolution per component.

#### 3. Run-length encoding (RLE)

Because a stable grid produces near-identical phasor values cycle after cycle, consecutive cycles with the **same quantised value** are collapsed into a single `{count, X, Y}` triplet. This is where most of the compression comes from:

- Stable voltage/current → long runs → high compression
- Voltage sag, swell, or transient → short runs → fine time resolution near events

In the sample file (stable conditions), 2,999 cycles per minute compress down to ~460 RLE entries — roughly a **6.5× compression ratio** from this step alone.

#### 4. Container-level compression

The entire PQZip file uses **LZO compression** on the binary payload, giving an additional layer on top of the RLE-encoded data.

#### Summary

| Step | Technique | Ratio |
|------|-----------|-------|
| Signal representation | Per-cycle H1 phasor (X, Y) | Reduces 256 samples/cycle → 2 values |
| Quantisation | 16-bit with right-shift factor | ~10–11 bits effective resolution |
| Time compression | Run-length encoding | ~6.5× for stable conditions |
| Container | LZO | Additional ~1.5–2× |

#### Effective resolution

The effective output resolution of ~8 samples/second in stable conditions is an artefact of the RLE, **not** a hardware limitation. The underlying data is at full 50 Hz (one phasor per power cycle). Near a power quality event — a voltage dip, harmonic injection, or load step — the run-lengths shorten and the time resolution automatically increases toward the full 50 Hz. In the worst case (every cycle is unique), you get one data point every 20 ms.

### Decoding V/I RMS

```
# Get phasor components for a given run index
H1.GetDataWithFactor(run_index, 0) → (X, Y)

# Compute RMS amplitude
magnitude = sqrt(X² + Y²)

# Scale to engineering units
V_rms (V)  = magnitude / (MultFactor_V × √2)   # MultFactor_V ≈ 2499.93
I_rms (A)  = magnitude / (MultFactor_I × √2)   # MultFactor_I = 40000
```

### Channel layout (ChannelFormatedDataContainer)

| Index | Channel | MultFactor | Nominal |
|-------|---------|-----------|---------|
| 0 | V1 | 2499.928 | 250 V phase-neutral |
| 1 | I1 | 40000 | 4000 A CT primary |
| 2 | V2 | 2499.928 | 250 V phase-neutral |
| 3 | I2 | 40000 | 4000 A CT primary |
| 4 | V3 | 2499.928 | 250 V phase-neutral |
| 5 | I3 | 40000 | 4000 A CT primary |
| 6 | VN | 2499.928 | Neutral voltage |
| 7 | IN | 40000 | Neutral current |
| 8 | F  | 500 | Frequency channel |
| 9 | Sync | 100 | Internal sync reference |

### Harmonics

Each channel stores averaged harmonic spectra (H0, H1, H4, H5, H6, H7, H9, H13, H15) per minute. These represent the average amplitude of each harmonic component over the chunk duration — useful for THD analysis but averaged, not per-cycle. The H1 entry is the one used for the per-cycle waveform extraction described above.
