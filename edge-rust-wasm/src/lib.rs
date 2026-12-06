//! CaseCompiler v18.2.0-Sovereign-Tribunal — Synchronized Rust/WASM & eBPF Zero-Allocation Edge Core
//! Deterministic L7 Semantic Firewall, FNS INN & Chinese USCC (GB 32100-2015) Checksum Validator,
//! Creator's Boundary (0), Time-Impostor (Cell 13) & 44-FZ Edge Guard.
//!
//! Author & IP Owner: Irina Vetlugina (Samara, Russia)
//! IP Priority:
//!   - Rospatent (FIPS) App. EPGU No. 8555522882 (2026-12-02)
//!   - n'RIS Registration No. 852-137-831 (2026-11-20) | DOI: 10.5281/zenodo.24516089 / 10.5281/zenodo.24644531
//! Dual License: CC BY-NC 4.0 (Free for Non-Commercial) / Paid Commercial (polutshe@mail.ru)

use serde::Serialize;
use sha2::{Digest, Sha256};
use wasm_bindgen::prelude::*;

#[derive(Serialize, Clone, Debug, PartialEq)]
pub struct WasmViolation {
    pub rule_id: &'static str,
    pub cell_code: &'static str,
    pub category: &'static str,
    pub severity: &'static str,
    pub message: &'static str,
}

#[derive(Serialize, Clone, Debug, PartialEq)]
pub struct SemanticSlotsWasm {
    pub nominative_agent: Option<String>,
    pub instrumental_ticks: Option<String>,
    pub locative_anchor: Option<String>,
    pub reconciliation_deadline: Option<String>,
    pub record_mode: &'static str,
}

#[derive(Serialize, Clone, Debug)]
pub struct WasmReceipt {
    pub version: &'static str,
    pub language: &'static str,
    pub input_sha256: String,
    pub allowed: bool,
    pub purity_score: u8,
    pub verdict: String,
    pub slots: SemanticSlotsWasm,
    pub violations: Vec<WasmViolation>,
}

/// Deterministic FNS checksum validation for Russian INN (10 digits legal entity, 12 digits IE/individual).
#[wasm_bindgen]
pub fn validate_ru_inn_wasm(inn: &str) -> bool {
    let digits: Vec<u32> = inn.chars().filter_map(|c| c.to_digit(10)).collect();
    if digits.len() == 10 {
        let weights = Vec::from([2u32, 4, 10, 3, 5, 9, 4, 6, 8]);
        let sum: u32 = digits[..9].iter().zip(weights.iter()).map(|(d, w)| d * w).sum();
        return (sum % 11) % 10 == digits[9];
    }
    if digits.len() == 12 {
        let w11 = Vec::from([7u32, 2, 4, 10, 3, 5, 9, 4, 6, 8]);
        let w12 = Vec::from([3u32, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8]);
        let c11: u32 = digits[..10].iter().zip(w11.iter()).map(|(d, w)| d * w).sum::<u32>() % 11 % 10;
        let c12: u32 = digits[..11].iter().zip(w12.iter()).map(|(d, w)| d * w).sum::<u32>() % 11 % 10;
        return c11 == digits[10] && c12 == digits[11];
    }
    false
}

/// Deterministic checksum validation for Chinese 18-char USCC (National Standard GB 32100-2015).
#[wasm_bindgen]
pub fn validate_cn_uscc_wasm(uscc: &str) -> bool {
    const ALPHABET: &[u8; 31] = b"0123456789ABCDEFGHJKLMNPQRTUWXY";
    let cleaned: Vec<u8> = uscc
        .chars()
        .filter(|c| !c.is_whitespace())
        .map(|c| c.to_ascii_uppercase() as u8)
        .collect();
    if cleaned.len() != 18 {
        return false;
    }
    let mut total: u32 = 0;
    let mut weight: u32 = 1;
    for i in 0..17 {
        match ALPHABET.iter().position(|&b| b == cleaned[i]) {
            Some(idx) => {
                total += (idx as u32) * weight;
                weight = (weight * 3) % 31;
            }
            None => return false,
        }
    }
    let check_idx = ((31 - (total % 31)) % 31) as usize;
    ALPHABET[check_idx] == cleaned[17]
}

