use axum::{
    extract::State,
    http::StatusCode,
    routing::{get, post},
    Json, Router,
};
use ndarray::Array2;
use ort::session::builder::GraphOptimizationLevel;
use ort::session::Session;
use ort::value::{Tensor, TensorValueType};
use serde::{Deserialize, Serialize};
use std::path::Path;
use std::sync::Arc;
use tokio::sync::Mutex;
use tracing::info;

#[derive(Clone)]
struct AppState {
    session: Arc<Mutex<Session>>,
}

#[derive(Deserialize)]
struct PredictRequest {
    features: Vec<f32>,
    batch_size: Option<usize>,
}

#[derive(Serialize)]
struct PredictResponse {
    scores: Vec<f32>,
    backend: String,
}

#[derive(Serialize)]
struct HealthResponse {
    status: String,
    model_loaded: bool,
}

async fn health_check(State(state): State<AppState>) -> Json<HealthResponse> {
    let _ = state.session.lock().await;
    Json(HealthResponse {
        status: "online".to_string(),
        model_loaded: true,
    })
}

async fn predict(
    State(state): State<AppState>,
    Json(req): Json<PredictRequest>,
) -> Result<Json<PredictResponse>, (StatusCode, String)> {
    let batch_size = req.batch_size.unwrap_or(1);
    info!(batch_size = batch_size, features = req.features.len(), "predict request received");

    let mut session = state.session.lock().await;

    let batch_size = req.batch_size.unwrap_or(1);
    if batch_size == 0 {
        return Err((StatusCode::BAD_REQUEST, "batch_size must be > 0".to_string()));
    }
    if req.features.len() % batch_size != 0 {
        return Err((
            StatusCode::BAD_REQUEST,
            format!(
                "Feature count {} not divisible by batch_size {}",
                req.features.len(),
                batch_size
            ),
        ));
    }
    let feature_count = req.features.len() / batch_size;

    let input_array = Array2::from_shape_vec((batch_size, feature_count), req.features)
        .map_err(|e| (StatusCode::BAD_REQUEST, format!("Invalid input shape: {}", e)))?;

    let input_tensor = Tensor::from_array(input_array)
        .map_err(|e| (StatusCode::INTERNAL_SERVER_ERROR, format!("Tensor creation error: {}", e)))?;

    let input_name = session.inputs()[0].name().to_string();
    let outputs = session
        .run(vec![(input_name.as_str(), input_tensor)])
        .map_err(|e| (StatusCode::INTERNAL_SERVER_ERROR, format!("Inference error: {}", e)))?;

    let output_tensor = outputs
        .into_iter()
        .next()
        .ok_or((StatusCode::INTERNAL_SERVER_ERROR, "No output from model".to_string()))?
        .1
        .downcast::<TensorValueType<f32>>()
        .map_err(|e| (StatusCode::INTERNAL_SERVER_ERROR, format!("Output type error: {}", e)))?;

    let (_shape, data) = output_tensor
        .try_extract_tensor()
        .map_err(|e| (StatusCode::INTERNAL_SERVER_ERROR, format!("Tensor extraction error: {}", e)))?;

    let scores: Vec<f32> = data.to_vec();

    Ok(Json(PredictResponse {
        scores,
        backend: "rust_onnx".to_string(),
    }))
}

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    tracing_subscriber::fmt::init();

    let model_path = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "models/model.onnx".to_string());

    info!(model_path = %model_path, "loading ONNX model");

    let session = Session::builder()
        .map_err(|e| anyhow::anyhow!("Session builder error: {}", e))?
        .with_optimization_level(GraphOptimizationLevel::Level3)
        .map_err(|e| anyhow::anyhow!("Optimization error: {}", e))?
        .commit_from_file(Path::new(&model_path))
        .map_err(|e| anyhow::anyhow!("Model load error: {}", e))?;

    info!("ONNX model loaded successfully");

    let state = AppState {
        session: Arc::new(Mutex::new(session)),
    };

    let app = Router::new()
        .route("/health", get(health_check))
        .route("/predict", post(predict))
        .with_state(state);

    let listener = tokio::net::TcpListener::bind("0.0.0.0:3001").await?;
    info!("[RUST SERVER] Listening on http://0.0.0.0:3001");
    axum::serve(listener, app).await?;

    Ok(())
}
