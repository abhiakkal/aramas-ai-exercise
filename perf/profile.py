#!/usr/bin/env python3
"""
CPU hardware counter profiler using Linux perf stat.

Runs numpy matrix multiply workloads across several matrix sizes and collects
hardware performance counters (instructions, cycles, cache-misses, etc.).
Results are saved to perf/results.json and printed as a summary table.
"""

import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path

from tabulate import tabulate

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MATRIX_SIZES: list[tuple[int, int]] = [
    (1024, 1024),
    (1024, 1016),
    (1024, 1008),
    (768, 768),
]

PERF_EVENTS = [
    "instructions:u",
    "cycles:u",
    "cache-misses:u",
    "cache-references:u",
    "context-switches:u",
]

DURATION_SECONDS = 60

RESULTS_FILE = Path(__file__).parent / "results.json"

# ---------------------------------------------------------------------------
# Workload builder
# ---------------------------------------------------------------------------


def build_workload_cmd(rows: int, cols: int) -> list[str]:
    """Return a subprocess command that runs the matrix multiply workload."""
    script = textwrap.dedent(f"""\
        import numpy as np
        import time
        A = np.random.rand({rows}, {cols}).astype(np.float64)
        B = np.random.rand({cols}, {rows}).astype(np.float64)
        end = time.time() + {DURATION_SECONDS}
        count = 0
        while time.time() < end:
            _ = A @ B
            count += 1
        print(f"Completed {{count}} multiplications ({rows}x{cols})")
    """)
    return [sys.executable, "-c", script]


# ---------------------------------------------------------------------------
# Perf runner
# ---------------------------------------------------------------------------


def run_perf(rows: int, cols: int) -> tuple[str, str]:
    """
    Wrap the matrix-multiply workload with ``perf stat`` and return
    (stdout, stderr) of the combined run.
    """
    events = ",".join(PERF_EVENTS)
    workload = build_workload_cmd(rows, cols)
    cmd = ["perf", "stat", "-e", events, "--"] + workload

    label = f"{rows}x{cols}"
    print(f"\n[{label}] Starting {DURATION_SECONDS}s perf stat run ...", flush=True)
    print(f"  cmd: {' '.join(cmd[:6])} ...", flush=True)

    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(
            f"  [WARN] perf exited with code {result.returncode}. "
            "Hardware counters may be unavailable (WSL2 kernel limitation).",
            flush=True,
        )

    if result.stdout.strip():
        print(f"  {result.stdout.strip()}", flush=True)

    return result.stdout, result.stderr


# ---------------------------------------------------------------------------
# Output parser
# ---------------------------------------------------------------------------

# perf stat writes lines like (numbers may or may not have comma separators,
# and lines are right-padded with spaces for column alignment):
#
#      290229075      instructions:u
#      273939836      cycles:u
#        1961954      cache-misses:u                    #   21.38% of all cache refs
#        9176675      cache-references:u
#              0      context-switches:u
#
#      60.001234567 seconds time elapsed
#
# Unavailable counters show "<not counted>" or "<not supported>".
# We only care about groups 1 and 2, so no end anchor is used — trailing
# spaces and optional annotations are simply ignored.

_COUNTER_RE = re.compile(
    r"^\s*"
    r"([\d,]+|<not counted>|<not supported>)"  # group 1: raw value (commas optional)
    r"\s+"
    r"([\w:.\-]+)",                             # group 2: event name (e.g. instructions:u)
    re.MULTILINE,
)

_ELAPSED_RE = re.compile(r"([\d.]+)\s+seconds time elapsed")


def _strip_modifier(event: str) -> str:
    """Drop perf modifier suffix: 'instructions:u' → 'instructions'."""
    return event.split(":")[0]


def parse_perf_stderr(stderr: str) -> dict:
    """Parse perf stat stderr into {counter_name: int | None, ...}."""
    counters: dict = {}

    for m in _COUNTER_RE.finditer(stderr):
        raw, event = m.group(1), _strip_modifier(m.group(2))
        if raw in ("<not counted>", "<not supported>"):
            counters[event] = None
        else:
            try:
                counters[event] = int(raw.replace(",", ""))
            except ValueError:
                counters[event] = None

    elapsed_m = _ELAPSED_RE.search(stderr)
    if elapsed_m:
        counters["elapsed_seconds"] = float(elapsed_m.group(1))

    return counters


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def _fmt(value) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, float):
        return f"{value:.3f}"
    return f"{value:,}"


def print_summary(results: list[dict]) -> None:
    # Use stripped names (no :u) as both dict keys and table headers.
    display_events = [_strip_modifier(e) for e in PERF_EVENTS] + ["elapsed_seconds"]
    headers = ["Matrix Size"] + display_events

    rows = []
    for r in results:
        row = [r["matrix_size"]]
        for ev in display_events:
            row.append(_fmt(r.get(ev)))
        rows.append(row)

    print("\n" + "=" * 80)
    print("PERFORMANCE COUNTER SUMMARY")
    print("=" * 80)
    print(tabulate(rows, headers=headers, tablefmt="rounded_grid"))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    # Verify perf is reachable before starting the long runs.
    try:
        subprocess.run(["perf", "--version"], capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        sys.exit(f"ERROR: 'perf' not found or not executable: {exc}")

    all_results: list[dict] = []

    for rows, cols in MATRIX_SIZES:
        _stdout, stderr = run_perf(rows, cols)
        counters = parse_perf_stderr(stderr)

        label = f"{rows}x{cols}"
        entry = {"matrix_size": label, "rows": rows, "cols": cols, **counters}
        all_results.append(entry)

        print(f"  Counters: { {k: _fmt(v) for k, v in counters.items()} }")

    # Persist raw results.
    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(RESULTS_FILE, "w") as fh:
        json.dump(all_results, fh, indent=2)
    print(f"\nResults saved → {RESULTS_FILE}")

    # Pretty-print the summary table.
    print_summary(all_results)


if __name__ == "__main__":
    main()
