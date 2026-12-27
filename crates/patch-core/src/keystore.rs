use crate::crypto;
use crate::error::{PatchError, Result};
use crate::util;
use p256::ecdsa::SigningKey;
use serde::{Deserialize, Serialize};
use std::fs;
use std::io::Write;
use std::path::Path;

pub const KEYSTORE_SCHEMA: &str = "kosuzu.keystore.v1";
pub const KEY_ALGORITHM: &str = "ecdsa-p256-sha256";

#[derive(Serialize, Deserialize)]
struct KeystoreFile {
    schema: String,
    algorithm: String,
    private_key: String,
    spki: String,
    cert: String,
    created_unix: u64,
    key_id: String,
}

/// Private key material for APK signing. Never log or serialize the private scalar.
pub struct KeyMaterial {
    signing_key: SigningKey,
    spki_der: Vec<u8>,
    cert_der: Vec<u8>,
    created_unix: u64,
}

impl std::fmt::Debug for KeyMaterial {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("KeyMaterial")
            .field("key_id", &self.key_id())
            .field("created_unix", &self.created_unix)
            .finish()
    }
}

impl KeyMaterial {
    pub fn generate(created_unix: u64) -> Result<Self> {
        let signing_key = crypto::generate_signing_key();
        let spki_der = crypto::spki_from_signing_key(&signing_key);
        let cert_der = crypto::build_self_signed_cert(&signing_key, &spki_der, created_unix)?;
        Ok(Self { signing_key, spki_der, cert_der, created_unix })
    }

    pub fn from_parts(signing_key: SigningKey, spki_der: Vec<u8>, cert_der: Vec<u8>, created_unix: u64) -> Result<Self> {
        let derived_spki = crypto::spki_from_signing_key(&signing_key);
        if derived_spki != spki_der {
            return Err(PatchError::key("keystore public key does not match private key"));
        }
        let info = crypto::verify_cert_self_signed(&cert_der)
            .map_err(|e| PatchError::key(format!("keystore certificate invalid: {}", e.message)))?;
        if info.spki_der != spki_der {
            return Err(PatchError::key("keystore certificate does not match key"));
        }
        Ok(Self { signing_key, spki_der, cert_der, created_unix })
    }

    pub fn signing_key(&self) -> &SigningKey { &self.signing_key }
    pub fn spki_der(&self) -> &[u8] { &self.spki_der }
    pub fn cert_der(&self) -> &[u8] { &self.cert_der }
    pub fn created_unix(&self) -> u64 { self.created_unix }
    pub fn key_id(&self) -> String { util::sha256_hex(&self.spki_der) }

    pub fn to_json_string(&self) -> Result<String> {
        let file = KeystoreFile {
            schema: KEYSTORE_SCHEMA.to_string(),
            algorithm: KEY_ALGORITHM.to_string(),
            private_key: util::base64_encode(&crypto::signing_key_scalar_bytes(&self.signing_key)),
            spki: util::base64_encode(&self.spki_der),
            cert: util::base64_encode(&self.cert_der),
            created_unix: self.created_unix,
            key_id: self.key_id(),
        };
        serde_json::to_string_pretty(&file)
            .map(|mut s| { s.push('\n'); s })
            .map_err(|e| PatchError::internal(format!("keystore serialization failed: {}", e)))
    }

    pub fn from_json_str(text: &str) -> Result<Self> {
        let file: KeystoreFile = serde_json::from_str(text)
            .map_err(|_| PatchError::key("invalid keystore JSON"))?;
        if file.schema != KEYSTORE_SCHEMA || file.algorithm != KEY_ALGORITHM {
            return Err(PatchError::key("unsupported keystore schema or algorithm"));
        }
        let scalar = util::base64_decode(&file.private_key)
            .map_err(|_| PatchError::key("invalid private key encoding"))?;
        let spki = util::base64_decode(&file.spki)
            .map_err(|_| PatchError::key("invalid public key encoding"))?;
        let cert = util::base64_decode(&file.cert)
            .map_err(|_| PatchError::key("invalid certificate encoding"))?;
        let signing_key = crypto::signing_key_from_scalar(&scalar)?;
        let material = Self::from_parts(signing_key, spki, cert, file.created_unix)?;
        if material.key_id() != file.key_id {
            return Err(PatchError::key("keystore key_id mismatch"));
        }
        Ok(material)
    }
}

