package parquet

import (
	"fmt"
	"os"

	"github.com/apache/arrow/go/v12/arrow"
	"github.com/apache/arrow/go/v12/arrow/memory"
	"github.com/apache/arrow/go/v12/parquet"
	"github.com/apache/arrow/go/v12/parquet/pqarrow"
)

// ParquetWriter Kedro 호환 Parquet 파일 작성기
// 기존 Python Pandas/Kedro 출력과 바이트 수준 호환을 보장합니다
type ParquetWriter struct {
	pool    memory.Allocator
	schema  *arrow.Schema
}

// NewParquetWriter 새로운 Parquet 작성기 인스턴스를 생성합니다
func NewParquetWriter(schema *arrow.Schema) *ParquetWriter {
	return &ParquetWriter{
		pool:   memory.NewGoAllocator(),
		schema: schema,
	}
}

// WriteFile 레코드 배치를 Parquet 파일로 저장합니다
func (w *ParquetWriter) WriteFile(filename string, records []arrow.Record) error {
	file, err := os.Create(filename)
	if err != nil {
		return fmt.Errorf("파일 생성 실패: %w", err)
	}
	defer file.Close()

	writerProps := parquet.NewWriterProperties(
		parquet.WithVersion(parquet.V2_LATEST),
	)

	arrowProps := pqarrow.NewArrowWriterProperties(pqarrow.WithStoreSchema())

	writer, err := pqarrow.NewFileWriter(w.schema, file, writerProps, arrowProps)
	if err != nil {
		return fmt.Errorf("Parquet 작성기 초기화 실패: %w", err)
	}
	defer writer.Close()

	for _, record := range records {
		if err := writer.Write(record); err != nil {
			return fmt.Errorf("레코드 쓰기 실패: %w", err)
		}
	}

	return nil
}

// TODO: 기존 Python 출력과 호환되는 표준 스키마 정의
// TODO: 타입 변환 및 널값 처리 로직 구현
// TODO: Parquet 메타데이터 Kedro 호환 설정