#!/usr/bin/env python3
"""
plot_pqzip.py — Generate graphs from Elspec PQZip extracted CSV files.

Usage:
    python plot_pqzip.py vi_waveform.csv [energy.csv] [--output-dir output]

Generates:
    voltage_waveform.png  — V1/V2/V3 RMS over time
    current_waveform.png  — I1/I2/I3 RMS over time
    energy.png            — Active energy per minute (if energy CSV provided)

Requirements:
    pip install matplotlib
"""

import argparse
import csv
import os
import sys

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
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


def add_minute_lines(ax, t_list):
    max_t = max(t_list) if t_list else 300
    for m in range(60, int(max_t) + 60, 60):
        ax.axvline(m, color='#e0e0e0', lw=0.8, zorder=0)
        ax.text(m, ax.get_ylim()[0], f'{m}s', fontsize=7, color='#aaa',
                ha='center', va='bottom')


def plot_voltage(vi_rows, out_path, title_suffix=''):
    t  = [float(r['time_offset_s']) for r in vi_rows]
    v1 = [float(r['V1_V']) for r in vi_rows]
    v2 = [float(r['V2_V']) for r in vi_rows]
    v3 = [float(r['V3_V']) for r in vi_rows]

    v_avg = sum(v1 + v2 + v3) / len(v1 + v2 + v3)
    nominal = round(v_avg / 10) * 10  # Nearest 10V as rough nominal

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=FIGSIZE)
        ax.plot(t, v1, color='#2196F3', lw=1.5, label='V1')
        ax.plot(t, v2, color='#FF9800', lw=1.5, label='V2')
        ax.plot(t, v3, color='#4CAF50', lw=1.5, label='V3')
        ax.axhline(nominal, color='#ccc', ls='--', lw=1, label=f'{nominal} V nominal')
        ax.set_xlabel('Time (seconds from file start)')
        ax.set_ylabel('Voltage RMS (V)')
        ax.set_title(f'V1 / V2 / V3 RMS — Elspec G4500 BLACKBOX{title_suffix}\n'
                     f'H1 fundamental, sub-second resolution  |  avg {v_avg:.1f} V')
        ax.legend(loc='upper right', fontsize=9)
        ax.grid(True)
        add_minute_lines(ax, t)
        plt.tight_layout()
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
    print(f'  Saved: {out_path}')


def plot_current(vi_rows, out_path, title_suffix=''):
    t  = [float(r['time_offset_s']) for r in vi_rows]
    i1 = [float(r['I1_A']) for r in vi_rows]
    i2 = [float(r['I2_A']) for r in vi_rows]
    i3 = [float(r['I3_A']) for r in vi_rows]

    i_avg = sum(i1) / len(i1)

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=FIGSIZE)
        ax.plot(t, i1, color='#9C27B0', lw=1.5, label='I1')
        ax.plot(t, i2, color='#FF5722', lw=1.5, label='I2')
        ax.plot(t, i3, color='#009688', lw=1.5, label='I3')
        ax.set_xlabel('Time (seconds from file start)')
        ax.set_ylabel('Current RMS (A)')
        ax.set_title(f'I1 / I2 / I3 RMS — Elspec G4500 BLACKBOX{title_suffix}\n'
                     f'H1 fundamental, sub-second resolution  |  avg I1={i_avg:.2f} A')
        ax.legend(loc='upper right', fontsize=9)
        ax.grid(True)
        add_minute_lines(ax, t)
        plt.tight_layout()
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
    print(f'  Saved: {out_path}')


def plot_energy(energy_rows, out_path, title_suffix=''):
    labels = []
    active_in = []
    for r in energy_rows:
        ts = r.get('timestamp_utc', '')
        val = r.get('active_energy_in_Wh', '')
        if ts and val:
            try:
                labels.append(ts[-8:])
                active_in.append(float(val))
            except ValueError:
                pass

    if not active_in:
        print('  No energy data to plot, skipping')
        return

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=FIGSIZE)
        x = list(range(len(labels)))
        bars = ax.bar(x, active_in, color='#42A5F5', edgecolor='#1565C0', lw=0.8)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=30, ha='right', fontsize=9)
        ax.set_xlabel('Interval start time (UTC)')
        ax.set_ylabel('Active Energy In (Wh)')
        ax.set_title(f'Active Energy Import per Minute — Elspec G4500 BLACKBOX{title_suffix}')
        ax.grid(True, axis='y')
        for bar in bars:
            h = bar.get_height()
            if h > 0:
                ax.annotate(f'{h:,.0f}', xy=(bar.get_x() + bar.get_width() / 2, h),
                            xytext=(0, 4), textcoords='offset points',
                            ha='center', fontsize=8)
        plt.tight_layout()
        plt.savefig(out_path, dpi=150, bbox_inches='tight')
        plt.close()
    print(f'  Saved: {out_path}')


def main():
    parser = argparse.ArgumentParser(description='Plot Elspec PQZip extracted data')
    parser.add_argument('vi_csv', help='vi_waveform.csv from extract_vi.ps1')
    parser.add_argument('energy_csv', nargs='?', help='energy.csv from extract_energy.ps1 (optional)')
    parser.add_argument('--output-dir', default='output', help='Directory for output PNGs')
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    # Use filename as chart title suffix
    title = f'\n{os.path.basename(args.vi_csv).replace("_vi_waveform.csv", "")}'

    print(f'Loading V/I data from: {args.vi_csv}')
    vi_rows = load_csv(args.vi_csv)
    print(f'  {len(vi_rows)} data points')

    print('\nGenerating plots...')
    plot_voltage(vi_rows, os.path.join(args.output_dir, 'voltage_waveform.png'), title)
    plot_current(vi_rows, os.path.join(args.output_dir, 'current_waveform.png'), title)

    if args.energy_csv:
        print(f'\nLoading energy data from: {args.energy_csv}')
        energy_rows = load_csv(args.energy_csv)
        print(f'  {len(energy_rows)} intervals')
        plot_energy(energy_rows, os.path.join(args.output_dir, 'energy.png'), title)

    print('\nDone.')


if __name__ == '__main__':
    main()
