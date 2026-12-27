use crate::apk::{content_digest_sections, ApkZip, OutEntry, PreparedZip};
use crate::crypto::{
    build_pkcs7, parse_cert, pkcs7_first_cert, sign_bytes, spki_from_signing_key,
    verify_bytes, verify_cert_self_signed, verify_pkcs7, verifying_key_from_spki,
};
use crate::error::{PatchError, Result};
use crate::util::{base64_encode, put_lp, read_u32, sha256};
use p256::ecdsa::SigningKey;
use serde::Serialize;
use std::collections::BTreeMap;

pub const APK_SIG_SCHEME_V2_BLOCK_ID: u32 = 0x7109_871a;
pub const APK_SIG_SCHEME_V3_BLOCK_ID: u32 = 0xf053_68c0;
pub const APK_SIG_PADDING_BLOCK_ID: u32 = 0x4272_6577;
pub const SIG_ALG_ECDSA_P256_SHA256: u32 = 0x0201;
const STRIPPING_PROTECTION_ATTR_ID: u32 = 0xbeef_f00d;
const APK_SIG_BLOCK_MAGIC: &[u8; 16] = b"APK Sig Block 42";
const V1_SIG_PREFIX: &str = "KOSUZU";
const U32_MAX_SDK: u32 = 0x7fff_ffff;

#[derive(Debug, Clone, Serialize)]
pub struct SignatureReport {
    pub v1: bool,
    pub v2: bool,
    pub v3: bool,
}

fn put_u32(out: &mut Vec<u8>, v: u32) { out.extend_from_slice(&v.to_le_bytes()); }

/// Returns whether `name` is a root META-INF JAR signature file.
pub fn is_v1_signature_entry(name: &str) -> bool {
    let Some(rest) = name.strip_prefix("META-INF/") else { return false; };
    if rest.contains('/') || rest.is_empty() { return false; }
    let upper = rest.to_ascii_uppercase();
    upper == "MANIFEST.MF" || upper.ends_with(".SF") || upper.ends_with(".RSA")
        || upper.ends_with(".DSA") || upper.ends_with(".EC")
}

fn check_key_and_cert(key: &SigningKey, cert_der: &[u8]) -> Result<()> {
    let cert = parse_cert(cert_der)?;
    let key_spki = spki_from_signing_key(key);
    if cert.spki_der != key_spki {
        return Err(PatchError::key("signing key does not match certificate public key"));
    }
    Ok(())
}

fn build_v2_value(content_digest: &[u8; 32], key: &SigningKey, cert_der: &[u8], spki: &[u8]) -> Result<Vec<u8>> {
    let mut digest_item = Vec::new();
    put_u32(&mut digest_item, SIG_ALG_ECDSA_P256_SHA256);
    put_lp(&mut digest_item, content_digest);
    let mut digests = Vec::new();
    put_lp(&mut digests, &digest_item);

    let mut certs = Vec::new();
    put_lp(&mut certs, cert_der);

    let mut stripping_attr = Vec::new();
    put_u32(&mut stripping_attr, STRIPPING_PROTECTION_ATTR_ID);
    put_u32(&mut stripping_attr, 3);
    let mut attrs = Vec::new();
    put_lp(&mut attrs, &stripping_attr);

    let mut sd = Vec::new();
    put_lp(&mut sd, &digests);
    put_lp(&mut sd, &certs);
    put_lp(&mut sd, &attrs);
    put_lp(&mut sd, &[]);

    let sig = sign_bytes(key, &sd);
    let mut sig_item = Vec::new();
    put_u32(&mut sig_item, SIG_ALG_ECDSA_P256_SHA256);
    put_lp(&mut sig_item, &sig);
    let mut sigs = Vec::new();
    put_lp(&mut sigs, &sig_item);

    let mut signer_fields = Vec::new();
    put_lp(&mut signer_fields, &sd);
    put_lp(&mut signer_fields, &sigs);
    put_lp(&mut signer_fields, spki);

    let mut signers_seq = Vec::new();
    put_lp(&mut signers_seq, &signer_fields);
    let mut value = Vec::new();
    put_lp(&mut value, &signers_seq);
    Ok(value)
}

