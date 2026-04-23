package api

import (
	"math"
	"net/http"
	"time"
)

const (
	MaxRetries            = 3
	RetryBackoffFactor    = 1.0
)

var RetryStatusCodes = []int{404, 500, 502, 503, 504}

// RetryTransport 지수 백오프 재시도 로직이 포함된 RoundTripper
type RetryTransport struct {
	transport http.RoundTripper
}

// NewRetryTransport 새로운 재시도 전송 계층을 생성합니다
func NewRetryTransport() *RetryTransport {
	return &RetryTransport{
		transport: http.DefaultTransport,
	}
}

// RoundTrip HTTP 요청 실행 및 자동 재시도
func (t *RetryTransport) RoundTrip(req *http.Request) (*http.Response, error) {
	var resp *http.Response
	var err error

	for attempt := 0; attempt <= MaxRetries; attempt++ {
		resp, err = t.transport.RoundTrip(req)

		if err == nil && !shouldRetry(resp.StatusCode) {
			return resp, nil
		}

		if attempt == MaxRetries {
			break
		}

		// 지수 백오프 대기
		backoff := time.Duration(math.Pow(2, float64(attempt)) * RetryBackoffFactor * float64(time.Second))
		
		select {
		case <-req.Context().Done():
			return nil, req.Context().Err()
		case <-time.After(backoff):
		}
	}

	return resp, err
}

// shouldRetry 재시도 대상 상태코드 확인
func shouldRetry(statusCode int) bool {
	for _, code := range RetryStatusCodes {
		if statusCode == code {
			return true
		}
	}
	return false
}