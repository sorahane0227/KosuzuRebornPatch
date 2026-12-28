use serde::Serialize;
use crate::error::{PatchError, Result};
use crate::util::{read_u16, read_u32};

const RES_XML_TYPE: u16 = 0x0003;
const RES_STRING_POOL_TYPE: u16 = 0x0001;
const RES_XML_START_ELEMENT_TYPE: u16 = 0x0102;
const NO_INDEX: u32 = 0xffff_ffff;
const TYPE_STRING: u8 = 0x03;
const TYPE_INT_DEC: u8 = 0x10;
const TYPE_INT_HEX: u8 = 0x11;
const TYPE_INT_BOOLEAN: u8 = 0x12;
const ANDROID_NS: &str = "http://schemas.android.com/apk/res/android";

#[derive(Debug, Clone, Serialize)]
pub struct ManifestInfo {
    pub package: String,
    pub version_code: u32,
    pub version_name: String,
    pub min_sdk: u32,
    pub target_sdk: Option<u32>,
    pub extract_native_libs: Option<bool>,
    pub debuggable: Option<bool>,
    pub split: Option<String>,
    /// Literal `android:label` on `<application>`, when present. Resource
    /// references (the stock APK) are reported as `None`.
    pub app_label: Option<String>,
}

#[derive(Debug, Clone)]
enum Val {
    Str(String),
    Int(i64),
    Bool(bool),
    Other,
}

#[derive(Debug, Clone)]
struct Attr {
    name: String,
    val: Val,
}

impl Attr {
    fn as_str(&self) -> Option<&str> {
        match &self.val { Val::Str(s) => Some(s.as_str()), _ => None }
    }
    fn as_i64(&self) -> Option<i64> {
        match &self.val {
            Val::Int(v) => Some(*v),
            Val::Str(s) => s.trim().parse::<i64>().ok(),
            _ => None,
        }
    }
    fn as_bool(&self) -> Option<bool> {
        match &self.val {
            Val::Bool(b) => Some(*b),
            Val::Str(s) => match s.trim() {
                "true" | "1" => Some(true),
                "false" | "0" => Some(false),
                _ => None,
            },
            Val::Int(v) => Some(*v != 0),
            _ => None,
        }
    }
}

fn decode_utf8_len(data: &[u8], pos: &mut usize) -> Result<usize> {
    if *pos >= data.len() { return Err(PatchError::invalid("truncated string length")); }
    let b0 = data[*pos];
    *pos += 1;
    if b0 & 0x80 != 0 {
        if *pos >= data.len() { return Err(PatchError::invalid("truncated string length")); }
        let b1 = data[*pos];
        *pos += 1;
        Ok((((b0 & 0x7f) as usize) << 8) | b1 as usize)
    } else {
        Ok(b0 as usize)
    }
}