fn build_v3_value(content_digest: &[u8; 32], key: &SigningKey, cert_der: &[u8], spki: &[u8], min_sdk: u32) -> Result<Vec<u8>> {
    let min_sdk = min_sdk.max(24);
    let mut digest_item = Vec::new();
    put_u32(&mut digest_item, SIG_ALG_ECDSA_P256_SHA256);
    put_lp(&mut digest_item, content_digest);
    let mut digests = Vec::new();
    put_lp(&mut digests, &digest_item);

    let mut certs = Vec::new();
    put_lp(&mut certs, cert_der);

    let mut sd = Vec::new();
    put_lp(&mut sd, &digests);
    put_lp(&mut sd, &certs);
    put_u32(&mut sd, min_sdk);
    put_u32(&mut sd, U32_MAX_SDK);
    put_lp(&mut sd, &[]);

    let sig = sign_bytes(key, &sd);
    let mut sig_item = Vec::new();
    put_u32(&mut sig_item, SIG_ALG_ECDSA_P256_SHA256);
    put_lp(&mut sig_item, &sig);
    let mut sigs = Vec::new();
    put_lp(&mut sigs, &sig_item);

    let mut signer_fields = Vec::new();
    put_lp(&mut signer_fields, &sd);
    put_u32(&mut signer_fields, min_sdk);
    put_u32(&mut signer_fields, U32_MAX_SDK);
    put_lp(&mut signer_fields, &sigs);
    put_lp(&mut signer_fields, spki);

    let mut signers_seq = Vec::new();
    put_lp(&mut signers_seq, &signer_fields);
    let mut value = Vec::new();
    put_lp(&mut value, &signers_seq);
    Ok(value)
}

fn add_block_pair(out: &mut Vec<u8>, id: u32, value: &[u8]) {
    out.extend_from_slice(&((value.len() as u64 + 4).to_le_bytes()));
    put_u32(out, id);
    out.extend_from_slice(value);
}

/// Builds the APK Signing Block containing v2 and v3 signatures (plus padding).
pub fn build_signing_block(zip: &PreparedZip, key: &SigningKey, cert_der: &[u8], min_sdk: u32) -> Result<Vec<u8>> {
    check_key_and_cert(key, cert_der)?;
    let spki = spki_from_signing_key(key);
    let digest = zip.content_digest()?;
    let v2 = build_v2_value(&digest, key, cert_der, &spki)?;
    let v3 = build_v3_value(&digest, key, cert_der, &spki, min_sdk)?;
    let base = 32usize + 12 + v2.len() + 12 + v3.len();
    let needed = base.checked_add(13).ok_or_else(|| PatchError::internal("signing block size overflow"))?;
    let target_len = needed.div_ceil(4096) * 4096;
    let pad_len = target_len - base - 12;
    if pad_len == 0 {
        return Err(PatchError::internal("unexpected zero signing block padding"));
    }
    let mut out = Vec::with_capacity(target_len);
    out.extend_from_slice(&((target_len - 8) as u64).to_le_bytes());
    add_block_pair(&mut out, APK_SIG_SCHEME_V2_BLOCK_ID, &v2);
    add_block_pair(&mut out, APK_SIG_SCHEME_V3_BLOCK_ID, &v3);
    let mut padding = vec![0u8; pad_len];
    add_block_pair(&mut out, APK_SIG_PADDING_BLOCK_ID, &padding);
    padding.clear();
    out.extend_from_slice(&((target_len - 8) as u64).to_le_bytes());
    out.extend_from_slice(APK_SIG_BLOCK_MAGIC);
    if out.len() != target_len {
        return Err(PatchError::internal("signing block size mismatch"));
    }
    Ok(out)
}

