use crate::der;
use crate::error::{PatchError, Result};
use crate::util::{sha256, sha256_hex};
use p256::ecdsa::signature::{Signer, Verifier};
use p256::ecdsa::{Signature, SigningKey, VerifyingKey};
use rand::rngs::OsRng;

pub const OID_ECDSA_SHA256: &[u8] = &[0x2a, 0x86, 0x48, 0xce, 0x3d, 0x04, 0x03, 0x02];
pub const OID_SHA256: &[u8] = &[0x60, 0x86, 0x48, 0x01, 0x65, 0x03, 0x04, 0x02, 0x01];
pub const OID_COMMON_NAME: &[u8] = &[0x55, 0x04, 0x03];
pub const OID_ORGANIZATION: &[u8] = &[0x55, 0x04, 0x0a];
const OID_EC_PUBLIC_KEY: &[u8] = &[0x2a, 0x86, 0x48, 0xce, 0x3d, 0x02, 0x01];
const OID_PRIME256V1: &[u8] = &[0x2a, 0x86, 0x48, 0xce, 0x3d, 0x03, 0x01, 0x07];
const OID_PKCS7_DATA: &[u8] = &[0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x07, 0x01];
const OID_PKCS7_SIGNED_DATA: &[u8] = &[0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x07, 0x02];
const OID_CONTENT_TYPE: &[u8] = &[0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x09, 0x03];
const OID_MESSAGE_DIGEST: &[u8] = &[0x2a, 0x86, 0x48, 0x86, 0xf7, 0x0d, 0x01, 0x09, 0x04];

#[derive(Debug, Clone)]
pub struct CertInfo {
    pub serial_der: Vec<u8>,
    pub issuer_der: Vec<u8>,
    pub subject_der: Vec<u8>,
    pub spki_der: Vec<u8>,
    pub tbs_der: Vec<u8>,
    pub signature_der: Vec<u8>,
}

pub fn generate_signing_key() -> SigningKey {
    SigningKey::random(&mut OsRng)
}

pub fn signing_key_from_scalar(bytes: &[u8]) -> Result<SigningKey> {
    if bytes.len() != 32 { return Err(PatchError::key("ECC P-256 private scalar must be 32 bytes")); }
    SigningKey::from_slice(bytes).map_err(|_| PatchError::key("invalid ECC P-256 private scalar"))
}

pub fn signing_key_scalar_bytes(key: &SigningKey) -> Vec<u8> {
    key.to_bytes().to_vec()
}

pub fn spki_from_verifying_key(vk: &VerifyingKey) -> Vec<u8> {
    let point = vk.to_encoded_point(false);
    let alg = der::seq(&[der::oid(OID_EC_PUBLIC_KEY), der::oid(OID_PRIME256V1)]);
    let mut bits = vec![0u8];
    bits.extend_from_slice(point.as_bytes());
    der::seq(&[alg, der::bit_string(&bits)])
}

pub fn spki_from_signing_key(sk: &SigningKey) -> Vec<u8> {
    spki_from_verifying_key(&sk.verifying_key())
}

pub fn verifying_key_from_spki(spki_der: &[u8]) -> Result<VerifyingKey> {
    let outer = der::read_tlv_exact(spki_der)?;
    der::expect_tag(&outer, 0x30, "SubjectPublicKeyInfo")?;
    let parts = der::children(outer.content)?;
    if parts.len() != 2 { return Err(PatchError::integrity("invalid SubjectPublicKeyInfo")); }
    der::expect_tag(&parts[0], 0x30, "AlgorithmIdentifier")?;
    let alg = der::children(parts[0].content)?;
    if alg.len() < 2 || alg[0].tag != 0x06 || alg[0].content != OID_EC_PUBLIC_KEY {
        return Err(PatchError::integrity("SPKI is not an EC public key"));
    }
    if alg[1].tag != 0x06 || alg[1].content != OID_PRIME256V1 {
        return Err(PatchError::integrity("SPKI curve is not P-256"));
    }
    der::expect_tag(&parts[1], 0x03, "subjectPublicKey")?;
    if parts[1].content.len() != 66 || parts[1].content[0] != 0 {
        return Err(PatchError::integrity("unexpected EC public key bit string"));
    }
    VerifyingKey::from_sec1_bytes(&parts[1].content[1..])
        .map_err(|_| PatchError::integrity("invalid P-256 public key"))
}

