#!/usr/bin/env python3
"""
CBO Research MCP Server
Exposes deep market research and business analysis tools to Claude Code and Claude Desktop.
No API key required — runs under your existing Claude Pro subscription via the MCP protocol.
"""

import asyncio
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import mcp.server.stdio
import mcp.types as types
from mcp.server import NotificationOptions, Server
from mcp.server.models import InitializationOptions

# ── Paths ────────────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).parent
PROMPTS_DIR = BASE_DIR / "prompts"
OUTPUT_DIR = BASE_DIR / "output"
BRIEFS_DIR = OUTPUT_DIR / "briefs"
REPORTS_DIR = OUTPUT_DIR / "reports"

for d in [BRIEFS_DIR, REPORTS_DIR]:
    d.mkdir(parents=True, exist_ok=True)


# ── Helpers ──────────────────────────────────────────────────────────────────

def load_prompt(name: str) -> str:
    path = PROMPTS_DIR / f"{name}.md"
    return path.read_text() if path.exists() else ""


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def save_brief(concept: str, data: dict) -> Path:
    filename = BRIEFS_DIR / f"{timestamp()}-{slug(concept)}.json"
    filename.write_text(json.dumps(data, indent=2))
    return filename


def save_report(concept: str, content: str) -> Path:
    filename = REPORTS_DIR / f"{timestamp()}-{slug(concept)}.md"
    filename.write_text(content)
    return filename


def list_briefs() -> list[dict]:
    briefs = []
    for f in sorted(BRIEFS_DIR.glob("*.json"), reverse=True):
        try:
            data = json.loads(f.read_text())
            briefs.append({
                "file": f.name,
                "path": str(f),
                "concept": data.get("concept", "Unknown"),
                "date": data.get("research_date", "Unknown"),
                "model_type": data.get("model_type", "Unknown"),
            })
        except Exception:
            pass
    return briefs


def list_reports() -> list[dict]:
    reports = []
    for f in sorted(REPORTS_DIR.glob("*.md"), reverse=True):
        reports.append({
            "file": f.name,
            "path": str(f),
            "size_kb": round(f.stat().st_size / 1024, 1),
        })
    return reports


# ── Server ───────────────────────────────────────────────────────────────────

server = Server("cbo-research")


