# ort v2.0.0-rc.12 API Migration Guide

## Status

`ort` crate `v2.0.0-rc.12` introduced a major API redesign.
All API mappings listed below have been fully applied to the codebase.

---

## API Mapping (Legacy -> Current)

- `ort::Environment` -> Removed (integrated into Session)
- `SessionBuilder::new(&env)` -> `Session::builder()`
- `builder.with_model_from_file()` -> `builder.commit_from_file()`
- `Value::from_array(shape, data)` -> `Tensor::from_array(ndarray::Array)`
- `session.run([tensor])` -> `session.run(vec![("input_name", tensor)])`
- `output.try_extract()` -> `output.try_extract_tensor()` (for tensor outputs)
- `input.dimensions()` -> `input.shape.dimensions()`

---

## Phase 2 Completion Status: 100%

- LightGBM -> ONNX conversion script (`export_onnx_model.py`) completed
- Rust ONNX dependencies (`ort`, `ndarray`) installed
- `ONNXModel` struct with `Session::builder()`, `GraphOptimizationLevel::Level3`, `Tensor::from_array()`, `try_extract_tensor()` fully implemented
- Dynamic `feature_count` extraction via `session.inputs()[0].shape().dimensions()` applied
- Python PyO3 bindings (`#[pyclass(unsendable)]`, `#[pymethods]`) added for Kedro pipeline integration
- All `unwrap()` calls in inference path replaced with `map_err()` error handling

---

## Usage Pattern (Python)

```python
from rust_worker import ONNXModel

model = ONNXModel("path/to/model.onnx")
result = model.predict(features)  # features: list[float]
batch_result = model.predict_batch(features, batch_size=16)
```

---

## Notes

- `ONNXModel` is marked `unsendable` because `ort::Session` is not `Send`.
- Input shape is resolved dynamically at load time; no hardcoded feature count.
- All inference errors are propagated as Python `RuntimeError` or `ValueError`.
