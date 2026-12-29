use crate::error::{PatchError, Result};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::{BTreeMap, HashSet};

pub const ADAPTER_SCHEMA: &str = "kosuzu.adapter.v1";
pub const REQUIRED_HOOKS: [&str; 4] = [
    "populate_string",
    "populate_stringbuilder",
    "populate_chararray",
    "getmessage_by_label",
];
pub const KNOWN_HOOKS: [&str; 7] = [
    "populate_string",
    "populate_stringbuilder",
    "populate_chararray",
    "getmessage_by_label",
    "set_command_list",
    "is_embedded_bundle",
    "set_target_frame_rate",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct GameIdentity {
    pub package: String,
    pub version_code: u64,
    pub version_name: String,
    pub min_sdk: u32,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ApkIdentity {
    pub sha256: String,
    pub size: u64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct LibraryIdentity {
    pub sha256: String,
    pub size: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub build_id: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct HookMetadata {
    pub assembly: String,
    pub namespace: String,
    #[serde(rename = "type")]
    pub type_name: String,
    pub method: String,
    pub params: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Hook {
    pub id: String,
    pub enabled: bool,
    pub rva: String,
    pub prologue: Vec<String>,
    pub metadata: HookMetadata,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Adapter {
    pub schema: String,
    pub adapter_id: String,
    pub platform: String,
    pub abi: String,
    pub module_abi: u32,
    pub translation_abi: u32,
    pub font_profile: String,
    pub game: GameIdentity,
    pub apk: ApkIdentity,
    pub libraries: BTreeMap<String, LibraryIdentity>,
    pub anchors: BTreeMap<String, String>,
    pub hooks: Vec<Hook>,
}

fn err(msg: impl Into<String>) -> PatchError { PatchError::invalid(msg) }

fn require_str<'a>(obj: &'a serde_json::Map<String, Value>, key: &str, where_: &str) -> Result<&'a str> {
    match obj.get(key) {
        Some(Value::String(s)) if !s.is_empty() => Ok(s),
        _ => Err(err(format!("{}.{}: expected non-empty string", where_, key))),
    }
}

fn require_u64(obj: &serde_json::Map<String, Value>, key: &str, where_: &str, minimum: u64) -> Result<u64> {
    match obj.get(key) {
        Some(Value::Number(n)) if !n.is_f64() => {
            let v = n.as_u64().ok_or_else(|| err(format!("{}.{}: expected unsigned integer", where_, key)))?;
            if v < minimum { return Err(err(format!("{}.{}: must be >= {}", where_, key, minimum))); }
            Ok(v)
        }
        _ => Err(err(format!("{}.{}: expected integer >= {}", where_, key, minimum))),
    }
}

fn exact_hex(s: &str, len: usize) -> bool {
    s.len() == len && s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn parse_u32_value(v: &Value, what: &str) -> Result<u32> {
    match v {
        Value::Number(n) if !n.is_f64() => {
            let x = n.as_u64().ok_or_else(|| err(format!("{}: expected unsigned integer", what)))?;
            if x > u32::MAX as u64 { return Err(err(format!("{}: out of 32-bit range", what))); }
            Ok(x as u32)
        }
        Value::String(s) if s.len() > 2 && (s.starts_with("0x") || s.starts_with("0X")) => {
            let x = u32::from_str_radix(&s[2..], 16).map_err(|_| err(format!("{}: invalid hex value", what)))?;
            Ok(x)
        }
        _ => Err(err(format!("{}: expected integer or 0x-hex string", what))),
    }
}

fn parse_hex32_word(s: &str, what: &str) -> Result<u32> {
    let t = s.strip_prefix("0x").or_else(|| s.strip_prefix("0X")).unwrap_or(s);
    if t.is_empty() || t.len() > 8 || !t.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err(err(format!("{}: expected 32-bit hex string", what)));
    }
    u32::from_str_radix(t, 16).map_err(|_| err(format!("{}: invalid hex word", what)))
}

impl Adapter {
    pub fn parse_value(value: &Value) -> Result<Self> {
        let root = value.as_object().ok_or_else(|| err("adapter root must be an object"))?;
        if require_str(root, "schema", "adapter")? != ADAPTER_SCHEMA {
            return Err(err(format!("schema must be {:?}", ADAPTER_SCHEMA)));
        }
        let adapter_id = require_str(root, "adapter_id", "adapter")?;
        if require_str(root, "platform", "adapter")? != "android" { return Err(err("platform must be 'android'")); }
        if require_str(root, "abi", "adapter")? != "arm64-v8a" { return Err(err("abi must be 'arm64-v8a'")); }
        if require_u64(root, "module_abi", "adapter", 1)? != 1 { return Err(err("module_abi must be 1")); }
        if require_u64(root, "translation_abi", "adapter", 1)? != 1 { return Err(err("translation_abi must be 1")); }
        let font_profile = require_str(root, "font_profile", "adapter")?;

        let game_obj = root.get("game").and_then(|v| v.as_object()).ok_or_else(|| err("game must be an object"))?;
        let game = GameIdentity {
            package: require_str(game_obj, "package", "game")?.to_string(),
            version_code: require_u64(game_obj, "version_code", "game", 1)?,
            version_name: require_str(game_obj, "version_name", "game")?.to_string(),
            min_sdk: u32::try_from(require_u64(game_obj, "min_sdk", "game", 1)?)
                .map_err(|_| err("game.min_sdk: out of range"))?,
        };
        let apk_obj = root.get("apk").and_then(|v| v.as_object()).ok_or_else(|| err("apk must be an object"))?;
        let apk_sha = require_str(apk_obj, "sha256", "apk")?;
        if !exact_hex(apk_sha, 64) { return Err(err("apk.sha256: invalid format")); }
        let apk = ApkIdentity {
            sha256: apk_sha.to_string(),
            size: require_u64(apk_obj, "size", "apk", 1)?,
        };
        let libs_obj = root.get("libraries").and_then(|v| v.as_object()).ok_or_else(|| err("libraries must be an object"))?;
        let mut libraries = BTreeMap::new();
        for name in ["libil2cpp.so", "libunity.so", "libmain.so"] {
            let lib = libs_obj.get(name).and_then(|v| v.as_object()).ok_or_else(|| err(format!("libraries.{}: expected object", name)))?;
            let sha = require_str(lib, "sha256", &format!("libraries.{}", name))?;
            if !exact_hex(sha, 64) { return Err(err(format!("libraries.{}.sha256: invalid format", name))); }
            let size = require_u64(lib, "size", &format!("libraries.{}", name), 1)?;
            let build_id = if name == "libil2cpp.so" || name == "libunity.so" {
                let b = require_str(lib, "build_id", &format!("libraries.{}", name))?;
                if !exact_hex(b, 40) { return Err(err(format!("libraries.{}.build_id: invalid format", name))); }
                Some(b.to_string())
            } else if let Some(Value::String(b)) = lib.get("build_id") {
                if !exact_hex(b, 40) { return Err(err(format!("libraries.{}.build_id: invalid format", name))); }
                Some(b.clone())
            } else {
                None
            };
            libraries.insert(name.to_string(), LibraryIdentity { sha256: sha.to_string(), size, build_id });
        }
        let anchors_obj = root.get("anchors").and_then(|v| v.as_object()).ok_or_else(|| err("anchors must be an object"))?;
        if anchors_obj.len() != 1 || !anchors_obj.contains_key("il2cpp_string_new_utf16") {
            return Err(err("anchors currently supports only il2cpp_string_new_utf16"));
        }
        let anchor_val = parse_u32_value(&anchors_obj["il2cpp_string_new_utf16"], "anchors.il2cpp_string_new_utf16")?;
        let mut anchors = BTreeMap::new();
        anchors.insert("il2cpp_string_new_utf16".to_string(), format!("0x{:x}", anchor_val));

        let hooks_val = root.get("hooks").and_then(|v| v.as_array()).ok_or_else(|| err("hooks must be a non-empty array"))?;
        if hooks_val.is_empty() { return Err(err("hooks must be a non-empty array")); }
        let mut hooks = Vec::new();
        let mut seen_ids = HashSet::new();
        let mut seen_rvas = HashSet::new();
        for (i, hv) in hooks_val.iter().enumerate() {
            let where_ = format!("hooks[{}]", i);
            let hobj = hv.as_object().ok_or_else(|| err(format!("{}: expected object", where_)))?;
            let id = require_str(hobj, "id", &where_)?.to_string();
            if !KNOWN_HOOKS.contains(&id.as_str()) { return Err(err(format!("{}.id: unknown hook id {:?}", where_, id))); }
            if !seen_ids.insert(id.clone()) { return Err(err(format!("{}.id: duplicate hook id {:?}", where_, id))); }
            let enabled = hobj.get("enabled").and_then(|v| v.as_bool())
                .ok_or_else(|| err(format!("{}.enabled: expected boolean", where_)))?;
            let rva = parse_u32_value(hobj.get("rva").unwrap_or(&Value::Null), &format!("{}.rva", where_))?;
            if rva & 3 != 0 { return Err(err(format!("{}.rva: must be 4-byte aligned", where_))); }
            if !seen_rvas.insert(rva) { return Err(err(format!("{}.rva: duplicate RVA", where_))); }
            let prologue_vals = hobj.get("prologue").and_then(|v| v.as_array()).ok_or_else(|| err(format!("{}.prologue: expected 4 instruction words", where_)))?;
            if prologue_vals.len() != 4 { return Err(err(format!("{}.prologue: expected 4 instruction words", where_))); }
            let mut prologue = Vec::with_capacity(4);
            for (wi, pv) in prologue_vals.iter().enumerate() {
                let s = pv.as_str().ok_or_else(|| err(format!("{}.prologue[{}]: expected hex string", where_, wi)))?;
                let w = parse_hex32_word(s, &format!("{}.prologue[{}]", where_, wi))?;
                prologue.push(format!("0x{:08x}", w));
            }
            let meta = hobj.get("metadata").and_then(|v| v.as_object()).ok_or_else(|| err(format!("{}.metadata: expected object", where_)))?;
            let metadata = HookMetadata {
                assembly: require_str(meta, "assembly", &format!("{}.metadata", where_))?.to_string(),
                namespace: require_str(meta, "namespace", &format!("{}.metadata", where_))?.to_string(),
                type_name: require_str(meta, "type", &format!("{}.metadata", where_))?.to_string(),
                method: require_str(meta, "method", &format!("{}.metadata", where_))?.to_string(),
                params: meta.get("params").and_then(|v| v.as_array())
                    .ok_or_else(|| err(format!("{}.metadata.params: expected string array", where_)))?
                    .iter().map(|p| p.as_str().filter(|s| !s.is_empty()).map(|s| s.to_string())
                        .ok_or_else(|| err(format!("{}.metadata.params: expected string array", where_)))).collect::<Result<Vec<_>>>()?,
            };
            hooks.push(Hook { id, enabled, rva: format!("0x{:x}", rva), prologue, metadata });
        }
        let missing: Vec<&str> = REQUIRED_HOOKS.iter().copied().filter(|id| !seen_ids.contains(*id)).collect();
        if !missing.is_empty() { return Err(err(format!("missing required hooks: {}", missing.join(", ")))); }
        if !hooks.iter().any(|h| h.enabled) { return Err(err("at least one hook must be enabled")); }
        Ok(Self {
            schema: ADAPTER_SCHEMA.to_string(),
            adapter_id: adapter_id.to_string(),
            platform: "android".to_string(),
            abi: "arm64-v8a".to_string(),
            module_abi: 1,
            translation_abi: 1,
            font_profile: font_profile.to_string(),
            game, apk, libraries, anchors, hooks,
        })
    }

    pub fn parse_str(text: &str) -> Result<Self> {
        let value: Value = serde_json::from_str(text).map_err(|e| err(format!("adapter JSON parse error: {}", e)))?;
        Self::parse_value(&value)
    }

    pub fn anchor_rva(&self) -> u32 {
        let s = &self.anchors["il2cpp_string_new_utf16"];
        u32::from_str_radix(s.trim_start_matches("0x"), 16).unwrap_or(0)
    }

    pub fn hook_rva(hook: &Hook) -> u32 {
        u32::from_str_radix(hook.rva.trim_start_matches("0x"), 16).unwrap_or(0)
    }

    pub fn hook_prologue_words(hook: &Hook) -> [u32; 4] {
        let mut out = [0u32; 4];
        for (i, s) in hook.prologue.iter().enumerate() {
            out[i] = parse_hex32_word(s, "prologue").unwrap_or(0);
        }
        out
    }

    pub fn hook(&self, id: &str) -> Option<&Hook> {
        self.hooks.iter().find(|h| h.id == id)
    }
}
