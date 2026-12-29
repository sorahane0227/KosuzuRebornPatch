use crate::adapter::{Adapter, ApkIdentity};
use crate::apk::{parse_apk, ApkZip, OutEntry, PreparedZip};
use crate::axml::{self, ManifestInfo};
use crate::bundle::{
    self, BundleRole, PatchBundle, ADAPTER_APK_PATH, EMBEDDED_MANIFEST_PATH, FONT_APK_PATH,
    MODULE_APK_PATH, TRANSLATION_APK_PATH, WRAPPER_APK_PATH,
};
use crate::elf;
use crate::error::{ErrorKind, PatchError, Result};
use crate::keystore::KeyMaterial;
use crate::kztp::PackSummary;
use crate::signing;
use crate::util;
use serde::Serialize;
use std::collections::{BTreeMap, BTreeSet};

const ANDROID_MANIFEST_PATH: &str = "AndroidManifest.xml";
const ABI_LIB_PREFIX: &str = "lib/arm64-v8a/";
const LIBORIG_PATH: &str = "lib/arm64-v8a/liborig.so";
/// Launcher / system application name written to the patched APK manifest.
pub const PATCHED_APP_LABEL: &str = "东方弹幕神乐 Reborn";

/// Optional non-default patch features selected at patch time.
pub const FEATURE_HIGH_FPS: &str = "high-fps";
pub const KNOWN_FEATURES: [&str; 1] = [FEATURE_HIGH_FPS];
/// Marker asset read by the native module to enable strict high-fps locking.
/// When it is absent the frame-rate hook stays uninstalled and behavior is unchanged.
pub const FEATURE_HIGH_FPS_MARKER_PATH: &str = "assets/kosuzu_feature_high_fps";
const FEATURE_HIGH_FPS_MARKER_DATA: &[u8] = b"kosuzu.feature.high_fps.v1\n";

/// Validates requested optional features and returns canonical, deduplicated
/// names in stable order.
pub fn normalize_features(features: &[String]) -> Result<Vec<String>> {
    for feature in features {
        if !KNOWN_FEATURES.contains(&feature.as_str()) {
            return Err(PatchError::invalid(format!(
                "unsupported feature {:?} (supported: {})",
                feature,
                KNOWN_FEATURES.join(", ")
            )));
        }
    }
    let mut normalized = Vec::new();
    for known in KNOWN_FEATURES {
        if features.iter().any(|feature| feature == known) {
            normalized.push(known.to_string());
        }
    }
    Ok(normalized)
}

