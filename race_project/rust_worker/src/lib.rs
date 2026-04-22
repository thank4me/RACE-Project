use pyo3::prelude::*;
use pyo3::types::PyDict;
use rayon::prelude::*;
use serde::Deserialize;

use serde::de::{self, Deserializer};

fn deserialize_int_from_string<'de, D>(deserializer: D) -> Result<Option<i32>, D::Error>
where
    D: Deserializer<'de>,
{
    #[derive(Deserialize)]
    #[serde(untagged)]
    enum IntOrStr {
        Int(i32),
        Str(String),
        Null
    }

    let value = IntOrStr::deserialize(deserializer)?;
    
    match value {
        IntOrStr::Null => Ok(None),
        IntOrStr::Int(n) => Ok(Some(n)),
        IntOrStr::Str(s) => {
            let cleaned = s.trim();
            if cleaned.is_empty() || cleaned.eq_ignore_ascii_case("nan") {
                Ok(None)
            } else {
                cleaned.parse::<i32>()
                    .map(Some)
                    .map_err(de::Error::custom)
            }
        }
    }
}

fn deserialize_string_any<'de, D>(deserializer: D) -> Result<String, D::Error>
where
    D: Deserializer<'de>,
{
    #[derive(Deserialize)]
    #[serde(untagged)]
    enum AnyType {
        Str(String),
        Int(i64),
        Float(f64),
        Bool(bool),
        Null
    }

    let value = AnyType::deserialize(deserializer)?;
    
    match value {
        AnyType::Str(s) => Ok(s),
        AnyType::Int(n) => Ok(n.to_string()),
        AnyType::Float(f) => Ok(f.to_string()),
        AnyType::Bool(b) => Ok(b.to_string()),
        AnyType::Null => Ok(String::new()),
    }
}

fn default_rating() -> f64 {
    1500.0
}

#[derive(Debug, Deserialize, Clone)]
struct RaceEntry {
    #[serde(rename = "rcDate")]
    rc_date: String,
    #[serde(deserialize_with = "deserialize_string_any")]
    meet: String,
    #[serde(rename = "rcNo", deserialize_with = "deserialize_int_from_string")]
    rc_no: Option<i32>,
    #[serde(rename = "hrNo")]
    hr_no: String,
    #[serde(rename = "wgBudam")]
    wg_budam: Option<f64>,
    #[serde(rename = "wgHr")]
    wg_hr: Option<f64>,
    #[serde(deserialize_with = "deserialize_int_from_string")]
    ord: Option<i32>,
    #[serde(deserialize_with = "deserialize_int_from_string", default)]
    rc_dist: Option<i32>,
    #[serde(default = "default_rating")]
    rating: f64,
}

#[pyclass]
struct RaceFeatureExtractor {
    elo_k_factor: f64,
    elo_initial: f64,
}

#[pymethods]
impl RaceFeatureExtractor {
    #[new]
    fn new() -> Self {
        RaceFeatureExtractor {
            elo_k_factor: 16.0,
            elo_initial: 1500.0,
        }
    }

    /// ✅ 병렬 배치 처리 엔트리 포인트
    /// Rayon을 이용하여 모든 CPU 코어에서 병렬 연산 수행
    /// 입력 순서는 100% 보장됨
    fn process_batch(&self, py: Python, races: Vec<Py<PyDict>>) -> PyResult<Vec<PyObject>> {
        // GIL 해제 후 병렬 연산 실행
        let results: Vec<PyObject> = py.allow_threads(|| {
            races.into_par_iter()
                .map(|race_obj| {
                    // 각 스레드에서 개별적으로 GIL 획득
                    Python::with_gil(|py| {
                        let race = race_obj.as_ref(py);
                        
                        // ✅ 피처 계산 로직 이식 진행중
                        let speed_score = self.calculate_speed_score(race);
                        let stamina_score = self.calculate_stamina_score(race);

                        // 결과 딕셔너리 생성
                        let result = PyDict::new(py);
                        result.set_item("early_speed_score", speed_score)?;
                        result.set_item("mid_stamina_score", stamina_score)?;

                        Ok(result.to_object(py))
                    })
                })
                .collect::<PyResult<Vec<_>>>()
                .unwrap()
        });

        Ok(results)
    }
}