fn parse_string_pool(data: &[u8], start: usize, header_size: usize, chunk_size: usize) -> Result<Vec<String>> {
    let end = start.checked_add(chunk_size).ok_or_else(|| PatchError::invalid("string pool overflow"))?;
    if header_size < 28 || start + header_size > end || end > data.len() {
        return Err(PatchError::invalid("invalid string pool header"));
    }
    let chunk = &data[start..end];
    let string_count = read_u32(chunk, 8)? as usize;
    let style_count = read_u32(chunk, 12)? as usize;
    let flags = read_u32(chunk, 16)?;
    let strings_start = read_u32(chunk, 20)? as usize;
    let styles_start = read_u32(chunk, 24)? as usize;
    let offsets_bytes = string_count.checked_mul(4).ok_or_else(|| PatchError::invalid("string pool too large"))?;
    let styles_bytes = style_count.checked_mul(4).ok_or_else(|| PatchError::invalid("style pool too large"))?;
    if header_size.checked_add(offsets_bytes).and_then(|v| v.checked_add(styles_bytes)).map(|v| v > chunk_size).unwrap_or(true) {
        return Err(PatchError::invalid("string pool offset table out of bounds"));
    }
    let strings_end = if styles_start != 0 { styles_start } else { chunk_size };
    if strings_start < header_size + offsets_bytes + styles_bytes || strings_start > strings_end || strings_end > chunk_size {
        return Err(PatchError::invalid("invalid string pool data range"));
    }
    let utf8 = flags & 0x100 != 0;
    let mut out = Vec::with_capacity(string_count);
    let str_data = &chunk[strings_start..strings_end];
    for i in 0..string_count {
        let off = read_u32(chunk, header_size + i * 4)? as usize;
        if off >= str_data.len() {
            if off == str_data.len() && str_data.is_empty() { out.push(String::new()); continue; }
            return Err(PatchError::invalid("string pool entry offset out of bounds"));
        }
        if utf8 {
            let mut pos = off;
            let _char_len = decode_utf8_len(str_data, &mut pos)?;
            let byte_len = decode_utf8_len(str_data, &mut pos)?;
            let s_end = pos.checked_add(byte_len).ok_or_else(|| PatchError::invalid("string length overflow"))?;
            if s_end > str_data.len() { return Err(PatchError::invalid("string data exceeds pool")); }
            let s = std::str::from_utf8(&str_data[pos..s_end])
                .map_err(|_| PatchError::invalid("invalid UTF-8 in string pool"))?;
            out.push(s.to_string());
        } else {
            let read_len16 = |p: &mut usize| -> Result<usize> {
                if *p + 2 > str_data.len() { return Err(PatchError::invalid("truncated UTF-16 string length")); }
                let first = u16::from_le_bytes([str_data[*p], str_data[*p + 1]]);
                *p += 2;
                if first & 0x8000 != 0 {
                    if *p + 2 > str_data.len() { return Err(PatchError::invalid("truncated UTF-16 string length")); }
                    let second = u16::from_le_bytes([str_data[*p], str_data[*p + 1]]);
                    *p += 2;
                    Ok((((first & 0x7fff) as usize) << 16) | second as usize)
                } else {
                    Ok(first as usize)
                }
            };
            let mut pos = off;
            let units = read_len16(&mut pos)?;
            let bytes = units.checked_mul(2).ok_or_else(|| PatchError::invalid("string length overflow"))?;
            if pos + bytes > str_data.len() { return Err(PatchError::invalid("UTF-16 string exceeds pool")); }
            let mut u16s = Vec::with_capacity(units);
            for k in 0..units {
                u16s.push(u16::from_le_bytes([str_data[pos + k * 2], str_data[pos + k * 2 + 1]]));
            }
            let s = String::from_utf16(&u16s).map_err(|_| PatchError::invalid("invalid UTF-16 in string pool"))?;
            out.push(s);
        }
    }
    Ok(out)
}

fn string_at(strings: &[String], idx: u32) -> Result<String> {
    strings.get(idx as usize).cloned().ok_or_else(|| PatchError::invalid("string pool index out of bounds"))
}

