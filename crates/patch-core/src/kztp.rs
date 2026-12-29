use crate::error::{PatchError, Result};
use crate::util::{fnv1a_u16, read_u16, read_u32, read_u64};
use serde::Serialize;

pub const MAX_PACKAGE_BYTES: usize = 32 * 1024 * 1024;
pub const MAX_BLOB_BYTES: usize = 16 * 1024 * 1024;
pub const MAX_ENTRIES: usize = 500_000;
const HEADER_SIZE: usize = 64;
const ENTRY_SIZE: usize = 32;
const PROTECTED_SIZE: usize = 16;
const FLAG_DISPLAY: u32 = 1;
const FLAG_TEMPLATE: u32 = 2;

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct PackSummary {
    pub total_bytes: usize,
    pub entry_count: u32,
    pub display_count: u32,
    pub template_count: u32,
    pub protected_count: u32,
    pub source_set_id: u64,
    pub crc32: u32,
}

pub fn utf16_units_valid(s: &[u16]) -> bool {
    if s.is_empty() { return false; }
    let mut i = 0;
    while i < s.len() {
        let c = s[i];
        if c == 0 { return false; }
        if (0xd800..=0xdbff).contains(&c) {
            if i + 1 >= s.len() { return false; }
            let d = s[i + 1];
            if !(0xdc00..=0xdfff).contains(&d) { return false; }
            i += 2;
        } else if (0xdc00..=0xdfff).contains(&c) {
            return false;
        } else {
            i += 1;
        }
    }
    true
}

fn collect_tags(s: &[u16]) -> std::result::Result<Vec<(usize, usize)>, ()> {
    let mut out = Vec::new();
    let mut i = 0;
    while i < s.len() {
        if s[i] != b'<' as u16 { i += 1; continue; }
        let mut j = i + 1;
        while j < s.len() && s[j] != b'>' as u16 { j += 1; }
        if j >= s.len() { break; }
        out.push((i, j - i + 1));
        i = j + 1;
    }
    Ok(out)
}

const STYLE_OPEN: &[u16] = &[
    b'<' as u16, b's' as u16, b't' as u16, b'y' as u16, b'l' as u16, b'e' as u16, b'=' as u16, b'p' as u16,
];
const STYLE_CLOSE: &[u16] = &[
    b'<' as u16, b'/' as u16, b's' as u16, b't' as u16, b'y' as u16, b'l' as u16, b'e' as u16, b'>' as u16,
];

fn is_pinyin_letter(c: u16) -> bool {
    (b'A' as u16..=b'Z' as u16).contains(&c)
        || (b'a' as u16..=b'z' as u16).contains(&c)
        || (0x00c0..=0x024f).contains(&c)
}

// A ruby span is `<style=pN>...</style>` (N digits). Returns
// (content_start, span_end) relative to the opening '<'.
fn style_span(s: &[u16], i: usize) -> Option<(usize, usize)> {
    if i + STYLE_OPEN.len() + 2 > s.len() || &s[i..i + STYLE_OPEN.len()] != STYLE_OPEN { return None; }
    let mut j = i + STYLE_OPEN.len();
    let digits_start = j;
    while j < s.len() && is_digit(s[j]) { j += 1; }
    if j == digits_start || j >= s.len() || s[j] != b'>' as u16 { return None; }
    let content_start = j + 1;
    let mut k = content_start;
    while k + STYLE_CLOSE.len() <= s.len() {
        if &s[k..k + STYLE_CLOSE.len()] == STYLE_CLOSE {
            return Some((content_start, k + STYLE_CLOSE.len()));
        }
        k += 1;
    }
    None
}

fn without_style_spans(s: &[u16]) -> Vec<u16> {
    let mut out = Vec::with_capacity(s.len());
    let mut i = 0;
    while i < s.len() {
        if let Some((_, end)) = style_span(s, i) {
            i = end;
            continue;
        }
        out.push(s[i]);
        i += 1;
    }
    out
}