/// Encodes one JAR manifest attribute with 72-byte line folding and CRLF endings.
fn write_attr(out: &mut Vec<u8>, name: &str, value: &str) {
    let line = format!("{}: {}", name, value);
    let bytes = line.as_bytes();
    let mut pos = 0usize;
    let mut first = true;
    while pos < bytes.len() {
        if !first { out.push(b' '); }
        let avail = if first { 70 } else { 69 };
        let mut end = (pos + avail).min(bytes.len());
        while end > pos && end < bytes.len() && (bytes[end] & 0xc0) == 0x80 {
            end -= 1;
        }
        out.extend_from_slice(&bytes[pos..end]);
        out.extend_from_slice(b"\r\n");
        pos = end;
        first = false;
    }
}

/// Generates the three JAR signature files (MANIFEST.MF, KOSUZU.SF, KOSUZU.EC)
/// covering every non-signature, non-directory output entry.
pub fn build_v1_signature_files(entries: &[OutEntry], key: &SigningKey, cert_der: &[u8]) -> Result<(Vec<u8>, Vec<u8>, Vec<u8>)> {
    check_key_and_cert(key, cert_der)?;
    let mut main = Vec::new();
    write_attr(&mut main, "Manifest-Version", "1.0");
    write_attr(&mut main, "Created-By", "KosuzuRebornPatch");
    main.extend_from_slice(b"\r\n");
    let mut manifest = main.clone();
    let mut sf_sections: Vec<(String, String)> = Vec::new();
    for e in entries {
        if is_v1_signature_entry(&e.name) || e.name.ends_with('/') {
            continue;
        }
        let data = e.read_data()?;
        let digest = base64_encode(&sha256(&data));
        let mut section = Vec::new();
        write_attr(&mut section, "Name", &e.name);
        write_attr(&mut section, "SHA-256-Digest", &digest);
        section.extend_from_slice(b"\r\n");
        let section_digest = base64_encode(&sha256(&section));
        sf_sections.push((e.name.clone(), section_digest));
        manifest.extend_from_slice(&section);
    }
    let manifest_digest = base64_encode(&sha256(&manifest));
    let main_digest = base64_encode(&sha256(&main));
    let mut sf = Vec::new();
    write_attr(&mut sf, "Signature-Version", "1.0");
    write_attr(&mut sf, "Created-By", "KosuzuRebornPatch");
    write_attr(&mut sf, "X-Android-APK-Signed", "2, 3");
    write_attr(&mut sf, "SHA-256-Digest-Manifest", &manifest_digest);
    write_attr(&mut sf, "SHA-256-Digest-Manifest-Main-Attributes", &main_digest);
    sf.extend_from_slice(b"\r\n");
    for (name, digest) in &sf_sections {
        write_attr(&mut sf, "Name", name);
        write_attr(&mut sf, "SHA-256-Digest", digest);
        sf.extend_from_slice(b"\r\n");
    }
    let pkcs7 = build_pkcs7(&sf, key, cert_der)?;
    Ok((manifest, sf, pkcs7))
}

pub fn v1_signature_entries(manifest: Vec<u8>, sf: Vec<u8>, pkcs7: Vec<u8>) -> Result<Vec<OutEntry>> {
    let mut out = Vec::with_capacity(3);
    out.push(OutEntry::new_deflated("META-INF/MANIFEST.MF", &manifest)?);
    out.push(OutEntry::new_deflated(&format!("META-INF/{}.SF", V1_SIG_PREFIX), &sf)?);
    out.push(OutEntry::new_deflated(&format!("META-INF/{}.EC", V1_SIG_PREFIX), &pkcs7)?);
    Ok(out)
}

