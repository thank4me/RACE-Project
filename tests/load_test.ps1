# RACE 부하테스트 스크립트
# Go 서버(3002) vs Rust 서버(3001) 응답 시간 비교

param(
    [int]$Duration = 30,      # 테스트 지속 시간(초)
    [int]$Connections = 100,  # 동시 연결 수
    [int]$Rate = 1000        # 초당 요청 수
)

$ErrorActionPreference = "Stop"

# bombardier 경로 확인
$bombardier = "$env:GOPATH\bin\bombardier.exe"
if (-not (Test-Path $bombardier)) {
    $bombardier = "$env:USERPROFILE\go\bin\bombardier.exe"
}
if (-not (Test-Path $bombardier)) {
    Write-Error "bombardier not found. Run: go install github.com/codesenberg/bombardier@latest"
    exit 1
}

# 테스트 데이터 (31개 피처, batch_size=1)
$testData = @{
    features = @(
        0.5, 0.3, 0.7, 0.4, 0.6,  # 5개
        0.5, 0.5, 0.5, 0.5, 0.5,  # 10개
        0.5, 0.5, 0.5, 0.5, 0.5,  # 15개
        0.5, 0.5, 0.5, 0.5, 0.5,  # 20개
        0.5, 0.5, 0.5, 0.5, 0.5,  # 25개
        0.5, 0.5, 0.5, 0.5, 0.5,  # 30개
        0.5                       # 31개
    )
    batch_size = 1
} | ConvertTo-Json -Compress

$testData | Out-File -FilePath "tests/test_payload.json" -Encoding UTF8

Write-Host "========================================"
Write-Host "RACE Load Test - Go vs Rust"
Write-Host "========================================"
Write-Host "Duration:    $Duration seconds"
Write-Host "Connections: $Connections"
Write-Host "Rate:        $Rate req/sec"
Write-Host "Payload:     31 features, batch_size=1"
Write-Host ""

# 서버 상태 확인
function Test-ServerHealth($url, $name) {
    try {
        $resp = Invoke-RestMethod -Uri "$url/health" -Method GET -TimeoutSec 5
        Write-Host "✅ $name is ONLINE" -ForegroundColor Green
        return $true
    } catch {
        Write-Host "❌ $name is OFFLINE" -ForegroundColor Red
        return $false
    }
}

# 부하테스트 실행 함수
function Run-LoadTest($url, $name) {
    Write-Host ""
    Write-Host "----------------------------------------"
    Write-Host "Testing $name ($url)"
    Write-Host "----------------------------------------"

    $output = & $bombardier `
        -c $Connections `
        -d ${Duration}s `
        -r $Rate `
        -m POST `
        -f "tests/test_payload.json" `
        -t "application/json" `
        --print=r `
        $url/predict 2>&1

    # 결과 파싱
    $output | ForEach-Object { Write-Host $_ }

    # Latency 추출 (평균, P99)
    $avgMatch = $output | Select-String "Avg:\s+([\d.]+)"
    $p99Match = $output | Select-String "99%\s+in\s+([\d.]+)"

    $result = @{
        Name = $name
        AvgLatency = if ($avgMatch) { $avgMatch.Matches[0].Groups[1].Value } else { "N/A" }
        P99Latency = if ($p99Match) { $p99Match.Matches[0].Groups[1].Value } else { "N/A" }
        RawOutput = $output -join "`n"
    }

    return $result
}

# 메인 실행
$rustOnline = Test-ServerHealth "http://localhost:3001" "Rust Server (3001)"
$goOnline = Test-ServerHealth "http://localhost:3002" "Go Server (3002)"

if (-not $rustOnline) {
    Write-Host ""
    Write-Host "Rust 서버를 먼저 시작하세요:"
    Write-Host "  cd race_project/rust_worker"
    Write-Host "  cargo run --release --bin server -- models/model.onnx"
    exit 1
}

if (-not $goOnline) {
    Write-Host ""
    Write-Host "Go 서버를 먼저 시작하세요:"
    Write-Host "  cd serving"
    Write-Host "  .\server.exe"
    exit 1
}

Write-Host ""
Write-Host "두 서버 모두 준비됨. 5초 후 테스트 시작..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# Rust 서버 테스트
$rustResult = Run-LoadTest "http://localhost:3001" "Rust"

# 잠시 대기
Start-Sleep -Seconds 3

# Go 서버 테스트
$goResult = Run-LoadTest "http://localhost:3002" "Go"

# 결과 비교
Write-Host ""
Write-Host "========================================"
Write-Host "Results Comparison"
Write-Host "========================================"

Write-Host ""
Write-Host "Rust Server (3001):"
Write-Host "  Avg Latency: $($rustResult.AvgLatency)"
Write-Host "  P99 Latency: $($rustResult.P99Latency)"

Write-Host ""
Write-Host "Go Server (3002):"
Write-Host "  Avg Latency: $($goResult.AvgLatency)"
Write-Host "  P99 Latency: $($goResult.P99Latency)"

# Go/Rust 비율 계산
try {
    $rustAvg = [double]$rustResult.AvgLatency
    $goAvg = [double]$goResult.AvgLatency
    $ratio = ($goAvg / $rustAvg) * 100

    Write-Host ""
    Write-Host "Go/Rust Latency Ratio: $([math]::Round($ratio, 1))%"

    if ($ratio -le 110) {
        Write-Host "✅ PASS: Go latency within 10% of Rust" -ForegroundColor Green
    } else {
        Write-Host "⚠️ WARNING: Go latency exceeds 110% of Rust" -ForegroundColor Yellow
    }
} catch {
    Write-Host "⚠️ Could not calculate ratio (parsing error)" -ForegroundColor Yellow
}

# 결과 저장
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$results = @{
    timestamp = $timestamp
    duration = $Duration
    connections = $Connections
    rate = $Rate
    rust = $rustResult
    go = $goResult
} | ConvertTo-Json -Depth 5

$results | Out-File -FilePath "tests/load_test_results_$timestamp.json" -Encoding UTF8
Write-Host ""
Write-Host "Results saved to: tests/load_test_results_$timestamp.json"
