#!/usr/bin/env python3
"""
Visualize perf stat results from results.json.

Generates a grouped bar chart comparing cache-misses and cache-references
across matrix sizes, saved to perf/counters_chart.png.
"""

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

RESULTS_FILE = Path(__file__).parent / "results.json"
OUTPUT_FILE = Path(__file__).parent / "counters_chart.png"

COUNTERS = ["cache-misses", "cache-references"]
COLORS = ["#d62728", "#1f77b4"]  # red, blue


def load_results() -> list[dict]:
    if not RESULTS_FILE.exists():
        sys.exit(f"ERROR: {RESULTS_FILE} not found. Run profile.py first.")
    with open(RESULTS_FILE) as f:
        data = json.load(f)
    if not data:
        sys.exit("ERROR: results.json is empty.")
    return data


def main() -> None:
    results = load_results()

    labels = [r["matrix_size"] for r in results]
    values = {c: [r.get(c) for r in results] for c in COUNTERS}

    n_groups = len(labels)
    n_bars = len(COUNTERS)
    bar_width = 0.35
    x = np.arange(n_groups)

    fig, ax = plt.subplots(figsize=(9, 5))

    for i, (counter, color) in enumerate(zip(COUNTERS, COLORS)):
        offsets = x + (i - (n_bars - 1) / 2) * bar_width
        vals = [v if v is not None else 0 for v in values[counter]]
        bars = ax.bar(offsets, vals, bar_width, label=counter, color=color, alpha=0.85)

        # Label each bar with the raw count
        for bar, v in zip(bars, values[counter]):
            if v is None:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() * 1.15,
                    "N/A",
                    ha="center", va="bottom", fontsize=7, color="gray",
                )
            else:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() * 1.15,
                    f"{v:,}",
                    ha="center", va="bottom", fontsize=7, rotation=30,
                )

    ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_xlabel("Matrix Size", fontsize=11)
    ax.set_ylabel("Event Count (log scale)", fontsize=11)
    ax.set_title("Cache Misses vs Cache References by Matrix Size\n(perf stat, 60 s workload per size)", fontsize=12)
    ax.legend(fontsize=10)
    ax.yaxis.grid(True, which="both", linestyle="--", linewidth=0.5, alpha=0.7)
    ax.set_axisbelow(True)

    fig.tight_layout()
    fig.savefig(OUTPUT_FILE, dpi=150)
    print(f"Chart saved → {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
