"""
RACE 서버 응답 시간 벤치마크 (Python requests 사용)
Go 서버(3002) vs Rust 서버(3001) 비교
"""
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

# 테스트 설정
RUST_URL = "http://localhost:3001"
GO_URL = "http://localhost:3002"
PAYLOAD = {
    "features": [0.5] * 31,  # 31개 피처
    "batch_size": 1
}
NUM_REQUESTS = 1000
CONCURRENT_WORKERS = 50


def check_server(url: str, name: str) -> bool:
    """서버 헬스체크"""
    try:
        resp = requests.get(f"{url}/health", timeout=5)
        if resp.status_code == 200:
            print(f"✅ {name} ({url}) is ONLINE")
            return True
    except Exception:
        pass
    print(f"❌ {name} ({url}) is OFFLINE")
    return False


def measure_request(url: str) -> tuple[float, bool]:
    """단일 요청 측정"""
    start = time.perf_counter()
    try:
        resp = requests.post(
            f"{url}/predict",
            json=PAYLOAD,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        elapsed = (time.perf_counter() - start) * 1000  # ms
        return elapsed, resp.status_code == 200
    except Exception:
        return -1, False


def benchmark_server(url: str, name: str) -> dict:
    """서버 벤치마크 실행"""
    print(f"\n{'='*50}")
    print(f"Benchmarking {name} ({url})")
    print(f"{'='*50}")
    print(f"Requests: {NUM_REQUESTS}, Workers: {CONCURRENT_WORKERS}")

    latencies = []
    errors = 0

    with ThreadPoolExecutor(max_workers=CONCURRENT_WORKERS) as executor:
        futures = [executor.submit(measure_request, url) for _ in range(NUM_REQUESTS)]

        for i, future in enumerate(as_completed(futures)):
            if i % 100 == 0:
                print(f"  Progress: {i}/{NUM_REQUESTS}")

            latency, success = future.result()
            if success:
                latencies.append(latency)
            else:
                errors += 1

    if not latencies:
        return {"error": "No successful requests"}

    results = {
        "name": name,
        "url": url,
        "total_requests": NUM_REQUESTS,
        "successful": len(latencies),
        "errors": errors,
        "min_ms": round(min(latencies), 3),
        "max_ms": round(max(latencies), 3),
        "mean_ms": round(statistics.mean(latencies), 3),
        "median_ms": round(statistics.median(latencies), 3),
        "stdev_ms": round(statistics.stdev(latencies), 3) if len(latencies) > 1 else 0,
        "p95_ms": round(sorted(latencies)[int(len(latencies) * 0.95)], 3),
        "p99_ms": round(sorted(latencies)[int(len(latencies) * 0.99)], 3),
        "throughput_rps": round(len(latencies) / sum(latencies) * 1000, 1),
    }

    return results


def print_results(results: dict):
    """결과 출력"""
    print(f"\n{'='*50}")
    print(f"Results: {results['name']}")
    print(f"{'='*50}")
    print(f"  Total:     {results['total_requests']}")
    print(f"  Success:   {results['successful']}")
    print(f"  Errors:    {results['errors']}")
    print(f"")
    print(f"  Latency:")
    print(f"    Min:     {results['min_ms']:.3f} ms")
    print(f"    Mean:    {results['mean_ms']:.3f} ms")
    print(f"    Median:  {results['median_ms']:.3f} ms")
    print(f"    Max:     {results['max_ms']:.3f} ms")
    print(f"    P95:     {results['p95_ms']:.3f} ms")
    print(f"    P99:     {results['p99_ms']:.3f} ms")
    print(f"    StdDev:  {results['stdev_ms']:.3f} ms")
    print(f"")
    print(f"  Throughput: {results['throughput_rps']} req/sec")


def compare_results(rust: dict, go: dict):
    """결과 비교"""
    print(f"\n{'='*50}")
    print("Comparison: Go vs Rust")
    print(f"{'='*50}")

    ratio = (go['mean_ms'] / rust['mean_ms']) * 100
    print(f"  Go/Rust Mean Latency Ratio: {ratio:.1f}%")

    if ratio <= 110:
        print(f"  ✅ PASS: Go latency within 10% of Rust")
    elif ratio <= 120:
        print(f"  ⚠️ WARNING: Go latency 10-20% higher than Rust")
    else:
        print(f"  ❌ FAIL: Go latency >20% higher than Rust")

    # 성능 차이
    diff = go['mean_ms'] - rust['mean_ms']
    print(f"  Absolute difference: {diff:+.3f} ms")

    # Throughput 비교
    tp_ratio = (go['throughput_rps'] / rust['throughput_rps']) * 100
    print(f"  Throughput ratio: {tp_ratio:.1f}%")


def main():
    print("RACE Server Benchmark: Go (3002) vs Rust (3001)")
    print(f"Payload: 31 features, batch_size=1")
    print(f"Requests: {NUM_REQUESTS}, Workers: {CONCURRENT_WORKERS}")

    # 서버 확인
    print("\nChecking servers...")
    rust_online = check_server(RUST_URL, "Rust Server")
    go_online = check_server(GO_URL, "Go Server")

    if not rust_online:
        print("\nRust 서버를 먼저 시작하세요:")
        print("  cd race_project/rust_worker")
        print("  cargo run --release --bin server -- models/model.onnx")
        sys.exit(1)

    if not go_online:
        print("\nGo 서버를 먼저 시작하세요:")
        print("  cd serving")
        print("  .\\server.exe")
        sys.exit(1)

    print("\n두 서버 모두 준비됨. 3초 후 테스트 시작...")
    time.sleep(3)

    # 벤치마크 실행
    rust_results = benchmark_server(RUST_URL, "Rust")
    print_results(rust_results)

    time.sleep(2)

    go_results = benchmark_server(GO_URL, "Go")
    print_results(go_results)

    # 비교
    compare_results(rust_results, go_results)

    # 결과 저장
    results = {
        "timestamp": time.strftime("%Y%m%d_%H%M%S"),
        "config": {
            "num_requests": NUM_REQUESTS,
            "workers": CONCURRENT_WORKERS,
            "payload": PAYLOAD,
        },
        "rust": rust_results,
        "go": go_results,
    }

    output_file = Path("tests/benchmark_results.json")
    with open(output_file, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    main()