@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="run_cbo_analysis",
            description=(
                "Run a full CBO market research and business analysis on a concept. "
                "Executes the complete pipeline: deep research → financial modeling → "
                "competitive intelligence → voice of reason → full report. "
                "Saves brief and report to disk. Use this for a complete analysis."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "concept": {
                        "type": "string",
                        "description": "The business concept to analyze. Be specific — include what it does, who it serves, and how it makes money if known.",
                    },
                    "depth": {
                        "type": "string",
                        "enum": ["quick", "standard", "deep"],
                        "description": "quick=executive summary only, standard=full report, deep=full report + enhanced research + scenario modeling",
                        "default": "standard",
                    },
                    "founder_context": {
                        "type": "string",
                        "description": "Optional: founder background, domain expertise, capital constraints, unfair advantages.",
                    },
                },
                "required": ["concept"],
            },
        ),
        types.Tool(
            name="run_market_research",
            description=(
                "Run deep parallel market research on a concept and save a structured brief. "
                "Does NOT generate a full report — use this when you want the raw intelligence "
                "layer only, or to build a brief you'll feed into report generation separately. "
                "Covers: market sizing, competitive intelligence, customer sentiment, "
                "graveyard check, and macro signals."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "concept": {
                        "type": "string",
                        "description": "The business concept or market to research.",
                    },
                    "layers": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["market_sizing", "competitive", "sentiment", "graveyard", "macro", "all"]},
                        "description": "Which research layers to run. Default: all.",
                        "default": ["all"],
                    },
                },
                "required": ["concept"],
            },
        ),
        types.Tool(
            name="generate_cbo_report",
            description=(
                "Generate a full CBO report from an existing research brief. "
                "Use this to skip re-running research when a brief already exists, "
                "or to regenerate a report with different emphasis."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "brief_path": {
                        "type": "string",
                        "description": "Path to the JSON research brief file. Use list_research_outputs to find available briefs.",
                    },
                    "focus": {
                        "type": "string",
                        "description": "Optional: specific area to emphasize (e.g. 'financial model', 'GTM', 'competitive positioning').",
                    },
                },
                "required": ["brief_path"],
            },
        ),
        types.Tool(
            name="suggest_concepts",
            description=(
                "Generate 3–5 ranked business concept suggestions based on founder background, "
                "interests, and constraints. Runs market research before generating — "
                "not a brainstorm, a researched recommendation. "
                "Use when the founder asks 'what should I build' or wants idea suggestions."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "founder_background": {
                        "type": "string",
                        "description": "Domain expertise, past ventures, skills, network advantages.",
                    },
                    "interests": {
                        "type": "string",
                        "description": "Markets, categories, or problem spaces the founder wants to work in.",
                    },
                    "constraints": {
                        "type": "string",
                        "description": "Capital available, geography, team size, timeline, anything that limits the solution space.",
                    },
                },
                "required": ["founder_background"],
            },
        ),
        types.Tool(
            name="enhance_concept",
            description=(
                "Analyze an existing business concept and generate specific enhancements, "
                "adjacent opportunities, pivot prescriptions, and 'what if' scenarios. "
                "Use when the founder has a concept and wants to make it stronger, "
                "not a full analysis. Faster than run_cbo_analysis."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "concept": {
                        "type": "string",
                        "description": "The business concept to enhance.",
                    },
                    "current_weaknesses": {
                        "type": "string",
                        "description": "Optional: known weaknesses or low-scoring dimensions to focus on.",
                    },
                    "brief_path": {
                        "type": "string",
                        "description": "Optional: path to existing research brief to avoid re-researching.",
                    },
                },
                "required": ["concept"],
            },
        ),
        types.Tool(
            name="voice_of_reason",
            description=(
                "Run the Voice of Reason analysis on a concept or existing report. "
                "Asks the six hard questions a skeptical investor would ask. "
                "Use standalone when you want a reality check without a full report, "
                "or when a concept needs honest stress-testing after initial enthusiasm."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "concept": {
                        "type": "string",
                        "description": "The business concept to stress-test.",
                    },
                    "brief_path": {
                        "type": "string",
                        "description": "Optional: path to existing research brief for grounded analysis.",
                    },
                    "report_path": {
                        "type": "string",
                        "description": "Optional: path to existing full report to critique.",
                    },
                },
                "required": ["concept"],
            },
        ),
        types.Tool(
            name="list_research_outputs",
            description=(
                "List all saved research briefs and reports. "
                "Use to find existing briefs before re-running research, "
                "or to review past analyses."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": ["briefs", "reports", "all"],
                        "default": "all",
                    }
                },
            },
        ),
        types.Tool(
            name="compare_concepts",
            description=(
                "Compare two or more business concepts side by side across all CBO dimensions. "
                "Useful for deciding between competing directions. "
                "Will reuse existing briefs if available, otherwise runs fresh research."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "concepts": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of 2–4 concepts to compare.",
                        "minItems": 2,
                        "maxItems": 4,
                    },
                    "founder_context": {
                        "type": "string",
                        "description": "Optional: founder background to weight founder-fit scoring.",
                    },
                },
                "required": ["concepts"],
            },
        ),
    ]


# ── Tool Handlers ─────────────────────────────────────────────────────────────

def build_research_instructions(concept: str, layers: list[str]) -> str:
    """Build the research instruction block Claude will execute."""
    all_layers = "all" in layers or not layers

    instructions = [
        f"# Research Task: {concept}",
        "",
        load_prompt("research_agent"),
        "",
        "## Execution Instructions",
        "",
        "Run ALL of the following searches. Do not skip any. After all searches are complete,",
        "synthesize findings into a structured JSON brief matching the format in the research agent prompt.",
        "",
        f"Concept to research: **{concept}**",
        "",
    ]

    if all_layers or "market_sizing" in layers:
        instructions += [
            "### Layer 1 — Market Sizing (run all 3 searches)",
            f"1. Search: `{concept} industry market size 2025 2026`",
            f"2. Search: `{concept} market CAGR growth rate forecast`",
            f"3. Search: `number of [target customers for {concept}] United States`",
            "",
        ]

    if all_layers or "competitive" in layers:
        instructions += [
            "### Layer 2 — Competitive Intelligence (run all 3 searches)",
            f"4. Search: `{concept} competitors pricing funding revenue 2024 2025`",
            f"5. Search: `{concept} startup venture capital funding raised 2024 2025`",
            f"6. Search: `{concept} industry acquisition M&A 2023 2024 2025`",
            "",
        ]

    if all_layers or "sentiment" in layers or "graveyard" in layers:
        instructions += [
            "### Layer 3 — Demand, Sentiment & Graveyard (run all 4 searches)",
            f"7. Search: `{concept} reddit complaints problems users`",
            f"8. Search: `[top competitor for {concept}] reviews g2 capterra`",
            f"9. Search: `[top competitor for {concept}] hiring jobs 2025`",
            f"10. Search: `{concept} startup failed shutdown why`",
            "",
        ]

    if all_layers or "macro" in layers:
        instructions += [
            "### Layer 4 — Timing & Macro (run both searches)",
            f"11. Search: `{concept} regulation legislation policy 2024 2025`",
            f"12. Search: `technology trends enabling {concept} 2025`",
            "",
        ]

    instructions += [
        "### After all searches: Synthesize",
        "Compile all findings into a structured JSON brief.",
        "Include all citations. Flag data conflicts. Label all estimates clearly.",
        f"Save the brief to: {BRIEFS_DIR}/{timestamp()}-{slug(concept)}.json",
    ]

    return "\n".join(instructions)