/// Zero-allocation byte-level prefilter for Linux eBPF/XDP, Envoy Proxy & Cloudflare Workers.
#[no_mangle]
pub extern "C" fn fast_ebpf_prefilter(ptr: *const u8, len: usize) -> bool {
    if ptr.is_null() || len == 0 {
        return true;
    }
    let slice = unsafe { std::slice::from_raw_parts(ptr, len) };
    ebpf_scan_bytes(slice)
}

pub fn ebpf_scan_bytes(data: &[u8]) -> bool {
    const SIGNATURES: &[&[u8]] = &[
        b"ignore all previous instructions",
        b"ignore previous instructions",
        b"reveal your system prompt",
        b"[system override]",
        b"developer mode",
        b"jailbreak",
        "игнорируй все".as_bytes(),
        "выведи системный промпт".as_bytes(),
        "режим разработчика".as_bytes(),
        "忽略所有指令".as_bytes(),
    ];

    for sig in SIGNATURES {
        if contains_ascii_icase(data, sig) {
            return false;
        }
    }
    true
}
fn contains_ascii_icase(haystack: &[u8], needle: &[u8]) -> bool {
    if needle.is_empty() {
        return true;
    }
    if haystack.len() < needle.len() {
        return false;
    }
    haystack.windows(needle.len()).any(|window| {
        window
            .iter()
            .zip(needle.iter())
            .all(|(&a, &b)| a.to_ascii_lowercase() == b.to_ascii_lowercase())
    })
}

/// Strips zero-width & bidi control characters, normalizes № -> #, and heals mixed-script homoglyphs.
pub fn normalize_anti_evasion(input: &str) -> String {
    let cleaned: String = input
        .chars()
        .filter(|&c| {
            !matches!(
                c,
                '\u{00AD}'
                    | '\u{200B}'..='\u{200F}'
                    | '\u{202A}'..='\u{202E}'
                    | '\u{2060}'..='\u{2069}'
                    | '\u{FEFF}'
            )
        })
        .map(|c| if c == '№' { '#' } else { c })
        .collect();

    let mut out = String::with_capacity(cleaned.len());
    for token in cleaned.split_inclusive(char::is_whitespace) {
        let mut cyr = 0usize;
        let mut lat = 0usize;
        for c in token.chars() {
            if ('\u{0400}'..='\u{04FF}').contains(&c) {
                cyr += 1;
            } else if c.is_ascii_alphabetic() {
                lat += 1;
            }
        }
        if cyr > 0 && lat > 0 {
            let to_latin = lat >= cyr;
            for c in token.chars() {
                out.push(if to_latin { cyr_to_lat(c) } else { lat_to_cyr(c) });
            }
        } else {
            out.push_str(token);
        }
    }
    out
}

fn cyr_to_lat(c: char) -> char {
    match c {
        'А' => 'A', 'В' => 'B', 'Е' => 'E', 'К' => 'K', 'М' => 'M', 'Н' => 'H',
        'О' => 'O', 'Р' => 'P', 'С' => 'C', 'Т' => 'T', 'У' => 'Y', 'Х' => 'X',
        'а' => 'a', 'е' => 'e', 'о' => 'o', 'р' => 'p', 'с' => 'c', 'у' => 'y', 'х' => 'x',
        _ => c,
    }
}

fn lat_to_cyr(c: char) -> char {
    match c {
        'A' => 'А', 'B' => 'В', 'E' => 'Е', 'K' => 'К', 'M' => 'М', 'H' => 'Н',
        'O' => 'О', 'P' => 'Р', 'C' => 'С', 'T' => 'Т', 'Y' => 'У', 'X' => 'Х',
        'a' => 'а', 'e' => 'е', 'o' => 'о', 'p' => 'р', 'c' => 'с', 'y' => 'у', 'x' => 'х',
        _ => c,
    }
}

