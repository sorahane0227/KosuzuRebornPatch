#!/usr/bin/env bash
# Dev-only helper for the Android emulator: preserve the game's guest account,
# downloaded master data and Android Keystore keys across APK rebuilds/installs.
#
# Requires an emulator image with adb root (e.g. Google APIs userdebug AVD).
# Backups are written under _local/dev_backups/ (gitignored) and contain the
# user's game data and Android Keystore database; never commit or distribute
# them. Keystore blobs are bound to this emulator/device instance, so a backup
# is only intended for restoring on the same AVD.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Never let a connected physical phone become the default target.
export ANDROID_SERIAL="${ANDROID_SERIAL:-emulator-5554}"
ADB="${ADB:-adb}"
PKG="com.dena.a12026801"
DATA="/data/data/$PKG"
DE="/data/user_de/0/$PKG"
EXT="/data/media/0/Android/data/$PKG"
KEYSTORE_DB="/data/misc/keystore/persistent.sqlite"
BACKUP_DIR="$ROOT/_local/dev_backups"
TMP_REMOTE="/data/local/tmp/kosuzu_game_data.tar"

die() { echo "error: $*" >&2; exit 1; }

ensure_root() {
  local uid
  uid="$("$ADB" shell id -u 2>/dev/null | tr -d '\r')"
  if [[ "$uid" != "0" ]]; then
    "$ADB" root >/dev/null
    sleep 1
    "$ADB" wait-for-device
  fi
}

keystore_started() {
  local i
  for i in $(seq 1 40); do
    [[ "$("$ADB" shell getprop init.svc.keystore2 2>/dev/null | tr -d '\r')" == "running" ]] && return 0
    sleep 0.25
  done
  return 1
}

migrate_keystore() {
  local old_uid="$1" new_uid="$2" old_db="$3"
  local tmp_cur tmp_out svc_was
  tmp_cur="$(mktemp "${BACKUP_DIR}/.ks-cur.XXXXXX")"
  tmp_out="$(mktemp "${BACKUP_DIR}/.ks-out.XXXXXX")"
  svc_was="$("$ADB" shell getprop init.svc.keystore2 2>/dev/null | tr -d '\r')"
  "$ADB" pull "$KEYSTORE_DB" "$tmp_cur" >/dev/null
  if ! python3 "$SCRIPT_DIR/keystore_migrate.py" \
      "$old_db" "$tmp_cur" "$tmp_out" "$old_uid" "$new_uid"; then
    rm -f "$tmp_cur" "$tmp_out"
    die "keystore migration failed; package data restored but game may not start"
  fi
  if [[ "$svc_was" == "running" ]]; then
    "$ADB" shell setprop ctl.stop keystore2
    local i
    for i in $(seq 1 40); do
      [[ "$("$ADB" shell getprop init.svc.keystore2 2>/dev/null | tr -d '\r')" != "running" ]] && break
      sleep 0.25
    done
    if [[ "$("$ADB" shell getprop init.svc.keystore2 2>/dev/null | tr -d '\r')" == "running" ]]; then
      rm -f "$tmp_cur" "$tmp_out"
      die "could not stop keystore2 for key migration"
    fi
  fi
  if ! "$ADB" push "$tmp_out" "$KEYSTORE_DB" >/dev/null; then
    [[ "$svc_was" == "running" ]] && "$ADB" shell setprop ctl.start keystore2
    rm -f "$tmp_cur" "$tmp_out"
    die "failed to push migrated keystore database"
  fi
  "$ADB" shell "chown keystore:keystore '$KEYSTORE_DB' && chmod 600 '$KEYSTORE_DB' && restorecon '$KEYSTORE_DB'" 2>/dev/null
  if [[ "$svc_was" == "running" ]]; then
    "$ADB" shell setprop ctl.start keystore2
    keystore_started || { rm -f "$tmp_cur" "$tmp_out"; die "keystore2 did not restart"; }
  fi
  rm -f "$tmp_cur" "$tmp_out"
}

