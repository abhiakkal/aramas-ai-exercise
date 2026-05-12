# Prompts Used to Build This Project

## Prompt 1 — Generate agent.py

> Create a file agents/agent.py — a minimal LangGraph agent that acts as a performance analyst with a StateGraph with exactly two nodes: Node 1 (extract_metrics) takes a raw perf stat output string and extracts key metrics into structured state fields. Node 2 (summarize_bottleneck) takes the extracted metrics and calls an LLM to generate a one-paragraph plain-English bottleneck summary. State schema uses TypedDict with fields: raw_perf_output, metrics, and summary. Use a hardcoded sample perf input so it runs end-to-end without live profiling.

## Prompt 2 — Swap to Groq backend

> Update agents/agent.py to use Groq instead of Anthropic as the LLM backend. Use model llama-3.3-70b-versatile. Read the API key from GROQ_API_KEY environment variable. Keep same two nodes, same state schema, same logic.
