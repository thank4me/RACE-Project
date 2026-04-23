package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"time"

	"github.com/thank4me/race/pkg/api"
)

const (
	MaxConcurrentRequests = 32
)

func main() {
	var (
		serviceKey = flag.String("key", os.Getenv("KRA_SERVICE_KEY"), "KRA Open API Service Key")
		meetCode   = flag.String("meet", "1", "경마장 코드 (1:서울, 2:부산경남, 3:제주)")
		date       = flag.String("date", time.Now().Format("20060102"), "경주 날짜 YYYYMMDD")
		apiType    = flag.String("api", "4_3", "사용할 API (4_3, 26_2, 214, 227)")
	)

	flag.Parse()

	if *serviceKey == "" {
		fmt.Println("[WARN] Service Key는 필수입니다. -key 옵션을 지정해 주세요.")
		flag.Usage()
		os.Exit(1)
	}

	client, err := api.NewKRAAPIClient(*serviceKey)
	if err != nil {
		fmt.Printf("[FAIL] API 클라이언트 초기화 실패: %v\n", err)
		os.Exit(1)
	}

	raceDate, err := time.Parse("20060102", *date)
	if err != nil {
		fmt.Printf("[FAIL] 날짜 형식 오류: %v\n", err)
		os.Exit(1)
	}

	mappedMeetCode := api.MeetCodeMapping("API"+*apiType, *meetCode)

	fmt.Println("[START] RACE Go Data Collector")
	fmt.Println("────────────────────────────────────────")
	fmt.Printf("  대상 날짜:  %s\n", raceDate.Format("2006-01-02"))
	fmt.Printf("  경마장:     %s → %s\n", *meetCode, mappedMeetCode)
	fmt.Printf("  API 버전:   API%s\n", *apiType)
	fmt.Printf("  동시요청:   %d개\n", MaxConcurrentRequests)
	fmt.Println("────────────────────────────────────────")
	fmt.Println()

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Minute)
	defer cancel()

	startTime := time.Now()

	var result []map[string]interface{}

	switch *apiType {
	case "4_3":
		fmt.Println("[FETCH] API4_3 경주결과 조회중...")
		result, err = client.FetchRaceResultAPI43(ctx, mappedMeetCode, raceDate)
	case "214":
		fmt.Println("[FETCH] API214_1 경주성적 조회중...")
		result, err = client.FetchRaceData(ctx, mappedMeetCode, raceDate)
	case "26_2":
		fmt.Println("[FETCH] API26_2 출전표 조회중...")
		result, err = client.FetchEntrySheet(ctx, raceDate)
	default:
		err = fmt.Errorf("지원하지 않는 API 타입입니다: %s", *apiType)
	}

	if err != nil {
		fmt.Printf("[FAIL] API 호출 실패: %v\n", err)
		os.Exit(1)
	}

	fmt.Printf("[OK] 수집 완료: 총 %d건\n", len(result))
	fmt.Printf("[OK] 소요시간: %v\n\n", time.Since(startTime))

	if len(result) > 0 {
		fmt.Println("[PREVIEW] 수집 결과 미리보기:")
		fmt.Println("────────────────────────────────────────")

		displayCount := min(10, len(result))
		for i := 0; i < displayCount; i++ {
			item := result[i]
			fmt.Printf("  %3d. 경주%3d | %-12s | 순위 %2s\n",
				i+1,
				item["rc_no"],
				item["hr_name"],
				item["ord"],
			)
		}

		if len(result) > 10 {
			fmt.Printf("  ... 외 %d건 더 있음\n", len(result)-10)
		}
	}

	fmt.Println()
	fmt.Println("[DONE] 모든 작업이 정상 완료되었습니다.")
}

func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}