struct Cursor<'a> { data: &'a [u8], pos: usize }
impl<'a> Cursor<'a> {
    fn new(data: &'a [u8]) -> Self { Self { data, pos: 0 } }
    fn remaining(&self) -> usize { self.data.len() - self.pos }
    fn lp(&mut self) -> Result<&'a [u8]> {
        if self.remaining() < 4 { return Err(PatchError::integrity("truncated length-prefixed field")); }
        let n = read_u32(self.data, self.pos)? as usize;
        self.pos += 4;
        let end = self.pos.checked_add(n).ok_or_else(|| PatchError::integrity("field length overflow"))?;
        if end > self.data.len() { return Err(PatchError::integrity("length-prefixed field exceeds bounds")); }
        let out = &self.data[self.pos..end];
        self.pos = end;
        Ok(out)
    }
    fn u32(&mut self) -> Result<u32> {
        let v = read_u32(self.data, self.pos).map_err(|_| PatchError::integrity("truncated uint32"))?;
        self.pos += 4;
        Ok(v)
    }
    fn finish(&self, what: &str) -> Result<()> {
        if self.remaining() != 0 { return Err(PatchError::integrity(format!("unexpected trailing bytes in {}", what))); }
        Ok(())
    }
}

fn parse_digest_sequence(content: &[u8], expected: &[u8; 32]) -> Result<Vec<u8>> {
    let mut c = Cursor::new(content);
    let item = c.lp()?;
    c.finish("digest sequence")?;
    let mut ic = Cursor::new(item);
    let alg = ic.u32()?;
    let digest = ic.lp()?;
    ic.finish("digest item")?;
    if alg != SIG_ALG_ECDSA_P256_SHA256 {
        return Err(PatchError::integrity("unsupported APK signature digest algorithm"));
    }
    if digest != expected.as_slice() {
        return Err(PatchError::integrity("APK content digest mismatch"));
    }
    Ok(digest.to_vec())
}

fn parse_single_cert(content: &[u8]) -> Result<Vec<u8>> {
    let mut c = Cursor::new(content);
    let cert = c.lp()?;
    c.finish("certificate sequence")?;
    let info = parse_cert(cert).map_err(|e| PatchError::integrity(format!("invalid signer certificate: {}", e.message)))?;
    verify_cert_self_signed(cert)?;
    Ok(info.spki_der)
}

fn parse_signature_sequence(content: &[u8]) -> Result<Vec<u8>> {
    let mut c = Cursor::new(content);
    let item = c.lp()?;
    c.finish("signature sequence")?;
    let mut ic = Cursor::new(item);
    let alg = ic.u32()?;
    let sig = ic.lp()?;
    ic.finish("signature item")?;
    if alg != SIG_ALG_ECDSA_P256_SHA256 {
        return Err(PatchError::integrity("unsupported APK signature algorithm"));
    }
    Ok(sig.to_vec())
}

fn validate_signature(spki: &[u8], sd: &[u8], sig_der: &[u8]) -> Result<()> {
    let vk = verifying_key_from_spki(spki).map_err(|e| PatchError::integrity(format!("invalid signer public key: {}", e.message)))?;
    if !verify_bytes(&vk, sd, sig_der) {
        return Err(PatchError::integrity("APK signature verification failed"));
    }
    Ok(())
}

fn parse_attrs(content: &[u8]) -> Result<()> {
    let mut c = Cursor::new(content);
    while c.remaining() > 0 {
        let attr = c.lp()?;
        if attr.len() < 4 { return Err(PatchError::integrity("truncated signature attribute")); }
    }
    Ok(())
}

