package parquet

import "github.com/apache/arrow/go/v12/arrow"

// StandardSchema 기존 Python/Pandas/Kedro와 100% 호환되는 표준 Parquet 스키마
// 모든 컬럼 타입과 순서는 정확히 일치해야 합니다
var StandardSchema = arrow.NewSchema([]arrow.Field{
	{Name: "meet", Type: arrow.BinaryTypes.String, Nullable: true},
	{Name: "rc_date", Type: arrow.BinaryTypes.String, Nullable: true},
	{Name: "rc_no", Type: arrow.PrimitiveTypes.Int32, Nullable: true},
	{Name: "hr_no", Type: arrow.BinaryTypes.String, Nullable: true},
	{Name: "hr_name", Type: arrow.BinaryTypes.String, Nullable: true},
	{Name: "ord", Type: arrow.PrimitiveTypes.Int32, Nullable: true},
	{Name: "wg_hr", Type: arrow.PrimitiveTypes.Int32, Nullable: true},
	{Name: "jockey", Type: arrow.BinaryTypes.String, Nullable: true},
	{Name: "trainer", Type: arrow.BinaryTypes.String, Nullable: true},
	{Name: "rc_time", Type: arrow.PrimitiveTypes.Float64, Nullable: true},
	{Name: "track", Type: arrow.BinaryTypes.String, Nullable: true},
	{Name: "weather", Type: arrow.BinaryTypes.String, Nullable: true},
	{Name: "distance", Type: arrow.PrimitiveTypes.Int32, Nullable: true},
	{Name: "odds", Type: arrow.PrimitiveTypes.Float64, Nullable: true},
	{Name: "rating", Type: arrow.PrimitiveTypes.Float64, Nullable: true},
}, nil)

// ColumnOrder Parquet 파일 칼럼 순서
// Python 출력과 정확히 일치하도록 순서를 고정합니다
var ColumnOrder = []string{
	"meet",
	"rc_date",
	"rc_no",
	"hr_no",
	"hr_name",
	"ord",
	"wg_hr",
	"jockey",
	"trainer",
	"rc_time",
	"track",
	"weather",
	"distance",
	"odds",
	"rating",
}