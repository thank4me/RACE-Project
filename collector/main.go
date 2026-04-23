package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"time"

	"github.com/apache/arrow/go/v12/arrow"
	"github.com/apache/arrow/go/v12/arrow/array"
	"github.com/apache/arrow/go/v12/arrow/memory"
	"github.com/thank4me/race/pkg/api"
	"github.com/thank4me/race/pkg/parquet"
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
		outputDir  = flag.String("output", "data/01_raw", "Parquet 출력 디렉토리")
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

		// Parquet 파일로 저장
		fmt.Println()
		fmt.Println("[SAVE] Parquet 파일 저장중...")

		if err := os.MkdirAll(*outputDir, 0755); err != nil {
			fmt.Printf("[WARN] 출력 디렉토리 생성 실패: %v\n", err)
		} else {
			filename := filepath.Join(*outputDir, fmt.Sprintf("race_%s_%s.parquet", *date, *meetCode))
			if err := writeToParquet(result, filename); err != nil {
				fmt.Printf("[WARN] Parquet 저장 실패: %v\n", err)
			} else {
				fmt.Printf("[OK] Parquet 저장 완료: %s\n", filename)
			}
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

// writeToParquet converts API results to Arrow records and writes to Parquet file
func writeToParquet(data []map[string]interface{}, filename string) error {
	pool := memory.NewGoAllocator()
	schema := parquet.StandardSchema

	// Create builders for each column
	meetBuilder := array.NewStringBuilder(pool)
	defer meetBuilder.Release()
	rcDateBuilder := array.NewStringBuilder(pool)
	defer rcDateBuilder.Release()
	rcNoBuilder := array.NewInt32Builder(pool)
	defer rcNoBuilder.Release()
	hrNoBuilder := array.NewStringBuilder(pool)
	defer hrNoBuilder.Release()
	hrNameBuilder := array.NewStringBuilder(pool)
	defer hrNameBuilder.Release()
	ordBuilder := array.NewInt32Builder(pool)
	defer ordBuilder.Release()

	// Extract values from maps and append to builders
	for _, item := range data {
		// meet
		if meet, ok := item["meet"].(string); ok {
			meetBuilder.Append(meet)
		} else {
			meetBuilder.AppendNull()
		}

		// rc_date
		if rcDate, ok := item["rc_date"].(string); ok {
			rcDateBuilder.Append(rcDate)
		} else if rcDate, ok := item["rcDate"].(string); ok {
			rcDateBuilder.Append(rcDate)
		} else {
			rcDateBuilder.AppendNull()
		}

		// rc_no
		if rcNo, ok := item["rc_no"].(int); ok {
			rcNoBuilder.Append(int32(rcNo))
		} else if rcNo, ok := item["rc_no"].(float64); ok {
			rcNoBuilder.Append(int32(rcNo))
		} else {
			rcNoBuilder.AppendNull()
		}

		// hr_no
		if hrNo, ok := item["hr_no"].(string); ok {
			hrNoBuilder.Append(hrNo)
		} else if hrNo, ok := item["hrNo"].(string); ok {
			hrNoBuilder.Append(hrNo)
		} else {
			hrNoBuilder.AppendNull()
		}

		// hr_name
		if hrName, ok := item["hr_name"].(string); ok {
			hrNameBuilder.Append(hrName)
		} else if hrName, ok := item["hrName"].(string); ok {
			hrNameBuilder.Append(hrName)
		} else {
			hrNameBuilder.AppendNull()
		}

		// ord (finish order)
		if ord, ok := item["ord"].(int); ok {
			ordBuilder.Append(int32(ord))
		} else if ord, ok := item["ord"].(float64); ok {
			ordBuilder.Append(int32(ord))
		} else {
			ordBuilder.AppendNull()
		}
	}

	// Create record batch
	columns := []arrow.Array{
		meetBuilder.NewArray(),
		rcDateBuilder.NewArray(),
		rcNoBuilder.NewArray(),
		hrNoBuilder.NewArray(),
		hrNameBuilder.NewArray(),
		ordBuilder.NewArray(),
	}

	record := array.NewRecord(schema, columns, int64(len(data)))
	defer record.Release()

	// Write using parquet writer
	writer := parquet.NewParquetWriter(schema)
	return writer.WriteFile(filename, []arrow.Record{record})
}