pub fn parse_manifest(data: &[u8]) -> Result<ManifestInfo> {
    if data.len() < 8 { return Err(PatchError::invalid("AndroidManifest.xml too small")); }
    let root_type = read_u16(data, 0)?;
    let root_header = read_u16(data, 2)? as usize;
    let root_size = read_u32(data, 4)? as usize;
    if root_type != RES_XML_TYPE || root_header < 8 || root_size > data.len() || root_size < 8 {
        return Err(PatchError::invalid("not a binary AndroidManifest.xml"));
    }
    let mut strings: Option<Vec<String>> = None;
    let mut pos = root_header;
    let mut package: Option<String> = None;
    let mut version_code: Option<u32> = None;
    let mut version_name: Option<String> = None;
    let mut min_sdk: Option<u32> = None;
    let mut target_sdk: Option<u32> = None;
    let mut extract_native_libs: Option<bool> = None;
    let mut debuggable: Option<bool> = None;
    let mut split: Option<String> = None;
    let mut app_label: Option<String> = None;
    let mut saw_manifest = false;
    while pos + 8 <= root_size {
        let ctype = read_u16(data, pos)?;
        let chsz = read_u16(data, pos + 2)? as usize;
        let csize = read_u32(data, pos + 4)? as usize;
        if chsz < 8 || csize < chsz || pos.checked_add(csize).map(|e| e > root_size).unwrap_or(true) {
            return Err(PatchError::invalid("malformed XML chunk"));
        }
        match ctype {
            RES_STRING_POOL_TYPE => {
                if strings.is_some() { return Err(PatchError::invalid("duplicate string pool")); }
                strings = Some(parse_string_pool(data, pos, chsz, csize)?);
            }
            RES_XML_START_ELEMENT_TYPE => {
                let pool = strings.as_ref().ok_or_else(|| PatchError::invalid("element before string pool"))?;
                if chsz < 16 || pos + chsz > pos + csize {
                    return Err(PatchError::invalid("malformed start element chunk"));
                }
                let ext = pos + chsz;
                if ext + 20 > pos + csize {
                    return Err(PatchError::invalid("truncated start element"));
                }
                let name_idx = read_u32(data, ext + 4)?;
                let attr_start = read_u16(data, ext + 8)? as usize;
                let attr_size = read_u16(data, ext + 10)? as usize;
                let attr_count = read_u16(data, ext + 12)? as usize;
                let attrs_base = ext.checked_add(attr_start).ok_or_else(|| PatchError::invalid("attr overflow"))?;
                if attr_size < 20 || attrs_base.checked_add(attr_count.saturating_mul(attr_size)).map(|e| e > pos + csize).unwrap_or(true) {
                    return Err(PatchError::invalid("attributes exceed element chunk"));
                }
                let tag = string_at(pool, name_idx)?;
                let mut attrs: Vec<Attr> = Vec::with_capacity(attr_count);
                for i in 0..attr_count {
                    let a = attrs_base + i * attr_size;
                    let aname = string_at(pool, read_u32(data, a + 4)?)?;
                    let raw = read_u32(data, a + 8)?;
                    let dtype = data[a + 15];
                    let adata = read_u32(data, a + 16)?;
                    let val = match dtype {
                        TYPE_STRING => Val::Str(string_at(pool, adata)?),
                        TYPE_INT_DEC => Val::Int(adata as i32 as i64),
                        TYPE_INT_HEX => Val::Int(adata as i64),
                        TYPE_INT_BOOLEAN => Val::Bool(adata != 0),
                        _ if raw != NO_INDEX => Val::Str(string_at(pool, raw)?),
                        _ => Val::Other,
                    };
                    let short = aname.rsplit(':').next().unwrap_or(&aname).to_string();
                    attrs.push(Attr { name: short, val });
                }
                let find = |n: &str| attrs.iter().find(|a| a.name == n);
                match tag.as_str() {
                    "manifest" => {
                        if saw_manifest { return Err(PatchError::invalid("duplicate manifest element")); }
                        saw_manifest = true;
                        let get = |n: &str| find(n).ok_or_else(|| PatchError::invalid(format!("manifest missing android:{}", n)));
                        let p = get("package")?.as_str().ok_or_else(|| PatchError::invalid("manifest package is not a string"))?;
                        if p.is_empty() || p.bytes().any(|b| b.is_ascii_whitespace() || b == b'/' || b == b'\\') {
                            return Err(PatchError::invalid("invalid package name"));
                        }
                        package = Some(p.to_string());
                        let vc = get("versionCode")?.as_i64().ok_or_else(|| PatchError::invalid("manifest versionCode is not an integer"))?;
                        if vc <= 0 || vc > u32::MAX as i64 { return Err(PatchError::invalid("manifest versionCode out of range")); }
                        version_code = Some(vc as u32);
                        let vn = get("versionName")?.as_str().ok_or_else(|| PatchError::invalid("manifest versionName is not a string"))?;
                        if vn.is_empty() { return Err(PatchError::invalid("manifest versionName is empty")); }
                        version_name = Some(vn.to_string());
                        if let Some(s) = find("split") {
                            let sv = s.as_str().ok_or_else(|| PatchError::invalid("manifest split is not a string"))?;
                            if !sv.is_empty() { split = Some(sv.to_string()); }
                        }
                    }
                    "uses-sdk" => {
                        if let Some(a) = find("minSdkVersion") {
                            let v = a.as_i64().ok_or_else(|| PatchError::invalid("minSdkVersion is not an integer"))?;
                            if v < 1 || v > 10_000 { return Err(PatchError::invalid("minSdkVersion out of range")); }
                            if min_sdk.is_none() { min_sdk = Some(v as u32); }
                        }
                        if min_sdk.is_none() {
                            if let Some(a) = find("minSdkVersion") {
                                let _ = a;
                            } else {
                                min_sdk = Some(1);
                            }
                        }
                        if let Some(a) = find("targetSdkVersion") {
                            let v = a.as_i64().ok_or_else(|| PatchError::invalid("targetSdkVersion is not an integer"))?;
                            if v < 1 || v > 10_000 { return Err(PatchError::invalid("targetSdkVersion out of range")); }
                            target_sdk = Some(v as u32);
                        }
                    }
                    "application" => {
                        if let Some(a) = find("extractNativeLibs") {
                            extract_native_libs = Some(a.as_bool().ok_or_else(|| PatchError::invalid("invalid extractNativeLibs"))?);
                        }
                        if let Some(a) = find("debuggable") {
                            debuggable = Some(a.as_bool().ok_or_else(|| PatchError::invalid("invalid debuggable"))?);
                        }
                        if let Some(a) = find("label") {
                            app_label = a.as_str().map(|s| s.to_string());
                        }
                    }
                    _ => {}
                }
            }
            RES_XML_START_NAMESPACE | RES_XML_END_NAMESPACE | 0x0103 | 0x0104 | 0x0180 => {}
            _ => {}
        }
        pos += csize;
    }
    if !saw_manifest {
        return Err(PatchError::invalid("manifest element not found"));
    }
    Ok(ManifestInfo {
        package: package.ok_or_else(|| PatchError::invalid("missing package"))?,
        version_code: version_code.ok_or_else(|| PatchError::invalid("missing versionCode"))?,
        version_name: version_name.ok_or_else(|| PatchError::invalid("missing versionName"))?,
        min_sdk: min_sdk.ok_or_else(|| PatchError::invalid("missing uses-sdk minSdkVersion"))?,
        target_sdk,
        extract_native_libs,
        debuggable,
        split,
        app_label,
    })
}

