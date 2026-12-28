use crate::error::{PatchError, Result};
use crate::util::{read_u16, read_u32, read_u64};
use flate2::read::DeflateDecoder;
use flate2::write::DeflateEncoder;
use flate2::Compression;
use std::collections::HashSet;
use std::io::{Read, Write};

const EOCD_SIG: u32 = 0x0605_4b50;
const CENTRAL_SIG: u32 = 0x0201_4b50;
const LOCAL_SIG: u32 = 0x0403_4b50;
const APK_SIG_BLOCK_MAGIC: &[u8; 16] = b"APK Sig Block 42";
const ONE_MIB: usize = 1024 * 1024;

#[derive(Debug, Clone)]
pub struct RawZipEntry {
    pub name: String,
    pub version_made: u16,
    pub version_needed: u16,
    pub flags: u16,
    pub method: u16,
    pub time: u16,
    pub date: u16,
    pub crc32: u32,
    pub compressed_size: u32,
    pub uncompressed_size: u32,
    pub internal_attrs: u16,
    pub external_attrs: u32,
    pub local_header_offset: u32,
    pub compressed: Vec<u8>,
}

#[derive(Debug, Clone)]
pub struct SigningBlock {
    pub start: usize,
    pub end: usize,
    pub pairs: Vec<(u32, Vec<u8>)>,
}

#[derive(Debug, Clone)]
pub struct ApkZip {
    pub entries: Vec<RawZipEntry>,
    pub signing_block: Option<SigningBlock>,
    pub cd_offset: usize,
    pub cd_size: usize,
    pub eocd_pos: usize,
}

impl RawZipEntry {
    pub fn read_data(&self) -> Result<Vec<u8>> {
        if self.flags & 0x0001 != 0 || self.flags & 0x0040 != 0 {
            return Err(PatchError::invalid("encrypted ZIP entries are not supported"));
        }
        let out = match self.method {
            0 => {
                if self.compressed.len() != self.uncompressed_size as usize {
                    return Err(PatchError::invalid("stored ZIP entry size mismatch"));
                }
                self.compressed.clone()
            }
            8 => {
                let mut dec = DeflateDecoder::new(&self.compressed[..]);
                let mut buf = Vec::with_capacity(self.uncompressed_size.min(64 * 1024 * 1024) as usize);
                dec.read_to_end(&mut buf)
                    .map_err(|e| PatchError::invalid(format!("ZIP deflate error: {}", e)))?;
                if buf.len() != self.uncompressed_size as usize {
                    return Err(PatchError::invalid("ZIP entry uncompressed size mismatch"));
                }
                buf
            }
            other => return Err(PatchError::invalid(format!("unsupported ZIP compression method {}", other))),
        };
        if crc32fast::hash(&out) != self.crc32 {
            return Err(PatchError::invalid(format!("CRC mismatch for ZIP entry {}", self.name)));
        }
        Ok(out)
    }
}

fn validate_entry_name(name: &str) -> Result<()> {
    if name.is_empty() || name.len() > 65535 { return Err(PatchError::invalid("invalid ZIP entry name length")); }
    if name.starts_with('/') || name.contains('\\') || name.contains('\0') {
        return Err(PatchError::invalid("unsafe ZIP entry name"));
    }
    let trimmed = name.strip_suffix('/').unwrap_or(name);
    if trimmed.is_empty() { return Err(PatchError::invalid("invalid ZIP directory name")); }
    for seg in trimmed.split('/') {
        if seg.is_empty() || seg == "." || seg == ".." {
            return Err(PatchError::invalid("unsafe ZIP entry path segment"));
        }
    }
    Ok(())
}

fn find_eocd(data: &[u8]) -> Result<usize> {
    if data.len() < 22 { return Err(PatchError::invalid("file too small to be a ZIP/APK")); }
    let min = data.len().saturating_sub(22 + 65535);
    let mut pos = data.len() - 22;
    loop {
        if read_u32(data, pos)? == EOCD_SIG {
            let comment_len = read_u16(data, pos + 20)? as usize;
            if pos + 22 + comment_len == data.len() {
                return Ok(pos);
            }
        }
        if pos == min { break; }
        pos -= 1;
    }
    Err(PatchError::invalid("ZIP end of central directory not found"))
}

