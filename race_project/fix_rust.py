import re

with open("c:/Work/RACE/race_project/rust_worker/src/lib.rs", "r", encoding="utf-8") as f:
    content = f.read()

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

content = content.replace("impl RaceFeatureExtractor {", helpers + "impl RaceFeatureExtractor {", 1)

content = re.sub(r'let (\w+):\s*String\s*=\s*race\.get_item\("([^"]+)"\)\.ok\(\)\.flatten\(\)\.and_then\(\|x\|\s*x\.extract\(\)\.ok\(\)\)\.unwrap_or_default\(\);', r'let \1: String = extract_string(race.get_item("\2").ok().flatten()).unwrap_or_default();', content)
content = re.sub(r'let (\w+):\s*i32\s*=\s*race\.get_item\("([^"]+)"\)\.ok\(\)\.flatten\(\)\.and_then\(\|x\|\s*x\.extract\(\)\.ok\(\)\)\.unwrap_or\(([^)]+)\);', r'let \1: i32 = extract_i32(race.get_item("\2").ok().flatten()).unwrap_or(\3);', content)
content = re.sub(r'let (\w+):\s*f64\s*=\s*race\.get_item\("([^"]+)"\)\.ok\(\)\.flatten\(\)\.and_then\(\|x\|\s*x\.extract\(\)\.ok\(\)\)\.unwrap_or\(([^)]+)\);', r'let \1: f64 = extract_f64(race.get_item("\2").ok().flatten()).unwrap_or(\3);', content)


with open("c:/Work/RACE/race_project/rust_worker/src/lib.rs", "w", encoding="utf-8") as f:
    f.write(content)
