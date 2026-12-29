use crate::adapter::{Adapter, ApkIdentity, GameIdentity};
use crate::elf;
use crate::error::{PatchError, Result};
use crate::kztp::{self, PackSummary};
use crate::util;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

pub const BUNDLE_SCHEMA: &str = "kosuzu.bundle.v1";
pub const BUNDLE_FORMAT_VERSION: u32 = 1;

/// ZIP path of the bundle manifest copy embedded in a patched APK.
pub const EMBEDDED_MANIFEST_PATH: &str = "assets/kosuzu_bundle_manifest.json";

pub const ADAPTER_APK_PATH: &str = "assets/kosuzu_adapter.json";
pub const MODULE_APK_PATH: &str = "lib/arm64-v8a/libkosuzu_patch.so";
pub const WRAPPER_APK_PATH: &str = "lib/arm64-v8a/libmain.so";
pub const TRANSLATION_APK_PATH: &str = "assets/kosuzu_zh_hans.bin";
pub const FONT_APK_PATH: &str = "assets/font/common.xab";
pub const UI_C_UI_IMG_APK_PATH: &str = "assets/layout/c_ui/img.xab";
pub const UI_HAKO_IMG_APK_PATH: &str = "assets/layout/hako/img.xab";
pub const UI_M_EP_IMG_APK_PATH: &str = "assets/layout/m_ep/img.xab";
pub const UI_M_EVENT_IMG_APK_PATH: &str = "assets/layout/m_event/img.xab";
pub const UI_M_CLOUD_IMG_APK_PATH: &str = "assets/layout/m_cloud/img.xab";
pub const FONT_MATISSEVPRO_APK_PATH: &str = "assets/font/matissevpro.xab";
pub const FONT_TSUKUMINPR6NB_APK_PATH: &str = "assets/font/tsukuminpr6nb.xab";

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum BundleRole {
    Adapter,
    Module,
    Wrapper,
    Translation,
    Font,
    /// Optional localized `assets/layout/c_ui/img.xab` (home tabs and bottom icons).
    UiCUiImg,
    /// Optional localized `assets/layout/hako/img.xab` (home edit tabs).
    UiHakoImg,
    /// Optional localized `assets/layout/m_ep/img.xab` (episode menu banners).
    #[serde(rename = "ui_m_ep_img")]
    UiMEpImg,
    /// Optional localized `assets/layout/m_event/img.xab` (event helper icons).
    #[serde(rename = "ui_m_event_img")]
    UiMEventImg,
    /// Optional localized `assets/layout/m_cloud/img.xab` (Nakayoshi Cloud character-select button).
    #[serde(rename = "ui_m_cloud_img")]
    UiMCloudImg,
    /// Optional localized `assets/font/matissevpro.xab` (downloaded TMP font bundle).
    #[serde(rename = "font_matissevpro")]
    FontMatissevpro,
    /// Optional localized `assets/font/tsukuminpr6nb.xab` (downloaded TMP font bundle).
    #[serde(rename = "font_tsukuminpr6nb")]
    FontTsukuminpr6nb,
}

impl BundleRole {
    pub const REQUIRED: [BundleRole; 5] = [
        BundleRole::Adapter,
        BundleRole::Module,
        BundleRole::Wrapper,
        BundleRole::Translation,
        BundleRole::Font,
    ];
    pub const OPTIONAL: [BundleRole; 7] = [
        BundleRole::UiCUiImg,
        BundleRole::UiHakoImg,
        BundleRole::UiMEpImg,
        BundleRole::UiMEventImg,
        BundleRole::UiMCloudImg,
        BundleRole::FontMatissevpro,
        BundleRole::FontTsukuminpr6nb,
    ];
    pub const ALL: [BundleRole; 12] = [
        BundleRole::Adapter,
        BundleRole::Module,
        BundleRole::Wrapper,
        BundleRole::Translation,
        BundleRole::Font,
        BundleRole::UiCUiImg,
        BundleRole::UiHakoImg,
        BundleRole::UiMEpImg,
        BundleRole::UiMEventImg,
        BundleRole::UiMCloudImg,
        BundleRole::FontMatissevpro,
        BundleRole::FontTsukuminpr6nb,
    ];

