#!/usr/bin/env python3
"""Migrate an app's Android Keystore entries to a new app UID.

The game's LCX SDK stores encrypted data using Android Keystore keys
(`lcxsdk_alias`, `key2`) in the app's keystore namespace (the numeric UID).
Android deletes those keys on uninstall; reinstalling the APK assigns a new
UID, so restored app data cannot be decrypted until the old key entries are
moved to the new UID's namespace.

This helper is meant for the rooted emulator development workflow only. It
copies only entries belonging to `old_uid` into `new_uid` in the keystore
database, remapping IDs when needed. Run it while keystore2 is stopped and
restart keystore2 afterwards (scripts/dev/game_data.sh does this).

Usage:
    keystore_migrate.py OLD_DB NEW_DB OUT_DB OLD_UID NEW_UID

OLD_DB and NEW_DB are never modified; the result is written to OUT_DB.
"""

import os
import random
import sqlite3
import sys


def _exists(conn, table, col, value):
    return conn.execute(
        f"SELECT 1 FROM {table} WHERE {col} = ? LIMIT 1", (value,)
    ).fetchone() is not None


def _new_id(conn, table, col):
    rng = random.SystemRandom()
    while True:
        value = rng.randrange(1, 2**63 - 1)
        if not _exists(conn, table, col, value):
            return value


def _delete_namespace(conn, uid):
    keys = [r[0] for r in conn.execute(
        "SELECT id FROM keyentry WHERE namespace = ?", (uid,)
    ).fetchall()]
    for kid in keys:
        blobs = [r[0] for r in conn.execute(
            "SELECT id FROM blobentry WHERE keyentryid = ?", (kid,)
        ).fetchall()]
        for bid in blobs:
            conn.execute("DELETE FROM blobmetadata WHERE blobentryid = ?", (bid,))
            conn.execute("DELETE FROM blobentry WHERE id = ?", (bid,))
        conn.execute("DELETE FROM keyparameter WHERE keyentryid = ?", (kid,))
        conn.execute("DELETE FROM keymetadata WHERE keyentryid = ?", (kid,))
        conn.execute("DELETE FROM grant WHERE keyentryid = ?", (kid,))
        conn.execute("DELETE FROM keyentry WHERE id = ?", (kid,))


def migrate(old_db, new_db, out_db, old_uid, new_uid):
    if old_uid == new_uid:
        print("keystore: old and new UID are identical; nothing to migrate")
        with open(new_db, "rb") as src, open(out_db, "wb") as dst:
            dst.write(src.read())
        return

    # Work on a private copy of the current database so NEW_DB is untouched.
    if os.path.exists(out_db):
        os.unlink(out_db)
    with open(new_db, "rb") as src, open(out_db, "wb") as dst:
        dst.write(src.read())

    old = sqlite3.connect(f"file:{old_db}?mode=ro", uri=True)
    new = sqlite3.connect(out_db)
    old.row_factory = sqlite3.Row
    new.row_factory = sqlite3.Row
    try:
        old_keys = old.execute(
            "SELECT * FROM keyentry WHERE namespace = ?", (old_uid,)
        ).fetchall()
        if not old_keys:
            raise SystemExit(
                f"keystore: no key entries for UID {old_uid} in {old_db}"
            )
        old_ids = [r["id"] for r in old_keys]
        placeholders = ",".join("?" for _ in old_ids)

        _delete_namespace(new, new_uid)
        key_map = {}
        for row in old_keys:
            kid = row["id"]
            if _exists(new, "keyentry", "id", kid):
                kid = _new_id(new, "keyentry", "id")
            key_map[row["id"]] = kid
            new.execute(
                "INSERT INTO keyentry"
                " (id, key_type, domain, namespace, alias, state, km_uuid)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (kid, row["key_type"], row["domain"], new_uid,
                 row["alias"], row["state"], row["km_uuid"]),
            )

        for row in old.execute(
            f"SELECT * FROM blobentry WHERE keyentryid IN ({placeholders})",
            old_ids,
        ).fetchall():
            bid = row["id"]
            if _exists(new, "blobentry", "id", bid):
                bid = _new_id(new, "blobentry", "id")
            new.execute(
                "INSERT INTO blobentry"
                " (id, subcomponent_type, keyentryid, blob)"
                " VALUES (?, ?, ?, ?)",
                (bid, row["subcomponent_type"],
                 key_map[row["keyentryid"]], row["blob"]),
            )
            for meta in old.execute(
                "SELECT * FROM blobmetadata WHERE blobentryid = ?", (row["id"],)
            ).fetchall():
                mid = meta["id"]
                if _exists(new, "blobmetadata", "id", mid):
                    mid = _new_id(new, "blobmetadata", "id")
                new.execute(
                    "INSERT INTO blobmetadata (id, blobentryid, tag, data)"
                    " VALUES (?, ?, ?, ?)",
                    (mid, bid, meta["tag"], meta["data"]),
                )

        for row in old.execute(
            f"SELECT * FROM keyparameter WHERE keyentryid IN ({placeholders})",
            old_ids,
        ).fetchall():
            new.execute(
                "INSERT INTO keyparameter"
                " (keyentryid, tag, data, security_level)"
                " VALUES (?, ?, ?, ?)",
                (key_map[row["keyentryid"]], row["tag"], row["data"],
                 row["security_level"]),
            )

        for row in old.execute(
            f"SELECT * FROM keymetadata WHERE keyentryid IN ({placeholders})",
            old_ids,
        ).fetchall():
            new.execute(
                "INSERT INTO keymetadata (keyentryid, tag, data)"
                " VALUES (?, ?, ?)",
                (key_map[row["keyentryid"]], row["tag"], row["data"]),
            )

        for row in old.execute(
            f"SELECT * FROM grant WHERE keyentryid IN ({placeholders})",
            old_ids,
        ).fetchall():
            gid = row["id"]
            if _exists(new, "grant", "id", gid):
                gid = _new_id(new, "grant", "id")
            grantee = new_uid if row["grantee"] == old_uid else row["grantee"]
            new.execute(
                "INSERT INTO grant (id, grantee, keyentryid, access_vector)"
                " VALUES (?, ?, ?, ?)",
                (gid, grantee, key_map[row["keyentryid"]],
                 row["access_vector"]),
            )

        new.commit()
        integrity = new.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise SystemExit(f"keystore: integrity check failed: {integrity}")
        count = new.execute(
            "SELECT COUNT(*) FROM keyentry WHERE namespace = ?", (new_uid,)
        ).fetchone()[0]
        print(
            f"keystore: migrated {len(old_keys)} key(s) from UID {old_uid}"
            f" to UID {new_uid} (namespace now has {count} key(s))"
        )
    except Exception:
        new.close()
        if os.path.exists(out_db):
            os.unlink(out_db)
        raise
    finally:
        old.close()
        try:
            new.close()
        except Exception:
            pass


def main(argv):
    if len(argv) != 6:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    old_db, new_db, out_db = argv[1], argv[2], argv[3]
    try:
        old_uid = int(argv[4])
        new_uid = int(argv[5])
    except ValueError:
        print("old_uid and new_uid must be integers", file=sys.stderr)
        return 2
    migrate(old_db, new_db, out_db, old_uid, new_uid)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
