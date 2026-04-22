import sys, json
from graphify.build import build_from_json
from graphify.analyze import suggest_questions
from graphify.report import generate
from graphify.export import to_html, to_json
from pathlib import Path

# Load data
extraction = json.loads(Path('graphify-out/.graphify_extract.json').read_text(encoding='utf-8'))
detect = json.loads(Path('graphify-out/.graphify_detect.json').read_text(encoding='utf-8') if Path('graphify-out/.graphify_detect.json').read_bytes().startswith(b'{') else Path('graphify-out/.graphify_detect.json').read_text(encoding='utf-16'))
analysis = json.loads(Path('graphify-out/.graphify_analysis.json').read_text(encoding='utf-8'))

G = build_from_json(extraction)
communities = {int(k): v for k, v in analysis['communities'].items()}
cohesion = {int(k): v for k, v in analysis['cohesion'].items()}
tokens = {'input': extraction.get('input_tokens', 0), 'output': extraction.get('output_tokens', 0)}

# Define labels based on analysis
labels = {
    0: "Core Utilities & Helpers",
    1: "Data Structure & Logic",
    2: "System Core",
    3: "Database Interface",
    8: "Monitoring & Logging",
    9: "Configuration Management",
    10: "Cache & Persistence",
    11: "Strategy Orchestrator",
    12: "Data Preprocessing (Polars)",
    13: "Kedro Data Pipeline",
    14: "API Client & Normalization",
    15: "Database Integrity Checks",
    16: "Database Recovery Logic",
    17: "Query Filtering Tests",
    19: "Rust Worker Integration",
    20: "Yearly Integrity Validation",
    22: "Kedro Test Infrastructure",
    24: "System Bootstrapper",
    25: "Header Backfill Logic",
    27: "Database Initialization",
    30: "API Status Monitor",
    31: "Race Data Cleanup",
    32: "Global Project Settings",
    33: "API Integration Testing",
    38: "Security & Hot-Reload",
    43: "Model Training Interface"
}

# Fill in missing labels with generic names
for cid in communities:
    if cid not in labels:
        labels[cid] = f"Community {cid}"

# Final analysis
questions = suggest_questions(G, communities, labels)

# Generate outputs
report = generate(G, communities, cohesion, labels, analysis['gods'], analysis['surprises'], detect, tokens, '.', suggested_questions=questions)
Path('graphify-out/GRAPH_REPORT.md').write_text(report, encoding='utf-8')
to_json(G, communities, 'graphify-out/graph.json')
to_html(G, communities, 'graphify-out/graph.html', community_labels=labels)

print("Final outputs generated: graph.json, graph.html, GRAPH_REPORT.md")