impl RaceFeatureExtractor {
    const RATING_FACTOR: f64 = 1.0 / 400.0;
    const MIN_RATING: f64 = 100.0;
    const MAX_RATING: f64 = 3000.0;

    #[inline(always)]
    fn expected_score(rating_a: f64, rating_b: f64) -> f64 {
        1.0 / (1.0 + 10.0f64.powf((rating_b - rating_a) * Self::RATING_FACTOR))
    }

    /// ✅ Python EloPacer와 100% 동일한 로직
    /// 입력 순서, 계산 정밀도, 경계값 처리 완벽히 일치
    fn update_ratings_for_race(&self, race_results: &[RaceEntry]) -> std::collections::HashMap<String, f64> {
        let n = race_results.len();
        if n < 2 {
            return race_results.iter()
                .map(|r| (r.hr_no.clone(), r.rating.clamp(Self::MIN_RATING, Self::MAX_RATING)))
                .collect();
        }

        let effective_k = self.elo_k_factor / (n - 1) as f64;
        let mut new_ratings: std::collections::HashMap<_, _> = race_results.iter()
            .map(|r| (r.hr_no.clone(), r.rating))
            .collect();

        // ✅ O(n(n-1)/2) 최적화 - 각 쌍을 단 한번만 계산
        for i in 0..n {
            let a = &race_results[i];
            for j in (i + 1)..n {
                let b = &race_results[j];

                let exp_a = Self::expected_score(a.rating, b.rating);
                let delta = match a.ord.cmp(&b.ord) {
                    std::cmp::Ordering::Less => effective_k * (1.0 - exp_a),
                    std::cmp::Ordering::Equal => effective_k * (0.5 - exp_a),
                    std::cmp::Ordering::Greater => effective_k * (0.0 - exp_a),
                };

                *new_ratings.get_mut(&a.hr_no).unwrap() += delta;
                *new_ratings.get_mut(&b.hr_no).unwrap() -= delta;
            }
        }

        // 범위 클램핑
        new_ratings.values_mut().for_each(|r| *r = r.clamp(Self::MIN_RATING, Self::MAX_RATING));

        new_ratings
    }

    const _MAX_RANK_NORM: f64 = 12.0;
    const _RANK_GAIN_SCALE: f64 = 10.0;
    const _CONSISTENCY_SCALE: f64 = 5.0;
    const _MIN_SCORE: f64 = 0.1;
    const _NEUTRAL_SCORE: f64 = 0.5;

    /// ✅ 초반 스피드 점수 계산
    #[inline(always)]
    fn calculate_early_speed_score(&self, s1f_ords: &[i32]) -> f64 {
        if s1f_ords.is_empty() {
            return Self::_NEUTRAL_SCORE;
        }

        let avg = s1f_ords.iter().sum::<i32>() as f64 / s1f_ords.len() as f64;
        (1.0 - (avg / Self::_MAX_RANK_NORM)).max(Self::_MIN_SCORE)
    }

    /// ✅ 막판 스프린트 점수 계산
    #[inline(always)]
    fn calculate_final_sprint_score(&self, rank_gains: &[i32]) -> f64 {
        if rank_gains.is_empty() {
            return Self::_NEUTRAL_SCORE;
        }

        let avg_gain = rank_gains.iter().sum::<i32>() as f64 / rank_gains.len() as f64;
        let raw = Self::_NEUTRAL_SCORE + (avg_gain / Self::_RANK_GAIN_SCALE);
        
        raw.clamp(Self::_MIN_SCORE, 1.0)
    }

    /// ✅ 페이스 일관성 점수 계산
    #[inline(always)]
    fn calculate_pace_consistency(&self, ranks: &[i32]) -> f64 {
        if ranks.len() < 2 {
            return Self::_NEUTRAL_SCORE;
        }

        let n = ranks.len() as f64;
        let avg = ranks.iter().sum::<i32>() as f64 / n;
        let variance = ranks.iter()
            .map(|&r| (r as f64 - avg).powi(2))
            .sum::<f64>() / n;
        let volatility = variance.sqrt();
        
        (1.0 - (volatility / Self::_CONSISTENCY_SCALE)).max(Self::_MIN_SCORE)
    }

    #[inline(always)]
    fn calculate_speed_score(&self, _race: &PyDict) -> f64 {
        0.5
    }

    #[inline(always)]
    fn calculate_stamina_score(&self, _race: &PyDict) -> f64 {
        0.5
    }