fn has_pinyin_ruby(s: &[u16]) -> bool {
    let mut i = 0;
    while i < s.len() {
        if let Some((content_start, end)) = style_span(s, i) {
            let content_end = end.saturating_sub(STYLE_CLOSE.len());
            if s[content_start..content_end].iter().any(|&c| is_pinyin_letter(c)) {
                return true;
            }
            i = end;
            continue;
        }
        i += 1;
    }
    false
}

fn is_digit(c: u16) -> bool { (b'0' as u16..=b'9' as u16).contains(&c) }
fn is_name_start(c: u16) -> bool {
    (b'A' as u16..=b'Z' as u16).contains(&c)
        || (b'a' as u16..=b'z' as u16).contains(&c)
        || c == b'_' as u16
}
fn is_name_char(c: u16) -> bool { is_name_start(c) || is_digit(c) }

fn collect_composite(s: &[u16]) -> std::result::Result<Vec<(usize, usize)>, ()> {
    let mut out = Vec::new();
    let n = s.len();
    let mut i = 0;
    while i < n {
        let c = s[i];
        if c == b'{' as u16 {
            if i + 1 < n && s[i + 1] == b'{' as u16 { i += 2; continue; }
            let start = i;
            let mut j = i + 1;
            if j >= n { return Err(()); }
            if is_digit(s[j]) {
                while j < n && is_digit(s[j]) { j += 1; }
                if j < n && s[j] == b',' as u16 {
                    j += 1;
                    if j < n && s[j] == b'-' as u16 { j += 1; }
                    if j >= n || !is_digit(s[j]) { return Err(()); }
                    while j < n && is_digit(s[j]) { j += 1; }
                }
                if j < n && s[j] == b':' as u16 {
                    j += 1;
                    while j < n && s[j] != b'}' as u16 && s[j] != b'{' as u16 { j += 1; }
                    if j < n && s[j] == b'{' as u16 { return Err(()); }
                }
                if j >= n || s[j] != b'}' as u16 { return Err(()); }
            } else if is_name_start(s[j]) {
                j += 1;
                while j < n && is_name_char(s[j]) { j += 1; }
                if j >= n || s[j] != b'}' as u16 { return Err(()); }
            } else {
                return Err(());
            }
            out.push((start, j - start + 1));
            i = j + 1;
        } else if c == b'}' as u16 {
            if i + 1 < n && s[i + 1] == b'}' as u16 { i += 2; continue; }
            return Err(());
        } else {
            i += 1;
        }
    }
    Ok(out)
}

fn is_printf_flag(c: u16) -> bool {
    matches!(c, 0x2D | 0x2B | 0x20 | 0x23 | 0x30) // -+ #0
}
fn is_printf_length(c: u16) -> bool {
    matches!(c, 0x68 | 0x6C | 0x6A | 0x7A | 0x74 | 0x4C) // hljztL
}
fn is_printf_conv(c: u16) -> bool {
    matches!(
        c,
        0x64 | 0x69 | 0x6F | 0x75 | 0x78 | 0x58 | 0x66 | 0x46 | 0x65 | 0x45 | 0x67 | 0x47
            | 0x63 | 0x73 | 0x70
    ) // diouxXfFeEgGcsp
}

fn collect_printf(s: &[u16]) -> Vec<(usize, usize)> {
    let mut out = Vec::new();
    let n = s.len();
    let mut i = 0;
    while i < n {
        if s[i] != b'%' as u16 { i += 1; continue; }
        if i + 1 < n && s[i + 1] == b'%' as u16 { i += 2; continue; }
        let start = i;
        let mut j = i + 1;
        while j < n && is_printf_flag(s[j]) { j += 1; }
        if j < n && s[j] == b'*' as u16 {
            j += 1;
        } else {
            while j < n && is_digit(s[j]) { j += 1; }
        }
        if j < n && s[j] == b'.' as u16 {
            j += 1;
            if j < n && s[j] == b'*' as u16 {
                j += 1;
            } else {
                while j < n && is_digit(s[j]) { j += 1; }
            }
        }
        if j < n && is_printf_length(s[j]) {
            let first = s[j];
            j += 1;
            if (first == b'h' as u16 || first == b'l' as u16) && j < n && s[j] == first { j += 1; }
        }
        if j < n && is_printf_conv(s[j]) {
            j += 1;
            out.push((start, j - start));
            i = j;
        } else {
            i += 1;
        }
    }
    out
}

