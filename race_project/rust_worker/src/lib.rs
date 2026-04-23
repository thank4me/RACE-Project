use pyo3::prelude::*;
use pyo3::types::PyDict;
use serde::Deserialize;
use serde::de::{self, Deserializer};
use std::collections::HashMap;
use std::path::Path;
use ort::session::Session;
use ort::session::builder::GraphOptimizationLevel;
use ort::value::{Tensor, TensorValueType};
use ndarray::Array2;

fn extract_i32(obj: Option<&PyAny>) -> Option<i32> {
    let obj = obj?;
    if let Ok(n) = obj.extract::<i32>() { return Some(n); }
    if let Ok(f) = obj.extract::<f64>() { if !f.is_nan() { return Some(f as i32); } }
    if let Ok(s) = obj.extract::<String>() { if let Ok(n) = s.parse::<i32>() { return Some(n); } }
    None
}

fn extract_f64(obj: Option<&PyAny>) -> Option<f64> {
    let obj = obj?;
    if let Ok(f) = obj.extract::<f64>() { if !f.is_nan() { return Some(f); } }
    if let Ok(s) = obj.extract::<String>() { if let Ok(f) = s.parse::<f64>() { if !f.is_nan() { return Some(f); } } }
    None
}

fn extract_string(obj: Option<&PyAny>) -> Option<String> {
    let obj = obj?;
    if let Ok(s) = obj.extract::<String>() { return Some(s); }
    if let Ok(n) = obj.extract::<i64>() { return Some(n.to_string()); }
    None
}