fn intern_string(strings: &mut Vec<String>, value: &str) -> usize {
    if let Some(pos) = strings.iter().position(|s| s == value) {
        return pos;
    }
    strings.push(value.to_string());
    strings.len() - 1
}

fn push_u16(out: &mut Vec<u8>, value: u16) {
    out.extend_from_slice(&value.to_le_bytes());
}

fn push_u32(out: &mut Vec<u8>, value: u32) {
    out.extend_from_slice(&value.to_le_bytes());
}

fn build_string_pool(strings: &[String]) -> Result<Vec<u8>> {
    let header_size: usize = 28;
    let offsets_bytes = strings.len().checked_mul(4).ok_or_else(|| PatchError::invalid("string pool too large"))?;
    let strings_start = header_size.checked_add(offsets_bytes).ok_or_else(|| PatchError::invalid("string pool too large"))?;
    let mut offsets: Vec<u32> = Vec::with_capacity(strings.len());
    let mut str_data: Vec<u8> = Vec::new();
    for s in strings {
        let off = u32::try_from(str_data.len()).map_err(|_| PatchError::invalid("string pool too large"))?;
        offsets.push(off);
        let units: Vec<u16> = s.encode_utf16().collect();
        if units.len() > 0x7fff_ffff {
            return Err(PatchError::invalid("string too long for AXML string pool"));
        }
        if units.len() > 0x7fff {
            push_u16(&mut str_data, 0x8000 | (((units.len() >> 16) & 0x7fff) as u16));
            push_u16(&mut str_data, (units.len() & 0xffff) as u16);
        } else {
            push_u16(&mut str_data, units.len() as u16);
        }
        for unit in &units {
            str_data.extend_from_slice(&unit.to_le_bytes());
        }
        push_u16(&mut str_data, 0);
    }
    while str_data.len() % 4 != 0 {
        str_data.push(0);
    }
    let total = strings_start.checked_add(str_data.len()).ok_or_else(|| PatchError::invalid("string pool too large"))?;
    let total_u32 = u32::try_from(total).map_err(|_| PatchError::invalid("string pool too large"))?;
    let count_u32 = u32::try_from(strings.len()).map_err(|_| PatchError::invalid("string pool too large"))?;
    let strings_start_u32 = u32::try_from(strings_start).map_err(|_| PatchError::invalid("string pool too large"))?;
    let mut pool = Vec::with_capacity(total);
    push_u16(&mut pool, RES_STRING_POOL_TYPE);
    push_u16(&mut pool, header_size as u16);
    push_u32(&mut pool, total_u32);
    push_u32(&mut pool, count_u32);
    push_u32(&mut pool, 0); // styleCount
    push_u32(&mut pool, 0); // flags: UTF-16
    push_u32(&mut pool, strings_start_u32);
    push_u32(&mut pool, 0); // stylesStart
    for off in offsets {
        push_u32(&mut pool, off);
    }
    pool.extend_from_slice(&str_data);
    Ok(pool)
}

