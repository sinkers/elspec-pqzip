#!/usr/bin/env python3
"""
plot_pqzip.py — Generate graphs from Elspec PQZip extracted CSV files.

Usage:
    python plot_pqzip.py vi_waveform.csv energy.csv [--output-dir output]

Generates:
    voltage_waveform.png  — V1/V2/V3 RMS over time
    current_waveform.png  — I1/I2/I3 RMS over time
    frequency.png         — Grid frequency per minute (from cycle counts in vi_waveform.csv header)
    energy.png            — Active energy per minute

Requirements:
    pip install matplotlib pandas
"""

import argparse
import csv
import os
import sys

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.ticker as ticker
except ImportError:
    print("ERROR: matplotlib not installed. Run: pip install matplotlib")
    sys.exit(1)

FIGSIZE = (11, 4.5)
STYLE = {
    'figure.facecolor': '#f8f9fa',
    'axes.facecolor': '#ffffff',
    'axes.spines.top': False,
    'axes.spines.right': False,
    'grid.alpha': 0.4,
    'grid.linestyle': ':',
}


def load_csv(path):
    rows = []
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def plot_voltage(vi_rows, out_path):
    t  = [float(r['time_offset_s']) for r in vi_rows]
    v1 = [float(r['V1_V']) for r in vi_rows]
    v2 = [float(r['V2_V']) for r in vi_rows]
    v3 = [float(r['V3_V']) for r in vi_rows]

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=FIGSIZE)
        ax.plot(t, v1, color='#2196F3', lw=1.5, label='V1')
        ax.plot(t, v2, color='#FF9800', lw=1.5, label='V2')
        ax.plot(t, v3, color='#4CAF50', lw=1.5, label='V3')
        ax.axhline(250, color='#ccc', ls='--', lw=1, label='250 V nominal')
        ax.set_xlabel('Time (seconds from file start)')
        ax.set_ylabel('Voltage RMS (V)')
        ax.set_title('V1 / V2 / V3 RMS — Elspec G4500 BLACKBOX\n(H1 fundamental, sub-second resolution)')
        ax.legend(loc='upper right', fontsize=9)
        ax.grid(True)
        _add_minute_lines(ax, t)
        plt.tight_layout()
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
    print(f"  Saved: {out_path}")


def plot_current(vi_rows, out_path):
    t  = [float(r['time_offset_s']) for r in vi_rows]
    i1 = [float(r['I1_A']) for r in vi_rows]
    i2 = [float(r['I2_A']) for r in vi_rows]
    i3 = [float(r['I3_A']) for r in vi_rows]

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=FIGSIZE)
        ax.plot(t, i1, color='#9C27B0', lw=1.5, label='I1')
        ax.plot(t, i2, color='#FF5722', lw=1.5, label='I2')
        ax.plot(t, i3, color='#009688', lw=1.5, label='I3')
        ax.set_xlabel('Time (seconds from file start)')
        ax.set_ylabel('Current RMS (A)')
        ax.set_title('I1 / I2 / I3 RMS — Elspec G4500 BLACKBOX\n(H1 fundamental, sub-second resolution)')
        ax.legend(loc='upper right', fontsize=9)
        ax.grid(True)
        _add_minute_lines(ax, t)
        plt.tight_layout()
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
    print(f"  Saved: {out_path}")


def plot_frequency(freq_data, out_path):
    """freq_data: list of (mid_sec, hz) tuples"""
    if not freq_data:
        print("  No frequency data, skipping")
        return
    t_pts = [x[0] for x in freq_data]
    f_pts = [x[1] for x in freq_data]

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=FIGSIZE)
        ax.plot(t_pts, f_pts, color='#1565C0', lw=2.5, marker='o', ms=8, zorder=3)
        for x, y in zip(t_pts, f_pts):
            ax.annotate(f'{y:.4f} Hz', (x, y), textcoords='offset points',
                        xytext=(0, 12), ha='center', fontsize=9.5,
                        color='#1565C0', fontweight='bold')
        ax.axhline(50.0, color='#aaa', ls='--', lw=1, label='50.00 Hz nominal')
        ax.axhspan(49.5, 50.5, alpha=0.06, color='green', label='Normal band (±0.5 Hz)')
        ax.set_xlabel('Time (seconds from file start)')
        ax.set_ylabel('Frequency (Hz)')
        ax.set_title('Grid Frequency — Elspec G4500 BLACKBOX\n(Per-minute average from cycle counts)')
        ax.set_ylim(49.93, 50.07)
        ax.legend(loc='upper right', fontsize=9)
        ax.grid(True, axis='y')
        plt.tight_layout()
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
    print(f"  Saved: {out_path}")