fn parse_signing_block(data: &[u8], cd_offset: usize) -> Result<Option<SigningBlock>> {
    if cd_offset < 16 || &data[cd_offset - 16..cd_offset] != APK_SIG_BLOCK_MAGIC {
        return Ok(None);
    }
    if cd_offset < 24 { return Err(PatchError::invalid("truncated APK Signing Block")); }
    let footer_size = read_u64(data, cd_offset - 24)?;
    let total_u64 = footer_size.checked_add(8).ok_or_else(|| PatchError::invalid("APK Signing Block size overflow"))?;
    let total = usize::try_from(total_u64).map_err(|_| PatchError::invalid("APK Signing Block too large"))?;
    if total < 32 || total > cd_offset { return Err(PatchError::invalid("invalid APK Signing Block size")); }
    let start = cd_offset - total;
    let head_size = read_u64(data, start)?;
    if head_size != footer_size { return Err(PatchError::invalid("APK Signing Block header/footer size mismatch")); }
    let pairs_end = cd_offset - 24;
    let mut pairs = Vec::new();
    let mut pos = start + 8;
    while pos < pairs_end {
        if pos + 8 > pairs_end { return Err(PatchError::invalid("truncated APK Signing Block pair")); }
        let len = read_u64(data, pos)?;
        if len < 4 { return Err(PatchError::invalid("invalid APK Signing Block pair length")); }
        let len_usize = usize::try_from(len).map_err(|_| PatchError::invalid("signing pair too large"))?;
        let pair_end = pos.checked_add(8).and_then(|v| v.checked_add(len_usize))
            .ok_or_else(|| PatchError::invalid("signing pair overflow"))?;
        if pair_end > pairs_end { return Err(PatchError::invalid("APK Signing Block pair exceeds block")); }
        let id = read_u32(data, pos + 8)?;
        let value = data[pos + 12..pair_end].to_vec();
        pairs.push((id, value));
        pos = pair_end;
    }
    if pos != pairs_end { return Err(PatchError::invalid("malformed APK Signing Block")); }
    Ok(Some(SigningBlock { start, end: cd_offset, pairs }))
}