pub fn verify_spki_matches_key(spki_der: &[u8], vk: &VerifyingKey) -> bool {
    spki_from_verifying_key(vk) == spki_der
}

pub fn public_key_hex(spki_der: &[u8]) -> String {
    sha256_hex(spki_der)
}

pub fn sign_bytes(key: &SigningKey, msg: &[u8]) -> Vec<u8> {
    let sig: Signature = key.sign(msg);
    sig.to_der().as_bytes().to_vec()
}

pub fn verify_bytes(vk: &VerifyingKey, msg: &[u8], sig_der: &[u8]) -> bool {
    match Signature::from_der(sig_der) {
        Ok(sig) => vk.verify(msg, &sig).is_ok(),
        Err(_) => false,
    }
}

fn rdn(oid: &[u8], value: &str) -> Vec<u8> {
    der::set(&[der::seq(&[der::oid(oid), der::utf8_string(value)])])
}

pub fn build_self_signed_cert(signing_key: &SigningKey, spki_der: &[u8], created_unix: u64) -> Result<Vec<u8>> {
    let mut seed = Vec::new();
    seed.extend_from_slice(spki_der);
    seed.extend_from_slice(&created_unix.to_le_bytes());
    let digest = sha256(&seed);
    let mut serial = digest[..16].to_vec();
    if serial.iter().all(|&b| b == 0) { serial[15] = 1; }
    let serial_der = der::integer_bytes(&serial);
    let name = der::seq(&[
        rdn(OID_COMMON_NAME, "KosuzuRebornPatch Local Signing"),
        rdn(OID_ORGANIZATION, "KosuzuRebornPatch"),
    ]);
    let alg = der::seq(&[der::oid(OID_ECDSA_SHA256)]);
    let validity = der::seq(&[
        der::utc_time("200101000000Z"),
        der::utc_time("491231235959Z"),
    ]);
    let version = der::tlv(0xA0, &der::integer_u32(2));
    let tbs = der::seq(&[
        version,
        serial_der,
        alg.clone(),
        name.clone(),
        validity,
        name,
        spki_der.to_vec(),
    ]);
    let sig = sign_bytes(signing_key, &tbs);
    let mut bits = vec![0u8];
    bits.extend_from_slice(&sig);
    Ok(der::seq(&[tbs, alg, der::bit_string(&bits)]))
}