fn tokens_equal(a: &[u16], ta: (usize, usize), b: &[u16], tb: (usize, usize)) -> bool {
    ta.1 == tb.1 && a[ta.0..ta.0 + ta.1] == b[tb.0..tb.0 + tb.1]
}

fn ordered_equal(a: &[u16], ta: &[(usize, usize)], b: &[u16], tb: &[(usize, usize)]) -> bool {
    ta.len() == tb.len() && ta.iter().zip(tb.iter()).all(|(&x, &y)| tokens_equal(a, x, b, y))
}

fn multiset_equal(a: &[u16], ta: &[(usize, usize)], b: &[u16], tb: &[(usize, usize)]) -> bool {
    if ta.len() != tb.len() { return false; }
    let mut used = vec![false; tb.len()];
    for &x in ta {
        let mut found = false;
        for (j, &y) in tb.iter().enumerate() {
            if !used[j] && tokens_equal(a, x, b, y) {
                used[j] = true;
                found = true;
                break;
            }
        }
        if !found { return false; }
    }
    true
}

fn has_non_whitespace(s: &[u16]) -> bool {
    s.iter().any(|&c| !matches!(c as u32, 0x20 | 0x09 | 0x0a | 0x0d))
}

fn syntax_ok(s: &[u16]) -> bool {
    if !utf16_units_valid(s) || !has_non_whitespace(s) { return false; }
    if collect_composite(s).is_err() { return false; }
    let _ = collect_printf(s);
    true
}

pub fn validate_display_pair(src: &[u16], dst: &[u16]) -> bool {
    if !syntax_ok(src) || !syntax_ok(dst) { return false; }
    if has_pinyin_ruby(dst) { return false; }
    // Ruby <style=pN> spans are optional in translations: dropping the
    // Japanese reading / pinyin annotation is not a tag mismatch.
    let src_clean = without_style_spans(src);
    let dst_clean = without_style_spans(dst);
    let tags_s = match collect_tags(&src_clean) { Ok(v) => v, Err(_) => return false };
    let tags_d = match collect_tags(&dst_clean) { Ok(v) => v, Err(_) => return false };
    if !ordered_equal(&src_clean, &tags_s, &dst_clean, &tags_d) { return false; }
    let comp_s = match collect_composite(src) { Ok(v) => v, Err(_) => return false };
    let comp_d = match collect_composite(dst) { Ok(v) => v, Err(_) => return false };
    if !multiset_equal(src, &comp_s, dst, &comp_d) { return false; }
    let pf_s = collect_printf(src);
    let pf_d = collect_printf(dst);
    ordered_equal(src, &pf_s, dst, &pf_d)
}

pub fn validate_template_syntax(tmpl: &[u16]) -> bool {
    syntax_ok(tmpl) && !has_pinyin_ruby(tmpl)
}

pub fn validate_template_binding(original: &[u16], tmpl: &[u16]) -> bool {
    validate_display_pair(original, tmpl)
}

fn units_vec(blob: &[u8], off: usize, len: usize) -> Result<Vec<u16>> {
    if off % 2 != 0 || len % 2 != 0 || len == 0 { return Err(PatchError::invalid("invalid KZTP blob slice")); }
    let end = off.checked_add(len).ok_or_else(|| PatchError::invalid("KZTP blob range overflow"))?;
    if end > blob.len() { return Err(PatchError::invalid("KZTP blob slice out of bounds")); }
    Ok(blob[off..end].chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).collect())
}

