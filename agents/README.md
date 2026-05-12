# agents — LangGraph Performance Analyst

A minimal two-node LangGraph agent that parses raw `perf stat` output and
produces a plain-English bottleneck analysis using Claude.

## Graph Structure

```
START → extract_metrics → summarize_bottleneck → END
```

Data flows in one direction through the state.  Each node reads what it needs
and writes exactly one field back.

### Node 1 — `extract_metrics`

**Reads:** `raw_perf_output`
**Writes:** `metrics`

Scans the raw `perf stat` text with a regex, strips the `:u` userspace
modifier from each event name, and stores counter values as plain integers in
a dict.  No external calls; purely deterministic.

### Node 2 — `summarize_bottleneck`

**Reads:** `metrics`
**Writes:** `summary`

Derives two secondary values from the parsed counters — IPC
(`instructions / cycles`) and LLC miss rate (`cache-misses / cache-references`)
— then calls `claude-sonnet-4-20250514` via the Anthropic Python SDK.  The
model returns a one-paragraph plain-English analysis identifying the primary
performance bottleneck.

## State Schema

```python
class PerfState(TypedDict):
    raw_perf_output: str   # raw text from perf stat stderr (input)
    metrics: dict          # parsed counter values  (written by extract_metrics)
    summary: str           # Claude's bottleneck analysis (written by summarize_bottleneck)
```

Each field is written exactly once and by exactly one node, keeping the data
flow unambiguous.

## Running

```bash
export ANTHROPIC_API_KEY=sk-...
python agents/agent.py
```

The script runs end-to-end using a hardcoded sample perf output — no live
profiling required.  Expected output:

```
Extracted metrics:
  instructions: 290,229,075
  cycles: 273,939,836
  cache-misses: 1,961,954
  cache-references: 9,176,675
  context-switches: 0

Bottleneck summary:
<one paragraph from Claude identifying the bottleneck>
```

## Dependencies

```
anthropic
langgraph
```
