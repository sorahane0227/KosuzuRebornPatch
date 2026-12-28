use clap::{Parser, Subcommand};
use kosuzu_patch_core::adapter::Adapter;
use kosuzu_patch_core::bundle::{create_bundle, load_bundle, BundleCreateRequest};
use kosuzu_patch_core::error::{PatchError, Result};
use kosuzu_patch_core::keystore::{self, KeyMaterial};
use kosuzu_patch_core::patcher::{inspect_apk_bytes, patch_apk_bytes, verify_patched_apk_bytes};
use kosuzu_patch_core::util;
use serde_json::{json, Value};
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

#[derive(Parser)]
#[command(
    name = "kosuzu-reborn-patch",
    version,
    about = "Offline Simplified Chinese patch builder for Dankagu Reborn (Android arm64-v8a)"
)]
struct Cli {
    /// Emit a single machine-readable JSON envelope on stdout.
    #[arg(long, global = true)]
    json: bool,
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Inspect an APK manifest, native libraries and signature presence.
    Inspect {
        apk: PathBuf,
        /// Optional adapter JSON to check compatibility against.
        #[arg(long)]
        adapter: Option<PathBuf>,
    },
    /// Check the tool, optional bundle and optional keystore health.
    Doctor {
        #[arg(long)]
        bundle: Option<PathBuf>,
        #[arg(long)]
        key: Option<PathBuf>,
    },
    /// Apply a validated bundle to an original APK and sign it locally.
    Patch {
        apk: PathBuf,
        #[arg(short, long)]
        output: PathBuf,
        #[arg(long)]
        bundle: PathBuf,
        #[arg(long)]
        key: Option<PathBuf>,
        #[arg(long)]
        force: bool,
    },
    /// Verify a patched APK (signatures + embedded bundle + injection).
    Verify {
        apk: PathBuf,
        /// Also require the embedded bundle to match this bundle directory.
        #[arg(long)]
        bundle: Option<PathBuf>,
    },
    /// Manage the local signing key.
    Key {
        #[command(subcommand)]
        command: KeyCommands,
    },
    /// Create or verify a patch bundle directory.
    Bundle {
        #[command(subcommand)]
        command: BundleCommands,
    },
    /// Write a non-secret diagnostic JSON file.
    ExportLogs {
        #[arg(long)]
        out: PathBuf,
        #[arg(long)]
        input: Option<PathBuf>,
        #[arg(long)]
        adapter: Option<PathBuf>,
        #[arg(long)]
        bundle: Option<PathBuf>,
        #[arg(long)]
        force: bool,
    },
}

#[derive(Subcommand)]
enum KeyCommands {
    Show {
        #[arg(long)]
        key: Option<PathBuf>,
    },
    Generate {
        #[arg(long)]
        key: Option<PathBuf>,
        #[arg(long)]
        force: bool,
    },
    Export {
        #[arg(long)]
        out: PathBuf,
        #[arg(long)]
        key: Option<PathBuf>,
        #[arg(long)]
        force: bool,
    },
    Import {
        #[arg(long)]
        input: PathBuf,
        #[arg(long)]
        key: Option<PathBuf>,
        #[arg(long)]
        force: bool,
    },
    Rotate {
        #[arg(long)]
        key: Option<PathBuf>,
        #[arg(long)]
        backup: Option<PathBuf>,
        #[arg(long)]
        force: bool,
    },
}

#[derive(Subcommand)]
enum BundleCommands {
    Create {
        #[arg(long)]
        adapter: PathBuf,
        #[arg(long)]
        module: PathBuf,
        #[arg(long)]
        wrapper: PathBuf,
        #[arg(long)]
        translation: PathBuf,
        #[arg(long)]
        font: PathBuf,
        /// Optional localized UI image bundle for assets/layout/c_ui/img.xab.
        #[arg(long)]
        ui_c_ui_image: Option<PathBuf>,
        /// Optional localized UI image bundle for assets/layout/hako/img.xab.
        #[arg(long)]
        ui_hako_image: Option<PathBuf>,
        /// Optional localized UI image bundle for assets/layout/m_ep/img.xab.
        #[arg(long)]
        ui_m_ep_image: Option<PathBuf>,
        #[arg(long)]
        out: PathBuf,
        #[arg(long)]
        bundle_id: Option<String>,
        #[arg(long = "bundle-version", default_value = "0.1.0")]
        version: String,
        #[arg(long)]
        force: bool,
    },
    Verify {
        dir: PathBuf,
    },
}