    const Z_SCORE_SCALE_FACTOR: f64 = 3.0;
    const PHYSICAL_RATIO_BASE: f64 = 5.0;
    const DEFAULT_SCORE: f64 = 0.5;

    /// ✅ 경쟁력 지수 계산 - Python과 100% 동일 로직
    /// 모델 Feature Importance 1위 피처
    #[inline(always)]
    fn calculate_competitiveness_index(&self, current_rating: f64, all_ratings: &[f64]) -> f64 {
        if all_ratings.is_empty() {
            return Self::DEFAULT_SCORE;
        }

        let n = all_ratings.len() as f64;
        let average = all_ratings.iter().sum::<f64>() / n;
        
        let variance = all_ratings.iter()
            .map(|&r| (r - average).powi(2))
            .sum::<f64>() / n;
        
        let std_dev = variance.sqrt();
        
        if std_dev == 0.0 {
            return Self::DEFAULT_SCORE;
        }

        let z_score = (current_rating - average) / std_dev;
        let normalized = 0.5 + (z_score / Self::Z_SCORE_SCALE_FACTOR);
        
        normalized.clamp(0.0, 1.0)
    }

    /// ✅ 신체 효율 점수 계산 - Python과 100% 동일 로직
    /// 모델 Feature Importance 5위 피처
    #[inline(always)]
    fn calculate_physical_score(&self, weight: f64, payload: f64) -> f64 {
        if weight <= 0.0 {
            return Self::DEFAULT_SCORE;
        }

        let ratio = payload / weight;
        let normalized = 1.0 - (ratio * Self::PHYSICAL_RATIO_BASE);
        
        normalized.clamp(0.0, 1.0)
    }

    /// ✅ 게이트 위치 이점 점수 계산
    #[inline(always)]
    fn calculate_gate_position_score(&self, gate_position: i32, recent_positions: &[i32]) -> f64 {
        let gate_advantage = if gate_position > 0 {
            (1.0 - (gate_position - 1) as f64 * 0.1).max(0.0)
        } else {
            Self::DEFAULT_SCORE
        };

        let position_stability = if recent_positions.len() >= 2 {
            let n = recent_positions.len() as f64;
            let avg = recent_positions.iter().sum::<i32>() as f64 / n;
            let variance = recent_positions.iter()
                .map(|&p| (p as f64 - avg).powi(2))
                .sum::<f64>() / n;
            let std_dev = variance.sqrt();
            
            1.0 - (std_dev / 5.0).min(1.0)
        } else {
            Self::DEFAULT_SCORE
        };

        gate_advantage * 0.6 + position_stability * 0.4
    }

    /// ✅ 안정성 점수 계산
    #[inline(always)]
    fn calculate_stability_score(&self, recent_ranks: &[i32]) -> f64 {
        if recent_ranks.len() < 2 {
            return Self::DEFAULT_SCORE;
        }

        let n = recent_ranks.len() as f64;
        let avg = recent_ranks.iter().sum::<i32>() as f64 / n;
        let variance = recent_ranks.iter()
            .map(|&r| (r as f64 - avg).powi(2))
            .sum::<f64>() / n;
        let std_dev = variance.sqrt();
        
        1.0 - (std_dev / 5.0).min(1.0)
    }

    /// ✅ 경쟁 강도 계산
    #[inline(always)]
    fn calculate_competition_intensity(&self, all_entries_avg_ranks: &[f64]) -> f64 {
        if all_entries_avg_ranks.is_empty() {
            return Self::DEFAULT_SCORE;
        }

        let leading_count = all_entries_avg_ranks.iter()
            .filter(|&&rank| rank <= 3.0)
            .count() as f64;

        (leading_count / all_entries_avg_ranks.len() as f64).min(1.0)
    }

    // ✅ 상호작용 피처 모음
    #[inline(always)]
    fn elo_uncertainty_interaction(elo: f64, uncertainty: f64) -> f64 {
        elo / (1.0 + uncertainty)
    }

    #[inline(always)]
    fn payload_weight_interaction(payload: f64, weight: f64) -> f64 {
        if weight <= 0.0 {
            return 0.1;
        }
        payload / weight
    }

    #[inline(always)]
    fn elo_synergy_interaction(elo: f64, jk_synergy: f64, tr_synergy: f64) -> f64 {
        elo * (1.0 + jk_synergy + tr_synergy)
    }