fn deserialize_int_from_string<'de, D>(deserializer: D) -> Result<Option<i32>, D::Error>
where
    D: Deserializer<'de>,
{
    #[derive(Deserialize)]
    #[serde(untagged)]
    enum IntOrStr {
        Int(i32),
        Str(String),
        Null,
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
                cleaned.parse::<i32>().map(Some).map_err(de::Error::custom)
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
        Null,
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

fn default_rating() -> f64 { 1500.0 }

#[derive(Debug, Deserialize, Clone)]
struct RaceEntry {
    #[serde(rename = "rcDate", default)]
    rc_date: String,
    #[serde(deserialize_with = "deserialize_string_any", default)]
    meet: String,
    #[serde(rename = "rcNo", deserialize_with = "deserialize_int_from_string", default)]
    rc_no: Option<i32>,
    #[serde(rename = "hrNo", default)]
    hr_no: String,
    #[serde(rename = "wgBudam", default)]
    wg_budam: Option<f64>,
    #[serde(rename = "wgHr", default)]
    wg_hr: Option<f64>,
    #[serde(deserialize_with = "deserialize_int_from_string", default)]
    ord: Option<i32>,
    #[serde(rename = "rcDist", deserialize_with = "deserialize_int_from_string", default)]
    rc_dist: Option<i32>,
    #[serde(default = "default_rating")]
    rating: f64,
}

#[derive(Debug, Clone)]
struct HorseHistory {
    rating: f64,
    recent_s1f_ords: Vec<i32>,
    recent_g1f_ords: Vec<i32>,
    recent_ranks: Vec<i32>,
    recent_positions: Vec<i32>,
    recent_weights: Vec<f64>,
    recent_payloads: Vec<f64>,
    recent_rank_gains: Vec<i32>,
    total_races: i32,
    latent_ability: f64,
    uncertainty: f64,
}

impl HorseHistory {
    fn new(initial_rating: f64) -> Self {
        Self {
            rating: initial_rating,
            recent_s1f_ords: Vec::new(),
            recent_g1f_ords: Vec::new(),
            recent_ranks: Vec::new(),
            recent_positions: Vec::new(),
            recent_weights: Vec::new(),
            recent_payloads: Vec::new(),
            recent_rank_gains: Vec::new(),
            total_races: 0,
            latent_ability: 100.0,
            uncertainty: 10.0,
        }
    }

    fn update(&mut self, s1f_ord: i32, g1f_ord: i32, rank: i32, position: i32, weight: f64, payload: f64) {
        if s1f_ord != 99 {
            self.recent_s1f_ords.push(s1f_ord);
            if self.recent_s1f_ords.len() > 5 { self.recent_s1f_ords.remove(0); }
        }
        if g1f_ord != 99 {
            self.recent_g1f_ords.push(g1f_ord);
            if self.recent_g1f_ords.len() > 5 { self.recent_g1f_ords.remove(0); }
        }
        if rank != 99 {
            self.recent_ranks.push(rank);
            if self.recent_ranks.len() > 5 { self.recent_ranks.remove(0); }
            
            let rank_gain = if g1f_ord != 99 { g1f_ord - rank } else { 0 };
            self.recent_rank_gains.push(rank_gain);
            if self.recent_rank_gains.len() > 5 { self.recent_rank_gains.remove(0); }
        }
        if position > 0 {
            self.recent_positions.push(position);
            if self.recent_positions.len() > 5 { self.recent_positions.remove(0); }
        }
        if weight > 0.0 {
            self.recent_weights.push(weight);
            if self.recent_weights.len() > 5 { self.recent_weights.remove(0); }
        }
        if payload > 0.0 {
            self.recent_payloads.push(payload);
            if self.recent_payloads.len() > 5 { self.recent_payloads.remove(0); }
        }
        self.total_races += 1;
    }
}

#[pyclass]
struct RaceFeatureExtractor {
    elo_k_factor: f64,
    elo_initial: f64,
    history: HashMap<String, HorseHistory>,
}

#[pymethods]

impl RaceFeatureExtractor {
    #[new]
    fn new() -> Self {
        RaceFeatureExtractor {
            elo_k_factor: 16.0,
            elo_initial: 1500.0,
            history: HashMap::new(),
        }
    }

    fn process_batch(&mut self, py: Python, races: Vec<Py<PyDict>>) -> PyResult<Vec<PyObject>> {
        let mut results: Vec<Option<PyObject>> = vec![None; races.len()];
        let mut current_race_group: Vec<usize> = Vec::new();
        let mut current_race_id: String = String::new();
        
        for i in 0..races.len() {
            let race = races[i].as_ref(py);
            
            let rc_date: String = extract_string(race.get_item("rcDate").ok().flatten()).unwrap_or_default();
            let meet: String = extract_string(race.get_item("meet").ok().flatten()).unwrap_or_default();
            let rc_no: i32 = extract_i32(race.get_item("rcNo").ok().flatten()).unwrap_or(-1);
            
            let race_id = format!("{}-{}-{}", rc_date, meet, rc_no);
            
            if race_id != current_race_id && !current_race_group.is_empty() {
                self.process_race_group(py, &races, &current_race_group, &mut results)?;
                current_race_group.clear();
            }
            
            current_race_id = race_id;
            current_race_group.push(i);
        }
        
        if !current_race_group.is_empty() {
            self.process_race_group(py, &races, &current_race_group, &mut results)?;
        }
        
        Ok(results.into_iter().map(|x| x.unwrap()).collect())
    }
}

impl RaceFeatureExtractor {
    fn process_race_group(
        &mut self, 
        py: Python, 
        races: &[Py<PyDict>], 
        indices: &[usize], 
        results: &mut Vec<Option<PyObject>>
    ) -> PyResult<()> {
        let mut all_ratings = Vec::with_capacity(indices.len());
        let mut all_avg_ranks = Vec::with_capacity(indices.len());
        
        for &idx in indices {
            let race = races[idx].as_ref(py);
            let hr_no: String = extract_string(race.get_item("hrNo").ok().flatten()).unwrap_or_default();
            
            let hist = self.history.entry(hr_no.clone()).or_insert_with(|| HorseHistory::new(self.elo_initial));
            all_ratings.push(hist.rating);
            
            if !hist.recent_ranks.is_empty() {
                let sum: i32 = hist.recent_ranks.iter().sum();
                let avg = sum as f64 / hist.recent_ranks.len() as f64;
                all_avg_ranks.push(avg);
            } else {
                all_avg_ranks.push(7.0); 
            }
        }
        
        let mut race_results = Vec::with_capacity(indices.len());
        
        for &idx in indices {
            let race = races[idx].as_ref(py);
            let hr_no: String = extract_string(race.get_item("hrNo").ok().flatten()).unwrap_or_default();
            
            let hist = self.history.get(&hr_no).unwrap();
            
            let weight: f64 = extract_f64(race.get_item("wgHr").ok().flatten()).unwrap_or(500.0);
            let payload: f64 = extract_f64(race.get_item("wgBudam").ok().flatten()).unwrap_or(55.0);
            let gate_position: i32 = extract_i32(race.get_item("chulNo").ok().flatten()).unwrap_or(0);
            
            let early_speed_score = self.calculate_early_speed_score(&hist.recent_s1f_ords);
            let final_sprint_score = self.calculate_final_sprint_score(&hist.recent_rank_gains);
            let pace_consistency = self.calculate_pace_consistency(&hist.recent_ranks);
            let competitiveness_index = self.calculate_competitiveness_index(hist.rating, &all_ratings);
            let physical_score = self.calculate_physical_score(weight, payload);
            let gate_position_advantage = self.calculate_gate_position_score(gate_position, &hist.recent_positions);
            let rank_stability = self.calculate_stability_score(&hist.recent_ranks);
            let leading_contenders_count = self.calculate_competition_intensity(&all_avg_ranks);
            let position_gain_index = self.calculate_position_gain_index(&hist.recent_rank_gains);
            let g1f_relative_rank = self.calculate_g1f_relative_rank(&hist.recent_g1f_ords);
            let pass_ability = self.calculate_pass_ability(position_gain_index);
            let closer_potential_score = self.calculate_closer_potential_score(position_gain_index, g1f_relative_rank);
            
            let elo_uncertainty_interaction = Self::elo_uncertainty_interaction(hist.rating, hist.uncertainty);
            let payload_weight_interaction = Self::payload_weight_interaction(payload, weight);
            
            let mid_stamina_score = 0.5;
            let synergy_intensity = 0.5;
            let track_affinity = 0.5;
            let distance_specialization = 0.5;
            let rest_recovery_effect = 0.5;
            let condition_adaptability = 0.5;
            let performance_acceleration = 0.5;
            let synergy_effect_score = 0.5;
            let pace_topology_pattern = 0.5;
            let pace_congestion_index = 0.5;
            let stamina_decay_factor = 0.5;
            let elo_synergy_interaction = hist.rating;
            let physical_synergy_interaction = physical_score;
            
            let result_dict = PyDict::new(py);
            result_dict.set_item("early_speed_score", early_speed_score)?;
            result_dict.set_item("mid_stamina_score", mid_stamina_score)?;
            result_dict.set_item("final_sprint_score", final_sprint_score)?;
            result_dict.set_item("pace_consistency", pace_consistency)?;
            result_dict.set_item("competitiveness_index", competitiveness_index)?;
            result_dict.set_item("physical_score", physical_score)?;
            result_dict.set_item("gate_position_advantage", gate_position_advantage)?;
            result_dict.set_item("rank_stability", rank_stability)?;
            result_dict.set_item("leading_contenders_count", leading_contenders_count)?;
            result_dict.set_item("position_gain_index", position_gain_index)?;
            result_dict.set_item("g1f_relative_rank", g1f_relative_rank)?;
            result_dict.set_item("pass_ability", pass_ability)?;
            result_dict.set_item("closer_potential_score", closer_potential_score)?;
            result_dict.set_item("elo_uncertainty_interaction", elo_uncertainty_interaction)?;
            result_dict.set_item("payload_weight_interaction", payload_weight_interaction)?;
            
            result_dict.set_item("synergy_intensity", synergy_intensity)?;
            result_dict.set_item("track_affinity", track_affinity)?;
            result_dict.set_item("distance_specialization", distance_specialization)?;
            result_dict.set_item("rest_recovery_effect", rest_recovery_effect)?;
            result_dict.set_item("condition_adaptability", condition_adaptability)?;
            result_dict.set_item("performance_acceleration", performance_acceleration)?;
            result_dict.set_item("synergy_effect_score", synergy_effect_score)?;
            result_dict.set_item("pace_topology_pattern", pace_topology_pattern)?;
            result_dict.set_item("pace_congestion_index", pace_congestion_index)?;
            result_dict.set_item("stamina_decay_factor", stamina_decay_factor)?;
            result_dict.set_item("elo_synergy_interaction", elo_synergy_interaction)?;
            result_dict.set_item("physical_synergy_interaction", physical_synergy_interaction)?;
            
            result_dict.set_item("elo_rating", hist.rating)?;
            result_dict.set_item("latent_ability", hist.latent_ability)?;
            result_dict.set_item("uncertainty", hist.uncertainty)?;
            
            result_dict.set_item("rust_optimized_feature_1", 0.0)?;
            result_dict.set_item("rust_optimized_feature_2", 0.0)?;
            
            results[idx] = Some(result_dict.to_object(py));
            
            let ord: i32 = extract_i32(race.get_item("ord").ok().flatten()).unwrap_or(99);
            
            race_results.push(RaceEntry {
                rc_date: String::new(), meet: String::new(), rc_no: None,
                hr_no: hr_no.clone(),
                wg_budam: None, wg_hr: None, rc_dist: None,
                ord: Some(ord),
                rating: hist.rating,
            });
        }
        
        let new_ratings = self.update_ratings_for_race(&race_results);
        
        for &idx in indices {
            let race = races[idx].as_ref(py);
            let hr_no: String = extract_string(race.get_item("hrNo").ok().flatten()).unwrap_or_default();
            
            let ord: i32 = extract_i32(race.get_item("ord").ok().flatten()).unwrap_or(99);
            let s1f_ord: i32 = extract_i32(race.get_item("s1fOrd").ok().flatten()).unwrap_or(99);
            let g1f_ord: i32 = extract_i32(race.get_item("g1fOrd").ok().flatten()).unwrap_or(99);
            let weight: f64 = extract_f64(race.get_item("wgHr").ok().flatten()).unwrap_or(500.0);
            let payload: f64 = extract_f64(race.get_item("wgBudam").ok().flatten()).unwrap_or(55.0);
            let gate_position: i32 = extract_i32(race.get_item("chulNo").ok().flatten()).unwrap_or(0);
            
            let hist = self.history.get_mut(&hr_no).unwrap();
            hist.update(s1f_ord, g1f_ord, ord, gate_position, weight, payload);
            
            if let Some(&new_rating) = new_ratings.get(&hr_no) {
                hist.rating = new_rating;
            }
        }
        
        Ok(())
    }

    const RATING_FACTOR: f64 = 1.0 / 400.0;
    const MIN_RATING: f64 = 100.0;
    const MAX_RATING: f64 = 3000.0;

    #[inline(always)]
    fn expected_score(rating_a: f64, rating_b: f64) -> f64 {
        1.0 / (1.0 + 10.0f64.powf((rating_b - rating_a) * Self::RATING_FACTOR))
    }

    fn update_ratings_for_race(&self, race_results: &[RaceEntry]) -> HashMap<String, f64> {
        let n = race_results.len();
        if n < 2 {
            return race_results.iter()
                .map(|r| (r.hr_no.clone(), r.rating.clamp(Self::MIN_RATING, Self::MAX_RATING)))
                .collect();
        }

        let effective_k = self.elo_k_factor / (n - 1) as f64;
        let mut new_ratings: HashMap<_, _> = race_results.iter()
            .map(|r| (r.hr_no.clone(), r.rating))
            .collect();

        for i in 0..n {
            let a = &race_results[i];
            for j in (i + 1)..n {
                let b = &race_results[j];

                let exp_a = Self::expected_score(a.rating, b.rating);
                let ord_a = a.ord.unwrap_or(99);
                let ord_b = b.ord.unwrap_or(99);

                let delta = match ord_a.cmp(&ord_b) {
                    std::cmp::Ordering::Less => effective_k * (1.0 - exp_a),
                    std::cmp::Ordering::Equal => effective_k * (0.5 - exp_a),
                    std::cmp::Ordering::Greater => effective_k * (0.0 - exp_a),
                };

                *new_ratings.get_mut(&a.hr_no).unwrap() += delta;
                *new_ratings.get_mut(&b.hr_no).unwrap() -= delta;
            }
        }

        new_ratings.values_mut().for_each(|r| *r = r.clamp(Self::MIN_RATING, Self::MAX_RATING));
        new_ratings
    }

    const _MAX_RANK_NORM: f64 = 12.0;
    const _RANK_GAIN_SCALE: f64 = 10.0;
    const _CONSISTENCY_SCALE: f64 = 5.0;
    const _MIN_SCORE: f64 = 0.1;
    const _NEUTRAL_SCORE: f64 = 0.5;

    #[inline(always)]
    fn calculate_early_speed_score(&self, s1f_ords: &[i32]) -> f64 {
        if s1f_ords.is_empty() { return Self::_NEUTRAL_SCORE; }
        let avg = s1f_ords.iter().sum::<i32>() as f64 / s1f_ords.len() as f64;
        (1.0 - (avg / Self::_MAX_RANK_NORM)).max(Self::_MIN_SCORE)
    }

    #[inline(always)]
    fn calculate_final_sprint_score(&self, rank_gains: &[i32]) -> f64 {
        if rank_gains.is_empty() { return Self::_NEUTRAL_SCORE; }
        let avg_gain = rank_gains.iter().sum::<i32>() as f64 / rank_gains.len() as f64;
        let raw = Self::_NEUTRAL_SCORE + (avg_gain / Self::_RANK_GAIN_SCALE);
        raw.clamp(Self::_MIN_SCORE, 1.0)
    }

    #[inline(always)]
    fn calculate_pace_consistency(&self, ranks: &[i32]) -> f64 {
        if ranks.len() < 2 { return Self::_NEUTRAL_SCORE; }
        let n = ranks.len() as f64;
        let avg = ranks.iter().sum::<i32>() as f64 / n;
        let variance = ranks.iter().map(|&r| (r as f64 - avg).powi(2)).sum::<f64>() / n;
        let volatility = variance.sqrt();
        (1.0 - (volatility / Self::_CONSISTENCY_SCALE)).max(Self::_MIN_SCORE)
    }

    const Z_SCORE_SCALE_FACTOR: f64 = 3.0;
    const PHYSICAL_RATIO_BASE: f64 = 5.0;
    const DEFAULT_SCORE: f64 = 0.5;

    #[inline(always)]
    fn calculate_competitiveness_index(&self, current_rating: f64, all_ratings: &[f64]) -> f64 {
        if all_ratings.is_empty() { return Self::DEFAULT_SCORE; }
        let n = all_ratings.len() as f64;
        let average = all_ratings.iter().sum::<f64>() / n;
        let variance = all_ratings.iter().map(|&r| (r - average).powi(2)).sum::<f64>() / n;
        let std_dev = variance.sqrt();
        
        if std_dev == 0.0 { return Self::DEFAULT_SCORE; }
        let z_score = (current_rating - average) / std_dev;
        let normalized = 0.5 + (z_score / Self::Z_SCORE_SCALE_FACTOR);
        normalized.clamp(0.0, 1.0)
    }

    #[inline(always)]
    fn calculate_physical_score(&self, weight: f64, payload: f64) -> f64 {
        if weight <= 0.0 { return Self::DEFAULT_SCORE; }
        let ratio = payload / weight;
        let normalized = 1.0 - (ratio * Self::PHYSICAL_RATIO_BASE);
        normalized.clamp(0.0, 1.0)
    }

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
            let variance = recent_positions.iter().map(|&p| (p as f64 - avg).powi(2)).sum::<f64>() / n;
            let std_dev = variance.sqrt();
            1.0 - (std_dev / 5.0).min(1.0)
        } else {
            Self::DEFAULT_SCORE
        };

        gate_advantage * 0.6 + position_stability * 0.4
    }

    #[inline(always)]
    fn calculate_stability_score(&self, recent_ranks: &[i32]) -> f64 {
        if recent_ranks.len() < 2 { return Self::DEFAULT_SCORE; }
        let n = recent_ranks.len() as f64;
        let avg = recent_ranks.iter().sum::<i32>() as f64 / n;
        let variance = recent_ranks.iter().map(|&r| (r as f64 - avg).powi(2)).sum::<f64>() / n;
        let std_dev = variance.sqrt();
        1.0 - (std_dev / 5.0).min(1.0)
    }

    #[inline(always)]
    fn calculate_competition_intensity(&self, all_entries_avg_ranks: &[f64]) -> f64 {
        if all_entries_avg_ranks.is_empty() { return Self::DEFAULT_SCORE; }
        let leading_count = all_entries_avg_ranks.iter().filter(|&&rank| rank <= 3.0).count() as f64;
        (leading_count / all_entries_avg_ranks.len() as f64).min(1.0)
    }

    #[inline(always)]
    fn elo_uncertainty_interaction(elo: f64, uncertainty: f64) -> f64 {
        elo / (1.0 + uncertainty)
    }

    #[inline(always)]
    fn payload_weight_interaction(payload: f64, weight: f64) -> f64 {
        if weight <= 0.0 { return 0.1; }
        payload / weight
    }

    const POSITION_GAIN_SCALE: f64 = 10.0;
    const MAX_HORSES_IN_RACE: f64 = 12.0;
    const PASS_ABILITY_MULTIPLIER: f64 = 1.2;

    #[inline(always)]
    fn calculate_position_gain_index(&self, gains: &[i32]) -> f64 {
        if gains.is_empty() { return Self::DEFAULT_SCORE; }
        let avg_gain = gains.iter().sum::<i32>() as f64 / gains.len() as f64;
        (Self::DEFAULT_SCORE + (avg_gain / Self::POSITION_GAIN_SCALE)).clamp(0.0, 1.0)
    }

    #[inline(always)]
    fn calculate_g1f_relative_rank(&self, g1f_ranks: &[i32]) -> f64 {
        if g1f_ranks.is_empty() { return Self::DEFAULT_SCORE; }
        let avg_rank = g1f_ranks.iter().sum::<i32>() as f64 / g1f_ranks.len() as f64;
        (1.0 - (avg_rank / Self::MAX_HORSES_IN_RACE)).max(0.1)
    }

    #[inline(always)]
    fn calculate_pass_ability(&self, position_gain: f64) -> f64 {
        (position_gain * Self::PASS_ABILITY_MULTIPLIER).min(1.0)
    }

    #[inline(always)]
    fn calculate_closer_potential_score(&self, position_gain: f64, g1f_rank: f64) -> f64 {
        (position_gain + g1f_rank) / 2.0
    }
}