fn command_name(command: &Commands) -> &'static str {
    match command {
        Commands::Inspect { .. } => "inspect",
        Commands::Doctor { .. } => "doctor",
        Commands::Patch { .. } => "patch",
        Commands::Verify { .. } => "verify",
        Commands::Key { command } => match command {
            KeyCommands::Show { .. } => "key show",
            KeyCommands::Generate { .. } => "key generate",
            KeyCommands::Export { .. } => "key export",
            KeyCommands::Import { .. } => "key import",
            KeyCommands::Rotate { .. } => "key rotate",
        },
        Commands::Bundle { command } => match command {
            BundleCommands::Create { .. } => "bundle create",
            BundleCommands::Verify { .. } => "bundle verify",
        },
        Commands::ExportLogs { .. } => "export-logs",
    }
}

fn key_path(opt: Option<PathBuf>) -> PathBuf {
    opt.unwrap_or_else(keystore::default_key_path)
}

fn key_info(material: &KeyMaterial, path: &Path) -> Value {
    json!({
        "key_id": material.key_id(),
        "algorithm": "ecdsa-p256-sha256",
        "created_unix": material.created_unix(),
        "spki_sha256": util::sha256_hex(material.spki_der()),
        "cert_sha256": util::sha256_hex(material.cert_der()),
        "path": path.display().to_string(),
    })
}

fn load_adapter(path: &Path) -> Result<Adapter> {
    let bytes = fs::read(path)
        .map_err(|e| PatchError::io(format!("cannot read adapter {}: {}", path.display(), e)))?;
    let text = std::str::from_utf8(&bytes)
        .map_err(|_| PatchError::invalid(format!("adapter {} is not valid UTF-8", path.display())))?;
    Adapter::parse_str(text)
}

fn normalized_abs(path: &Path) -> Option<PathBuf> {
    if path.exists() {
        return fs::canonicalize(path).ok();
    }
    let parent = path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    let name = path.file_name()?;
    let parent = fs::canonicalize(parent).ok()?;
    Some(parent.join(name))
}

fn paths_same(a: &Path, b: &Path) -> bool {
    if a == b {
        return true;
    }
    match (normalized_abs(a), normalized_abs(b)) {
        (Some(x), Some(y)) => x == y,
        _ => false,
    }
}

fn write_output_atomic(path: &Path, data: &[u8], force: bool) -> Result<()> {
    let parent = path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    fs::create_dir_all(parent)?;
    let mut tmp = tempfile::NamedTempFile::new_in(parent)?;
    tmp.write_all(data)?;
    tmp.flush()?;
    tmp.as_file().sync_all()?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(tmp.path(), fs::Permissions::from_mode(0o644))?;
    }
    if force {
        tmp.persist(path)
            .map_err(|e| PatchError::io(format!("cannot write {}: {}", path.display(), e.error)))?;
    } else {
        tmp.persist_noclobber(path).map_err(|e| {
            PatchError::invalid(format!(
                "cannot write {} (already exists or unavailable): {}",
                path.display(),
                e.error
            ))
        })?;
    }
    Ok(())
}

fn inspect_with_adapter(apk: &Path, adapter: Option<&Path>) -> Result<Value> {
    let bytes = fs::read(apk)
        .map_err(|e| PatchError::io(format!("cannot read APK {}: {}", apk.display(), e)))?;
    let adapter_loaded = match adapter {
        Some(p) => Some(load_adapter(p)?),
        None => None,
    };
    let report = inspect_apk_bytes(&bytes, adapter_loaded.as_ref())?;
    serde_json::to_value(report)
        .map_err(|e| PatchError::internal(format!("cannot serialize inspect report: {}", e)))
}