/// Rewrites a binary AndroidManifest.xml so `<application android:label>`
/// is a literal string (`label`). All other manifest bytes, permissions,
/// components and resource references are preserved. The existing compiled
/// attribute keeps its resource-map entry; when a synthetic manifest has no
/// label attribute, one is appended to the application element.
pub fn set_application_label(data: &[u8], label: &str) -> Result<Vec<u8>> {
    if data.len() < 8 {
        return Err(PatchError::invalid("AndroidManifest.xml too small"));
    }
    let root_type = read_u16(data, 0)?;
    let root_header = read_u16(data, 2)? as usize;
    let root_size = read_u32(data, 4)? as usize;
    if root_type != RES_XML_TYPE || root_header != 8 || root_size != data.len() {
        return Err(PatchError::invalid("not a binary AndroidManifest.xml"));
    }
    let mut chunks: Vec<(u16, usize, usize)> = Vec::new();
    let mut pool_span: Option<(usize, usize, usize)> = None;
    let mut pos = root_header;
    while pos < root_size {
        if pos + 8 > root_size {
            return Err(PatchError::invalid("truncated XML chunk header"));
        }
        let ctype = read_u16(data, pos)?;
        let chsz = read_u16(data, pos + 2)? as usize;
        let csize = read_u32(data, pos + 4)? as usize;
        if chsz < 8 || csize < chsz || pos.checked_add(csize).map(|e| e > root_size).unwrap_or(true) {
            return Err(PatchError::invalid("malformed XML chunk"));
        }
        if ctype == RES_STRING_POOL_TYPE {
            if pool_span.is_some() {
                return Err(PatchError::invalid("duplicate string pool"));
            }
            pool_span = Some((pos, chsz, csize));
        }
        chunks.push((ctype, pos, chsz));
        pos += csize;
    }
    let (pool_pos, pool_hsz, pool_size) = pool_span.ok_or_else(|| PatchError::invalid("XML string pool not found"))?;
    let mut strings = parse_string_pool(data, pool_pos, pool_hsz, pool_size)?;
    let mut rendered: Vec<Option<Vec<u8>>> = Vec::with_capacity(chunks.len());
    let mut saw_application = false;
    for &(ctype, start, chsz) in &chunks {
        if ctype == RES_STRING_POOL_TYPE {
            rendered.push(None);
            continue;
        }
        let csize = read_u32(data, start + 4)? as usize;
        let mut chunk = data[start..start + csize].to_vec();
        if ctype == RES_XML_START_ELEMENT_TYPE {
            if chsz < 16 || chsz + 20 > chunk.len() {
                return Err(PatchError::invalid("malformed start element chunk"));
            }
            let ext = chsz;
            let tag_idx = read_u32(&chunk, ext + 4)?;
            let tag = strings.get(tag_idx as usize).ok_or_else(|| PatchError::invalid("string pool index out of bounds"))?.clone();
            if tag == "application" {
                if saw_application {
                    return Err(PatchError::invalid("duplicate application element"));
                }
                saw_application = true;
                let attr_start = read_u16(&chunk, ext + 8)? as usize;
                let attr_size = read_u16(&chunk, ext + 10)? as usize;
                let attr_count = read_u16(&chunk, ext + 12)? as usize;
                let attrs_base = ext.checked_add(attr_start).ok_or_else(|| PatchError::invalid("attribute overflow"))?;
                if attr_size < 20 {
                    return Err(PatchError::invalid("invalid attribute size"));
                }
                let attrs_end = attr_count.checked_mul(attr_size).and_then(|n| attrs_base.checked_add(n))
                    .ok_or_else(|| PatchError::invalid("attribute overflow"))?;
                if attrs_end > chunk.len() {
                    return Err(PatchError::invalid("attributes exceed element chunk"));
                }
                let mut label_attr: Option<usize> = None;
                for i in 0..attr_count {
                    let a = attrs_base + i * attr_size;
                    let name_idx = read_u32(&chunk, a + 4)?;
                    let name = strings.get(name_idx as usize).ok_or_else(|| PatchError::invalid("string pool index out of bounds"))?;
                    let short = name.rsplit(':').next().unwrap_or(name);
                    if short == "label" {
                        label_attr = Some(a);
                        break;
                    }
                }
                let label_idx = intern_string(&mut strings, label);
                if let Some(a) = label_attr {
                    chunk[a + 8..a + 12].copy_from_slice(&(label_idx as u32).to_le_bytes());
                    chunk[a + 15] = TYPE_STRING;
                    chunk[a + 16..a + 20].copy_from_slice(&(label_idx as u32).to_le_bytes());
                } else {
                    if attrs_end != chunk.len() {
                        return Err(PatchError::invalid("application attributes are not at chunk end"));
                    }
                    if attr_count >= u16::MAX as usize {
                        return Err(PatchError::invalid("too many application attributes"));
                    }
                    let ns_idx = intern_string(&mut strings, ANDROID_NS);
                    let name_idx = intern_string(&mut strings, "label");
                    let mut attr = vec![0u8; attr_size];
                    attr[0..4].copy_from_slice(&(ns_idx as u32).to_le_bytes());
                    attr[4..8].copy_from_slice(&(name_idx as u32).to_le_bytes());
                    attr[8..12].copy_from_slice(&(label_idx as u32).to_le_bytes());
                    attr[12..14].copy_from_slice(&8u16.to_le_bytes());
                    attr[15] = TYPE_STRING;
                    attr[16..20].copy_from_slice(&(label_idx as u32).to_le_bytes());
                    chunk.extend_from_slice(&attr);
                    let new_count = (attr_count + 1) as u16;
                    chunk[ext + 12..ext + 14].copy_from_slice(&new_count.to_le_bytes());
                    let new_size = u32::try_from(chunk.len()).map_err(|_| PatchError::invalid("element too large"))?;
                    chunk[4..8].copy_from_slice(&new_size.to_le_bytes());
                }
            }
        }
        rendered.push(Some(chunk));
    }
    if !saw_application {
        return Err(PatchError::invalid("application element not found"));
    }
    let new_pool = build_string_pool(&strings)?;
    let body_len: usize = rendered.iter().map(|c| c.as_ref().map(|v| v.len()).unwrap_or(new_pool.len())).sum();
    let total = 8usize.checked_add(body_len).ok_or_else(|| PatchError::invalid("manifest too large"))?;
    let total_u32 = u32::try_from(total).map_err(|_| PatchError::invalid("manifest too large"))?;
    let mut out = Vec::with_capacity(total);
    push_u16(&mut out, RES_XML_TYPE);
    push_u16(&mut out, 8);
    push_u32(&mut out, total_u32);
    let mut pool_used = false;
    for item in rendered {
        match item {
            Some(chunk) => out.extend_from_slice(&chunk),
            None => {
                out.extend_from_slice(&new_pool);
                pool_used = true;
            }
        }
    }
    if !pool_used || out.len() != total {
        return Err(PatchError::invalid("manifest rewrite size mismatch"));
    }
    // Self-check: the rewritten manifest must parse and expose the literal label.
    let parsed = parse_manifest(&out)?;
    if parsed.app_label.as_deref() != Some(label) {
        return Err(PatchError::invalid("manifest label rewrite did not take effect"));
    }
    Ok(out)
}

const RES_XML_START_NAMESPACE: u16 = 0x0100;
const RES_XML_END_NAMESPACE: u16 = 0x0101;
// Re-exported constant block intentionally placed after use; Rust permits item order independence.