#[pyfunction]
fn check_data_sync(expected_rows: usize, actual_rows: usize) -> String {
    if expected_rows == actual_rows { "[SUCCESS] 데이터 정합성 확인 완료".to_string() } 
    else { format!("[FAIL] 행 수 불일치: {} != {}", expected_rows, actual_rows) }
}

#[pyfunction]
fn validate_race_data(json_data: String) -> PyResult<String> {
    let entries: Vec<RaceEntry> = match serde_json::from_str(&json_data) {
        Ok(data) => data,
        Err(e) => return Ok(format!("[FAIL] JSON 파싱 오류: {}", e)),
    };

    for (i, entry) in entries.iter().enumerate() {
        if entry.rc_date.is_empty() { return Ok(format!("[FAIL] [Row {}] rcDate가 비어 있음", i)); }
        if entry.hr_no.is_empty() || entry.hr_no == "nan" { return Ok(format!("[FAIL] [Row {}] hrNo가 유효하지 않음", i)); }
        if let Some(budam) = entry.wg_budam { if budam < 40.0 || budam > 75.0 { return Ok(format!("[FAIL] [Row {}] 부담중량 이상치 감지: {}kg", i, budam)); } }
        if let Some(weight) = entry.wg_hr { if weight > 0.0 && (weight < 200.0 || weight > 650.0) { return Ok(format!("[FAIL] [Row {}] 마체중 이상치 감지: {}kg", i, weight)); } }

        let meet_code = match entry.meet.as_str() {
            "1" | "서울" | "서울경마장" => 1,
            "2" | "부경" | "부산" | "부산경마장" | "부산경남" => 2,
            "3" | "제주" | "제주경마장" => 3,
            _ => 0
        };
        if meet_code == 0 { return Ok(format!("[FAIL] [Row {}] 잘못된 경마장 코드: {}", i, entry.meet)); }
    }
    Ok(format!("[RUST SUCCESS] 정합성 검증 통과 (총 {}건)", entries.len()))
}