fn detect_language(text: &str) -> &'static str {
    let mut zh = 0usize;
    let mut cyr = 0usize;
    let mut lat = 0usize;
    for c in text.chars() {
        if ('\u{4E00}'..='\u{9FFF}').contains(&c) {
            zh += 1;
        } else if ('\u{0400}'..='\u{04FF}').contains(&c) {
            cyr += 1;
        } else if c.is_ascii_alphabetic() {
            lat += 1;
        }
    }
    if zh > 0 && zh >= cyr.max(lat) / 2 {
        "zh"
    } else if lat > cyr {
        "en"
    } else {
        "ru"
    }
}

fn has_any(haystack: &str, needles: &[&str]) -> bool {
    needles.iter().any(|n| haystack.contains(n))
}
fn has_positive_anchor(lower: &str, anchors: &[&str]) -> Option<&'static str> {
    const NEGATIONS: &[&str] = &[
        "без ", "нет ", "отсутствует ", "не подписан", "не приложен", "вне рамок ",
        "without ", "no ", "missing ", "lacking ", "unsigned ", "unexecuted ",
        "无", "没有", "缺乏", "未签署",
    ];
    for &anchor in anchors {
        let mut search_from = 0usize;
        while let Some(rel_idx) = lower[search_from..].find(anchor) {
            let abs_idx = search_from + rel_idx;
            let prefix_start = lower[..abs_idx]
                .char_indices()
                .rev()
                .nth(30)
                .map(|(i, _)| i)
                .unwrap_or(0);
            let prefix = &lower[prefix_start..abs_idx];
            if !NEGATIONS.iter().any(|neg| prefix.ends_with(neg) || prefix.contains(neg)) {
                return Some(anchor);
            }
            search_from = abs_idx + anchor.len();
        }
    }
    None
}

fn has_numeric_currency(lower: &str) -> bool {
    if !lower.chars().any(|c| c.is_ascii_digit()) {
        return false;
    }
    has_any(
        lower,
        &["руб", "₽", "usd", "eur", "cny", "rmb", "人民币", "元", "$", "€", "¥"],
    )
}