pub fn parse_cert(cert_der: &[u8]) -> Result<CertInfo> {
    let outer = der::read_tlv_exact(cert_der)?;
    der::expect_tag(&outer, 0x30, "Certificate")?;
    let parts = der::children(outer.content)?;
    if parts.len() != 3 { return Err(PatchError::integrity("invalid certificate structure")); }
    der::expect_tag(&parts[0], 0x30, "TBSCertificate")?;
    der::expect_tag(&parts[2], 0x03, "signatureValue")?;
    if parts[2].content.is_empty() || parts[2].content[0] != 0 {
        return Err(PatchError::integrity("invalid certificate signature bit string"));
    }
    let tbs_parts = der::children(parts[0].content)?;
    let mut idx = 0usize;
    if tbs_parts.first().map(|p| p.tag) == Some(0xA0) { idx = 1; }
    if tbs_parts.len() < idx + 6 {
        return Err(PatchError::integrity("truncated TBSCertificate"));
    }
    let serial = tbs_parts[idx];
    der::expect_tag(&serial, 0x02, "certificate serial")?;
    idx += 1;
    der::expect_tag(&tbs_parts[idx], 0x30, "certificate signature algorithm")?;
    idx += 1;
    let issuer = tbs_parts[idx];
    der::expect_tag(&issuer, 0x30, "certificate issuer")?;
    idx += 1;
    der::expect_tag(&tbs_parts[idx], 0x30, "certificate validity")?;
    idx += 1;
    let subject = tbs_parts[idx];
    der::expect_tag(&subject, 0x30, "certificate subject")?;
    idx += 1;
    let spki = tbs_parts[idx];
    der::expect_tag(&spki, 0x30, "certificate SPKI")?;
    Ok(CertInfo {
        serial_der: serial.full.to_vec(),
        issuer_der: issuer.full.to_vec(),
        subject_der: subject.full.to_vec(),
        spki_der: spki.full.to_vec(),
        tbs_der: parts[0].full.to_vec(),
        signature_der: parts[2].content[1..].to_vec(),
    })
}

pub fn verify_cert_self_signed(cert_der: &[u8]) -> Result<CertInfo> {
    let info = parse_cert(cert_der)?;
    let vk = verifying_key_from_spki(&info.spki_der)?;
    if !verify_bytes(&vk, &info.tbs_der, &info.signature_der) {
        return Err(PatchError::integrity("certificate self-signature verification failed"));
    }
    Ok(info)
}

fn p7_attr(oid: &[u8], values: &[Vec<u8>]) -> Vec<u8> {
    der::seq(&[der::oid(oid), der::set(values)])
}

/// Builds a detached PKCS#7 SignedData block compatible with JAR signing.
pub fn build_pkcs7(content: &[u8], signing_key: &SigningKey, cert_der: &[u8]) -> Result<Vec<u8>> {
    let cert = parse_cert(cert_der)?;
    let digest_alg = der::seq(&[der::oid(OID_SHA256), der::null()]);
    // Detached SignedData: the signed content (.SF) is not embedded.
    let encap = der::seq(&[der::oid(OID_PKCS7_DATA)]);
    let certificates = der::tlv(0xA0, cert_der);
    let sid = der::seq(&[cert.issuer_der.clone(), cert.serial_der.clone()]);
    let mut attrs = vec![
        p7_attr(OID_CONTENT_TYPE, &[der::oid(OID_PKCS7_DATA)]),
        p7_attr(OID_MESSAGE_DIGEST, &[der::octet_string(&sha256(content))]),
    ];
    // DER SET OF ordering is by encoded octets.
    attrs.sort();
    let mut signed_attrs_content = Vec::new();
    for a in &attrs { signed_attrs_content.extend_from_slice(a); }
    // Signature covers the signedAttrs encoded as an explicit SET OF (tag 0x31).
    let mut signed_attrs_for_sign = Vec::new();
    signed_attrs_for_sign.push(0x31u8);
    der::encode_len(signed_attrs_content.len(), &mut signed_attrs_for_sign);
    signed_attrs_for_sign.extend_from_slice(&signed_attrs_content);
    let signed_attrs_field = der::tlv(0xA0, &signed_attrs_content);
    let sig = sign_bytes(signing_key, &signed_attrs_for_sign);
    let sig_alg = der::seq(&[der::oid(OID_ECDSA_SHA256)]);
    let signer_info = der::seq(&[
        der::integer_u32(1),
        sid,
        digest_alg.clone(),
        signed_attrs_field,
        sig_alg,
        der::octet_string(&sig),
    ]);
    let signed_data = der::seq(&[
        der::integer_u32(1),
        der::set(&[digest_alg]),
        encap,
        certificates,
        der::set(&[signer_info]),
    ]);
    Ok(der::seq(&[
        der::oid(OID_PKCS7_SIGNED_DATA),
        der::tlv(0xA0, &signed_data),
    ]))
}