    #[inline(always)]
    fn physical_synergy_interaction(physical: f64, jk_synergy: f64, tr_synergy: f64) -> f64 {
        physical * (1.0 + jk_synergy + tr_synergy)
    }

    const POSITION_GAIN_SCALE: f64 = 10.0;
    const MAX_HORSES_IN_RACE: f64 = 12.0;
    const PASS_ABILITY_MULTIPLIER: f64 = 1.2;

    /// ✅ 순위 상승 지수 계산
    #[inline(always)]
    fn calculate_position_gain_index(&self, gains: &[i32]) -> f64 {
        if gains.is_empty() {
            return Self::DEFAULT_SCORE;
        }

        let avg_gain = gains.iter().sum::<i32>() as f64 / gains.len() as f64;
        (Self::DEFAULT_SCORE + (avg_gain / Self::POSITION_GAIN_SCALE)).clamp(0.0, 1.0)
    }

    /// ✅ G1F 상대 순위 계산
    #[inline(always)]
    fn calculate_g1f_relative_rank(&self, g1f_ranks: &[i32]) -> f64 {
        if g1f_ranks.is_empty() {
            return Self::DEFAULT_SCORE;
        }

        let avg_rank = g1f_ranks.iter().sum::<i32>() as f64 / g1f_ranks.len() as f64;
        (1.0 - (avg_rank / Self::MAX_HORSES_IN_RACE)).max(0.1)
    }

    /// ✅ 추입 능력 지수
    #[inline(always)]
    fn calculate_pass_ability(&self, position_gain: f64) -> f64 {
        (position_gain * Self::PASS_ABILITY_MULTIPLIER).min(1.0)
    }

    /// ✅ 클로저 잠재력 종합 점수
    #[inline(always)]
    fn calculate_closer_potential_score(&self, position_gain: f64, g1f_rank: f64) -> f64 {
        (position_gain + g1f_rank) / 2.0
    }
}

#[pyfunction]
fn check_data_sync(expected_rows: usize, actual_rows: usize) -> String {
    if expected_rows == actual_rows {
        "[SUCCESS] 데이터 정합성 확인 완료".to_string()
    } else {
        format!("[FAIL] 행 수 불일치: {} != {}", expected_rows, actual_rows)
    }
}

#[pyfunction]
fn validate_race_data(json_data: String) -> PyResult<String> {
    let entries: Vec<RaceEntry> = match serde_json::from_str(&json_data) {
        Ok(data) => data,
        Err(e) => return Ok(format!("[FAIL] JSON 파싱 오류: {}", e)),
    };

    for (i, entry) in entries.iter().enumerate() {
        if entry.rc_date.is_empty() {
            return Ok(format!("[FAIL] [Row {}] rcDate가 비어 있음", i));
        }
        if entry.hr_no.is_empty() || entry.hr_no == "nan" {
            return Ok(format!("[FAIL] [Row {}] hrNo가 유효하지 않음", i));
        }

        if let Some(budam) = entry.wg_budam {
            if budam < 40.0 || budam > 75.0 {
                return Ok(format!("[FAIL] [Row {}] 부담중량 이상치 감지: {}kg", i, budam));
            }
        }
        
        if let Some(weight) = entry.wg_hr {
            if weight > 0.0 && (weight < 200.0 || weight > 650.0) {
                return Ok(format!("[FAIL] [Row {}] 마체중 이상치 감지: {}kg", i, weight));
            }
        }

        let meet_code = match entry.meet.as_str() {
            "1" | "서울" | "서울경마장" => 1,
            "2" | "부경" | "부산" | "부산경마장" | "부산경남" => 2,
            "3" | "제주" | "제주경마장" => 3,
            _ => 0
        };
        
        if meet_code == 0 {
            return Ok(format!("[FAIL] [Row {}] 잘못된 경마장 코드: {}", i, entry.meet));
        }
    }

    Ok(format!("[RUST SUCCESS] 정합성 검증 통과 (총 {}건)", entries.len()))
}

#[pymodule]
fn rust_worker(_py: Python, m: &PyModule) -> PyResult<()> {
    m.add_class::<RaceFeatureExtractor>()?;
    m.add_function(wrap_pyfunction!(check_data_sync, m)?)?;
    m.add_function(wrap_pyfunction!(validate_race_data, m)?)?;
    Ok(())
}