fn dispatch(command: &Commands) -> Result<Value> {
    match command {
        Commands::Inspect { apk, adapter } => inspect_with_adapter(apk, adapter.as_deref()),
        Commands::Doctor { bundle, key } => {
            let default_key = keystore::default_key_path();
            let selected_key = key.clone().unwrap_or_else(|| default_key.clone());
            let key_report = if key.is_some() || selected_key.exists() {
                let material = keystore::load_key(&selected_key)?;
                json!({
                    "status": "ok",
                    "present": true,
                    "key": key_info(&material, &selected_key),
                })
            } else {
                json!({
                    "status": "not_initialized",
                    "present": false,
                    "path": selected_key.display().to_string(),
                })
            };
            let bundle_report = match bundle {
                Some(dir) => {
                    let b = load_bundle(dir)?;
                    json!({
                        "status": "ok",
                        "root": dir.display().to_string(),
                        "bundle": b.manifest.summary(),
                        "translation": b.pack,
                        "adapter_id": b.adapter.adapter_id,
                    })
                }
                None => Value::Null,
            };
            Ok(json!({
                "healthy": true,
                "tool": {
                    "name": "kosuzu-reborn-patch",
                    "version": env!("CARGO_PKG_VERSION"),
                    "os": std::env::consts::OS,
                    "arch": std::env::consts::ARCH,
                },
                "features": {
                    "android_apk": true,
                    "android_arm64_v8a": true,
                    "apk_signature_v1": true,
                    "apk_signature_v2": true,
                    "apk_signature_v3": true,
                    "ios": false,
                    "gui": false,
                },
                "default_key_path": default_key.display().to_string(),
                "default_key_exists": default_key.exists(),
                "key": key_report,
                "bundle": bundle_report,
            }))
        }
        Commands::Patch { apk, output, bundle, key, force } => {
            if output.exists() && !*force {
                return Err(PatchError::invalid(format!(
                    "output {} already exists (use --force to overwrite)",
                    output.display()
                )));
            }
            if paths_same(apk, output) {
                return Err(PatchError::invalid("output path must differ from the input APK"));
            }
            let original = fs::read(apk)
                .map_err(|e| PatchError::io(format!("cannot read APK {}: {}", apk.display(), e)))?;
            let loaded_bundle = load_bundle(bundle)?;
            let kp = key_path(key.clone());
            let material = keystore::ensure_key(&kp)?;
            let output_data = patch_apk_bytes(&original, &loaded_bundle, &material)?;
            write_output_atomic(output, &output_data.bytes, *force)?;
            Ok(json!({
                "output": output.display().to_string(),
                "key_path": kp.display().to_string(),
                "key_id": material.key_id(),
                "output_sha256": output_data.report.output_sha256,
                "output_size": output_data.report.output_size,
                "verification": output_data.report.verification,
            }))
        }
        Commands::Verify { apk, bundle } => {
            let bytes = fs::read(apk)
                .map_err(|e| PatchError::io(format!("cannot read APK {}: {}", apk.display(), e)))?;
            let loaded_bundle = match bundle {
                Some(dir) => Some(load_bundle(dir)?),
                None => None,
            };
            let report = verify_patched_apk_bytes(&bytes, loaded_bundle.as_ref())?;
            serde_json::to_value(report)
                .map_err(|e| PatchError::internal(format!("cannot serialize verify report: {}", e)))
        }
        Commands::Key { command } => match command {
            KeyCommands::Show { key } => {
                let kp = key_path(key.clone());
                let material = keystore::load_key(&kp)?;
                Ok(key_info(&material, &kp))
            }
            KeyCommands::Generate { key, force } => {
                let kp = key_path(key.clone());
                let material = KeyMaterial::generate(util::now_unix())?;
                keystore::save_new_key(&kp, &material, *force)?;
                Ok(key_info(&material, &kp))
            }
            KeyCommands::Export { out, key, force } => {
                let kp = key_path(key.clone());
                let material = keystore::load_key(&kp)?;
                keystore::export_key(&material, out, *force)?;
                Ok(json!({
                    "exported": true,
                    "key_id": material.key_id(),
                    "out": out.display().to_string(),
                }))
            }
            KeyCommands::Import { input, key, force } => {
                let kp = key_path(key.clone());
                let material = keystore::import_key(input, &kp, *force)?;
                Ok(key_info(&material, &kp))
            }
            KeyCommands::Rotate { key, backup, force } => {
                let kp = key_path(key.clone());
                let backup = backup
                    .clone()
                    .unwrap_or_else(|| PathBuf::from(format!("{}.bak-{}", kp.display(), util::now_unix())));
                let (material, old_id) = keystore::rotate_key(&kp, &backup, *force)?;
                Ok(json!({
                    "rotated": true,
                    "old_key_id": old_id,
                    "new_key": key_info(&material, &kp),
                    "backup": backup.display().to_string(),
                }))
            }
        },
        Commands::Bundle { command } => match command {
            BundleCommands::Create { adapter, module, wrapper, translation, font, ui_c_ui_image, ui_hako_image, ui_m_ep_image, out, bundle_id, version, force } => {
                let req = BundleCreateRequest {
                    adapter: adapter.clone(),
                    module: module.clone(),
                    wrapper: wrapper.clone(),
                    translation: translation.clone(),
                    font: font.clone(),
                    ui_c_ui_image: ui_c_ui_image.clone(),
                    ui_hako_image: ui_hako_image.clone(),
                    ui_m_ep_image: ui_m_ep_image.clone(),
                    out: out.clone(),
                    bundle_id: bundle_id.clone(),
                    version: version.clone(),
                    force: *force,
                };
                let manifest = create_bundle(&req)?;
                Ok(json!({
                    "created": true,
                    "out": out.display().to_string(),
                    "bundle": manifest.summary(),
                }))
            }
            BundleCommands::Verify { dir } => {
                let b = load_bundle(dir)?;
                Ok(json!({
                    "valid": true,
                    "root": dir.display().to_string(),
                    "bundle": b.manifest.summary(),
                    "translation": b.pack,
                }))
            }
        },
        Commands::ExportLogs { out, input, adapter, bundle, force } => {
            if adapter.is_some() && input.is_none() {
                return Err(PatchError::invalid("--adapter requires --input"));
            }
            if out.exists() && !*force {
                return Err(PatchError::invalid(format!(
                    "export file {} already exists (use --force to overwrite)",
                    out.display()
                )));
            }
            let default_key = keystore::default_key_path();
            let bundle_value = match bundle {
                Some(dir) => {
                    let b = load_bundle(dir)?;
                    json!({
                        "root": dir.display().to_string(),
                        "bundle": b.manifest.summary(),
                        "translation": b.pack,
                    })
                }
                None => Value::Null,
            };
            let inspect_value = match input {
                Some(apk) => inspect_with_adapter(apk, adapter.as_deref())?,
                None => Value::Null,
            };
            let logs = json!({
                "schema": "kosuzu.export_logs.v1",
                "exported_unix": util::now_unix(),
                "tool": {
                    "name": "kosuzu-reborn-patch",
                    "version": env!("CARGO_PKG_VERSION"),
                },
                "platform": {
                    "os": std::env::consts::OS,
                    "arch": std::env::consts::ARCH,
                },
                "default_key_path": default_key.display().to_string(),
                "default_key_present": default_key.exists(),
                "bundle": bundle_value,
                "inspect": inspect_value,
            });
            let mut text = serde_json::to_string_pretty(&logs)
                .map_err(|e| PatchError::internal(format!("cannot serialize logs: {}", e)))?;
            text.push('\n');
            if let Some(parent) = out.parent().filter(|p| !p.as_os_str().is_empty()) {
                fs::create_dir_all(parent)?;
            }
            fs::write(out, text.as_bytes())
                .map_err(|e| PatchError::io(format!("cannot write {}: {}", out.display(), e)))?;
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let _ = fs::set_permissions(out, fs::Permissions::from_mode(0o644));
            }
            Ok(json!({
                "exported": true,
                "out": out.display().to_string(),
                "schema": "kosuzu.export_logs.v1",
            }))
        }
    }
}