pub fn parse_apk(data: &[u8]) -> Result<ApkZip> {
    let eocd_pos = find_eocd(data)?;
    if read_u16(data, eocd_pos + 4)? != 0 || read_u16(data, eocd_pos + 6)? != 0 {
        return Err(PatchError::invalid("multi-disk ZIP is not supported"));
    }
    let disk_entries = read_u16(data, eocd_pos + 8)? as usize;
    let total_entries = read_u16(data, eocd_pos + 10)? as usize;
    if disk_entries != total_entries { return Err(PatchError::invalid("ZIP entry count mismatch")); }
    if total_entries == 0xffff { return Err(PatchError::invalid("ZIP64 is not supported")); }
    let cd_size = read_u32(data, eocd_pos + 12)? as usize;
    let cd_offset = read_u32(data, eocd_pos + 16)? as usize;
    if cd_offset.checked_add(cd_size) != Some(eocd_pos) {
        return Err(PatchError::invalid("ZIP central directory bounds mismatch"));
    }
    if cd_offset > eocd_pos { return Err(PatchError::invalid("invalid ZIP central directory offset")); }
    let signing_block = parse_signing_block(data, cd_offset)?;
    let mut entries = Vec::with_capacity(total_entries);
    let mut names = HashSet::new();
    let mut pos = cd_offset;
    let cd_end = cd_offset + cd_size;
    for _ in 0..total_entries {
        if pos + 46 > cd_end { return Err(PatchError::invalid("truncated ZIP central directory")); }
        if read_u32(data, pos)? != CENTRAL_SIG { return Err(PatchError::invalid("bad ZIP central directory signature")); }
        let version_made = read_u16(data, pos + 4)?;
        let version_needed = read_u16(data, pos + 6)?;
        let flags = read_u16(data, pos + 8)?;
        let method = read_u16(data, pos + 10)?;
        let time = read_u16(data, pos + 12)?;
        let date = read_u16(data, pos + 14)?;
        let crc32 = read_u32(data, pos + 16)?;
        let compressed_size = read_u32(data, pos + 20)?;
        let uncompressed_size = read_u32(data, pos + 24)?;
        let name_len = read_u16(data, pos + 28)? as usize;
        let extra_len = read_u16(data, pos + 30)? as usize;
        let comment_len = read_u16(data, pos + 32)? as usize;
        let disk_start = read_u16(data, pos + 34)?;
        let internal_attrs = read_u16(data, pos + 36)?;
        let external_attrs = read_u32(data, pos + 38)?;
        let local_offset = read_u32(data, pos + 42)?;
        if disk_start != 0 { return Err(PatchError::invalid("multi-disk ZIP entry is not supported")); }
        if compressed_size == u32::MAX || uncompressed_size == u32::MAX || local_offset == u32::MAX {
            return Err(PatchError::invalid("ZIP64 entries are not supported"));
        }
        let name_start = pos + 46;
        let name_end = name_start.checked_add(name_len).ok_or_else(|| PatchError::invalid("name overflow"))?;
        let extra_end = name_end.checked_add(extra_len).ok_or_else(|| PatchError::invalid("extra overflow"))?;
        let next = extra_end.checked_add(comment_len).ok_or_else(|| PatchError::invalid("comment overflow"))?;
        if next > cd_end { return Err(PatchError::invalid("central directory entry exceeds bounds")); }
        let name = std::str::from_utf8(&data[name_start..name_end])
            .map_err(|_| PatchError::invalid("ZIP entry name is not UTF-8"))?.to_string();
        validate_entry_name(&name)?;
        if !names.insert(name.clone()) {
            return Err(PatchError::invalid(format!("duplicate ZIP entry name {}", name)));
        }
        if flags & 0x0001 != 0 || flags & 0x0040 != 0 {
            return Err(PatchError::invalid("encrypted ZIP entries are not supported"));
        }
        let lo = local_offset as usize;
        if lo + 30 > data.len() { return Err(PatchError::invalid("ZIP local header out of bounds")); }
        if read_u32(data, lo)? != LOCAL_SIG { return Err(PatchError::invalid("bad ZIP local header signature")); }
        let lflags = read_u16(data, lo + 6)?;
        let lmethod = read_u16(data, lo + 8)?;
        if lflags & 0x0001 != 0 || lflags & 0x0040 != 0 {
            return Err(PatchError::invalid("encrypted ZIP local entry is not supported"));
        }
        if lmethod != method { return Err(PatchError::invalid("ZIP local/central compression method mismatch")); }
        let lname_len = read_u16(data, lo + 26)? as usize;
        let lextra_len = read_u16(data, lo + 28)? as usize;
        let lname_start = lo + 30;
        let lname_end = lname_start.checked_add(lname_len).ok_or_else(|| PatchError::invalid("local name overflow"))?;
        if lname_end > data.len() || &data[lname_start..lname_end] != name.as_bytes() {
            return Err(PatchError::invalid("ZIP local header name mismatch"));
        }
        let data_start = lname_end.checked_add(lextra_len).ok_or_else(|| PatchError::invalid("local extra overflow"))?;
        let data_end = data_start.checked_add(compressed_size as usize).ok_or_else(|| PatchError::invalid("entry data overflow"))?;
        if data_end > data.len() { return Err(PatchError::invalid("ZIP entry data exceeds file")); }
        let compressed = data[data_start..data_end].to_vec();
        entries.push(RawZipEntry {
            name, version_made, version_needed, flags, method, time, date, crc32,
            compressed_size, uncompressed_size, internal_attrs, external_attrs,
            local_header_offset: local_offset, compressed,
        });
        pos = next;
    }
    if pos != cd_end { return Err(PatchError::invalid("central directory size mismatch")); }
    Ok(ApkZip { entries, signing_block, cd_offset, cd_size, eocd_pos })
}