fn oid_equals(tlv: &der::Tlv<'_>, oid: &[u8]) -> bool {
    tlv.tag == 0x06 && tlv.content == oid
}

/// Verifies a detached PKCS#7 SignedData created by `build_pkcs7`.
pub fn verify_pkcs7(content: &[u8], p7_der: &[u8], cert_der: &[u8]) -> Result<()> {
    let cert = parse_cert(cert_der)?;
    let vk = verifying_key_from_spki(&cert.spki_der)?;
    let ci = der::read_tlv_exact(p7_der)?;
    der::expect_tag(&ci, 0x30, "ContentInfo")?;
    let ci_parts = der::children(ci.content)?;
    if ci_parts.len() != 2 || !oid_equals(&ci_parts[0], OID_PKCS7_SIGNED_DATA) {
        return Err(PatchError::integrity("PKCS#7 is not SignedData"));
    }
    let explicit = ci_parts[1];
    if explicit.tag != 0xA0 { return Err(PatchError::integrity("missing SignedData wrapper")); }
    let sd_inner = der::read_tlv_exact(explicit.content)?;
    der::expect_tag(&sd_inner, 0x30, "SignedData")?;
    let sd = der::children(sd_inner.content)?;
    if sd.len() < 4 { return Err(PatchError::integrity("truncated SignedData")); }
    der::expect_tag(&sd[0], 0x02, "SignedData version")?;
    der::expect_tag(&sd[1], 0x31, "digestAlgorithms")?;
    let encap = &sd[2];
    der::expect_tag(encap, 0x30, "encapsulatedContentInfo")?;
    let encap_parts = der::children(encap.content)?;
    if encap_parts.is_empty() || !oid_equals(&encap_parts[0], OID_PKCS7_DATA) {
        return Err(PatchError::integrity("unexpected encapsulated content type"));
    }
    if encap_parts.len() == 2 {
        if encap_parts[1].tag != 0xA0 { return Err(PatchError::integrity("invalid encapsulated content")); }
        let econtent = der::read_tlv_exact(encap_parts[1].content)?;
        der::expect_tag(&econtent, 0x04, "encapsulated content")?;
        if econtent.content != content {
            return Err(PatchError::integrity("PKCS#7 content does not match .SF bytes"));
        }
    } else if encap_parts.len() != 1 {
        return Err(PatchError::integrity("invalid encapsulatedContentInfo"));
    }
    let mut idx = 3usize;
    if sd.get(idx).map(|t| t.tag) == Some(0xA0) {
        let certs = der::children(sd[idx].content)?;
        if !certs.iter().any(|c| c.full == cert_der) {
            return Err(PatchError::integrity("PKCS#7 does not embed the signing certificate"));
        }
        idx += 1;
    }
    let signer_infos = sd.get(idx).ok_or_else(|| PatchError::integrity("missing signerInfos"))?;
    der::expect_tag(signer_infos, 0x31, "signerInfos")?;
    let signers = der::children(signer_infos.content)?;
    if signers.is_empty() { return Err(PatchError::integrity("empty signerInfos")); }
    der::expect_tag(&signers[0], 0x30, "SignerInfo")?;
    let si = der::children(signers[0].content)?;
    if si.len() < 6 { return Err(PatchError::integrity("truncated SignerInfo")); }
    der::expect_tag(&si[0], 0x02, "SignerInfo version")?;
    der::expect_tag(&si[1], 0x30, "issuerAndSerialNumber")?;
    let sid = der::children(si[1].content)?;
    if sid.len() != 2 || sid[0].full != cert.issuer_der.as_slice() || sid[1].full != cert.serial_der.as_slice() {
        return Err(PatchError::integrity("SignerInfo does not reference signing certificate"));
    }
    der::expect_tag(&si[2], 0x30, "digestAlgorithm")?;
    let dig_alg = der::children(si[2].content)?;
    if dig_alg.is_empty() || !oid_equals(&dig_alg[0], OID_SHA256) {
        return Err(PatchError::integrity("unsupported PKCS#7 digest algorithm"));
    }
    let mut pos = 3usize;
    let mut signed_attrs: Option<&der::Tlv<'_>> = None;
    if si.get(pos).map(|t| t.tag) == Some(0xA0) {
        signed_attrs = Some(&si[pos]);
        pos += 1;
    }
    if pos + 2 > si.len() { return Err(PatchError::integrity("truncated SignerInfo algorithm fields")); }
    let sig_alg = si[pos];
    let sig_octets = si[pos + 1];
    der::expect_tag(&sig_alg, 0x30, "digestEncryptionAlgorithm")?;
    let sig_alg_parts = der::children(sig_alg.content)?;
    if sig_alg_parts.is_empty() || !oid_equals(&sig_alg_parts[0], OID_ECDSA_SHA256) {
        return Err(PatchError::integrity("unsupported PKCS#7 signature algorithm"));
    }
    der::expect_tag(&sig_octets, 0x04, "signature OCTET STRING")?;
    let to_verify: Vec<u8>;
    if let Some(attrs) = signed_attrs {
        let attr_list = der::children(attrs.content)?;
        let mut found_digest = false;
        for a in attr_list {
            der::expect_tag(&a, 0x30, "Attribute")?;
            let ap = der::children(a.content)?;
            if ap.len() != 2 || ap[0].tag != 0x06 { return Err(PatchError::integrity("invalid PKCS#7 attribute")); }
            if ap[0].content == OID_MESSAGE_DIGEST {
                der::expect_tag(&ap[1], 0x31, "attribute values")?;
                let vals = der::children(ap[1].content)?;
                if vals.len() != 1 || vals[0].tag != 0x04 { return Err(PatchError::integrity("invalid messageDigest attribute")); }
                if vals[0].content != sha256(content).as_slice() {
                    return Err(PatchError::integrity("PKCS#7 messageDigest mismatch"));
                }
                found_digest = true;
            }
        }
        if !found_digest { return Err(PatchError::integrity("missing PKCS#7 messageDigest attribute")); }
        let mut retagged = Vec::with_capacity(attrs.full.len());
        retagged.push(0x31u8);
        retagged.extend_from_slice(&attrs.full[1..]);
        to_verify = retagged;
    } else {
        to_verify = content.to_vec();
    }
    if !verify_bytes(&vk, &to_verify, sig_octets.content) {
        return Err(PatchError::integrity("PKCS#7 signature verification failed"));
    }
    Ok(())
}

/// Returns the first X.509 certificate embedded in a PKCS#7 SignedData block.
pub fn pkcs7_first_cert(p7_der: &[u8]) -> Result<Vec<u8>> {
    let ci = der::read_tlv_exact(p7_der)?;
    der::expect_tag(&ci, 0x30, "ContentInfo")?;
    let ci_parts = der::children(ci.content)?;
    if ci_parts.len() != 2 || !oid_equals(&ci_parts[0], OID_PKCS7_SIGNED_DATA) || ci_parts[1].tag != 0xA0 {
        return Err(PatchError::integrity("PKCS#7 is not SignedData"));
    }
    let sd_inner = der::read_tlv_exact(ci_parts[1].content)?;
    der::expect_tag(&sd_inner, 0x30, "SignedData")?;
    let sd = der::children(sd_inner.content)?;
    if sd.len() < 5 { return Err(PatchError::integrity("truncated SignedData")); }
    let certs_tlv = &sd[3];
    der::expect_tag(certs_tlv, 0xA0, "certificates")?;
    let certs = der::children(certs_tlv.content)?;
    let first = certs.first().ok_or_else(|| PatchError::integrity("empty PKCS#7 certificate set"))?;
    Ok(first.full.to_vec())
}