fn verify_v2_value(value: &[u8], digest: &[u8; 32]) -> Result<()> {
    let mut vc = Cursor::new(value);
    let signers_seq = vc.lp()?;
    vc.finish("v2 signer sequence")?;
    let mut sc = Cursor::new(signers_seq);
    let sf = sc.lp()?;
    sc.finish("v2 signer block")?;
    let mut fc = Cursor::new(sf);
    let sd = fc.lp()?;
    let sigs = fc.lp()?;
    let spki = fc.lp()?;
    fc.finish("v2 signer fields")?;

    let mut sdc = Cursor::new(sd);
    let digests = sdc.lp()?;
    let certs = sdc.lp()?;
    let attrs = sdc.lp()?;
    let empty = sdc.lp()?;
    sdc.finish("v2 signed data")?;
    if !empty.is_empty() { return Err(PatchError::integrity("unexpected trailing v2 signed data field")); }
    parse_attrs(attrs)?;
    parse_digest_sequence(digests, digest)?;
    let cert_spki = parse_single_cert(certs)?;
    if cert_spki != spki { return Err(PatchError::integrity("v2 signer public key does not match certificate")); }
    let sig = parse_signature_sequence(sigs)?;
    validate_signature(spki, sd, &sig)
}

fn verify_v3_value(value: &[u8], digest: &[u8; 32]) -> Result<()> {
    let mut vc = Cursor::new(value);
    let signers_seq = vc.lp()?;
    vc.finish("v3 signer sequence")?;
    let mut sc = Cursor::new(signers_seq);
    let sf = sc.lp()?;
    sc.finish("v3 signer block")?;
    let mut fc = Cursor::new(sf);
    let sd = fc.lp()?;
    let signer_min = fc.u32()?;
    let signer_max = fc.u32()?;
    let sigs = fc.lp()?;
    let spki = fc.lp()?;
    fc.finish("v3 signer fields")?;

    let mut sdc = Cursor::new(sd);
    let digests = sdc.lp()?;
    let certs = sdc.lp()?;
    let min_sdk = sdc.u32()?;
    let max_sdk = sdc.u32()?;
    let attrs = sdc.lp()?;
    sdc.finish("v3 signed data")?;
    if min_sdk != signer_min || max_sdk != signer_max {
        return Err(PatchError::integrity("v3 signer SDK range mismatch"));
    }
    if min_sdk < 24 || max_sdk < min_sdk {
        return Err(PatchError::integrity("invalid v3 signer SDK range"));
    }
    parse_attrs(attrs)?;
    parse_digest_sequence(digests, digest)?;
    let cert_spki = parse_single_cert(certs)?;
    if cert_spki != spki { return Err(PatchError::integrity("v3 signer public key does not match certificate")); }
    let sig = parse_signature_sequence(sigs)?;
    validate_signature(spki, sd, &sig)
}

/// Returns the v2/v3 content digest of an existing APK according to its EOCD.
fn existing_apk_digest(data: &[u8], zip: &ApkZip) -> Result<[u8; 32]> {
    let sb = zip.signing_block.as_ref().ok_or_else(|| PatchError::integrity("APK Signing Block is missing"))?;
    if zip.eocd_pos + 22 > data.len() { return Err(PatchError::integrity("truncated ZIP EOCD")); }
    let mut eocd = data[zip.eocd_pos..].to_vec();
    let start = u32::try_from(sb.start).map_err(|_| PatchError::integrity("signing block offset too large"))?;
    eocd[16..20].copy_from_slice(&start.to_le_bytes());
    let entries = &data[..sb.start];
    let central = &data[zip.cd_offset..zip.eocd_pos];
    content_digest_sections(&[entries, central, &eocd])
}

pub fn verify_v2_v3(data: &[u8], zip: &ApkZip) -> Result<SignatureReport> {
    let sb = zip.signing_block.as_ref().ok_or_else(|| PatchError::integrity("APK is not signed with v2/v3 (no signing block)"))?;
    let mut v2: Option<&[u8]> = None;
    let mut v3: Option<&[u8]> = None;
    for (id, val) in &sb.pairs {
        match *id {
            APK_SIG_SCHEME_V2_BLOCK_ID => {
                if v2.replace(val.as_slice()).is_some() {
                    return Err(PatchError::integrity("duplicate APK Signature Scheme v2 block"));
                }
            }
            APK_SIG_SCHEME_V3_BLOCK_ID => {
                if v3.replace(val.as_slice()).is_some() {
                    return Err(PatchError::integrity("duplicate APK Signature Scheme v3 block"));
                }
            }
            APK_SIG_PADDING_BLOCK_ID => {}
            _ => return Err(PatchError::integrity("unexpected APK Signing Block ID")),
        }
    }
    let digest = existing_apk_digest(data, zip)?;
    let v2 = v2.ok_or_else(|| PatchError::integrity("missing APK Signature Scheme v2 block"))?;
    let v3 = v3.ok_or_else(|| PatchError::integrity("missing APK Signature Scheme v3 block"))?;
    verify_v2_value(v2, &digest)?;
    verify_v3_value(v3, &digest)?;
    Ok(SignatureReport { v1: false, v2: true, v3: true })
}

