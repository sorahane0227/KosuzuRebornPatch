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
    about = "《弹幕神乐 Reborn》简体中文离线补丁器（Android arm64-v8a）",
    long_about = "《弹幕神乐 Reborn》（com.dena.a12026801 2.1.0 / 2092，arm64-v8a）简体中文离线补丁器。\n在本地为原版 APK 注入中文字体、翻译包、运行时补丁模块与可选界面图标，并重新签名；\n不修改联网协议、登录流程、master tar、缓存或完整性校验逻辑，发布包不包含游戏 APK。",
    after_help = "退出码：0 成功；1 I/O 或内部错误；3 不支持的输入/版本；4 完整性校验失败；5 参数或格式无效；6 密钥错误。\n重要提示：首次打补丁会生成本机签名密钥，请立即用 `key export --out <文件>` 离线备份；\n后续覆盖安装或升级 patched APK 必须使用同一密钥。覆盖已有输出文件需显式加 --force。"
)]
struct Cli {
    /// 以单行 JSON 信封格式输出到标准输出（便于自动化调用；人类可读提示请勿加此参数）。
    #[arg(long, global = true)]
    json: bool,
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// 检查 APK 的清单、架构、原生库指纹、签名状态与可选适配器兼容性。
    Inspect {
        /// 待检查的原版 APK 路径。
        apk: PathBuf,
        /// 可选：用于兼容性比对的版本适配器 JSON 文件。
        #[arg(long)]
        adapter: Option<PathBuf>,
    },
    /// 检查工具、可选补丁包与可选签名密钥的健康状态。
    Doctor {
        /// 可选：检查补丁包目录。
        #[arg(long)]
        bundle: Option<PathBuf>,
        /// 可选：检查签名密钥文件（缺省检查本机默认密钥）。
        #[arg(long)]
        key: Option<PathBuf>,
    },
    /// 将已校验的补丁包应用到原版 APK 并在本地重新签名。
    Patch {
        /// 原版 APK 路径（不会修改该文件）。
        apk: PathBuf,
        /// 输出 patched APK 路径（必须不同于输入 APK）。
        #[arg(short, long)]
        output: PathBuf,
        /// 补丁包目录（可用 `bundle verify` 预先校验）。
        #[arg(long)]
        bundle: PathBuf,
        /// 签名密钥文件（缺省使用本机默认密钥；不存在时自动生成，请及时备份）。
        #[arg(long)]
        key: Option<PathBuf>,
        /// 可选：启用非默认附加功能，可重复指定。目前支持：high-fps（可选高帧率严格模式：全局锁定 120 fps）。
        #[arg(long = "feature", value_name = "FEATURE")]
        feature: Vec<String>,
        /// 允许覆盖已存在的输出文件（覆盖安装前请确认已备份密钥）。
        #[arg(long)]
        force: bool,
    },
    /// 校验 patched APK 的签名、内嵌补丁包与注入结果。
    Verify {
        /// 待校验的 patched APK 路径。
        apk: PathBuf,
        /// 可选：同时要求内嵌补丁包与此补丁包目录完全一致。
        #[arg(long)]
        bundle: Option<PathBuf>,
    },
    /// 管理本机签名密钥：查看、生成、导出、导入或轮换。
    Key {
        #[command(subcommand)]
        command: KeyCommands,
    },
    /// 创建或校验补丁包目录。
    Bundle {
        #[command(subcommand)]
        command: BundleCommands,
    },
    /// 导出脱敏诊断 JSON 文件（不包含密钥、原文或绝对敏感路径）。
    ExportLogs {
        /// 诊断 JSON 输出路径。
        #[arg(long)]
        out: PathBuf,
        /// 可选：待检查的原版 APK 路径。
        #[arg(long)]
        input: Option<PathBuf>,
        /// 可选：配合 --input 使用的适配器 JSON。
        #[arg(long)]
        adapter: Option<PathBuf>,
        /// 可选：待检查的补丁包目录。
        #[arg(long)]
        bundle: Option<PathBuf>,
        /// 允许覆盖已存在的诊断文件。
        #[arg(long)]
        force: bool,
    },
}

#[derive(Subcommand)]
enum KeyCommands {
    /// 显示当前密钥的 ID、路径与算法。
    Show {
        /// 密钥文件路径（缺省为本机默认密钥）。
        #[arg(long)]
        key: Option<PathBuf>,
    },
    /// 生成新的本机签名密钥（权限 0600）；请立即备份。
    Generate {
        /// 密钥文件路径（缺省为本机默认密钥）。
        #[arg(long)]
        key: Option<PathBuf>,
        /// 允许覆盖已存在的密钥文件（旧密钥将无法找回）。
        #[arg(long)]
        force: bool,
    },
    /// 将签名密钥导出为备份文件（权限 0600；请妥善离线保管）。
    Export {
        /// 导出备份文件路径。
        #[arg(long)]
        out: PathBuf,
        /// 要导出的密钥文件路径（缺省为本机默认密钥）。
        #[arg(long)]
        key: Option<PathBuf>,
        /// 允许覆盖已存在的导出文件。
        #[arg(long)]
        force: bool,
    },
    /// 从备份文件导入签名密钥。
    Import {
        /// 备份文件路径。
        #[arg(long)]
        input: PathBuf,
        /// 导入到的密钥文件路径（缺省为本机默认密钥）。
        #[arg(long)]
        key: Option<PathBuf>,
        /// 允许覆盖已存在的本机密钥（请先备份旧密钥）。
        #[arg(long)]
        force: bool,
    },
    /// 生成新密钥并轮换本机密钥，同时把旧密钥导出到备份文件。
    Rotate {
        /// 本机密钥文件路径（缺省为本机默认密钥）。
        #[arg(long)]
        key: Option<PathBuf>,
        /// 旧密钥备份输出路径（缺省为密钥路径加时间戳后缀）。
        #[arg(long)]
        backup: Option<PathBuf>,
        /// 允许覆盖已存在的备份文件。
        #[arg(long)]
        force: bool,
    },
}