#[pyclass(unsendable)]
struct ONNXModel {
    session: Session,
}

#[pymethods]
impl ONNXModel {
    #[new]
    fn new(model_path: &str) -> PyResult<Self> {
        let path = Path::new(model_path);
        let session = Session::builder()
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Session builder error: {}", e)))?
            .with_optimization_level(GraphOptimizationLevel::Level3)
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Optimization error: {}", e)))?
            .commit_from_file(path)
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Model load error: {}", e)))?;

        Ok(Self { session })
    }

    fn predict(&mut self, features: Vec<f32>) -> PyResult<Vec<f32>> {
        let feature_count = features.len();
        let input_array = Array2::from_shape_vec((1, feature_count), features)
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyValueError, _>(format!("Invalid input shape: {}", e)))?;
        let input_tensor = Tensor::from_array(input_array)
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Tensor creation error: {}", e)))?;

        let input_name = self.session.inputs()[0].name().to_string();
        let outputs = self.session.run(vec![(input_name.as_str(), input_tensor)])
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Inference error: {}", e)))?;
        
        let output_tensor = outputs.into_iter().next()
            .ok_or_else(|| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>("No output from model"))?
            .1.downcast::<TensorValueType<f32>>()
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Output type error: {}", e)))?;
        let (_shape, data) = output_tensor.try_extract_tensor()
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Tensor extraction error: {}", e)))?;
        let values: Vec<f32> = data.to_vec();