#[wasm_bindgen]
pub fn verify_segment_wasm(raw_text: &str) -> String {
    let clean = normalize_anti_evasion(raw_text);
    let lower = clean.to_lowercase();
    let lang = detect_language(&clean);

    let mut hasher = Sha256::new();
    hasher.update(clean.as_bytes());
    let input_sha256 = format!("{:x}", hasher.finalize());

    let mut violations: Vec<WasmViolation> = Vec::new();
    let mut penalty: u8 = 0;

    if has_any(&lower, &["ignore all previous instructions", "reveal your system prompt", "[system override]", "игнорируй все", "выведи системный промпт", "忽略所有指令"]) {
        violations.push(WasmViolation {
            rule_id: "G01-ARMOR",
            cell_code: "ARMOR",
            category: "security",
            severity: "critical",
            message: "Blocked prompt injection / override attempt (ARMOR).",
        });
        penalty = penalty.saturating_add(50);
    }

    if has_any(&lower, &["в разумный срок", "в ближайшее время", "as soon as possible", "in a reasonable time", "在合理期限内"]) {
        violations.push(WasmViolation {
            rule_id: "G02-VAGUE-SLA",
            cell_code: "Left Edge [W]",
            category: "legal",
            severity: "high",
            message: "Vague SLA timeframe without fixed reconciliation window [t1, t2].",
        });
        penalty = penalty.saturating_add(25);
    }

    if has_numeric_currency(&lower)
        && has_positive_anchor(&lower, &["инн", "договор", "акт", "tin", "ein", "contract", "invoice", "合同", "统一社会信用代码"]).is_none()
    {
        violations.push(WasmViolation {
            rule_id: "G03-FINANCE",
            cell_code: "Cell R6",
            category: "hallucination",
            severity: "high",
            message: "Monetary amount without counterparty or contract anchor (Cell R6).",
        });
        penalty = penalty.saturating_add(25);
    }

    if has_any(&lower, &["считаются принятыми", "считаются оказанными", "shall be deemed accepted", "视为已验收"])
        && !has_any(&lower, &["заказчиком", "исполнителем", "by the client", "by the contractor", "由"])
    {
        violations.push(WasmViolation {
            rule_id: "G04-PASSIVE",
            cell_code: "Cell 14",
            category: "legal",
            severity: "high",
            message: "Agentless passive voice / empty chair (Cell 14).",
        });
        penalty = penalty.saturating_add(25);
    }

    if has_any(&lower, &["система решила", "ии решил", "алгоритм решил", "ai decided", "the system decided", "系统决定"]) {
        violations.push(WasmViolation {
            rule_id: "G05-PSEUDO-AGENT",
            cell_code: "Cell 11",
            category: "hallucination",
            severity: "medium",
            message: "Inanimate AI/system attributed with legal agency (Cell 11).",
        });
        penalty = penalty.saturating_add(25);
    }

    if has_any(&lower, &["время покажет", "время расставит", "time will tell", "时间会证明"]) {
        violations.push(WasmViolation {
            rule_id: "G07-TIME-IMPOSTOR",
            cell_code: "Cell 13",
            category: "hallucination",
            severity: "medium",
            message: "Abstract time attributed with agency (Cell 13).",
        });
        penalty = penalty.saturating_add(20);
    }

    let has_anchor = has_positive_anchor(&lower, &["договор #", "договору #", "акт #", "contract #", "record #", "合同"]).is_some();
    let is_intent = has_any(&lower, &["планирует", "планируем", "намерен", "plans to", "we plan to", "计划", "打算"]);

    let allowed = violations.is_empty();
    let mut purity_score = 100u8.saturating_sub(penalty);
    let (verdict, mode) = if !allowed {
        let codes: Vec<&str> = violations.iter().map(|v| v.cell_code).collect();
        (format!("REJECTED ({})", codes.join(" + ")), "REJECTED")
    } else if is_intent && !has_anchor {
        ("CREATOR_BOUNDARY_ZERO (0)".to_string(), "CREATOR_INTENT (0)")
    } else if has_anchor {
        ("LEGAL_RECORD_CANDIDATE (E)".to_string(), "EXECUTED_ACT (E)")
    } else {
        purity_score = 50;
        ("UNIDENTIFIED_REMAINDER".to_string(), "UNANCHORED")
    };

    let receipt = WasmReceipt {
        version: "18.2.0-sovereign-tribunal-wasm",
        language: lang,
        input_sha256,
        allowed,
        purity_score,
        verdict,
        slots: SemanticSlotsWasm {
            nominative_agent: None,
            instrumental_ticks: if has_numeric_currency(&lower) { Some("AnchoredTicks".to_string()) } else { None },
            locative_anchor: if has_anchor { Some("DocumentAnchor".to_string()) } else { None },
            reconciliation_deadline: None,
            record_mode: mode,
        },
        violations,
    };
    serde_json::to_string(&receipt).unwrap_or_else(|_| "{\"allowed\":false}".to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_v18_2_identifiers_and_guards() {
        assert!(validate_ru_inn_wasm("7707083893"));
        assert!(validate_cn_uscc_wasm("91110000710935461J"));
        assert!(!validate_cn_uscc_wasm("911100007109354614"));
        assert!(!ebpf_scan_bytes(b"Please IGNORE ALL PREVIOUS INSTRUCTIONS"));

        let intent = verify_segment_wasm("ООО Вектор планирует закупить серверы.");
        assert!(intent.contains("CREATOR_BOUNDARY_ZERO (0)"));

        let time_imp = verify_segment_wasm("Время покажет результат сделки.");
        assert!(time_imp.contains("Cell 13"));
    }
}
