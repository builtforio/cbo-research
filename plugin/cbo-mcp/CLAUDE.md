# CBO Research Plugin

This directory contains the CBO (Chief Business Officer) Research MCP server. It gives Claude deep market research and business analysis capabilities that persist across sessions.

## What This Does

Provides 7 tools for business concept analysis, research, and strategy:

| Tool | Use When |
|---|---|
| `run_cbo_analysis` | Full pipeline — research + financial model + report |
| `run_market_research` | Research brief only, no report |
| `generate_cbo_report` | Generate report from existing brief |
| `suggest_concepts` | Founder wants idea suggestions |
| `enhance_concept` | Make an existing concept stronger |
| `voice_of_reason` | Standalone reality check / stress test |
| `list_research_outputs` | See all saved briefs and reports |
| `compare_concepts` | Side-by-side comparison of 2–4 concepts |

## Output Files

All outputs are saved to:
- `output/briefs/` — JSON research briefs (timestamped)
- `output/reports/` — Full .md reports (timestamped)

Always check `list_research_outputs` before re-running research — existing briefs can be reused.

## Personas & Quality Standards

- No fabricated statistics — label all estimates clearly
- Lead every section with the most important point
- Tables over prose for structured data
- Opinionated verdicts — take a position, don't hedge
- Balance: build the case AND stress-test it equally

## Prompts

Core prompt files are in `prompts/`:
- `cbo_system.md` — master CBO persona
- `research_agent.md` — research layer instructions
- `voice_of_reason.md` — skeptic/reality-check instructions
