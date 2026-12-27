use crate::error::{PatchError, Result};
use sha2::{Digest, Sha256};

pub fn sha256(data: &[u8]) -> [u8; 32] {
    let mut h = Sha256::new();
    h.update(data);
    h.finalize().into()
}

pub fn sha256_hex(data: &[u8]) -> String {
    hex::encode(sha256(data))
}

pub fn sha256_b64(data: &[u8]) -> String {
    use base64::Engine;
    base64::engine::general_purpose::STANDARD.encode(sha256(data))
}

pub fn base64_encode(data: &[u8]) -> String {
    use base64::Engine;
    base64::engine::general_purpose::STANDARD.encode(data)
}

pub fn base64_decode(text: &str) -> Result<Vec<u8>> {
    use base64::Engine;
    base64::engine::general_purpose::STANDARD
        .decode(text.trim())
        .map_err(|_| PatchError::invalid("invalid base64 data"))
}

pub fn hex_lower(bytes: &[u8]) -> String {
    hex::encode(bytes)
}

pub fn decode_hex_fixed(text: &str, len: usize) -> Result<Vec<u8>> {
    if text.len() != len * 2 || !text.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err(PatchError::invalid(format!("expected {} hexadecimal characters", len * 2)));
    }
    hex::decode(text).map_err(|_| PatchError::invalid("invalid hexadecimal data"))
}

pub fn put_lp(out: &mut Vec<u8>, content: &[u8]) {
    out.extend_from_slice(&(content.len() as u32).to_le_bytes());
    out.extend_from_slice(content);
}

pub fn lp_bytes(data: &[u8]) -> Result<(&[u8], usize)> {
    if data.len() < 4 {
        return Err(PatchError::invalid("truncated length-prefixed field"));
    }
    let n = u32::from_le_bytes(data[0..4].try_into().unwrap()) as usize;
    let end = 4usize.checked_add(n).ok_or_else(|| PatchError::invalid("length overflow"))?;
    if end > data.len() {
        return Err(PatchError::invalid("length-prefixed field exceeds buffer"));
    }
    Ok((&data[4..end], end))
}

pub fn read_u16(data: &[u8], off: usize) -> Result<u16> {
    data.get(off..off + 2)
        .map(|s| u16::from_le_bytes([s[0], s[1]]))
        .ok_or_else(|| PatchError::invalid("truncated u16"))
}

pub fn read_u32(data: &[u8], off: usize) -> Result<u32> {
    data.get(off..off + 4)
        .map(|s| u32::from_le_bytes([s[0], s[1], s[2], s[3]]))
        .ok_or_else(|| PatchError::invalid("truncated u32"))
}

pub fn read_u64(data: &[u8], off: usize) -> Result<u64> {
    data.get(off..off + 8)
        .map(|s| u64::from_le_bytes(s.try_into().unwrap()))
        .ok_or_else(|| PatchError::invalid("truncated u64"))
}

pub fn fnv1a_u16(kind: u8, units: &[u16]) -> u64 {
    let mut h: u64 = 14695981039346656037;
    h ^= kind as u64;
    h = h.wrapping_mul(1099511628211);
    for &u in units {
        h ^= u as u64;
        h = h.wrapping_mul(1099511628211);
    }
    if h == 0 { 1 } else { h }
}

pub fn now_unix() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

/// Decode UTF-16LE bytes, rejecting odd length and NUL/unpaired surrogates.
pub fn utf16le_to_string_checked(bytes: &[u8]) -> std::result::Result<String, ()> {
    if bytes.len() % 2 != 0 { return Err(()); }
    let units: Vec<u16> = bytes
        .chunks_exact(2)
        .map(|c| u16::from_le_bytes([c[0], c[1]]))
        .collect();
    let mut out = String::new();
    let mut i = 0;
    while i < units.len() {
        let c = units[i];
        if c == 0 { return Err(()); }
        if (0xD800..=0xDBFF).contains(&c) {
            if i + 1 >= units.len() { return Err(()); }
            let d = units[i + 1];
            if !(0xDC00..=0xDFFF).contains(&d) { return Err(()); }
            let cp = 0x10000 + (((c as u32) - 0xD800) << 10) + ((d as u32) - 0xDC00);
            out.push(char::from_u32(cp).ok_or(())?);
            i += 2;
        } else if (0xDC00..=0xDFFF).contains(&c) {
            return Err(());
        } else {
            out.push(char::from_u32(c as u32).ok_or(())?);
            i += 1;
        }
    }
    Ok(out)
}