fn check_private_permissions(path: &Path) -> Result<()> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let meta = fs::metadata(path)?;
        let mode = meta.permissions().mode() & 0o777;
        if mode & 0o077 != 0 {
            return Err(PatchError::key(format!(
                "{} has insecure permissions {:04o}; expected 0600", path.display(), mode)));
        }
    }
    #[cfg(not(unix))]
    let _ = path;
    Ok(())
}

fn write_private_file(path: &Path, bytes: &[u8], force: bool) -> Result<()> {
    if let Some(parent) = path.parent() {
        if !parent.as_os_str().is_empty() {
            fs::create_dir_all(parent)?;
        }
    }
    if path.exists() && !force {
        return Err(PatchError::key(format!("{} already exists (use --force to overwrite)", path.display())));
    }
    let parent = path.parent().filter(|p| !p.as_os_str().is_empty()).unwrap_or_else(|| Path::new("."));
    let mut tmp = tempfile::NamedTempFile::new_in(parent)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        tmp.as_file().set_permissions(fs::Permissions::from_mode(0o600))?;
    }
    tmp.write_all(bytes)?;
    tmp.flush()?;
    tmp.as_file().sync_all()?;
    tmp.persist(path).map_err(|e| PatchError::io(format!("cannot write {}: {}", path.display(), e.error)))?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(path, fs::Permissions::from_mode(0o600))?;
    }
    Ok(())
}

pub fn load_key(path: &Path) -> Result<KeyMaterial> {
    check_private_permissions(path)?;
    let text = fs::read_to_string(path)?;
    KeyMaterial::from_json_str(&text)
}

pub fn save_new_key(path: &Path, material: &KeyMaterial, force: bool) -> Result<()> {
    let text = material.to_json_string()?;
    write_private_file(path, text.as_bytes(), force)
}

pub fn ensure_key(path: &Path) -> Result<KeyMaterial> {
    if path.exists() {
        load_key(path)
    } else {
        let material = KeyMaterial::generate(util::now_unix())?;
        save_new_key(path, &material, false)?;
        Ok(material)
    }
}

pub fn export_key(material: &KeyMaterial, out: &Path, force: bool) -> Result<()> {
    let text = material.to_json_string()?;
    write_private_file(out, text.as_bytes(), force)
}

pub fn import_key(input: &Path, out: &Path, force: bool) -> Result<KeyMaterial> {
    // Import sources may be arbitrary user files; do not enforce strict mode on input.
    let text = fs::read_to_string(input)?;
    let material = KeyMaterial::from_json_str(&text)?;
    save_new_key(out, &material, force)?;
    Ok(material)
}

pub fn rotate_key(key_path: &Path, backup_path: &Path, force_backup: bool) -> Result<(KeyMaterial, String)> {
    let old = load_key(key_path)
        .map_err(|e| PatchError::key(format!("cannot rotate missing/invalid key: {}", e.message)))?;
    let old_id = old.key_id();
    export_key(&old, backup_path, force_backup)?;
    let new_key = KeyMaterial::generate(util::now_unix())?;
    save_new_key(key_path, &new_key, true)?;
    Ok((new_key, old_id))
}

/// Default per-user keystore location (created on first patch, mode 0600).
pub fn default_key_path() -> std::path::PathBuf {
    use std::path::PathBuf;
    if cfg!(target_os = "macos") {
        if let Ok(home) = std::env::var("HOME") {
            return PathBuf::from(home).join("Library/Application Support/KosuzuRebornPatch/keystore.json");
        }
    } else if cfg!(windows) {
        if let Ok(appdata) = std::env::var("APPDATA") {
            return PathBuf::from(appdata).join("KosuzuRebornPatch").join("keystore.json");
        }
    } else {
        if let Ok(xdg) = std::env::var("XDG_CONFIG_HOME") {
            if !xdg.is_empty() {
                return PathBuf::from(xdg).join("kosuzu-reborn-patch").join("keystore.json");
            }
        }
        if let Ok(home) = std::env::var("HOME") {
            return PathBuf::from(home).join(".config/kosuzu-reborn-patch/keystore.json");
        }
    }
    PathBuf::from(".kosuzu-reborn-patch").join("keystore.json")
}