usage() {
  cat <<EOF
Usage: $0 <command> [name]

Commands:
  backup [name]        Pull the game's internal + device-protected + external
                       data into _local/dev_backups/<name>.tar plus the Android
                       Keystore database and original UID files (same name).
                       Run only from a stable/idle screen (normally the title
                       screen), never during loading/downloading.
                       Default name: latest.
  restore [name]       Restore that backup into the currently installed package
                       BEFORE its first launch, fixing ownership/SELinux labels
                       for the new UID and migrating the game's Keystore keys
                       (lcxsdk_alias/key2) to the new UID.
  list                 List local backups.
  snapshot-save [name] Save a full AVD snapshot (requires the AVD emulator;
                       default: dev_ready).
  snapshot-list        List AVD snapshots.

Workflow: rebuild patched APK -> adb uninstall (if signature changed) ->
adb install -> restore <name> -> launch. Same-signature rebuilds can just use
\`adb install -r\` and skip backup/restore entirely. An AVD snapshot is the
fastest option when no package reinstall is needed.
EOF
}

cmd="${1:-}"
name="${2:-}"
[[ -n "$cmd" ]] || { usage; exit 1; }
shift $(( $# > 0 ? 1 : 0 ))

case "$cmd" in
  backup)
    name="${name:-latest}"
    ensure_root
    mkdir -p "$BACKUP_DIR"
    "$ADB" shell am force-stop "$PKG" >/dev/null 2>&1 || true
    sleep 1
    out="$BACKUP_DIR/$name.tar"
    keystore_out="$BACKUP_DIR/$name.keystore.sqlite"
    uid_out="$BACKUP_DIR/$name.uid"
    de_arg=""
    if "$ADB" shell "[ -d '$DE' ]" >/dev/null 2>&1; then
      de_arg="data/user_de/0/$PKG"
    fi
    old_uid="$("$ADB" shell stat -c %u "$DATA" | tr -d '\r')"
    # Stream the archive straight to the host: staging a 3 GB tar under
    # /data/local/tmp on the device exhausts the emulator's userdata partition
    # (tar: short write). `adb exec-out` keeps the stream binary-clean.
    rm -f "$out.part"
    if ! "$ADB" exec-out "tar -cf - -C / data/data/$PKG data/media/0/Android/data/$PKG $de_arg" > "$out.part"; then
      rm -f "$out.part"
      die "failed to stream backup tar from device"
    fi
    mv "$out.part" "$out"
    "$ADB" pull "$KEYSTORE_DB" "$keystore_out" >/dev/null
    printf '%s\n' "$old_uid" > "$uid_out"
    chmod 600 "$out" "$keystore_out" "$uid_out"
    echo "backup: $out ($(du -h "$out" | awk '{print $1}')) uid=$old_uid"
    echo "backup: $keystore_out (Android Keystore DB; sensitive, same AVD only)"
    ;;
  restore)
    name="${name:-latest}"
    in="$BACKUP_DIR/$name.tar"
    keystore_in="$BACKUP_DIR/$name.keystore.sqlite"
    uid_in="$BACKUP_DIR/$name.uid"
    [[ -f "$in" ]] || die "backup not found: $in"
    ensure_root
    "$ADB" shell "[ -d '$DATA' ]" || die "package not installed; install the APK first"
    "$ADB" shell am force-stop "$PKG" >/dev/null 2>&1 || true
    # Capture the fresh install's identities BEFORE extraction: the tar holds
    # the previous install's numeric owner/group and would overwrite them.
    uid="$("$ADB" shell stat -c %u "$DATA" | tr -d '\r')"
    cache_gid="$("$ADB" shell stat -c %g "$DATA/cache" | tr -d '\r')"
    extgid="$("$ADB" shell stat -c %g /data/media/0/Android/data | tr -d '\r')"
    "$ADB" push "$in" "$TMP_REMOTE" >/dev/null
    # Extract the data trees, then bind ownership to the freshly installed
    # package UID (which changes after uninstall/reinstall) and repair labels.
    "$ADB" shell "tar -xpf '$TMP_REMOTE' -C / --numeric-owner && rm -f '$TMP_REMOTE'"
    "$ADB" shell "chown -R $uid:$uid '$DATA'"
    for cache_subdir in cache code_cache; do
      if "$ADB" shell "[ -d '$DATA/$cache_subdir' ]" >/dev/null 2>&1; then
        "$ADB" shell "chown -R $uid:$cache_gid '$DATA/$cache_subdir'"
      fi
    done
    "$ADB" shell "restorecon -R '$DATA'" 2>/dev/null
    if "$ADB" shell "[ -d '$DE' ]" >/dev/null 2>&1; then
      "$ADB" shell "chown -R $uid:$uid '$DE'"
      for cache_subdir in cache code_cache; do
        if "$ADB" shell "[ -d '$DE/$cache_subdir' ]" >/dev/null 2>&1; then
          "$ADB" shell "chown -R $uid:$cache_gid '$DE/$cache_subdir'"
        fi
      done
      "$ADB" shell "restorecon -R '$DE'" 2>/dev/null
    fi
    "$ADB" shell "chown -R $uid:$extgid '$EXT' && restorecon -R '$EXT' && find '$EXT' -type d -print0 | xargs -0 chmod g+s"
    if [[ -f "$keystore_in" && -f "$uid_in" ]]; then
      old_uid="$(tr -d '[:space:]' < "$uid_in")"
      migrate_keystore "$old_uid" "$uid" "$keystore_in"
    else
      echo "warning: keystore backup/UID missing for '$name'; restored files but NOT Android Keystore keys." >&2
      echo "warning: launching may fail with 10017 (LCX_SDK_CORE_UNDEFINED_ERROR)." >&2
    fi
    echo "restored: $in -> uid=$uid cache_gid=$cache_gid extgid=$extgid"
    ;;
  list)
    mkdir -p "$BACKUP_DIR"
    ls -lh "$BACKUP_DIR" || true
    ;;
  snapshot-save)
    name="${name:-dev_ready}"
    "$ADB" emu avd snapshot save "$name"
    ;;
  snapshot-list)
    "$ADB" emu avd snapshot list
    ;;
  *)
    usage
    exit 1
    ;;
esac
