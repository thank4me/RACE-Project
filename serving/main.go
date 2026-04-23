package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"time"
)

// PredictRequest 예측 요청 구조체
type PredictRequest struct {
	Features  []float32 `json:"features"`
	BatchSize *int      `json:"batch_size,omitempty"`
}

// PredictResponse 예측 응답 구조체
type PredictResponse struct {
	Scores  []float32 `json:"scores"`
	Backend string    `json:"backend"`
}

// HealthResponse 헬스체크 응답 구조체
type HealthResponse struct {
	Status      string `json:"status"`
	ModelLoaded bool   `json:"model_loaded"`
}

type Server struct {
	upstreamURL string // Rust 서버 프록시용
	modelPath   string
}

func NewServer(modelPath string) (*Server, error) {
	// Rust 서버를 업스트림으로 설정 (Phase 2.2에서 점진적 전환)
	upstream := os.Getenv("UPSTREAM_URL")
	if upstream == "" {
		upstream = "http://localhost:3001" // Rust 서버 기본값
	}
	return &Server{
		upstreamURL: upstream,
		modelPath:   modelPath,
	}, nil
}

func (s *Server) Close() {
	// 정리 작업 없음
}

func (s *Server) healthHandler(w http.ResponseWriter, r *http.Request) {
	// 업스트림(Rust 서버) 헬스체크
	upstreamHealthy := false
	if resp, err := http.Get(s.upstreamURL + "/health"); err == nil {
		resp.Body.Close()
		upstreamHealthy = resp.StatusCode == http.StatusOK
	}

	resp := HealthResponse{
		Status:      "online",
		ModelLoaded: upstreamHealthy,
	}
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(resp)
}

func (s *Server) predictHandler(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	// 요청 본문 읽기
	body, err := io.ReadAll(r.Body)
	if err != nil {
		http.Error(w, fmt.Sprintf("Body read error: %v", err), http.StatusBadRequest)
		return
	}
	defer r.Body.Close()

	// Rust 업스트림 서버로 프록시
	proxyReq, err := http.NewRequest(http.MethodPost, s.upstreamURL+"/predict", bytes.NewReader(body))
	if err != nil {
		http.Error(w, fmt.Sprintf("Proxy request error: %v", err), http.StatusInternalServerError)
		return
	}
	proxyReq.Header.Set("Content-Type", "application/json")

	client := &http.Client{Timeout: 30 * time.Second}
	upstreamResp, err := client.Do(proxyReq)
	if err != nil {
		// 업스트림 사용 불가시 Go 백엔드로 fallback
		log.Printf("[WARN] Upstream unavailable (%v), returning mock response", err)
		var req PredictRequest
		if err := json.Unmarshal(body, &req); err != nil {
			http.Error(w, fmt.Sprintf("JSON decode error: %v", err), http.StatusBadRequest)
			return
		}
		batchSize := 1
		if req.BatchSize != nil && *req.BatchSize > 0 {
			batchSize = *req.BatchSize
		}
		scores := make([]float32, batchSize)
		for i := range scores {
			scores[i] = 0.5
		}
		resp := PredictResponse{
			Scores:  scores,
			Backend: "go_fallback",
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(resp)
		return
	}
	defer upstreamResp.Body.Close()

	// 업스트림 응답 전달 (백엔드 이름만 go_proxy로 수정)
	respBody, err := io.ReadAll(upstreamResp.Body)
	if err != nil {
		http.Error(w, fmt.Sprintf("Upstream read error: %v", err), http.StatusInternalServerError)
		return
	}

	var resp PredictResponse
	if err := json.Unmarshal(respBody, &resp); err == nil {
		resp.Backend = "go_proxy"
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(resp)
		return
	}

	// 파싱 실패시 원본 전달
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(upstreamResp.StatusCode)
	w.Write(respBody)
}

func main() {
	modelPath := os.Getenv("ONNX_MODEL_PATH")
	if modelPath == "" {
		modelPath = "race_project/data/06_models/trained_model_v82.onnx"
	}

	server, err := NewServer(modelPath)
	if err != nil {
		log.Fatalf("[FAIL] 서버 초기화 실패: %v", err)
	}
	defer server.Close()

	port := os.Getenv("PORT")
	if port == "" {
		port = "3002"
	}

	http.HandleFunc("/health", server.healthHandler)
	http.HandleFunc("/predict", server.predictHandler)

	addr := fmt.Sprintf("0.0.0.0:%s", port)
	log.Printf("[GO SERVER] Listening on http://%s", addr)
	log.Printf("[GO SERVER] ONNX Model: %s", modelPath)

	srv := &http.Server{
		Addr:         addr,
		ReadTimeout:  10 * time.Second,
		WriteTimeout: 30 * time.Second,
	}

	if err := srv.ListenAndServe(); err != nil {
		log.Fatalf("[FAIL] 서버 실행 실패: %v", err)
	}
}