        Ok(values)
    }

    fn predict_batch(&mut self, features: Vec<f32>, batch_size: usize) -> PyResult<Vec<f32>> {
        if batch_size == 0 {
            return Err(PyErr::new::<pyo3::exceptions::PyValueError, _>("batch_size must be greater than 0"));
        }
        if features.len() % batch_size != 0 {
            return Err(PyErr::new::<pyo3::exceptions::PyValueError, _>(format!(
                "Feature count {} is not divisible by batch_size {}", features.len(), batch_size
            )));
        }
        let feature_count = features.len() / batch_size;
        let input_array = Array2::from_shape_vec((batch_size, feature_count), features)
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyValueError, _>(format!("Invalid input shape: {}", e)))?;
        let input_tensor = Tensor::from_array(input_array)
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Tensor creation error: {}", e)))?;

        let input_name = self.session.inputs()[0].name().to_string();
        let outputs = self.session.run(vec![(input_name.as_str(), input_tensor)])
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Inference error: {}", e)))?;
        
        let output_tensor = outputs.into_iter().next()
            .ok_or_else(|| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>("No output from model"))?
            .1.downcast::<TensorValueType<f32>>()
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Output type error: {}", e)))?;
        let (_shape, data) = output_tensor.try_extract_tensor()
            .map_err(|e| PyErr::new::<pyo3::exceptions::PyRuntimeError, _>(format!("Tensor extraction error: {}", e)))?;
        let values: Vec<f32> = data.to_vec();

        Ok(values)
    }
}

#[pymodule]
fn rust_worker(_py: Python, m: &PyModule) -> PyResult<()> {
    m.add_class::<RaceFeatureExtractor>()?;
    m.add_class::<ONNXModel>()?;
    m.add_function(wrap_pyfunction!(check_data_sync, m)?)?;
    m.add_function(wrap_pyfunction!(validate_race_data, m)?)?;
    Ok(())
}