#[derive(Debug, Clone)]
pub struct OutEntry {
    pub name: String,
    pub method: u16,
    pub crc32: u32,
    pub compressed: Vec<u8>,
    pub uncompressed_size: u32,
    pub flags: u16,
    pub time: u16,
    pub date: u16,
    pub version_made: u16,
    pub version_needed: u16,
    pub internal_attrs: u16,
    pub external_attrs: u32,
}

impl OutEntry {
    pub fn from_raw(raw: &RawZipEntry) -> Self {
        Self {
            name: raw.name.clone(),
            method: raw.method,
            crc32: raw.crc32,
            compressed: raw.compressed.clone(),
            uncompressed_size: raw.uncompressed_size,
            flags: (raw.flags & 0x0800) | if raw.name.is_ascii() { 0 } else { 0x0800 },
            time: raw.time,
            date: raw.date,
            version_made: if raw.version_made == 0 { 0x0314 } else { raw.version_made },
            version_needed: raw.version_needed.max(20),
            internal_attrs: raw.internal_attrs,
            external_attrs: raw.external_attrs,
        }
    }

    pub fn parse_raw(&self) -> Result<RawZipEntry> {
        self.read_data()?;
        Ok(RawZipEntry {
            name: self.name.clone(),
            version_made: self.version_made,
            version_needed: self.version_needed,
            flags: self.flags,
            method: self.method,
            time: self.time,
            date: self.date,
            crc32: self.crc32,
            compressed_size: self.compressed.len() as u32,
            uncompressed_size: self.uncompressed_size,
            internal_attrs: self.internal_attrs,
            external_attrs: self.external_attrs,
            local_header_offset: 0,
            compressed: self.compressed.clone(),
        })
    }

    pub fn read_data(&self) -> Result<Vec<u8>> {
        let tmp = RawZipEntry {
            name: self.name.clone(),
            version_made: self.version_made,
            version_needed: self.version_needed,
            flags: self.flags,
            method: self.method,
            time: self.time,
            date: self.date,
            crc32: self.crc32,
            compressed_size: self.compressed.len() as u32,
            uncompressed_size: self.uncompressed_size,
            internal_attrs: self.internal_attrs,
            external_attrs: self.external_attrs,
            local_header_offset: 0,
            compressed: self.compressed.clone(),
        };
        tmp.read_data()
    }

    /// Creates a fixed-timestamp stored addition (2026-01-01 00:00:00).
    /// Stored entries keep ZIP payloads directly addressable (required for
    /// Unity StreamingAssets `AssetBundle.LoadFromFileAsync` on Android).
    pub fn new_stored(name: &str, data: &[u8]) -> Result<Self> {
        validate_entry_name(name)?;
        if data.len() > u32::MAX as usize { return Err(PatchError::invalid("ZIP entry too large")); }
        Ok(Self {
            name: name.to_string(),
            method: 0,
            crc32: crc32fast::hash(data),
            compressed: data.to_vec(),
            uncompressed_size: data.len() as u32,
            flags: if name.is_ascii() { 0 } else { 0x0800 },
            time: 0,
            date: 0x5c21, // 2026-01-01
            version_made: 0x0314,
            version_needed: 20,
            internal_attrs: 0,
            external_attrs: 0o100644 << 16,
        })
    }

    /// Creates a fixed-timestamp deflated addition (2026-01-01 00:00:00).
    pub fn new_deflated(name: &str, data: &[u8]) -> Result<Self> {
        validate_entry_name(name)?;
        if data.len() > u32::MAX as usize { return Err(PatchError::invalid("ZIP entry too large")); }
        let mut enc = DeflateEncoder::new(Vec::new(), Compression::default());
        enc.write_all(data).map_err(|e| PatchError::invalid(format!("deflate failure: {}", e)))?;
        let compressed = enc.finish().map_err(|e| PatchError::invalid(format!("deflate failure: {}", e)))?;
        if compressed.len() > u32::MAX as usize { return Err(PatchError::invalid("compressed ZIP entry too large")); }
        Ok(Self {
            name: name.to_string(),
            method: 8,
            crc32: crc32fast::hash(data),
            compressed,
            uncompressed_size: data.len() as u32,
            flags: if name.is_ascii() { 0 } else { 0x0800 },
            time: 0,
            date: 0x5c21, // 2026-01-01
            version_made: 0x0314,
            version_needed: 20,
            internal_attrs: 0,
            external_attrs: 0o100644 << 16,
        })
    }
}