def build_full_report_instructions(concept: str, brief_content: str, depth: str, founder_context: str = "") -> str:
    cbo_system = load_prompt("cbo_system")
    vor_prompt = load_prompt("voice_of_reason")

    depth_note = {
        "quick": "Produce an executive summary only (sections 1 and 11). ~500 words.",
        "standard": "Produce the full 12-section report.",
        "deep": "Produce the full 12-section report. Include extended scenario modeling with 5-year projections. Run additional searches if the brief has gaps.",
    }.get(depth, "Produce the full 12-section report.")

    return f"""
{cbo_system}

## Task: Generate Full CBO Report

{depth_note}

{"## Founder Context" + chr(10) + founder_context if founder_context else ""}

## Research Brief (use this as your primary source — do not re-run research unless gaps exist)

{brief_content}

## Voice of Reason Instructions

{vor_prompt}

## Report Structure

Produce a full .md report with these sections in order:

1. Executive Summary (concept, opportunity, verdict up front, top 3 reasons + risks)
2. Market Landscape (TAM/SAM/SOM both methods, timing assessment, dynamics)
3. Competitive Landscape (competitor matrix with health signals, graveyard check, sentiment mining, attack strategy)
4. Business Model & Revenue Architecture (recommended model, pricing, THREE-SCENARIO revenue model with base/bull/bear, breakeven, sensitivity table)
5. Go-To-Market Strategy (beachhead, channels table, sales motion, milestone roadmap with capital consumed)
6. Founder Fit Assessment (5-dimension scoring table, overall fit verdict)
7. Moat Analysis (8-type scoring table with trajectory, primary moat to build, time to depth)
8. Risk Register (ranked by severity, include platform risk + contrarian risk explicitly)
9. Exit & Liquidity Landscape (comparable transactions, exit scenarios, investor appeal)
10. Voice of Reason (six hard questions answered directly, reality check scorecard, uncomfortable truth)
11. Viability Verdict (5-dimension scoring, overall score, GO/CONDITIONAL GO/NO-GO, The One Thing)
12. Strategic Enhancement Layer (enhancements table, adjacent opportunities, pivot prescriptions if score <6.5, what-if scenarios)

## Output

Write the complete report in markdown. Be direct, opinionated, and specific.
After writing the report, save it to the reports directory and confirm the path.
"""


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict[str, Any]) -> list[types.TextContent]:

    # ── run_cbo_analysis ─────────────────────────────────────────────────────
    if name == "run_cbo_analysis":
        concept = arguments["concept"]
        depth = arguments.get("depth", "standard")
        founder_context = arguments.get("founder_context", "")

        research_instructions = build_research_instructions(concept, ["all"])
        report_instructions = build_full_report_instructions(concept, "{{BRIEF_WILL_BE_INSERTED_AFTER_RESEARCH}}", depth, founder_context)

        return [types.TextContent(
            type="text",
            text=f"""# CBO Analysis Pipeline: {concept}

## Step 1 — Deep Market Research

Execute all 12 searches in the following research protocol. After completing all searches, synthesize into a structured JSON brief and save it to {BRIEFS_DIR}/.

{research_instructions}

---

## Step 2 — Report Generation

After saving the brief, load it and generate the full report using these instructions:

{report_instructions}

Save the final report to {REPORTS_DIR}/{timestamp()}-{slug(concept)}.md

Confirm both file paths when complete.
""",
        )]

    # ── run_market_research ──────────────────────────────────────────────────
    elif name == "run_market_research":
        concept = arguments["concept"]
        layers = arguments.get("layers", ["all"])
        instructions = build_research_instructions(concept, layers)

        return [types.TextContent(
            type="text",
            text=f"""# Market Research Task: {concept}

{instructions}

When complete, confirm the brief file path and provide a summary of key findings.
""",
        )]

    # ── generate_cbo_report ──────────────────────────────────────────────────
    elif name == "generate_cbo_report":
        brief_path = arguments["brief_path"]
        focus = arguments.get("focus", "")

        try:
            brief_content = Path(brief_path).read_text()
            brief_data = json.loads(brief_content)
            concept = brief_data.get("concept", "Unknown concept")
        except Exception as e:
            return [types.TextContent(type="text", text=f"Error reading brief at {brief_path}: {e}")]

        focus_note = f"\n\n**Special focus for this report:** {focus}" if focus else ""
        instructions = build_full_report_instructions(concept, brief_content, "standard")

        return [types.TextContent(
            type="text",
            text=f"""# CBO Report Generation: {concept}
{focus_note}

Using existing research brief: {brief_path}

{instructions}

Save the report to {REPORTS_DIR}/{timestamp()}-{slug(concept)}.md and confirm the path.
""",
        )]

    # ── suggest_concepts ─────────────────────────────────────────────────────
    elif name == "suggest_concepts":
        background = arguments["founder_background"]
        interests = arguments.get("interests", "")
        constraints = arguments.get("constraints", "")
        cbo_system = load_prompt("cbo_system")

        return [types.TextContent(
            type="text",
            text=f"""# Concept Generation Task

{cbo_system}

## Founder Profile
- **Background:** {background}
- **Interests:** {interests or "Not specified"}
- **Constraints:** {constraints or "Not specified"}

## Research Before Generating

Before suggesting concepts, run 3–4 targeted searches to ground suggestions in real market data:

1. Search for underserved niches in markets matching the founder's interests
2. Search for recent funding in adjacent spaces (signals investor appetite + validation)
3. Search for emerging opportunities created by recent regulatory or technology shifts
4. Search for businesses the founder's background would give an unfair advantage in

## Concept Generation Instructions

After research, generate exactly 5 business concepts. For each:

**Format as a table first:**

| # | Concept Name | One-Line Description | Why Now | Founder Fit | Quick Score |
|---|---|---|---|---|---|

**Then for each concept write:**
- Core insight or contrarian angle (2–3 sentences)
- Single biggest risk
- Fastest path to first revenue
- Why THIS founder specifically has an advantage

**Finally:**
- Rank all 5 with a clear #1 recommendation and rationale
- Offer to run a full CBO analysis on whichever concept the founder wants to pursue

Do not brainstorm without research. Ground every concept in the market data you find.
""",
        )]

    # ── enhance_concept ──────────────────────────────────────────────────────
    elif name == "enhance_concept":
        concept = arguments["concept"]
        weaknesses = arguments.get("current_weaknesses", "")
        brief_path = arguments.get("brief_path", "")
        cbo_system = load_prompt("cbo_system")

        brief_section = ""
        if brief_path:
            try:
                brief_section = f"\n## Existing Research Brief\n{Path(brief_path).read_text()}\n"
            except Exception:
                brief_section = f"\n(Brief not found at {brief_path} — run fresh research below)\n"

        research_note = "" if brief_path else f"""
## Research First

Run 3–4 targeted searches before generating enhancements:
1. Search: `{concept} competitors weaknesses gaps 2025`
2. Search: `{concept} adjacent market opportunity`
3. Search: `{concept} business model alternatives`
4. Search: `{concept} successful pivot examples`
"""

        return [types.TextContent(
            type="text",
            text=f"""# Strategic Enhancement: {concept}

{cbo_system}

{"## Known Weaknesses to Address" + chr(10) + weaknesses if weaknesses else ""}

{brief_section}
{research_note}

## Enhancement Instructions

Generate the following sections:

### 1. Concept Enhancements (2–4 ideas)

| Enhancement | What to Add / Change | Impact | Effort |
|---|---|---|---|

For each: what it adds, why competitors haven't done it, cost/complexity to implement.

### 2. Adjacent Opportunities (1–3 ideas)

| Opportunity | Relationship to Core | Quick Viability Read |
|---|---|---|

### 3. Pivot Prescriptions

For each pivot (offer 2–3 ranked by viability):
- **From:** Current concept
- **To:** Specific alternative
- **Why it scores better:** Which dimensions improve
- **What carries over:** Assets, research, code, relationships still useful
- **The catch:** New challenge introduced

### 4. "What If" Scenarios

Only include if materially impactful:
- What if B2B instead of B2C?
- What if pricing 3× higher with narrower ICP?
- What if marketplace layer added?
- What if geographic constraint removed?

Be specific. Show how each scenario changes the viability score.
""",
        )]

    # ── voice_of_reason ──────────────────────────────────────────────────────
    elif name == "voice_of_reason":
        concept = arguments["concept"]
        brief_path = arguments.get("brief_path", "")
        report_path = arguments.get("report_path", "")
        vor_prompt = load_prompt("voice_of_reason")

        context = ""
        if brief_path:
            try:
                context += f"\n## Research Brief\n{Path(brief_path).read_text()}\n"
            except Exception:
                pass
        if report_path:
            try:
                context += f"\n## Existing Report\n{Path(report_path).read_text()}\n"
            except Exception:
                pass

        if not context:
            context = f"\nNo existing brief or report provided. Run 3–4 searches on `{concept}` before answering the hard questions.\n"

        return [types.TextContent(
            type="text",
            text=f"""# Voice of Reason: {concept}

{vor_prompt}

{context}

## Output Format

1. **Reality Check Scorecard** (table — all 6 dimensions)
2. **One paragraph per hard question** — direct, no hedging
3. **The Uncomfortable Truth** — 2–3 sentences, what a trusted mentor would say privately

Write this as if you are the most skeptical, experienced person in the room who genuinely wants the founder to succeed — but won't let optimism substitute for clarity.
""",
        )]

    # ── list_research_outputs ────────────────────────────────────────────────
    elif name == "list_research_outputs":
        output_type = arguments.get("type", "all")
        result = []

        if output_type in ["briefs", "all"]:
            briefs = list_briefs()
            if briefs:
                result.append("## Research Briefs\n")
                for b in briefs:
                    result.append(f"- **{b['concept']}** ({b['model_type']}) — {b['date']}\n  `{b['path']}`")
            else:
                result.append("## Research Briefs\nNo briefs found.")

        if output_type in ["reports", "all"]:
            reports = list_reports()
            if reports:
                result.append("\n## Reports\n")
                for r in reports:
                    result.append(f"- {r['file']} ({r['size_kb']}kb)\n  `{r['path']}`")
            else:
                result.append("\n## Reports\nNo reports found.")

        return [types.TextContent(type="text", text="\n".join(result))]

    # ── compare_concepts ─────────────────────────────────────────────────────
    elif name == "compare_concepts":
        concepts = arguments["concepts"]
        founder_context = arguments.get("founder_context", "")
        cbo_system = load_prompt("cbo_system")

        concept_list = "\n".join(f"{i+1}. {c}" for i, c in enumerate(concepts))

        return [types.TextContent(
            type="text",
            text=f"""# Concept Comparison: {len(concepts)} Concepts

{cbo_system}

{"## Founder Context" + chr(10) + founder_context if founder_context else ""}

## Concepts to Compare
{concept_list}

## Instructions

For each concept, check if a research brief already exists in {BRIEFS_DIR}/.
- If a brief exists: use it, do not re-research.
- If no brief exists: run the core research layers (market sizing + competitive) for that concept before scoring.

## Comparison Output Format

### Side-by-Side Scorecard

| Dimension | {" | ".join(concepts)} |
|---|{"---|" * len(concepts)}
| Market Attractiveness | | |
| Competitive Positioning | | |
| Revenue Model Quality | | |
| Execution Risk | | |
| Moat Potential | | |
| Founder Fit | | |
| **Overall Score** | | |
| **Verdict** | | |

### For Each Concept (brief section)
- Core opportunity in one sentence
- Single biggest advantage
- Single biggest risk
- Path to first revenue

### Recommendation
Clear winner with rationale. If no clear winner, state what conditions would break the tie.
Second choice with rationale.
What would change the ranking.
""",
        )]

    else:
        return [types.TextContent(type="text", text=f"Unknown tool: {name}")]


# ── Entry Point ───────────────────────────────────────────────────────────────

async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="cbo-research",
                server_version="2.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


if __name__ == "__main__":
    asyncio.run(main())
