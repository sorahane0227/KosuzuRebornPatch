use crate::error::{PatchError, Result};

pub fn encode_len(n: usize, out: &mut Vec<u8>) {
    if n < 0x80 {
        out.push(n as u8);
    } else if n < 0x100 {
        out.push(0x81);
        out.push(n as u8);
    } else {
        out.push(0x82);
        out.push((n >> 8) as u8);
        out.push((n & 0xff) as u8);
    }
}

pub fn tlv(tag: u8, content: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(content.len() + 5);
    out.push(tag);
    encode_len(content.len(), &mut out);
    out.extend_from_slice(content);
    out
}

pub fn concat(items: &[Vec<u8>]) -> Vec<u8> {
    let total: usize = items.iter().map(|v| v.len()).sum();
    let mut out = Vec::with_capacity(total);
    for i in items { out.extend_from_slice(i); }
    out
}

pub fn seq(items: &[Vec<u8>]) -> Vec<u8> { tlv(0x30, &concat(items)) }
pub fn set(items: &[Vec<u8>]) -> Vec<u8> { tlv(0x31, &concat(items)) }

pub fn integer_bytes(unsigned_be: &[u8]) -> Vec<u8> {
    let mut s = unsigned_be;
    while s.len() > 1 && s[0] == 0 { s = &s[1..]; }
    let mut content = Vec::new();
    if s.is_empty() {
        content.push(0);
    } else {
        if s[0] & 0x80 != 0 { content.push(0); }
        content.extend_from_slice(s);
    }
    tlv(0x02, &content)
}

pub fn integer_u32(v: u32) -> Vec<u8> {
    integer_bytes(&v.to_be_bytes())
}

pub fn integer_u64(v: u64) -> Vec<u8> {
    integer_bytes(&v.to_be_bytes())
}

pub fn oid(encoded_value_bytes: &[u8]) -> Vec<u8> {
    tlv(0x06, encoded_value_bytes)
}

pub fn null() -> Vec<u8> { vec![0x05, 0x00] }
pub fn octet_string(content: &[u8]) -> Vec<u8> { tlv(0x04, content) }
pub fn bit_string(content: &[u8]) -> Vec<u8> { tlv(0x03, content) }
pub fn utf8_string(text: &str) -> Vec<u8> { tlv(0x0c, text.as_bytes()) }
pub fn printable_string(text: &str) -> Vec<u8> { tlv(0x13, text.as_bytes()) }
pub fn utc_time(text: &str) -> Vec<u8> { tlv(0x17, text.as_bytes()) }
pub fn generalized_time(text: &str) -> Vec<u8> { tlv(0x18, text.as_bytes()) }

#[derive(Debug, Clone, Copy)]
pub struct Tlv<'a> {
    pub tag: u8,
    pub full: &'a [u8],
    pub content: &'a [u8],
}

/// Reads one DER TLV from the beginning of `data`.
pub fn read_tlv(data: &[u8]) -> Result<(Tlv<'_>, usize)> {
    if data.len() < 2 { return Err(PatchError::integrity("truncated DER element")); }
    let tag = data[0];
    let first = data[1];
    let (len, header) = if first < 0x80 {
        (first as usize, 2usize)
    } else if first == 0x80 || first == 0xff {
        return Err(PatchError::integrity("indefinite DER length not allowed"));
    } else {
        let n = (first & 0x7f) as usize;
        if n > 4 || data.len() < 2 + n { return Err(PatchError::integrity("truncated DER length")); }
        let mut v = 0usize;
        for &b in &data[2..2 + n] { v = (v << 8) | b as usize; }
        (v, 2 + n)
    };
    let end = header.checked_add(len).ok_or_else(|| PatchError::integrity("DER length overflow"))?;
    if end > data.len() { return Err(PatchError::integrity("DER element exceeds buffer")); }
    Ok((Tlv { tag, full: &data[..end], content: &data[header..end] }, end))
}

/// Reads exactly one TLV occupying the whole slice.
pub fn read_tlv_exact(data: &[u8]) -> Result<Tlv<'_>> {
    let (tlv, used) = read_tlv(data)?;
    if used != data.len() { return Err(PatchError::integrity("trailing data after DER element")); }
    Ok(tlv)
}

/// Splits a SEQUENCE/SET content into its element TLVs (full DER slices).
pub fn children(content: &[u8]) -> Result<Vec<Tlv<'_>>> {
    let mut out = Vec::new();
    let mut off = 0usize;
    while off < content.len() {
        let (t, used) = read_tlv(&content[off..])?;
        out.push(t);
        off += used;
    }
    Ok(out)
}

pub fn expect_tag<'a>(tlv: &Tlv<'a>, tag: u8, what: &str) -> Result<()> {
    if tlv.tag != tag {
        return Err(PatchError::integrity(format!("unexpected DER tag for {}", what)));
    }
    Ok(())
}