fn print_human(command: &str, result: &Value) {
    match command {
        "patch" => {
            println!(
                "patched APK: {}\nsha256: {}\nsize: {}\nkey_id: {}\nverified: true",
                result["output"].as_str().unwrap_or("?"),
                result["output_sha256"].as_str().unwrap_or("?"),
                result["output_size"].as_u64().unwrap_or(0),
                result["key_id"].as_str().unwrap_or("?"),
            );
        }
        "verify" => {
            println!(
                "verified patched APK: {}\nsha256: {}\nbundle: {} {}\nsignatures: v1={} v2={} v3={}",
                result["valid"].as_bool().unwrap_or(false),
                result["apk_sha256"].as_str().unwrap_or("?"),
                result["bundle"]["bundle_id"].as_str().unwrap_or("?"),
                result["bundle"]["version"].as_str().unwrap_or("?"),
                result["signatures"]["v1"].as_bool().unwrap_or(false),
                result["signatures"]["v2"].as_bool().unwrap_or(false),
                result["signatures"]["v3"].as_bool().unwrap_or(false),
            );
        }
        "key show" | "key generate" | "key import" => {
            println!(
                "key_id: {}\npath: {}\nalgorithm: {}",
                result["key_id"].as_str().unwrap_or("?"),
                result["path"].as_str().unwrap_or("?"),
                result["algorithm"].as_str().unwrap_or("?"),
            );
        }
        "key export" => {
            println!(
                "exported key_id: {} to {}",
                result["key_id"].as_str().unwrap_or("?"),
                result["out"].as_str().unwrap_or("?"),
            );
        }
        "key rotate" => {
            println!(
                "rotated key: {} -> {}\nbackup: {}",
                result["old_key_id"].as_str().unwrap_or("?"),
                result["new_key"]["key_id"].as_str().unwrap_or("?"),
                result["backup"].as_str().unwrap_or("?"),
            );
        }
        "bundle create" => {
            println!(
                "created bundle {} {} at {}\nadapter: {} files: {}",
                result["bundle"]["bundle_id"].as_str().unwrap_or("?"),
                result["bundle"]["version"].as_str().unwrap_or("?"),
                result["out"].as_str().unwrap_or("?"),
                result["bundle"]["adapter_id"].as_str().unwrap_or("?"),
                result["bundle"]["file_count"].as_u64().unwrap_or(0),
            );
        }
        "bundle verify" => {
            println!(
                "valid bundle {} {}\nroot: {}\nentries: {} template: {} protected: {}",
                result["bundle"]["bundle_id"].as_str().unwrap_or("?"),
                result["bundle"]["version"].as_str().unwrap_or("?"),
                result["root"].as_str().unwrap_or("?"),
                result["translation"]["entry_count"].as_u64().unwrap_or(0),
                result["translation"]["template_count"].as_u64().unwrap_or(0),
                result["translation"]["protected_count"].as_u64().unwrap_or(0),
            );
        }
        "export-logs" => {
            println!(
                "wrote diagnostics to {}",
                result["out"].as_str().unwrap_or("?")
            );
        }
        _ => {
            match serde_json::to_string_pretty(result) {
                Ok(s) => println!("{}", s),
                Err(_) => println!("{}", result),
            }
        }
    }
}

fn main() {
    let cli = Cli::parse();
    let cmd = command_name(&cli.command);
    match dispatch(&cli.command) {
        Ok(value) => {
            if cli.json {
                let envelope = json!({"ok": true, "command": cmd, "result": value});
                println!("{}", envelope);
            } else {
                print_human(cmd, &value);
            }
        }
        Err(err) => {
            if cli.json {
                let envelope = json!({
                    "ok": false,
                    "command": cmd,
                    "error": {
                        "code": err.code(),
                        "message": err.message,
                        "exit_code": err.exit_code(),
                    }
                });
                println!("{}", envelope);
            } else {
                eprintln!("error [{}]: {}", err.code(), err.message);
            }
            std::process::exit(err.exit_code());
        }
    }
}