    pub fn as_str(self) -> &'static str {
        match self {
            BundleRole::Adapter => "adapter",
            BundleRole::Module => "module",
            BundleRole::Wrapper => "wrapper",
            BundleRole::Translation => "translation",
            BundleRole::Font => "font",
            BundleRole::UiCUiImg => "ui_c_ui_img",
            BundleRole::UiHakoImg => "ui_hako_img",
            BundleRole::UiMEpImg => "ui_m_ep_img",
            BundleRole::UiMEventImg => "ui_m_event_img",
            BundleRole::UiMCloudImg => "ui_m_cloud_img",
            BundleRole::FontMatissevpro => "font_matissevpro",
            BundleRole::FontTsukuminpr6nb => "font_tsukuminpr6nb",
        }
    }

    pub fn apk_path(self) -> &'static str {
        match self {
            BundleRole::Adapter => ADAPTER_APK_PATH,
            BundleRole::Module => MODULE_APK_PATH,
            BundleRole::Wrapper => WRAPPER_APK_PATH,
            BundleRole::Translation => TRANSLATION_APK_PATH,
            BundleRole::Font => FONT_APK_PATH,
            BundleRole::UiCUiImg => UI_C_UI_IMG_APK_PATH,
            BundleRole::UiHakoImg => UI_HAKO_IMG_APK_PATH,
            BundleRole::UiMEpImg => UI_M_EP_IMG_APK_PATH,
            BundleRole::UiMEventImg => UI_M_EVENT_IMG_APK_PATH,
            BundleRole::UiMCloudImg => UI_M_CLOUD_IMG_APK_PATH,
            BundleRole::FontMatissevpro => FONT_MATISSEVPRO_APK_PATH,
            BundleRole::FontTsukuminpr6nb => FONT_TSUKUMINPR6NB_APK_PATH,
        }
    }

    pub fn expected_bundle_path(self, adapter_id: &str) -> String {
        match self {
            BundleRole::Adapter => format!("adapters/{}.json", adapter_id),
            BundleRole::Module => MODULE_APK_PATH.to_string(),
            BundleRole::Wrapper => WRAPPER_APK_PATH.to_string(),
            BundleRole::Translation => TRANSLATION_APK_PATH.to_string(),
            BundleRole::Font => FONT_APK_PATH.to_string(),
            BundleRole::UiCUiImg => "ui/layout/c_ui/img.xab".to_string(),
            BundleRole::UiHakoImg => "ui/layout/hako/img.xab".to_string(),
            BundleRole::UiMEpImg => "ui/layout/m_ep/img.xab".to_string(),
            BundleRole::UiMEventImg => "ui/layout/m_event/img.xab".to_string(),
            BundleRole::UiMCloudImg => "ui/layout/m_cloud/img.xab".to_string(),
            BundleRole::FontMatissevpro => "font/matissevpro.xab".to_string(),
            BundleRole::FontTsukuminpr6nb => "font/tsukuminpr6nb.xab".to_string(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BundleFileEntry {
    pub path: String,
    pub role: BundleRole,
    pub sha256: String,
    pub size: u64,
    pub apk_path: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BundleManifest {
    pub schema: String,
    pub format_version: u32,
    pub bundle_id: String,
    pub version: String,
    pub adapter_id: String,
    pub platform: String,
    pub abi: String,
    pub game: GameIdentity,
    pub apk: ApkIdentity,
    pub files: Vec<BundleFileEntry>,
}

#[derive(Debug, Clone, Serialize)]
pub struct BundleSummary {
    pub bundle_id: String,
    pub version: String,
    pub adapter_id: String,
    pub file_count: usize,
}

impl BundleManifest {
    pub fn summary(&self) -> BundleSummary {
        BundleSummary {
            bundle_id: self.bundle_id.clone(),
            version: self.version.clone(),
            adapter_id: self.adapter_id.clone(),
            file_count: self.files.len(),
        }
    }

    pub fn file_for(&self, role: BundleRole) -> Option<&BundleFileEntry> {
        self.files.iter().find(|f| f.role == role)
    }
}

fn valid_sha256_hex(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn safe_adapter_id(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 128
        && s != "."
        && s != ".."
        && s.bytes().all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_' | b'.'))
}

fn safe_label(s: &str) -> bool {
    !s.is_empty() && s.len() <= 128 && s.bytes().all(|b| (0x21..=0x7e).contains(&b))
}

fn safe_relative_path(s: &str) -> bool {
    if s.is_empty() || s.len() > 512 || s.starts_with('/') || s.ends_with('/') {
        return false;
    }
    if s.contains('\\') || s.contains('\0') || s.contains(':') {
        return false;
    }
    s.split('/').all(|part| !part.is_empty() && part != "." && part != "..")
}

pub fn validate_manifest_shape(m: &BundleManifest) -> Result<()> {
    if m.schema != BUNDLE_SCHEMA {
        return Err(PatchError::invalid(format!("unsupported bundle schema {}", m.schema)));
    }
    if m.format_version != BUNDLE_FORMAT_VERSION {
        return Err(PatchError::invalid(format!(
            "unsupported bundle format_version {}",
            m.format_version
        )));
    }
    if !safe_label(&m.bundle_id) {
        return Err(PatchError::invalid("invalid bundle_id"));
    }
    if !safe_label(&m.version) {
        return Err(PatchError::invalid("invalid bundle version"));
    }
    if !safe_adapter_id(&m.adapter_id) {
        return Err(PatchError::invalid("invalid bundle adapter_id"));
    }
    if m.platform != "android" || m.abi != "arm64-v8a" {
        return Err(PatchError::invalid("bundle platform must be android/arm64-v8a"));
    }
    if m.game.package.is_empty() || m.game.version_code == 0 || m.game.version_name.is_empty() || m.game.min_sdk == 0 {
        return Err(PatchError::invalid("bundle game identity is incomplete"));
    }
    if !valid_sha256_hex(&m.apk.sha256) || m.apk.size == 0 {
        return Err(PatchError::invalid("bundle apk identity is invalid"));
    }
    if m.files.len() < BundleRole::REQUIRED.len() || m.files.len() > BundleRole::ALL.len() {
        return Err(PatchError::invalid(
            "bundle must contain the five required files and only recognized optional UI/font asset bundles",
        ));
    }
    let mut seen_roles = Vec::new();
    let mut seen_paths = Vec::new();
    let mut seen_apk_paths = Vec::new();
    for f in &m.files {
        if seen_roles.contains(&f.role) {
            return Err(PatchError::invalid("duplicate bundle role"));
        }
        seen_roles.push(f.role);
        if !safe_relative_path(&f.path) || seen_paths.contains(&f.path) {
            return Err(PatchError::invalid("invalid or duplicate bundle file path"));
        }
        seen_paths.push(f.path.clone());
        if f.path != f.role.expected_bundle_path(&m.adapter_id) {
            return Err(PatchError::invalid(format!(
                "bundle file path does not match role {}",
                f.role.as_str()
            )));
        }
        if f.apk_path != f.role.apk_path() || seen_apk_paths.contains(&f.apk_path) {
            return Err(PatchError::invalid(format!(
                "unexpected apk_path for role {}",
                f.role.as_str()
            )));
        }
        seen_apk_paths.push(f.apk_path.clone());
        if !valid_sha256_hex(&f.sha256) || f.size == 0 {
            return Err(PatchError::invalid(format!(
                "invalid file identity for role {}",
                f.role.as_str()
            )));
        }
    }
    for role in BundleRole::REQUIRED {
        if !seen_roles.contains(&role) {
            return Err(PatchError::invalid(format!("bundle missing role {}", role.as_str())));
        }
    }
    Ok(())
}

pub fn parse_manifest_bytes(bytes: &[u8]) -> Result<BundleManifest> {
    let manifest: BundleManifest = serde_json::from_slice(bytes)
        .map_err(|e| PatchError::invalid(format!("invalid bundle manifest JSON: {}", e)))?;
    validate_manifest_shape(&manifest)?;
    Ok(manifest)
}

pub fn serialize_manifest_bytes(m: &BundleManifest) -> Result<Vec<u8>> {
    validate_manifest_shape(m)?;
    let mut s = serde_json::to_string_pretty(m)
        .map_err(|e| PatchError::internal(format!("bundle manifest serialization failed: {}", e)))?;
    s.push('\n');
    Ok(s.into_bytes())
}

pub struct RoleValidation {
    pub adapter: Adapter,
    pub pack: PackSummary,
}

fn check_integrity(cond: bool, msg: impl Into<String>) -> Result<()> {
    if cond {
        Ok(())
    } else {
        Err(PatchError::integrity(msg.into()))
    }
}

/// Validates role bytes (already keyed by role) against the manifest hashes,
/// content rules, and adapter identity.
pub fn validate_role_contents(
    manifest: &BundleManifest,
    files: &BTreeMap<BundleRole, Vec<u8>>,
) -> Result<RoleValidation> {
    validate_manifest_shape(manifest)?;
    if files.len() != manifest.files.len() {
        return Err(PatchError::invalid("unexpected bundle role set"));
    }
    for f in &manifest.files {
        let data = files
            .get(&f.role)
            .ok_or_else(|| PatchError::invalid(format!("missing bundle role {}", f.role.as_str())))?;
        check_integrity(
            data.len() as u64 == f.size,
            format!("bundle file size mismatch for role {}", f.role.as_str()),
        )?;
        check_integrity(
            util::sha256_hex(data) == f.sha256,
            format!("bundle file sha256 mismatch for role {}", f.role.as_str()),
        )?;
    }

    let adapter_bytes = files
        .get(&BundleRole::Adapter)
        .ok_or_else(|| PatchError::invalid("missing bundle adapter"))?;
    let adapter_text = std::str::from_utf8(adapter_bytes)
        .map_err(|_| PatchError::invalid("bundle adapter is not valid UTF-8"))?;
    let adapter = Adapter::parse_str(adapter_text)?;
    if adapter.adapter_id != manifest.adapter_id
        || adapter.platform != manifest.platform
        || adapter.abi != manifest.abi
        || adapter.module_abi != 1
        || adapter.translation_abi != 1
        || adapter.game != manifest.game
        || adapter.apk != manifest.apk
    {
        return Err(PatchError::integrity("bundle adapter does not match bundle manifest"));
    }

    for f in &manifest.files {
        let role = f.role;
        let data = files.get(&role).expect("role set checked above");
        match role {
            BundleRole::Adapter => {}
            BundleRole::Module | BundleRole::Wrapper => {
                elf::validate_aarch64_shared(data, role.as_str())?;
            }
            BundleRole::Translation => {
                kztp::validate_pack(data)?;
            }
            BundleRole::Font => {
                if !data.starts_with(b"UnityFS\0") {
                    return Err(PatchError::invalid("bundle font asset is not a UnityFS bundle"));
                }
            }
            BundleRole::UiCUiImg | BundleRole::UiHakoImg | BundleRole::UiMEpImg | BundleRole::UiMEventImg | BundleRole::UiMCloudImg => {
                if !data.starts_with(b"UnityFS\0") {
                    return Err(PatchError::invalid(format!(
                        "bundle UI asset for role {} is not a UnityFS bundle",
                        role.as_str()
                    )));
                }
            }
            BundleRole::FontMatissevpro | BundleRole::FontTsukuminpr6nb => {
                if !data.starts_with(b"UnityFS\0") {
                    return Err(PatchError::invalid(format!(
                        "bundle font asset for role {} is not a UnityFS bundle",
                        role.as_str()
                    )));
                }
            }
        }
    }
    let translation = files.get(&BundleRole::Translation).expect("role set checked above");
    let pack = kztp::validate_pack(translation)?;
    Ok(RoleValidation { adapter, pack })
}

pub struct PatchBundle {
    pub root: PathBuf,
    pub manifest: BundleManifest,
    pub manifest_bytes: Vec<u8>,
    pub adapter: Adapter,
    pub adapter_bytes: Vec<u8>,
    pub pack: PackSummary,
    pub files: BTreeMap<BundleRole, Vec<u8>>,
}

impl PatchBundle {
    pub fn role(&self, role: BundleRole) -> &[u8] {
        &self.files[&role]
    }
}

/// Loads and fully validates a patch bundle directory.
pub fn load_bundle(dir: &Path) -> Result<PatchBundle> {
    let manifest_path = dir.join("manifest.json");
    let manifest_bytes = fs::read(&manifest_path)
        .map_err(|e| PatchError::io(format!("cannot read {}: {}", manifest_path.display(), e)))?;
    let manifest = parse_manifest_bytes(&manifest_bytes)?;
    let mut files = BTreeMap::new();
    for f in &manifest.files {
        let path = dir.join(&f.path);
        let data = fs::read(&path)
            .map_err(|e| PatchError::io(format!("cannot read {}: {}", path.display(), e)))?;
        files.insert(f.role, data);
    }
    let validation = validate_role_contents(&manifest, &files)?;
    let adapter_bytes = files
        .get(&BundleRole::Adapter)
        .cloned()
        .ok_or_else(|| PatchError::invalid("missing bundle adapter"))?;
    Ok(PatchBundle {
        root: dir.to_path_buf(),
        manifest,
        manifest_bytes,
        adapter: validation.adapter,
        adapter_bytes,
        pack: validation.pack,
        files,
    })
}

pub struct BundleCreateRequest {
    pub adapter: PathBuf,
    pub module: PathBuf,
    pub wrapper: PathBuf,
    pub translation: PathBuf,
    pub font: PathBuf,
    pub ui_c_ui_image: Option<PathBuf>,
    pub ui_hako_image: Option<PathBuf>,
    pub ui_m_ep_image: Option<PathBuf>,
    pub ui_m_event_image: Option<PathBuf>,
    pub ui_m_cloud_image: Option<PathBuf>,
    pub font_matissevpro: Option<PathBuf>,
    pub font_tsukuminpr6nb: Option<PathBuf>,
    pub out: PathBuf,
    pub bundle_id: Option<String>,
    pub version: String,
    pub force: bool,
}

fn read_input(path: &Path, what: &str) -> Result<Vec<u8>> {
    fs::read(path).map_err(|e| PatchError::io(format!("cannot read {} {}: {}", what, path.display(), e)))
}

fn write_bundle_tree(root: &Path, manifest: &BundleManifest, manifest_bytes: &[u8], files: &BTreeMap<BundleRole, Vec<u8>>) -> Result<()> {
    for f in &manifest.files {
        let data = files
            .get(&f.role)
            .ok_or_else(|| PatchError::internal("bundle role missing during write"))?;
        let path = root.join(&f.path);
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent)?;
        }
        let mut file = fs::File::create(&path)?;
        file.write_all(data)?;
        file.flush()?;
    }
    let mut mf = fs::File::create(root.join("manifest.json"))?;
    mf.write_all(manifest_bytes)?;
    mf.flush()?;
    Ok(())
}

/// Creates a signed-bundle-ready directory from compiled artifacts and validates it.
pub fn create_bundle(req: &BundleCreateRequest) -> Result<BundleManifest> {
    let adapter_bytes = read_input(&req.adapter, "adapter")?;
    let adapter_text = std::str::from_utf8(&adapter_bytes)
        .map_err(|_| PatchError::invalid("adapter is not valid UTF-8"))?;
    let adapter = Adapter::parse_str(adapter_text)?;
    if adapter.platform != "android" || adapter.abi != "arm64-v8a" || adapter.module_abi != 1 || adapter.translation_abi != 1 {
        return Err(PatchError::invalid("adapter does not support android arm64-v8a bundle"));
    }
    let mut files = BTreeMap::new();
    files.insert(BundleRole::Adapter, adapter_bytes);
    files.insert(BundleRole::Module, read_input(&req.module, "module")?);
    files.insert(BundleRole::Wrapper, read_input(&req.wrapper, "wrapper")?);
    files.insert(BundleRole::Translation, read_input(&req.translation, "translation pack")?);
    files.insert(BundleRole::Font, read_input(&req.font, "font asset")?);
    if let Some(path) = &req.ui_c_ui_image {
        files.insert(BundleRole::UiCUiImg, read_input(path, "UI c_ui image bundle")?);
    }
    if let Some(path) = &req.ui_hako_image {
        files.insert(BundleRole::UiHakoImg, read_input(path, "UI hako image bundle")?);
    }
    if let Some(path) = &req.ui_m_ep_image {
        files.insert(BundleRole::UiMEpImg, read_input(path, "UI m_ep image bundle")?);
    }
    if let Some(path) = &req.ui_m_event_image {
        files.insert(BundleRole::UiMEventImg, read_input(path, "UI m_event image bundle")?);
    }
    if let Some(path) = &req.ui_m_cloud_image {
        files.insert(BundleRole::UiMCloudImg, read_input(path, "UI m_cloud image bundle")?);
    }
    if let Some(path) = &req.font_matissevpro {
        files.insert(BundleRole::FontMatissevpro, read_input(path, "localized matissevpro font bundle")?);
    }
    if let Some(path) = &req.font_tsukuminpr6nb {
        files.insert(BundleRole::FontTsukuminpr6nb, read_input(path, "localized tsukuminpr6nb font bundle")?);
    }

    let bundle_id = req
        .bundle_id
        .clone()
        .unwrap_or_else(|| format!("dankagu-zh-hans-{}", adapter.game.version_code));
    let mut entries = Vec::new();
    for role in BundleRole::ALL {
        let Some(data) = files.get(&role) else { continue };
        entries.push(BundleFileEntry {
            path: role.expected_bundle_path(&adapter.adapter_id),
            role,
            sha256: util::sha256_hex(data),
            size: data.len() as u64,
            apk_path: role.apk_path().to_string(),
        });
    }
    let manifest = BundleManifest {
        schema: BUNDLE_SCHEMA.to_string(),
        format_version: BUNDLE_FORMAT_VERSION,
        bundle_id,
        version: req.version.clone(),
        adapter_id: adapter.adapter_id.clone(),
        platform: adapter.platform.clone(),
        abi: adapter.abi.clone(),
        game: adapter.game.clone(),
        apk: adapter.apk.clone(),
        files: entries,
    };
    validate_manifest_shape(&manifest)?;
    validate_role_contents(&manifest, &files)?;
    let manifest_bytes = serialize_manifest_bytes(&manifest)?;

    let out = &req.out;
    if out.exists() && !req.force {
        return Err(PatchError::invalid(format!(
            "bundle output {} already exists (use --force to overwrite)",
            out.display()
        )));
    }
    let parent = out
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    fs::create_dir_all(parent)?;
    let tmp = tempfile::Builder::new()
        .prefix(".kosuzu-bundle-")
        .tempdir_in(parent)?;
    write_bundle_tree(tmp.path(), &manifest, &manifest_bytes, &files)?;
    let tmp_path = tmp.keep();
    if out.exists() {
        if !req.force {
            let _ = fs::remove_dir_all(&tmp_path);
            return Err(PatchError::invalid(format!(
                "bundle output {} already exists (use --force to overwrite)",
                out.display()
            )));
        }
        let meta = fs::symlink_metadata(out)?;
        let remove_res = if meta.is_dir() { fs::remove_dir_all(out) } else { fs::remove_file(out) };
        if let Err(e) = remove_res {
            let _ = fs::remove_dir_all(&tmp_path);
            return Err(PatchError::io(format!("cannot replace {}: {}", out.display(), e)));
        }
    }
    if let Err(e) = fs::rename(&tmp_path, out) {
        let _ = fs::remove_dir_all(&tmp_path);
        return Err(PatchError::io(format!("cannot install bundle at {}: {}", out.display(), e)));
    }
    Ok(manifest)
}
