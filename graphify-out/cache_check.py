import json
from graphify.cache import check_semantic_cache
from pathlib import Path

# Load detection results
detect_path = Path('graphify-out/.graphify_detect.json')
data = detect_path.read_bytes()
text = data.decode('utf-16') if data.startswith(b'\xff\xfe') else data.decode('utf-8')
detect = json.loads(text)

all_files = []
for cat in ['docs', 'papers', 'images']:
    all_files.extend(detect.get('files', {}).get(cat, []))

# Include code files for semantic linking (even if AST already covered structure)
all_files.extend(detect.get('files', {}).get('code', []))

# Check cache
cached_nodes, cached_edges, cached_hyperedges, uncached = check_semantic_cache(all_files)

if cached_nodes or cached_edges or cached_hyperedges:
    Path('graphify-out/.graphify_cached.json').write_text(json.dumps({
        'nodes': cached_nodes, 
        'edges': cached_edges, 
        'hyperedges': cached_hyperedges
    }, indent=2), encoding='utf-8')

Path('graphify-out/.graphify_uncached.txt').write_text('\n'.join(uncached), encoding='utf-8')
print(f"Cache: {len(all_files)-len(uncached)} files hit, {len(uncached)} files need extraction")
