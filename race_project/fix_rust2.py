import re

with open("rust_worker/src/lib.rs", "r", encoding="utf-8") as f:
    content = f.read()

# Remove the incorrectly placed helpers if they exist
content = re.sub(r'fn extract_i32.*?None\n}\n\n', '', content, flags=re.DOTALL)
content = re.sub(r'fn extract_f64.*?None\n}\n\n', '', content, flags=re.DOTALL)
content = re.sub(r'fn extract_string.*?None\n}\n\n', '', content, flags=re.DOTALL)

helpers = """
fn extract_i32(obj: Option<&PyAny>) -> Option<i32> {
    let obj = obj?;
    if let Ok(n) = obj.extract::<i32>() { return Some(n); }
    if let Ok(f) = obj.extract::<f64>() { if !f.is_nan() { return Some(f as i32); } }
    if let Ok(s) = obj.extract::<String>() { if let Ok(n) = s.parse::<i32>() { return Some(n); } }
    None
}

fn extract_f64(obj: Option<&PyAny>) -> Option<f64> {
    let obj = obj?;
    if let Ok(f) = obj.extract::<f64>() { if !f.is_nan() { return Some(f); } }
    if let Ok(s) = obj.extract::<String>() { if let Ok(f) = s.parse::<f64>() { if !f.is_nan() { return Some(f); } } }
    None
}

fn extract_string(obj: Option<&PyAny>) -> Option<String> {
    let obj = obj?;
    if let Ok(s) = obj.extract::<String>() { return Some(s); }
    if let Ok(n) = obj.extract::<i64>() { return Some(n.to_string()); }
    None
}
"""

content = content.replace("use std::collections::HashMap;\n", "use std::collections::HashMap;\n" + helpers)

with open("rust_worker/src/lib.rs", "w", encoding="utf-8") as f:
    f.write(content)