// ---------------------------------------------------------------------------
// JAR (v1) verification

pub struct ManifestParsed {
    pub main_attrs: BTreeMap<String, String>,
    pub main_bytes_len: usize,
    pub entries: Vec<(String, BTreeMap<String, String>)>,
}

fn parse_manifest_attrs(data: &[u8]) -> Result<ManifestParsed> {
    if data.is_empty() { return Err(PatchError::integrity("empty JAR manifest")); }
    let mut main_attrs = BTreeMap::new();
    let mut entries: Vec<(String, BTreeMap<String, String>)> = Vec::new();
    let mut current: Vec<(String, String)> = Vec::new();
    let mut in_main = true;
    let mut main_bytes_len = None;
    let mut pos = 0usize;
    let mut last_finished_end = 0usize;
    while pos < data.len() {
        let end = data[pos..].windows(2).position(|w| w == b"\r\n")
            .map(|p| pos + p)
            .ok_or_else(|| PatchError::integrity("JAR manifest has malformed line endings"))?;
        let line = &data[pos..end];
        let next = end + 2;
        if line.is_empty() {
            if in_main {
                main_bytes_len = Some(next);
            }
            if in_main || !current.is_empty() {
                if current.is_empty() {
                    if in_main { in_main = false; }
                    pos = next;
                    continue;
                }
                let section: BTreeMap<String, String> = current.iter().cloned().collect();
                if in_main {
                    main_attrs = section;
                    in_main = false;
                } else {
                    let name = section.get("Name").cloned()
                        .ok_or_else(|| PatchError::integrity("JAR manifest section is missing Name"))?;
                    entries.push((name, section));
                }
                current.clear();
            }
            pos = next;
            last_finished_end = next;
            continue;
        }
        if line[0] == b' ' {
            if current.is_empty() { return Err(PatchError::integrity("JAR manifest continuation without attribute")); }
            let text = std::str::from_utf8(&line[1..]).map_err(|_| PatchError::integrity("JAR manifest is not UTF-8"))?;
            current.last_mut().unwrap().1.push_str(text);
        } else {
            let colon = line.windows(2).position(|w| w == b": ").ok_or_else(|| PatchError::integrity("malformed JAR manifest attribute"))?;
            let key = std::str::from_utf8(&line[..colon]).map_err(|_| PatchError::integrity("JAR manifest key is not UTF-8"))?;
            let value = std::str::from_utf8(&line[colon + 2..]).map_err(|_| PatchError::integrity("JAR manifest value is not UTF-8"))?;
            current.push((key.to_string(), value.to_string()));
        }
        pos = next;
        last_finished_end = next;
    }
    let _ = last_finished_end;
    if main_bytes_len.is_none() {
        if in_main && !current.is_empty() {
            main_attrs = current.iter().cloned().collect();
            main_bytes_len = Some(0);
        } else {
            return Err(PatchError::integrity("JAR manifest has no main section terminator"));
        }
    }
    Ok(ManifestParsed { main_attrs, main_bytes_len: main_bytes_len.unwrap_or(0), entries })
}

