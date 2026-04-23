# Phase 3: Real-time Communication Layer

## Overview

Phase 3 establishes the real-time inference communication layer between the Go collector, Rust ONNX worker, and Python FastAPI server. The goal is to eliminate file I/O bottlenecks for live prediction scenarios while maintaining 100% rollback capability to the existing Kedro pipeline.

---

## Architecture

```
[Go Collector] --HTTP--> [Python FastAPI] --PyO3--> [Rust ONNXModel]
                              |
                              +-- fallback --> [joblib LightGBM]
                              |
                    [Rust HTTP Server :3001] (standalone, optional)
```

### Components

1. **Python FastAPI Server** (`core/api_server.py`)
   - Primary serving layer with existing `/predict/v2` endpoint
   - ONNX Rust path: `rust_worker.ONNXModel` via PyO3 (primary)
   - Fallback path: `joblib` LightGBM model (guaranteed rollback)
   - Health check exposes `backend` field (`onnx` | `joblib` | `none`)

2. **Rust HTTP Microserver** (`race_project/rust_worker/src/bin/server.rs`)
   - Standalone high-performance inference server on port 3001
   - Endpoints: `POST /predict`, `GET /health`
   - Direct `ort` v2 API usage, no Python dependency
   - Optional: use when Python server becomes a bottleneck

3. **Go Data Collector** (`collector/main.go`)
   - CLI tool with optional `-server` flag for real-time push
   - Default behavior: Parquet file output (unchanged)

---

## API Endpoints

### Python FastAPI (default port 8000)

- `GET /` - Health check. Returns `model_loaded`, `onnx_loaded`, `backend`.
- `POST /predict/v2` - Race prediction. Returns `predictions` + `backend` field.

### Rust HTTP Server (port 3001)

- `GET /health` - Returns `status`, `model_loaded`.
- `POST /predict` - JSON body: `{"features": [f32], "batch_size": usize}`. Returns `scores`, `backend`.

---

## Usage Patterns

### Pattern A: Python FastAPI + Rust ONNX (Recommended)

```python
# Server startup
uvicorn core.api_server:app --host 0.0.0.0 --port 8000

# Client request
curl -X POST http://localhost:8000/predict/v2 \
  -H "Content-Type: application/json" \
  -d '{"race_data": [...]}'
```

### Pattern B: Standalone Rust Server

```bash
# Build
cargo build --manifest-path race_project/rust_worker/Cargo.toml --bin rust_server --release

# Run
./target/release/rust_server models/model.onnx

# Client request
curl -X POST http://localhost:3001/predict \
  -H "Content-Type: application/json" \
  -d '{"features": [0.1, 0.2, ...], "batch_size": 1}'
```

---

## Rollback Strategy

1. **ONNX failure**: FastAPI automatically falls back to `joblib` model. Logged as warning.
2. **Rust server failure**: Python FastAPI continues to serve via `joblib` or ONNX PyO3.
3. **Full model failure**: Endpoint returns 503. Kedro batch pipeline is unaffected.

---

## Performance Targets

| Metric | Target | Path |
|---|---|---|
| P99 Latency | < 10ms | Rust HTTP server |
| P99 Latency | < 50ms | Python FastAPI + ONNX |
| Throughput | 1,000 req/s | Rust HTTP server |
| Memory | < 512MB | Rust server standalone |

---

## Next Steps (Phase 4)

- Monitoring: Prometheus metrics export from both servers
- Logging: Structured JSON logging with trace IDs
- Error Hardening: Circuit breaker pattern for ONNX model loading
- Concept Drift: Data distribution snapshot comparison
