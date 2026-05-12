# perf — CPU Hardware Counter Profiler

Profiles a NumPy matrix multiply workload using Linux `perf stat`, collecting
hardware performance counters across four matrix sizes.  Run on Ubuntu WSL2
using userspace counters (`:u` suffix) because WSL2 does not expose kernel-mode
PMU access by default.

## Files

| File | Purpose |
|---|---|
| `profile.py` | Runs the workload and collects counters via `perf stat` |
| `visualize.py` | Reads `results.json` and renders `counters_chart.png` |
| `results.json` | Raw counter data (written by `profile.py`) |
| `counters_chart.png` | Grouped bar chart of cache-misses vs cache-references |

## Usage

```bash
python perf/profile.py      # ~4 minutes total (4 × 60 s runs)
python perf/visualize.py
```

---

## What Each Counter Measures

**`instructions`**
The number of machine instructions retired by the CPU. A direct measure of
the computational work actually performed.  Higher is generally better for a
fixed workload — it means the CPU spent more time doing useful work rather
than stalling.

**`cycles`**
CPU clock cycles consumed.  Dividing instructions by cycles gives IPC
(instructions per cycle), a key efficiency metric.  Stalls caused by cache
misses, branch mispredictions, or memory latency all show up as low IPC.

**`cache-misses`**
Last-level cache (LLC / L3) misses — memory accesses that could not be
satisfied by any cache level and required a round-trip to DRAM.  Each miss
costs hundreds of nanoseconds.  This is the single most important counter for
understanding memory-bound workloads.

**`cache-references`**
Total references to the last-level cache.  Together with cache-misses, this
gives the LLC miss rate: `miss rate = cache-misses / cache-references`.  A
high reference count with a low miss count means data is being reused
effectively from cache.

**`context-switches`**
The number of times the OS preempted the process and scheduled something else.
For a CPU-bound workload like matrix multiply, context switches represent
pure overhead — the CPU pipeline is flushed and cache state may be disturbed.
A well-isolated run should have near-zero context switches.

---

## Results

| Matrix Size | cache-misses | cache-references | Miss Rate | Multiplications / 60 s |
|---|---|---|---|---|
| 1024×1024 | 3.9 B | 23.9 B | 16.3 % | 178 |
| 1024×1016 | 3.6 B | 23.2 B | 15.5 % | 174 |
| 1024×1008 | 3.3 B | 23.7 B | 13.9 % | 179 |
| 768×768   | 197 M | 32.9 B |  0.6 % | 578 |

---

## Why 768×768 Has ~20× Fewer Cache Misses

The 768×768 result is the most striking observation in the data.  Despite
completing 3.2× more multiplications, it produces roughly 20× fewer LLC
misses and a miss rate of 0.6 % vs ~16 % for the 1024-wide matrices.  This
is a direct consequence of cache pressure.

**Working set sizes (A + B + result, float64):**

| Matrix Size | Per-matrix | Total (3 matrices) |
|---|---|---|
| 1024×1024 | 8.0 MB | 24.0 MB |
| 1024×1016 | 7.9 MB | 23.8 MB |
| 1024×1008 | 7.9 MB | 23.6 MB |
| 768×768   | 4.5 MB | 13.5 MB |

A typical desktop/laptop L3 cache is 8–32 MB.  For the 1024-wide matrices the
24 MB working set exceeds or saturates L3, so most accesses to matrix B
(which must be traversed column-by-column during the inner product) miss the
cache and go to DRAM.  The CPU ends up spending most of its time waiting for
memory rather than computing.

For 768×768 the 13.5 MB working set fits comfortably within a larger L3.
Once A and B are loaded they remain resident across many iterations of the
60 s loop.  The LLC miss count of 197 M is spread across 578 multiplications
— roughly 340 K misses per multiplication versus ~22 M per multiplication for
1024×1024.  The throughput difference (578 vs 178 multiplications) is the
direct payoff: 768×768 spends its time computing instead of waiting for DRAM.

The cache-references count for 768×768 (32.9 B) is actually *higher* than for
the 1024-wide cases (~23 B), which confirms the picture: the 768×768 run
accesses the LLC more often precisely because it hits the cache successfully
and reuses cached data across many more multiplications.

---

## Alignment Effects: 1024×1024 vs 1024×1016 vs 1024×1008

The three 1024-row matrices show a clear downward trend in cache misses
(3.9 B → 3.6 B → 3.3 B) as the column count steps away from 1024.  This is
a classic cache-set conflict effect.

**Row stride in bytes:**

| Columns | Bytes per row | Cache lines per row (64 B) |
|---|---|---|
| 1024 | 8,192 | 128 (power of 2) |
| 1016 | 8,128 | 127 |
| 1008 | 8,064 | 126 |

A set-associative L2/L3 cache maps addresses to sets using low-order address
bits.  When the row stride is an exact power-of-two multiple of the cache-line
size — as it is for 1024 columns — consecutive rows of the matrix map to
*exactly the same* cache sets.  With a direct-mapped or low-associativity
cache this causes systematic evictions: loading row *i+1* of matrix B kicks
out the line just loaded for row *i*, a pattern called cache thrashing or
cache-set aliasing.

Non-power-of-2 strides (1016 × 8 = 8,128 bytes; 1008 × 8 = 8,064 bytes)
shift successive rows to *different* cache sets, spreading the footprint more
evenly and reducing eviction conflicts.  The improvement grows as the column
count moves further from 1024: 1016 saves ~300 M misses over 1024×1024, and
1008 saves ~600 M misses.  This is why numerical libraries and GPU kernels
often deliberately pad array dimensions to non-power-of-2 values.

---

## Environment

- OS: Ubuntu 24.04 on WSL2 (Windows 11)
- Counters collected with `perf stat -e instructions:u,cycles:u,cache-misses:u,cache-references:u,context-switches:u`
- The `:u` modifier restricts counting to userspace; WSL2 does not grant
  access to kernel-mode PMU events without additional kernel configuration
- Each matrix size runs for 60 seconds to average out OS scheduling noise
- NumPy matrix multiply dispatches to the system BLAS (OpenBLAS on Ubuntu),
  which uses architecture-specific tiling and SIMD instructions internally
