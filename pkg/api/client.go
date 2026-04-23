package api

import (
	"context"
	"encoding/xml"
	"fmt"
	"net/http"
	"net/url"
	"time"
)

const (
	DefaultTimeoutSec   = 15
	DefaultMaxPages     = 50
	DefaultRowsFetchAll = 100
	DefaultRowsDefault  = 20
	DefaultRowsStats    = 300
	DefaultRowsSingle   = 1
)

// KRAAPIClient 한국마사회 공식 Open API 클라이언트
// 기존 Python 구현과 출력 결과 100% 호환을 보장합니다
type KRAAPIClient struct {
	serviceKey        string
	baseURL           string
	httpClient        *http.Client
	statsMemoryCache  map[string]interface{}
}

// NewKRAAPIClient 새로운 API 클라이언트 인스턴스를 생성합니다
func NewKRAAPIClient(serviceKey string) (*KRAAPIClient, error) {
	if serviceKey == "" {
		return nil, fmt.Errorf("service key is required")
	}

	// Service Key URL 디코딩 (Python 구현과 동일)
	decodedKey, err := url.QueryUnescape(serviceKey)
	if err != nil {
		decodedKey = serviceKey
	}

	return &KRAAPIClient{
		serviceKey: decodedKey,
		baseURL:    "https://apis.data.go.kr/B551015",
		httpClient: &http.Client{
			Timeout: DefaultTimeoutSec * time.Second,
		},
		statsMemoryCache: make(map[string]interface{}),
	}, nil
}

// Get API 공통 요청 메서드
func (c *KRAAPIClient) Get(ctx context.Context, endpoint string, params map[string]string) ([]map[string]interface{}, error) {
	reqURL, err := url.Parse(c.baseURL + endpoint)
	if err != nil {
		return nil, fmt.Errorf("URL 파싱 실패: %w", err)
	}

	// 쿼리 파라미터 설정
	q := reqURL.Query()
	q.Set("serviceKey", c.serviceKey)
	for k, v := range params {
		q.Set(k, v)
	}
	reqURL.RawQuery = q.Encode()

	req, err := http.NewRequestWithContext(ctx, http.MethodGet, reqURL.String(), nil)
	if err != nil {
		return nil, fmt.Errorf("요청 생성 실패: %w", err)
	}

	// 재시도 로직이 적용된 클라이언트 사용
	client := &http.Client{
		Transport: NewRetryTransport(),
		Timeout:   DefaultTimeoutSec * time.Second,
	}

	resp, err := client.Do(req)
	if err != nil {
		return nil, fmt.Errorf("요청 실패: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("API 오류: 상태코드 %d", resp.StatusCode)
	}

	// XML 응답 파싱
	decoder := xml.NewDecoder(resp.Body)
	result, err := xmlToDict(decoder)
	if err != nil {
		return nil, fmt.Errorf("XML 파싱 실패: %w", err)
	}

	// 응답 정규화
	return normalizeResponse(result)
}

// FetchRaceResultAPI43 API4_3 경주결과 상세 조회
// 가장 안정적이고 별도 쿼터를 사용하는 우선순위 최고 API 입니다
// ✅ 쿼터 제한이 별도로 적용되며 API214 쿼터 소진시 기본 폴백으로 사용
func (c *KRAAPIClient) FetchRaceResultAPI43(ctx context.Context, meetCode string, raceDate time.Time) ([]map[string]interface{}, error) {
	params := map[string]string{
		"rc_date": raceDate.Format("20060102"),
		"meet":    meetCode,
	}

	response, err := c.Get(ctx, "/API4_3/raceResult", params)
	if err != nil {
		return nil, err
	}

	return response, nil
}

// MeetCodeMapping API별 경마장 코드 맵핑 테이블
// 주의: API마다 경마장 코드가 다릅니다!
func MeetCodeMapping(apiType string, meetCode string) string {
	switch apiType {
	case "API4_3":
		switch meetCode {
		case "1": return "1" // 서울
		case "2": return "2" // 부산경남
		case "3": return "3" // 제주
		}
	case "API214", "API227":
		switch meetCode {
		case "1": return "1" // 서울
		case "2": return "3" // 부산경남
		case "3": return "2" // 제주
		}
	}
	return meetCode
}

// FetchRaceData 경주 기본 정보 조회 API (API214_1)
func (c *KRAAPIClient) FetchRaceData(ctx context.Context, meetCode string, raceDate time.Time) ([]map[string]interface{}, error) {
	params := map[string]string{
		"rc_date": raceDate.Format("20060102"),
		"meet":    meetCode,
	}

	response, err := c.Get(ctx, "/API214_1/RaceDetailResult_1", params)
	if err != nil {
		return nil, err
	}

	return response, nil
}

// FetchRaceDetail 경주별 상세 성적 조회 API (API227)
func (c *KRAAPIClient) FetchRaceDetail(ctx context.Context, raceNo int) ([]map[string]interface{}, error) {
	params := map[string]string{
		"race_no": fmt.Sprintf("%d", raceNo),
	}

	response, err := c.Get(ctx, "/API227/raceResultDetail", params)
	if err != nil {
		return nil, err
	}

	return response, nil
}

// FetchEntrySheet API26_2 출전표 상세 조회
func (c *KRAAPIClient) FetchEntrySheet(ctx context.Context, raceDate time.Time) ([]map[string]interface{}, error) {
	params := map[string]string{
		"rcDate": raceDate.Format("20060102"),
	}

	response, err := c.Get(ctx, "/API26_2/entrySheet_2", params)
	if err != nil {
		return nil, err
	}

	return response, nil
}

// FetchHorseStats 마필 통계 정보 조회 API
func (c *KRAAPIClient) FetchHorseStats(ctx context.Context, horseNo string) (map[string]interface{}, error) {
	// TODO: 통계 API 구현
	return nil, nil
}