pub fn validate_pack(bytes: &[u8]) -> Result<PackSummary> {
    if bytes.len() < HEADER_SIZE { return Err(PatchError::integrity("KZTP package too small")); }
    if bytes.len() > MAX_PACKAGE_BYTES { return Err(PatchError::integrity("KZTP package exceeds size limit")); }
    if &bytes[0..4] != b"KZTP" { return Err(PatchError::integrity("KZTP bad magic")); }
    let version = read_u16(bytes, 4)?;
    let header_size = read_u16(bytes, 6)? as usize;
    let total_size = read_u32(bytes, 8)? as usize;
    let flags = read_u32(bytes, 12)?;
    let entry_count = read_u32(bytes, 16)?;
    let protected_count = read_u32(bytes, 20)?;
    let entries_offset = read_u32(bytes, 24)? as usize;
    let protected_offset = read_u32(bytes, 28)? as usize;
    let blob_offset = read_u32(bytes, 32)? as usize;
    let blob_size = read_u32(bytes, 36)? as usize;
    let expected_crc = read_u32(bytes, 40)?;
    let source_set_id = read_u64(bytes, 48)?;
    if version != 1 { return Err(PatchError::integrity("unsupported KZTP version")); }
    if header_size != HEADER_SIZE { return Err(PatchError::integrity("invalid KZTP header size")); }
    if flags != 0 || total_size != bytes.len() || entry_count as usize > MAX_ENTRIES
        || protected_count as usize > MAX_ENTRIES || blob_size > MAX_BLOB_BYTES || blob_offset % 2 != 0 {
        return Err(PatchError::integrity("invalid KZTP header fields"));
    }
    if entries_offset != HEADER_SIZE { return Err(PatchError::integrity("invalid KZTP entries offset")); }
    let entries_end = entries_offset.checked_add(entry_count as usize * ENTRY_SIZE)
        .ok_or_else(|| PatchError::integrity("KZTP layout overflow"))?;
    let protected_end = entries_end.checked_add(protected_count as usize * PROTECTED_SIZE)
        .ok_or_else(|| PatchError::integrity("KZTP layout overflow"))?;
    let expected_end = protected_end.checked_add(blob_size)
        .ok_or_else(|| PatchError::integrity("KZTP layout overflow"))?;
    if protected_offset != entries_end || blob_offset != protected_end || expected_end != total_size {
        return Err(PatchError::integrity("invalid KZTP section layout"));
    }
    let actual_crc = crc32fast::hash(&bytes[HEADER_SIZE..]);
    if actual_crc != expected_crc { return Err(PatchError::integrity("KZTP CRC32 mismatch")); }
    let blob = &bytes[blob_offset..blob_offset + blob_size];
    let mut display_count = 0u32;
    let mut template_count = 0u32;
    let mut seen_entries: std::collections::HashSet<(u32, Vec<u16>)> = std::collections::HashSet::new();
    for i in 0..entry_count as usize {
        let d = &bytes[entries_offset + i * ENTRY_SIZE..entries_offset + (i + 1) * ENTRY_SIZE];
        let hash = read_u64(d, 0)?;
        let key_off = read_u32(d, 8)? as usize;
        let key_bytes = read_u32(d, 12)? as usize;
        let val_off = read_u32(d, 16)? as usize;
        let val_bytes = read_u32(d, 20)? as usize;
        let eflags = read_u32(d, 24)?;
        let reserved = read_u32(d, 28)?;
        if reserved != 0 || key_bytes == 0 || val_bytes == 0 || key_bytes % 2 != 0 || val_bytes % 2 != 0
            || key_off.checked_add(key_bytes).map(|e| e > blob_size).unwrap_or(true)
            || val_off.checked_add(val_bytes).map(|e| e > blob_size).unwrap_or(true) {
            return Err(PatchError::integrity(format!("invalid KZTP entry {}", i)));
        }
        let kind = match eflags {
            FLAG_DISPLAY => { display_count += 1; 1u8 }
            FLAG_TEMPLATE => { template_count += 1; 2u8 }
            _ => return Err(PatchError::integrity(format!("invalid KZTP entry flags at {}", i))),
        };
        let key = units_vec(blob, key_off, key_bytes)?;
        let val = units_vec(blob, val_off, val_bytes)?;
        if fnv1a_u16(kind, &key) != hash {
            return Err(PatchError::integrity(format!("KZTP entry hash mismatch at {}", i)));
        }
        if !utf16_units_valid(&key) || !utf16_units_valid(&val) {
            return Err(PatchError::integrity(format!("invalid UTF-16 in KZTP entry {}", i)));
        }
        let ok = if eflags == FLAG_DISPLAY {
            validate_display_pair(&key, &val)
        } else {
            validate_template_syntax(&val)
        };
        if !ok {
            return Err(PatchError::integrity(format!("KZTP validation failed for entry {}", i)));
        }
        if !seen_entries.insert((eflags, key)) {
            return Err(PatchError::integrity(format!("duplicate KZTP entry at {}", i)));
        }
    }
    let mut seen_protected: std::collections::HashSet<Vec<u16>> = std::collections::HashSet::new();
    for i in 0..protected_count as usize {
        let d = &bytes[protected_offset + i * PROTECTED_SIZE..protected_offset + (i + 1) * PROTECTED_SIZE];
        let hash = read_u64(d, 0)?;
        let key_off = read_u32(d, 8)? as usize;
        let key_bytes = read_u32(d, 12)? as usize;
        if key_bytes == 0 || key_bytes % 2 != 0
            || key_off.checked_add(key_bytes).map(|e| e > blob_size).unwrap_or(true) {
            return Err(PatchError::integrity(format!("invalid KZTP protected entry {}", i)));
        }
        let key = units_vec(blob, key_off, key_bytes)?;
        if fnv1a_u16(0, &key) != hash {
            return Err(PatchError::integrity(format!("KZTP protected hash mismatch at {}", i)));
        }
        if !utf16_units_valid(&key) {
            return Err(PatchError::integrity(format!("invalid UTF-16 in KZTP protected entry {}", i)));
        }
        if !seen_protected.insert(key) {
            return Err(PatchError::integrity(format!("duplicate KZTP protected entry at {}", i)));
        }
    }
    Ok(PackSummary {
        total_bytes: total_size,
        entry_count,
        display_count,
        template_count,
        protected_count,
        source_set_id,
        crc32: actual_crc,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn u(text: &str) -> Vec<u16> {
        text.encode_utf16().collect()
    }

    #[test]
    fn entry_limit_covers_v11_payload() {
        assert_eq!(MAX_ENTRIES, 500_000);
    }

    #[test]
    fn composite_placeholders_include_named_braces() {
        assert!(validate_display_pair(
            &u("{yyyy}年{mm}月 {0} {1:N2}"),
            &u("{0} {yyyy}年{mm}月 {1:N2}")
        ));
        assert!(validate_template_syntax(&u("版本 {target} #{0}")));
        assert!(!validate_display_pair(&u("{yyyy}年"), &u("{year}年")));
        assert!(!validate_template_syntax(&u("{bad-name}")));
        assert!(!validate_template_syntax(&u("{1abc}")));
        assert!(!validate_template_syntax(&u("{name")));
        assert!(!validate_display_pair(&u("{a}と{b}"), &u("{a}と{a}")));
        assert!(validate_display_pair(&u("「{0}」の奉納度{1}%で解放"), &u("“{0}”的奉纳度达到{1}%时解锁")));
    }

    #[test]
    fn ruby_style_spans_are_optional_but_pinyin_is_rejected() {
        let src = u("<size=2em>「後戸<style=p2>うしろど</style>の国へ」</size>");
        assert!(validate_display_pair(&src, &u("<size=2em>「后户之国」</size>")));
        assert!(!validate_display_pair(&src, &u("<size=2em>「后户<style=p2>hòu hù</style>之国」</size>")));
        assert!(!validate_display_pair(&src, &u("<size=3em>「后户之国」</size>")));
        let emph_src = u("ま<style=p1>・</style>と<style=p1>・</style>も<style=p1>・</style>");
        let emph_dst = u("好<style=p1>·</style>东<style=p1>·</style>西<style=p1>·</style>");
        assert!(validate_display_pair(&emph_src, &emph_dst));
        assert!(!validate_template_syntax(&u("名字<style=p1>míng zi</style>")));
        assert!(validate_template_syntax(&u("名字<style=p1>·</style>")));
    }
}