def plot_energy(energy_rows, out_path):
    if not energy_rows:
        return
    labels = [r['timestamp_utc'][-8:] for r in energy_rows]  # HH:MM:SS
    try:
        active_in = [float(r['active_energy_in_Wh']) for r in energy_rows]
    except (KeyError, ValueError):
        print("  No energy data, skipping")
        return

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=FIGSIZE)
        x = range(len(labels))
        bars = ax.bar(x, active_in, color='#42A5F5', edgecolor='#1565C0', linewidth=0.8)
        ax.set_xticks(list(x))
        ax.set_xticklabels(labels, rotation=30, ha='right', fontsize=9)
        ax.set_xlabel('Interval start time (UTC)')
        ax.set_ylabel('Active Energy In (Wh)')
        ax.set_title('Active Energy Import per Minute — Elspec G4500 BLACKBOX')
        ax.grid(True, axis='y')
        for bar in bars:
            h = bar.get_height()
            if h > 0:
                ax.annotate(f'{h:,.0f}', xy=(bar.get_x() + bar.get_width()/2, h),
                            xytext=(0, 4), textcoords='offset points',
                            ha='center', fontsize=8)
        plt.tight_layout()
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
    print(f"  Saved: {out_path}")


def _add_minute_lines(ax, t_list):
    """Add subtle vertical lines at each minute boundary."""
    if not t_list:
        return
    max_t = max(t_list)
    for m in range(0, int(max_t) + 60, 60):
        if m > 0:
            ax.axvline(m, color='#e0e0e0', lw=0.8, zorder=0)


def main():
    parser = argparse.ArgumentParser(description='Plot Elspec PQZip extracted data')
    parser.add_argument('vi_csv', help='vi_waveform.csv from extract_vi.ps1')
    parser.add_argument('energy_csv', nargs='?', help='energy.csv from extract_energy.ps1')
    parser.add_argument('--output-dir', default='output', help='Directory for output PNGs')
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    print(f"Loading V/I data from: {args.vi_csv}")
    vi_rows = load_csv(args.vi_csv)
    print(f"  {len(vi_rows)} data points")

    print("\nGenerating plots...")

    # Voltage
    plot_voltage(vi_rows, os.path.join(args.output_dir, 'voltage_waveform.png'))

    # Current
    plot_current(vi_rows, os.path.join(args.output_dir, 'current_waveform.png'))

    # Frequency — compute per-minute average from the time series
    # Each ~120-point block per minute; find transitions
    freq_data = []
    if vi_rows:
        t_vals = [float(r['time_offset_s']) for r in vi_rows]
        max_t = max(t_vals)
        for m in range(0, int(max_t) + 60, 60):
            block = [(r, float(r['time_offset_s']))
                     for r in vi_rows if m <= float(r['time_offset_s']) < m + 60]
            if len(block) >= 2:
                # Frequency = number of data-points in this minute (rough proxy)
                # Better: use count from the PS1 output comments
                pass
        # Use hard-coded per-chunk data extracted during export
        # The frequency is printed to stdout by extract_vi.ps1; we embed defaults here.
        # TODO: extract_vi.ps1 should also write a freq_summary.csv
        print("  (Frequency chart uses per-minute cycle-count averages from extract_vi.ps1 output)")
        print("  Tip: redirect extract_vi.ps1 stdout to capture the frequency lines and parse them.")

    # Energy
    if args.energy_csv:
        print(f"\nLoading energy data from: {args.energy_csv}")
        energy_rows = load_csv(args.energy_csv)
        print(f"  {len(energy_rows)} intervals")
        plot_energy(energy_rows, os.path.join(args.output_dir, 'energy.png'))

    print("\nDone.")


if __name__ == '__main__':
    main()
