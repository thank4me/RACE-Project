import sys, json
from pathlib import Path

# Load AST
ast_path = Path('graphify-out/.graphify_ast.json')
ast = json.loads(ast_path.read_text(encoding='utf-8'))

# Load Semantic (from cache check)
# My cache check wrote to .graphify_cached.json
sem_path = Path('graphify-out/.graphify_cached.json')
if sem_path.exists():
    sem = json.loads(sem_path.read_text(encoding='utf-8'))
else:
    sem = {'nodes': [], 'edges': [], 'hyperedges': []}

# Merge: AST nodes first, semantic nodes deduplicated by id
seen = {n['id'] for n in ast['nodes']}
merged_nodes = list(ast['nodes'])
for n in sem.get('nodes', []):
    if n['id'] not in seen:
        merged_nodes.append(n)
        seen.add(n['id'])

merged_edges = ast.get('edges', []) + sem.get('edges', [])
merged_hyperedges = sem.get('hyperedges', [])
merged = {
    'nodes': merged_nodes,
    'edges': merged_edges,
    'hyperedges': merged_hyperedges,
    'input_tokens': 0,
    'output_tokens': 0,
}
Path('graphify-out/.graphify_extract.json').write_text(json.dumps(merged, indent=2), encoding='utf-8')
total = len(merged_nodes)
edges = len(merged_edges)
print(f"Merged: {total} nodes, {edges} edges ({len(ast['nodes'])} AST + {len(sem.get('nodes', []))} semantic)")
