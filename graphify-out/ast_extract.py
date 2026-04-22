import sys, json, os
from graphify.extract import collect_files, extract
from pathlib import Path

# Load detection results
detect_path = Path('graphify-out/.graphify_detect.json')
data = detect_path.read_bytes()
text = data.decode('utf-16') if data.startswith(b'\xff\xfe') else data.decode('utf-8')
detect = json.loads(text)

# Collect files
code_files = []
for f in detect.get('files', {}).get('code', []):
    p = Path(f)
    if p.is_dir():
        code_files.extend(collect_files(p))
    else:
        code_files.append(p)

# Run AST extraction
if code_files:
    result = extract(code_files, cache_root=Path('.'))
    Path('graphify-out/.graphify_ast.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f"AST: {len(result['nodes'])} nodes, {len(result['edges'])} edges")
else:
    Path('graphify-out/.graphify_ast.json').write_text(json.dumps({'nodes':[], 'edges':[], 'input_tokens':0, 'output_tokens':0}))
    print("No code files found.")
