#!/usr/bin/env python3
"""
Minimal LangGraph performance analyst agent.

Graph:  START → extract_metrics → summarize_bottleneck → END

State fields:
  raw_perf_output  – raw perf stat text (input)
  metrics          – structured counter dict (populated by node 1)
  summary          – plain-English bottleneck analysis (populated by node 2)
"""

import re
from typing import TypedDict

import os

from groq import Groq
from langgraph.graph import END, START, StateGraph

# ---------------------------------------------------------------------------
# State schema
# ---------------------------------------------------------------------------


class PerfState(TypedDict):
    raw_perf_output: str
    metrics: dict
    summary: str


# ---------------------------------------------------------------------------
# Sample input (hardcoded for end-to-end execution without live profiling)
# ---------------------------------------------------------------------------

SAMPLE_PERF_OUTPUT = """\
 290229075      instructions:u
 273939836      cycles:u
   1961954      cache-misses:u
   9176675      cache-references:u
         0      context-switches:u
"""

# ---------------------------------------------------------------------------
# Node 1 — extract_metrics
# ---------------------------------------------------------------------------

_COUNTER_RE = re.compile(
    r"^\s*([\d,]+)\s+([\w:.\-]+)",
    re.MULTILINE,
)


def extract_metrics(state: PerfState) -> dict:
    """Parse raw perf stat text into a structured metrics dict."""
    metrics = {}
    for m in _COUNTER_RE.finditer(state["raw_perf_output"]):
        raw_value, event = m.group(1), m.group(2)
        key = event.split(":")[0]   # strip :u modifier → clean key
        metrics[key] = int(raw_value.replace(",", ""))
    return {"metrics": metrics}


# ---------------------------------------------------------------------------
# Node 2 — summarize_bottleneck
# ---------------------------------------------------------------------------


def _fmt(v) -> str:
    return f"{v:,}" if isinstance(v, int) else str(v)


def summarize_bottleneck(state: PerfState) -> dict:
    """Call Groq to produce a plain-English bottleneck summary."""
    m = state["metrics"]

    ipc = (
        f"{m['instructions'] / m['cycles']:.3f}"
        if m.get("instructions") and m.get("cycles")
        else "N/A"
    )
    miss_rate = (
        f"{m['cache-misses'] / m['cache-references']:.1%}"
        if m.get("cache-references")
        else "N/A"
    )

    prompt = (
        "You are a CPU performance analyst. Given the following hardware counter "
        "readings from a single 60-second matrix-multiply workload, write one concise "
        "paragraph identifying the primary performance bottleneck and explaining what "
        "the counters reveal about the workload's behavior.\n\n"
        f"instructions:      {_fmt(m.get('instructions', 'N/A'))}\n"
        f"cycles:            {_fmt(m.get('cycles', 'N/A'))}\n"
        f"IPC:               {ipc}\n"
        f"cache-misses:      {_fmt(m.get('cache-misses', 'N/A'))}\n"
        f"cache-references:  {_fmt(m.get('cache-references', 'N/A'))}\n"
        f"LLC miss rate:     {miss_rate}\n"
        f"context-switches:  {_fmt(m.get('context-switches', 'N/A'))}\n"
    )

    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        max_tokens=256,
        messages=[{"role": "user", "content": prompt}],
    )
    return {"summary": response.choices[0].message.content}


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------


def build_graph():
    graph = StateGraph(PerfState)
    graph.add_node("extract_metrics", extract_metrics)
    graph.add_node("summarize_bottleneck", summarize_bottleneck)
    graph.add_edge(START, "extract_metrics")
    graph.add_edge("extract_metrics", "summarize_bottleneck")
    graph.add_edge("summarize_bottleneck", END)
    return graph.compile()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    app = build_graph()

    result = app.invoke({
        "raw_perf_output": SAMPLE_PERF_OUTPUT,
        "metrics": {},
        "summary": "",
    })

    print("Extracted metrics:")
    for k, v in result["metrics"].items():
        print(f"  {k}: {_fmt(v)}")

    print("\nBottleneck summary:")
    print(result["summary"])


if __name__ == "__main__":
    main()