fn put_u16(out: &mut Vec<u8>, v: u16) { out.extend_from_slice(&v.to_le_bytes()); }
fn put_u32(out: &mut Vec<u8>, v: u32) { out.extend_from_slice(&v.to_le_bytes()); }

pub struct PreparedZip {
    pub entry_count: usize,
    pub entries_bytes: Vec<u8>,
    pub central_bytes: Vec<u8>,
}

impl PreparedZip {
    pub fn new(entries: &[OutEntry]) -> Result<Self> {
        if entries.is_empty() || entries.len() > 0xffff {
            return Err(PatchError::invalid("unsupported ZIP entry count"));
        }
        let mut names = HashSet::new();
        let mut entries_bytes = Vec::new();
        let mut central_bytes = Vec::new();
        for e in entries {
            validate_entry_name(&e.name)?;
            if !names.insert(e.name.as_str()) {
                return Err(PatchError::invalid(format!("duplicate ZIP entry name {}", e.name)));
            }
            if e.name.len() > 0xffff { return Err(PatchError::invalid("ZIP name too long")); }
            if e.method != 0 && e.method != 8 {
                return Err(PatchError::invalid(format!("unsupported output compression method {}", e.method)));
            }
            if e.method == 0 && e.compressed.len() != e.uncompressed_size as usize {
                return Err(PatchError::invalid("stored entry size mismatch"));
            }
            if e.compressed.len() > u32::MAX as usize { return Err(PatchError::invalid("entry too large")); }
            if entries_bytes.len() > u32::MAX as usize { return Err(PatchError::invalid("ZIP too large for ZIP32")); }
            let local_offset = entries_bytes.len() as u32;
            let flags = if e.name.is_ascii() { e.flags & !0x0800 } else { e.flags | 0x0800 };
            let mut extra = Vec::new();
            if e.method == 0 {
                let align: usize = if e.name.ends_with(".so") { 4096 } else { 4 };
                let base = local_offset as usize + 30 + e.name.len() + 6;
                let pad = (align - (base % align)) % align;
                extra.extend_from_slice(&0xd935u16.to_le_bytes());
                extra.extend_from_slice(&((2 + pad) as u16).to_le_bytes());
                extra.extend_from_slice(&(align as u16).to_le_bytes());
                extra.extend(std::iter::repeat(0u8).take(pad));
            }
            let extra_len = u16::try_from(extra.len()).map_err(|_| PatchError::invalid("ZIP extra too large"))?;
            put_u32(&mut entries_bytes, LOCAL_SIG);
            put_u16(&mut entries_bytes, e.version_needed.max(20));
            put_u16(&mut entries_bytes, flags);
            put_u16(&mut entries_bytes, e.method);
            put_u16(&mut entries_bytes, e.time);
            put_u16(&mut entries_bytes, e.date);
            put_u32(&mut entries_bytes, e.crc32);
            put_u32(&mut entries_bytes, e.compressed.len() as u32);
            put_u32(&mut entries_bytes, e.uncompressed_size);
            put_u16(&mut entries_bytes, e.name.len() as u16);
            put_u16(&mut entries_bytes, extra_len);
            entries_bytes.extend_from_slice(e.name.as_bytes());
            entries_bytes.extend_from_slice(&extra);
            entries_bytes.extend_from_slice(&e.compressed);

            put_u32(&mut central_bytes, CENTRAL_SIG);
            put_u16(&mut central_bytes, e.version_made.max(20));
            put_u16(&mut central_bytes, e.version_needed.max(20));
            put_u16(&mut central_bytes, flags);
            put_u16(&mut central_bytes, e.method);
            put_u16(&mut central_bytes, e.time);
            put_u16(&mut central_bytes, e.date);
            put_u32(&mut central_bytes, e.crc32);
            put_u32(&mut central_bytes, e.compressed.len() as u32);
            put_u32(&mut central_bytes, e.uncompressed_size);
            put_u16(&mut central_bytes, e.name.len() as u16);
            put_u16(&mut central_bytes, 0); // extra len
            put_u16(&mut central_bytes, 0); // comment len
            put_u16(&mut central_bytes, 0); // disk start
            put_u16(&mut central_bytes, e.internal_attrs);
            put_u32(&mut central_bytes, e.external_attrs);
            put_u32(&mut central_bytes, local_offset);
            central_bytes.extend_from_slice(e.name.as_bytes());
        }
        Ok(Self { entry_count: entries.len(), entries_bytes, central_bytes })
    }