fn verify_v1(entries: &[(String, Vec<u8>)]) -> Result<()> {
    let manifest = entries.iter().find(|(n, _)| n.eq_ignore_ascii_case("META-INF/MANIFEST.MF"))
        .map(|(_, d)| d.as_slice())
        .ok_or_else(|| PatchError::integrity("missing META-INF/MANIFEST.MF"))?;
    let parsed = parse_manifest_attrs(manifest)?;
    let main_bytes = &manifest[..parsed.main_bytes_len.min(manifest.len())];
    let manifest_digest = base64_encode(&sha256(manifest));
    let main_digest = base64_encode(&sha256(main_bytes));

    let mut sf_count = 0usize;
    for (name, sf_data) in entries {
        if !is_v1_signature_entry(name) { continue; }
        let upper = name.to_ascii_uppercase();
        if !upper.ends_with(".SF") { continue; }
        sf_count += 1;
        let base = &name[..name.len() - 3];
        let mut block_found: Option<&[u8]> = None;
        let mut block_count = 0usize;
        for ext in [".EC", ".RSA", ".DSA"] {
            let candidate = format!("{}{}", base, ext);
            if let Some((_, data)) = entries.iter().find(|(n, _)| n.eq_ignore_ascii_case(&candidate)) {
                block_found = Some(data.as_slice());
                block_count += 1;
            }
        }
        if block_count != 1 {
            return Err(PatchError::integrity("JAR signature file has missing or ambiguous signature block"));
        }
        let block = block_found.unwrap();
        let sf_parsed = parse_manifest_attrs(sf_data)?;
        let sf_main = &sf_parsed.main_attrs;
        let declared_manifest = sf_main.get("SHA-256-Digest-Manifest");
        let declared_main = sf_main.get("SHA-256-Digest-Manifest-Main-Attributes");
        if declared_manifest.is_none() && declared_main.is_none() {
            return Err(PatchError::integrity("JAR signature file has no manifest digest"));
        }
        if let Some(d) = declared_manifest {
            if *d != manifest_digest {
                return Err(PatchError::integrity("JAR signature file manifest digest mismatch"));
            }
        }
        if let Some(d) = declared_main {
            if *d != main_digest {
                return Err(PatchError::integrity("JAR signature file main attributes digest mismatch"));
            }
        }
        let cert = pkcs7_first_cert(block)?;
        verify_cert_self_signed(&cert)?;
        verify_pkcs7(sf_data, block, &cert)?;
    }
    if sf_count == 0 {
        return Err(PatchError::integrity("missing JAR signature file"));
    }

    for (name, data) in entries {
        if name.ends_with('/') || is_v1_signature_entry(name) { continue; }
        let section = parsed.entries.iter().find(|(n, _)| n == name)
            .map(|(_, s)| s)
            .ok_or_else(|| PatchError::integrity(format!("JAR manifest does not cover entry {}", name)))?;
        let expected = section.get("SHA-256-Digest")
            .ok_or_else(|| PatchError::integrity(format!("JAR manifest entry {} has no SHA-256 digest", name)))?;
        let actual = base64_encode(&sha256(data));
        if *expected != actual {
            return Err(PatchError::integrity(format!("JAR manifest digest mismatch for entry {}", name)));
        }
    }
    Ok(())
}

pub fn verify_v1_from_raw(entries: &[crate::apk::RawZipEntry]) -> Result<()> {
    let mut loaded = Vec::with_capacity(entries.len());
    for e in entries {
        loaded.push((e.name.clone(), e.read_data()?));
    }
    verify_v1(&loaded)
}

/// Checks the v1 signature when present, or requires it based on minSdk.
pub fn verify_signatures(data: &[u8], zip: &ApkZip, min_sdk: u32) -> Result<SignatureReport> {
    let mut report = verify_v2_v3(data, zip)?;
    let has_jar = zip.entries.iter().any(|e| is_v1_signature_entry(&e.name) && e.name.to_ascii_uppercase().ends_with(".SF"));
    if min_sdk < 24 || has_jar {
        verify_v1_from_raw(&zip.entries)?;
        report.v1 = true;
    }
    Ok(report)
}