#[derive(Subcommand)]
enum BundleCommands {
    /// 从组件与翻译载荷构建补丁包目录（含清单和 SHA-256 校验）。
    Create {
        /// 版本适配器 JSON。
        #[arg(long)]
        adapter: PathBuf,
        /// 原生补丁模块 libkosuzu_patch.so。
        #[arg(long)]
        module: PathBuf,
        /// 包装器 libmain.so。
        #[arg(long)]
        wrapper: PathBuf,
        /// KZTP 翻译载荷 kosuzu_zh_hans.bin。
        #[arg(long)]
        translation: PathBuf,
        /// 本地化字体 bundles 文件 common.xab。
        #[arg(long)]
        font: PathBuf,
        /// 可选：已本地化界面图标包 assets/layout/c_ui/img.xab（UnityFS）。
        #[arg(long)]
        ui_c_ui_image: Option<PathBuf>,
        /// 可选：已本地化界面图标包 assets/layout/hako/img.xab（UnityFS）。
        #[arg(long)]
        ui_hako_image: Option<PathBuf>,
        /// 可选：已本地化界面图标包 assets/layout/m_ep/img.xab（UnityFS）。
        #[arg(long)]
        ui_m_ep_image: Option<PathBuf>,
        /// 可选：已本地化界面图标包 assets/layout/m_event/img.xab（UnityFS）。
        #[arg(long = "ui-m-event-image")]
        ui_m_event_image: Option<PathBuf>,
        /// 可选：已本地化界面图标包 assets/layout/m_cloud/img.xab（UnityFS）。
        #[arg(long = "ui-m-cloud-image")]
        ui_m_cloud_image: Option<PathBuf>,
        /// 可选：已本地化字体包 assets/font/matissevpro.xab（UnityFS）。
        #[arg(long = "font-matissevpro")]
        font_matissevpro: Option<PathBuf>,
        /// 可选：已本地化字体包 assets/font/tsukuminpr6nb.xab（UnityFS）。
        #[arg(long = "font-tsukuminpr6nb")]
        font_tsukuminpr6nb: Option<PathBuf>,
        /// 补丁包输出目录。
        #[arg(long)]
        out: PathBuf,
        /// 可选：补丁包 ID（缺省由适配器推导）。
        #[arg(long)]
        bundle_id: Option<String>,
        /// 补丁包版本号。
        #[arg(long = "bundle-version", default_value = "0.1.0")]
        version: String,
        /// 允许覆盖已存在的输出目录。
        #[arg(long)]
        force: bool,
    },
    /// 校验补丁包目录的清单、组件哈希与翻译载荷。
    Verify {
        /// 补丁包目录。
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
        Commands::Patch { apk, output, bundle, key, feature, force } => {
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
            let output_data = patch_apk_bytes(&original, &loaded_bundle, &material, feature)?;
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
            BundleCommands::Create { adapter, module, wrapper, translation, font, ui_c_ui_image, ui_hako_image, ui_m_ep_image, ui_m_event_image, ui_m_cloud_image, font_matissevpro, font_tsukuminpr6nb, out, bundle_id, version, force } => {
                let req = BundleCreateRequest {
                    adapter: adapter.clone(),
                    module: module.clone(),
                    wrapper: wrapper.clone(),
                    translation: translation.clone(),
                    font: font.clone(),
                    ui_c_ui_image: ui_c_ui_image.clone(),
                    ui_hako_image: ui_hako_image.clone(),
                    ui_m_ep_image: ui_m_ep_image.clone(),
                    ui_m_event_image: ui_m_event_image.clone(),
                    ui_m_cloud_image: ui_m_cloud_image.clone(),
                    font_matissevpro: font_matissevpro.clone(),
                    font_tsukuminpr6nb: font_tsukuminpr6nb.clone(),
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

fn feature_display_names(value: &Value) -> String {
    let Some(items) = value.as_array() else {
        return "无".to_string();
    };
    let mut names = Vec::new();
    for item in items {
        if let Some(name) = item.as_str() {
            names.push(match name {
                "high-fps" => "高帧率严格模式（high-fps，全局 120 fps）",
                other => other,
            });
        }
    }
    if names.is_empty() {
        "无".to_string()
    } else {
        names.join("、")
    }
}

fn print_human(command: &str, result: &Value) {
    match command {
        "patch" => {
            println!(
                "已生成 patched APK：{}\nSHA-256：{}\n应用名称：{}\n可选功能：{}\n大小：{}\n密钥 ID：{}\n校验通过：true\n提示：请立即离线备份签名密钥（key export --out <文件>）；后续覆盖安装或升级 patched APK 必须使用同一密钥。",
                result["output"].as_str().unwrap_or("?"),
                result["output_sha256"].as_str().unwrap_or("?"),
                result["verification"]["app_label"].as_str().unwrap_or("（未设置）"),
                feature_display_names(&result["verification"]["features"]),
                result["output_size"].as_u64().unwrap_or(0),
                result["key_id"].as_str().unwrap_or("?"),
            );
        }
        "verify" => {
            println!(
                "已校验 patched APK：{}\nSHA-256：{}\n应用名称：{}\n可选功能：{}\n补丁包：{} {}\n签名：v1={} v2={} v3={}",
                result["valid"].as_bool().unwrap_or(false),
                result["apk_sha256"].as_str().unwrap_or("?"),
                result["app_label"].as_str().unwrap_or("（未设置）"),
                feature_display_names(&result["features"]),
                result["bundle"]["bundle_id"].as_str().unwrap_or("?"),
                result["bundle"]["version"].as_str().unwrap_or("?"),
                result["signatures"]["v1"].as_bool().unwrap_or(false),
                result["signatures"]["v2"].as_bool().unwrap_or(false),
                result["signatures"]["v3"].as_bool().unwrap_or(false),
            );
        }
        "key show" | "key generate" | "key import" => {
            println!(
                "密钥 ID：{}\n路径：{}\n算法：{}",
                result["key_id"].as_str().unwrap_or("?"),
                result["path"].as_str().unwrap_or("?"),
                result["algorithm"].as_str().unwrap_or("?"),
            );
            if command == "key generate" || command == "key import" {
                println!("提示：请立即离线备份签名密钥（key export --out <文件>），并妥善保管。");
            }
        }
        "key export" => {
            println!(
                "已导出密钥 {} 到 {}\n提示：备份文件包含私钥，请离线妥善保管，切勿泄露。",
                result["key_id"].as_str().unwrap_or("?"),
                result["out"].as_str().unwrap_or("?"),
            );
        }
        "key rotate" => {
            println!(
                "已轮换密钥：{} -> {}\n旧密钥备份：{}\n提示：旧密钥已保留用于旧 patched APK；后续新 patched APK 请统一使用新密钥。",
                result["old_key_id"].as_str().unwrap_or("?"),
                result["new_key"]["key_id"].as_str().unwrap_or("?"),
                result["backup"].as_str().unwrap_or("?"),
            );
        }
        "bundle create" => {
            println!(
                "已创建补丁包 {} {}，位置：{}\n适配器：{} 文件数：{}",
                result["bundle"]["bundle_id"].as_str().unwrap_or("?"),
                result["bundle"]["version"].as_str().unwrap_or("?"),
                result["out"].as_str().unwrap_or("?"),
                result["bundle"]["adapter_id"].as_str().unwrap_or("?"),
                result["bundle"]["file_count"].as_u64().unwrap_or(0),
            );
        }
        "bundle verify" => {
            println!(
                "补丁包有效：{} {}\n目录：{}\n条目总数：{} 模板：{} 受保护词：{}",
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
                "已写入诊断日志：{}",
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

fn error_hint(err: &PatchError) -> &'static str {
    match err.code() {
        "key_error" => "请检查签名密钥文件与备份文件：路径是否存在、权限是否为 0600、内容是否完整。首次使用可运行 `key generate`；备份请用 `key export --out <文件>`。切勿丢失密钥，否则已安装的 patched 版本可能无法覆盖升级。",
        "invalid_input" => {
            if err.message.contains("already exists") {
                "目标文件或目录已存在。确认覆盖请加 --force；覆盖前请确认已备份原密钥和原始 APK。"
            } else {
                "请检查命令参数与文件路径（可用 `kosuzu-reborn-patch <命令> --help` 查看说明）；错误详情见上行。"
            }
        }
        "unsupported_target" => "该 APK、版本或架构不受当前适配器支持。本工具面向 com.dena.a12026801 2.1.0 (2092) arm64-v8a 原版 APK；请确认输入文件未被修改过。",
        "integrity_failure" => "文件完整性校验失败：可能下载损坏、补丁包被篡改或签名不匹配。请重新获取原始 APK 或重建补丁包，不要使用来源不明的文件。",
        "io_error" => "请检查文件或目录是否存在、读写权限是否足够以及磁盘剩余空间。",
        "internal_error" => "发生内部错误。可运行 `export-logs` 导出脱敏诊断 JSON 后反馈。",
        _ => "",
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
                eprintln!("错误 [{}]（退出码 {}）：{}", err.code(), err.exit_code(), err.message);
                let hint = error_hint(&err);
                if !hint.is_empty() {
                    eprintln!("提示：{}", hint);
                }
            }
            std::process::exit(err.exit_code());
        }
    }
}