    pub fn eocd(&self, signing_block_len: usize) -> Result<Vec<u8>> {
        let cd_offset = self.entries_bytes.len().checked_add(signing_block_len)
            .ok_or_else(|| PatchError::invalid("ZIP offset overflow"))?;
        let cd_offset_u32 = u32::try_from(cd_offset).map_err(|_| PatchError::invalid("ZIP too large"))?;
        let cd_size_u32 = u32::try_from(self.central_bytes.len()).map_err(|_| PatchError::invalid("ZIP too large"))?;
        let count = self.entry_count as u16;
        let mut out = Vec::with_capacity(22);
        put_u32(&mut out, EOCD_SIG);
        put_u16(&mut out, 0);
        put_u16(&mut out, 0);
        put_u16(&mut out, count);
        put_u16(&mut out, count);
        put_u32(&mut out, cd_size_u32);
        put_u32(&mut out, cd_offset_u32);
        put_u16(&mut out, 0);
        Ok(out)
    }

    pub fn unsigned_bytes(&self) -> Result<Vec<u8>> {
        let mut out = Vec::with_capacity(self.entries_bytes.len() + self.central_bytes.len() + 22);
        out.extend_from_slice(&self.entries_bytes);
        out.extend_from_slice(&self.central_bytes);
        out.extend_from_slice(&self.eocd(0)?);
        Ok(out)
    }

    /// APK v2/v3 content digest. The signing block is excluded and the EOCD
    /// central directory offset is the start of the signing block (the
    /// unsigned ZIP layout), which is independent of the signing block size.
    pub fn content_digest(&self) -> Result<[u8; 32]> {
        let eocd = self.eocd(0)?;
        content_digest_sections(&[&self.entries_bytes, &self.central_bytes, &eocd])
    }

    pub fn finish(&self, signing_block: &[u8]) -> Result<Vec<u8>> {
        let eocd = self.eocd(signing_block.len())?;
        let mut out = Vec::with_capacity(self.entries_bytes.len() + signing_block.len() + self.central_bytes.len() + 22);
        out.extend_from_slice(&self.entries_bytes);
        out.extend_from_slice(signing_block);
        out.extend_from_slice(&self.central_bytes);
        out.extend_from_slice(&eocd);
        Ok(out)
    }
}

fn chunk_digest(chunk: &[u8]) -> [u8; 32] {
    use sha2::Digest;
    let mut h = sha2::Sha256::new();
    h.update([0xa5u8]);
    h.update((chunk.len() as u32).to_le_bytes());
    h.update(chunk);
    h.finalize().into()
}

/// Computes the APK v2/v3 content digest over the three sections: ZIP entries
/// (before the signing block), central directory, and unsigned EOCD.
pub fn content_digest_sections(sections: &[&[u8]]) -> Result<[u8; 32]> {
    let mut chunk_digests: Vec<u8> = Vec::new();
    let mut chunk_count: u32 = 0;
    for section in sections {
        let mut off = 0usize;
        while off < section.len() {
            let end = (off + ONE_MIB).min(section.len());
            let chunk = &section[off..end];
            let h = chunk_digest(chunk);
            chunk_digests.extend_from_slice(&h);
            chunk_count = chunk_count.checked_add(1).ok_or_else(|| PatchError::invalid("too many APK chunks"))?;
            off = end;
        }
    }
    let mut top = Vec::with_capacity(5 + chunk_digests.len());
    top.push(0x5a);
    top.extend_from_slice(&chunk_count.to_le_bytes());
    top.extend_from_slice(&chunk_digests);
    Ok(crate::util::sha256(&top))
}