#[derive(Debug, Clone, Serialize)]
pub struct SignaturePresence {
    pub v1_jar: bool,
    pub v2: bool,
    pub v3: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct PatchedMarkers {
    pub bundle_manifest: bool,
    pub adapter_asset: bool,
    pub translation_pack: bool,
    pub patch_module: bool,
    pub liborig: bool,
    pub kosuzu_sf: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct NativeLibReport {
    pub sha256: String,
    pub size: u64,
    pub build_id: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct AdapterCheck {
    pub adapter_id: String,
    pub compatible: bool,
    pub reasons: Vec<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct InspectReport {
    pub apk: ApkIdentity,
    pub manifest: ManifestInfo,
    pub abi: Vec<String>,
    pub entry_count: usize,
    pub native_libs: BTreeMap<String, NativeLibReport>,
    pub signatures: SignaturePresence,
    pub patched_markers: PatchedMarkers,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub adapter: Option<AdapterCheck>,
}

struct ApkFacts {
    manifest: ManifestInfo,
    abi: Vec<String>,
    native_data: BTreeMap<String, Vec<u8>>,
    native_libs: BTreeMap<String, NativeLibReport>,
    signatures: SignaturePresence,
    markers: PatchedMarkers,
}

fn find_entry<'a>(zip: &'a ApkZip, name: &str) -> Option<&'a crate::apk::RawZipEntry> {
    zip.entries.iter().find(|e| e.name == name)
}

fn gather_facts(zip: &ApkZip) -> Result<ApkFacts> {
    let manifest_entry = find_entry(zip, ANDROID_MANIFEST_PATH)
        .ok_or_else(|| PatchError::invalid("APK is missing AndroidManifest.xml"))?;
    let manifest_bytes = manifest_entry.read_data()?;
    let manifest = axml::parse_manifest(&manifest_bytes)?;

    let mut abi_set = BTreeSet::new();
    for e in &zip.entries {
        let parts: Vec<&str> = e.name.split('/').collect();
        if parts.len() >= 3 && parts[0] == "lib" && !parts[1].is_empty() {
            abi_set.insert(parts[1].to_string());
        }
    }

    let mut native_data = BTreeMap::new();
    let mut native_libs = BTreeMap::new();
    for e in &zip.entries {
        if e.name.starts_with(ABI_LIB_PREFIX) && e.name.ends_with(".so") {
            let data = e.read_data()?;
            let report = NativeLibReport {
                sha256: util::sha256_hex(&data),
                size: data.len() as u64,
                build_id: elf::build_id(&data).ok().flatten(),
            };
            native_data.insert(e.name.clone(), data);
            native_libs.insert(e.name.clone(), report);
        }
    }

    let v1_jar = zip.entries.iter().any(|e| {
        signing::is_v1_signature_entry(&e.name) && e.name.to_ascii_uppercase().ends_with(".SF")
    });
    let (mut v2, mut v3) = (false, false);
    if let Some(block) = &zip.signing_block {
        for (id, _) in &block.pairs {
            if *id == signing::APK_SIG_SCHEME_V2_BLOCK_ID {
                v2 = true;
            }
            if *id == signing::APK_SIG_SCHEME_V3_BLOCK_ID {
                v3 = true;
            }
        }
    }
    let names: BTreeSet<&str> = zip.entries.iter().map(|e| e.name.as_str()).collect();
    let markers = PatchedMarkers {
        bundle_manifest: names.contains(EMBEDDED_MANIFEST_PATH),
        adapter_asset: names.contains(ADAPTER_APK_PATH),
        translation_pack: names.contains(TRANSLATION_APK_PATH),
        patch_module: names.contains(MODULE_APK_PATH),
        liborig: names.contains(LIBORIG_PATH),
        kosuzu_sf: names.contains("META-INF/KOSUZU.SF"),
    };

    Ok(ApkFacts {
        manifest,
        abi: abi_set.into_iter().collect(),
        native_data,
        native_libs,
        signatures: SignaturePresence { v1_jar, v2, v3 },
        markers,
    })
}

fn game_identity_reasons(manifest: &ManifestInfo, adapter: &Adapter) -> Vec<String> {
    let mut reasons = Vec::new();
    if manifest.package != adapter.game.package {
        reasons.push("package_mismatch".to_string());
    }
    if manifest.version_code as u64 != adapter.game.version_code {
        reasons.push("version_code_mismatch".to_string());
    }
    if manifest.version_name != adapter.game.version_name {
        reasons.push("version_name_mismatch".to_string());
    }
    if manifest.min_sdk != adapter.game.min_sdk {
        reasons.push("min_sdk_mismatch".to_string());
    }
    reasons
}

fn prologue_matches(data: &[u8], rva: u32, expected: [u32; 4]) -> bool {
    match elf::bytes_at_rva(data, rva as u64, 16) {
        Ok(Some(bytes)) => {
            for (i, word) in expected.iter().enumerate() {
                let off = i * 4;
                if bytes[off..off + 4] != word.to_le_bytes() {
                    return false;
                }
            }
            true
        }
        _ => false,
    }
}

/// Checks compiled code/library identity (libil2cpp + libunity, and optionally
/// the stock libmain.so) against the adapter.
fn code_library_reasons(facts: &ApkFacts, adapter: &Adapter, check_libmain: bool) -> Vec<String> {
    let mut reasons = Vec::new();
    let mut names = vec!["libil2cpp.so", "libunity.so"];
    if check_libmain {
        names.push("libmain.so");
    }
    for name in names {
        let zip_path = format!("{}{}", ABI_LIB_PREFIX, name);
        let Some(expected) = adapter.libraries.get(name) else {
            reasons.push(format!("adapter_library_missing:{}", name));
            continue;
        };
        let Some(data) = facts.native_data.get(&zip_path) else {
            reasons.push(format!("library_missing:{}", name));
            continue;
        };
        if data.len() as u64 != expected.size {
            reasons.push(format!("library_size_mismatch:{}", name));
        }
        if util::sha256_hex(data) != expected.sha256 {
            reasons.push(format!("library_sha256_mismatch:{}", name));
        }
        if let Some(expected_build_id) = &expected.build_id {
            let actual = facts.native_libs.get(&zip_path).and_then(|r| r.build_id.as_deref());
            if actual != Some(expected_build_id.as_str()) {
                reasons.push(format!("library_build_id_mismatch:{}", name));
            }
        }
        if elf::validate_aarch64_shared(data, name).is_err() {
            reasons.push(format!("library_invalid_elf:{}", name));
        }
    }

    if let Some(il2cpp) = facts.native_data.get("lib/arm64-v8a/libil2cpp.so") {
        let anchor = adapter.anchor_rva();
        match elf::symbol_rva(il2cpp, "il2cpp_string_new_utf16") {
            Ok(Some(symbol)) if symbol == anchor as u64 => {}
            _ => reasons.push("anchor_symbol_mismatch".to_string()),
        }
        for hook in adapter.hooks.iter().filter(|h| h.enabled) {
            let rva = Adapter::hook_rva(hook);
            let prologue = Adapter::hook_prologue_words(hook);
            if !prologue_matches(il2cpp, rva, prologue) {
                reasons.push(format!("hook_prologue_mismatch:{}@0x{:x}", hook.id, rva));
            }
        }
    }
    reasons.sort();
    reasons.dedup();
    reasons
}

fn full_adapter_reasons(apk_sha256: &str, apk_size: u64, facts: &ApkFacts, adapter: &Adapter) -> Vec<String> {
    let mut reasons = Vec::new();
    if adapter.platform != "android" || adapter.abi != "arm64-v8a"
        || adapter.module_abi != 1 || adapter.translation_abi != 1
    {
        reasons.push("adapter_platform_unsupported".to_string());
    }
    if apk_sha256 != adapter.apk.sha256 {
        reasons.push("apk_sha256_mismatch".to_string());
    }
    if apk_size != adapter.apk.size {
        reasons.push("apk_size_mismatch".to_string());
    }
    reasons.extend(game_identity_reasons(&facts.manifest, adapter));
    reasons.extend(code_library_reasons(facts, adapter, true));
    reasons.sort();
    reasons.dedup();
    reasons
}

pub fn inspect_apk_bytes(bytes: &[u8], adapter: Option<&Adapter>) -> Result<InspectReport> {
    let zip = parse_apk(bytes)?;
    let facts = gather_facts(&zip)?;
    let apk = ApkIdentity {
        sha256: util::sha256_hex(bytes),
        size: bytes.len() as u64,
    };
    let adapter_check = adapter.map(|a| {
        let reasons = full_adapter_reasons(&apk.sha256, apk.size, &facts, a);
        AdapterCheck {
            adapter_id: a.adapter_id.clone(),
            compatible: reasons.is_empty(),
            reasons,
        }
    });
    Ok(InspectReport {
        apk,
        manifest: facts.manifest,
        abi: facts.abi,
        entry_count: zip.entries.len(),
        native_libs: facts.native_libs,
        signatures: facts.signatures,
        patched_markers: facts.markers,
        adapter: adapter_check,
    })
}

#[derive(Debug, Clone, Serialize)]
pub struct VerifyReport {
    pub valid: bool,
    pub apk_sha256: String,
    pub size: u64,
    pub package: String,
    pub version_code: u64,
    pub version_name: String,
    pub app_label: Option<String>,
    pub min_sdk: u32,
    pub signatures: signing::SignatureReport,
    pub bundle: bundle::BundleSummary,
    pub adapter_id: String,
    pub files_verified: usize,
    /// Optional non-default features embedded in this patched APK.
    pub features: Vec<String>,
    pub translation: PackSummary,
}

#[derive(Debug, Clone, Serialize)]
pub struct PatchReport {
    pub output_sha256: String,
    pub output_size: u64,
    pub verification: VerifyReport,
}

pub struct PatchOutput {
    pub bytes: Vec<u8>,
    pub report: PatchReport,
}

fn role_error_as_integrity(err: PatchError, context: &str) -> PatchError {
    if err.kind == ErrorKind::Integrity {
        err
    } else {
        PatchError::integrity(format!("{}: {}", context, err.message))
    }
}

/// Fully verifies a patched APK: v2/v3 signatures, v1 when required, embedded
/// bundle hashes, native injection invariants and retained adapter bindings.
pub fn verify_patched_apk_bytes(bytes: &[u8], bundle: Option<&PatchBundle>) -> Result<VerifyReport> {
    let zip = parse_apk(bytes).map_err(|e| PatchError::integrity(format!("invalid APK container: {}", e.message)))?;
    let facts = gather_facts(&zip).map_err(|e| PatchError::integrity(format!("invalid APK content: {}", e.message)))?;
    let signatures = signing::verify_signatures(bytes, &zip, facts.manifest.min_sdk)?;
    if !signatures.v2 || !signatures.v3 {
        return Err(PatchError::integrity("patched APK must carry valid v2 and v3 signatures"));
    }
    if facts.manifest.min_sdk < 24 && !signatures.v1 {
        return Err(PatchError::integrity("patched APK with minSdk < 24 must carry a valid v1 signature"));
    }
    if facts.manifest.extract_native_libs != Some(true) {
        return Err(PatchError::integrity("patched APK manifest does not declare extractNativeLibs=true"));
    }
    if facts.manifest.app_label.as_deref() != Some(PATCHED_APP_LABEL) {
        return Err(PatchError::integrity("patched APK application label does not match the expected localized name"));
    }

    let embedded_bytes = find_entry(&zip, EMBEDDED_MANIFEST_PATH)
        .ok_or_else(|| PatchError::integrity("patched APK is missing embedded bundle manifest"))?
        .read_data()
        .map_err(|e| PatchError::integrity(format!("cannot read embedded bundle manifest: {}", e.message)))?;
    let embedded_manifest = bundle::parse_manifest_bytes(&embedded_bytes)
        .map_err(|e| PatchError::integrity(format!("embedded bundle manifest invalid: {}", e.message)))?;

    let mut role_files: BTreeMap<BundleRole, Vec<u8>> = BTreeMap::new();
    for f in &embedded_manifest.files {
        let entry = find_entry(&zip, &f.apk_path).ok_or_else(|| {
            PatchError::integrity(format!("patched APK is missing asset for role {}", f.role.as_str()))
        })?;
        let data = entry.read_data().map_err(|e| {
            PatchError::integrity(format!("cannot read asset for role {}: {}", f.role.as_str(), e.message))
        })?;
        if data.len() as u64 != f.size || util::sha256_hex(&data) != f.sha256 {
            return Err(PatchError::integrity(format!(
                "embedded asset hash mismatch for role {}",
                f.role.as_str()
            )));
        }
        role_files.insert(f.role, data);
    }
    let validation = bundle::validate_role_contents(&embedded_manifest, &role_files)
        .map_err(|e| role_error_as_integrity(e, "embedded bundle validation failed"))?;
    let adapter = validation.adapter;

    if let Some(ext) = bundle {
        if ext.manifest != embedded_manifest {
            return Err(PatchError::integrity("embedded bundle manifest does not match supplied bundle"));
        }
    }

    let mut reasons = game_identity_reasons(&facts.manifest, &adapter);
    reasons.extend(code_library_reasons(&facts, &adapter, false));
    reasons.sort();
    reasons.dedup();
    if !reasons.is_empty() {
        return Err(PatchError::integrity(format!(
            "patched APK no longer matches adapter {}: {}",
            adapter.adapter_id,
            reasons.join(", ")
        )));
    }

    let mut features: Vec<String> = Vec::new();
    if let Some(marker) = find_entry(&zip, FEATURE_HIGH_FPS_MARKER_PATH) {
        let marker_data = marker
            .read_data()
            .map_err(|e| PatchError::integrity(format!("cannot read feature marker: {}", e.message)))?;
        if marker_data != FEATURE_HIGH_FPS_MARKER_DATA {
            return Err(PatchError::integrity("high-fps feature marker has unexpected content"));
        }
        features.push(FEATURE_HIGH_FPS.to_string());
    }

    let liborig = facts
        .native_data
        .get(LIBORIG_PATH)
        .ok_or_else(|| PatchError::integrity("patched APK is missing lib/arm64-v8a/liborig.so"))?;
    elf::validate_aarch64_shared(liborig, "liborig.so")
        .map_err(|e| PatchError::integrity(format!("liborig.so is not a valid AArch64 shared object: {}", e.message)))?;
    if !liborig.windows(b"liborig.so\0".len()).any(|w| w == b"liborig.so\0") {
        return Err(PatchError::integrity("liborig.so does not contain the expected SONAME string"));
    }

    Ok(VerifyReport {
        valid: true,
        apk_sha256: util::sha256_hex(bytes),
        size: bytes.len() as u64,
        package: facts.manifest.package,
        version_code: facts.manifest.version_code as u64,
        version_name: facts.manifest.version_name,
        app_label: facts.manifest.app_label,
        min_sdk: facts.manifest.min_sdk,
        signatures,
        bundle: embedded_manifest.summary(),
        adapter_id: adapter.adapter_id,
        files_verified: embedded_manifest.files.len(),
        features,
        translation: validation.pack,
    })
}

/// Transforms an original APK into a signed patched APK entirely in memory.
/// The caller writes the returned bytes atomically after this succeeds.
pub fn patch_apk_bytes(
    original: &[u8],
    bundle: &PatchBundle,
    key: &KeyMaterial,
    features: &[String],
) -> Result<PatchOutput> {
    let features = normalize_features(features)?;
    let zip = parse_apk(original)?;
    let facts = gather_facts(&zip)?;
    if facts.manifest.extract_native_libs != Some(true) {
        return Err(PatchError::unsupported(
            "APK does not declare extractNativeLibs=true; compressed native injection is unsupported",
        ));
    }
    let original_sha = util::sha256_hex(original);
    let original_size = original.len() as u64;
    let reasons = full_adapter_reasons(&original_sha, original_size, &facts, &bundle.adapter);
    if !reasons.is_empty() {
        return Err(PatchError::unsupported(format!(
            "target APK is not compatible with adapter {}: {}",
            bundle.adapter.adapter_id,
            reasons.join(", ")
        )));
    }

    let existing_names: BTreeSet<&str> = zip.entries.iter().map(|e| e.name.as_str()).collect();
    for name in [
        ADAPTER_APK_PATH,
        EMBEDDED_MANIFEST_PATH,
        TRANSLATION_APK_PATH,
        MODULE_APK_PATH,
        LIBORIG_PATH,
        FEATURE_HIGH_FPS_MARKER_PATH,
    ] {
        if existing_names.contains(name) {
            return Err(PatchError::unsupported(format!(
                "input APK already contains patch artifact {}",
                name
            )));
        }
    }
    if !existing_names.contains(WRAPPER_APK_PATH) {
        return Err(PatchError::unsupported("input APK is missing lib/arm64-v8a/libmain.so"));
    }
    if !existing_names.contains(FONT_APK_PATH) {
        return Err(PatchError::unsupported("input APK is missing assets/font/common.xab"));
    }

    let libmain_data = facts
        .native_data
        .get(WRAPPER_APK_PATH)
        .ok_or_else(|| PatchError::unsupported("input libmain.so could not be decoded"))?;
    let liborig_data = elf::replace_unique_bytes(libmain_data, b"libmain.so\0", b"liborig.so\0")
        .map_err(|e| PatchError::unsupported(format!("cannot prepare liborig.so: {}", e.message)))?;
    let manifest_data = find_entry(&zip, ANDROID_MANIFEST_PATH)
        .ok_or_else(|| PatchError::invalid("APK is missing AndroidManifest.xml"))?
        .read_data()?;
    let patched_manifest = axml::set_application_label(&manifest_data, PATCHED_APP_LABEL)?;

    // Optional localized UI/font asset bundles replace matching APK entries in
    // place or are appended when (as with hako/img.xab) the stock APK lacks
    // them. They stay ZIP_STORED so Unity can open them directly.
    let mut ui_overrides: Vec<(&str, &[u8])> = Vec::new();
    for f in &bundle.manifest.files {
        if matches!(
            f.role,
            BundleRole::UiCUiImg
                | BundleRole::UiHakoImg
                | BundleRole::UiMEpImg
                | BundleRole::UiMEventImg
                | BundleRole::UiMCloudImg
                | BundleRole::FontMatissevpro
                | BundleRole::FontTsukuminpr6nb
        ) {
            ui_overrides.push((f.apk_path.as_str(), bundle.role(f.role)));
        }
    }
    let mut ui_emitted = vec![false; ui_overrides.len()];

    let mut content_entries: Vec<OutEntry> = Vec::with_capacity(zip.entries.len() + 8 + ui_overrides.len());
    for raw in &zip.entries {
        if signing::is_v1_signature_entry(&raw.name) {
            continue;
        }
        if raw.name == ANDROID_MANIFEST_PATH {
            content_entries.push(OutEntry::new_deflated(ANDROID_MANIFEST_PATH, &patched_manifest)?);
        } else if raw.name == WRAPPER_APK_PATH {
            content_entries.push(OutEntry::new_deflated(WRAPPER_APK_PATH, bundle.role(BundleRole::Wrapper))?);
        } else if raw.name == FONT_APK_PATH {
            content_entries.push(OutEntry::new_deflated(FONT_APK_PATH, bundle.role(BundleRole::Font))?);
        } else if let Some(idx) = ui_overrides.iter().position(|(name, _)| *name == raw.name.as_str()) {
            content_entries.push(OutEntry::new_stored(raw.name.as_str(), ui_overrides[idx].1)?);
            ui_emitted[idx] = true;
        } else {
            content_entries.push(OutEntry::from_raw(raw));
        }
    }
    for (idx, (name, data)) in ui_overrides.iter().enumerate() {
        if !ui_emitted[idx] {
            content_entries.push(OutEntry::new_stored(name, data)?);
        }
    }

    let additions: [(&str, &[u8]); 5] = [
        (ADAPTER_APK_PATH, bundle.role(BundleRole::Adapter)),
        (EMBEDDED_MANIFEST_PATH, &bundle.manifest_bytes),
        (TRANSLATION_APK_PATH, bundle.role(BundleRole::Translation)),
        (MODULE_APK_PATH, bundle.role(BundleRole::Module)),
        (LIBORIG_PATH, &liborig_data),
    ];
    for (name, data) in additions {
        content_entries.push(OutEntry::new_deflated(name, data)?);
    }
    if features.iter().any(|feature| feature == FEATURE_HIGH_FPS) {
        content_entries.push(OutEntry::new_deflated(
            FEATURE_HIGH_FPS_MARKER_PATH,
            FEATURE_HIGH_FPS_MARKER_DATA,
        )?);
    }

    if facts.manifest.min_sdk < 24 {
        let (jar_manifest, jar_sf, jar_pkcs7) =
            signing::build_v1_signature_files(&content_entries, key.signing_key(), key.cert_der())?;
        let sig_entries = signing::v1_signature_entries(jar_manifest, jar_sf, jar_pkcs7)?;
        content_entries.extend(sig_entries);
    }

    let prepared = PreparedZip::new(&content_entries)?;
    let signing_block = signing::build_signing_block(
        &prepared,
        key.signing_key(),
        key.cert_der(),
        facts.manifest.min_sdk,
    )?;
    let bytes = prepared.finish(&signing_block)?;

    let verification = verify_patched_apk_bytes(&bytes, Some(bundle))
        .map_err(|e| PatchError::internal(format!("internal verification failed: {}", e.message)))?;
    let report = PatchReport {
        output_sha256: util::sha256_hex(&bytes),
        output_size: bytes.len() as u64,
        verification,
    };
    Ok(PatchOutput { bytes, report })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn optional_features_are_validated_and_canonicalized() {
        assert_eq!(normalize_features(&[]).unwrap(), Vec::<String>::new());
        assert_eq!(
            normalize_features(&["high-fps".to_string(), "high-fps".to_string()]).unwrap(),
            vec!["high-fps".to_string()]
        );
        let err = normalize_features(&["turbo".to_string()]).unwrap_err();
        assert_eq!(err.kind, ErrorKind::InvalidInput);
        assert!(err.message.contains("high-fps"));
    }
}
