# PROMPTS.md — perf/

## Prompt 1 — Generate profile.py

I'm building a CPU hardware counter profiler for a technical exercise. Create a file `perf/profile.py` that:
- Runs a matrix multiply workload using numpy across 4 matrix sizes: 1024x1024, 1024x1016, 1024x1008, and 768x768
- Each run lasts 60 seconds for stable counter readings
- Uses `subprocess` to invoke `perf stat` with these specific counters: instructions, cycles, cache-misses, cache-references, context-switches
- Parses the perf stderr output with regex and prints a clean summary table
- Saves results to `perf/results.json` for later visualization
- The script will be run on Ubuntu (WSL2).
- Use `tabulate` for the summary table output.

## Prompt 2 — Fix N/A hardware counters (WSL2 :u suffix)

The script ran but all hardware counters show N/A. This is because Ubuntu WSL2 only exposes userspace perf events with a `:u` suffix (e.g. `instructions:u`, `cycles:u`). Update `perf/profile.py` to:
- Change the `PERF_EVENTS` list to use the `:u` suffix variants: `instructions:u`, `cycles:u`, `cache-misses:u`, `cache-references:u`, `context-switches:u`
- Update the parser so it strips the `:u` suffix when storing keys, so the output table headers stay clean (e.g. just `instructions`, not `instructions:u`)

## Prompt 3 — Fix regex not matching perf output format

The perf output format is different than expected. The raw output looks like this:
```
         290229075      instructions:u
         273939836      cycles:u
           1961954      cache-misses:u
           9176675      cache-references:u
                 0      context-switches:u
```
The parser regex in `profile.py` is not matching these lines. Fix the `parse_perf_stderr` function so it correctly parses this format — numbers with no commas, followed by the event name with `:u` suffix. Strip the `:u` suffix when storing the key so table headers stay clean.
