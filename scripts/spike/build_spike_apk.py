#!/usr/bin/env python3
"""Stage 1 spike APK builder: patches a user-provided original APK into a
re-signed test APK in _local/ only. Never commits/redistributes game bytes."""
import os, sys, zipfile, shutil, subprocess, struct, tempfile, stat

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STAGE = os.path.join(ROOT, '_local', 'stage1')
BUILD = os.path.join(STAGE, 'build')
SDK = os.path.expanduser('~/Library/Android/sdk')
BT = os.path.join(SDK, 'build-tools', '35.0.0')
ZIPALIGN = os.path.join(BT, 'zipalign')
APKSIGNER = os.path.join(BT, 'apksigner')

def patch_libmain_soname(data: bytes) -> bytes:
    old = b'libmain.so\x00'
    new = b'liborig.so\x00'
    assert len(old) == len(new)
    count = data.count(old)
    if count != 1:
        raise SystemExit(f'unexpected libmain SONAME occurrence count: {count}')
    return data.replace(old, new)

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('original_apk')
    ap.add_argument('--out', default=os.path.join(STAGE, 'patched.apk'))
    ap.add_argument('--common-xab', default=None, help='optional replacement assets/font/common.xab')
    ap.add_argument('--no-patch-so', action='store_true')
    args = ap.parse_args()

    patch_so = os.path.join(BUILD, 'libkosuzu_patch.so')
    wrapper_so = os.path.join(BUILD, 'libmain.so')
    if not args.no_patch_so and not os.path.exists(patch_so):
        raise SystemExit('missing build; run scripts/spike/build_native.sh')
    if not os.path.exists(wrapper_so):
        raise SystemExit('missing wrapper build')

    tmp_unsigned = args.out + '.unsigned.apk'
    tmp_aligned = args.out + '.aligned.apk'
    replaced = set()

    with zipfile.ZipFile(args.original_apk, 'r') as zin, zipfile.ZipFile(tmp_unsigned, 'w') as zout:
        names = zin.namelist()
        assert 'lib/arm64-v8a/libmain.so' in names
        for info in zin.infolist():
            name = info.filename
            if name.startswith('META-INF/') and (
                name.endswith('.SF') or name.endswith('.RSA') or name.endswith('.DSA')
                or name.endswith('.EC') or name.endswith('.MF')):
                continue  # drop old signing material
            data = None
            if name == 'lib/arm64-v8a/libmain.so':
                data = open(wrapper_so, 'rb').read(); replaced.add(name)
            elif name == 'lib/arm64-v8a/liborig.so' or name == 'lib/arm64-v8a/libkosuzu_patch.so':
                raise SystemExit('unexpected pre-existing ' + name)
            elif name == 'assets/font/common.xab' and args.common_xab:
                data = open(args.common_xab, 'rb').read(); replaced.add(name)
            if data is None:
                zout.writestr(info, zin.read(name))
            else:
                zi = zipfile.ZipInfo(name, date_time=info.date_time)
                zi.compress_type = zipfile.ZIP_DEFLATED if name.endswith('.so') else info.compress_type
                zi.external_attr = info.external_attr
                zout.writestr(zi, data)

        # Add original libmain (SONAME patched to liborig.so) and patch module.
        orig_main = patch_libmain_soname(zin.read('lib/arm64-v8a/libmain.so'))
        for name, data in [('lib/arm64-v8a/liborig.so', orig_main)] + (
            [] if args.no_patch_so else [('lib/arm64-v8a/libkosuzu_patch.so', open(patch_so, 'rb').read())]
        ):
            zi = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zout.writestr(zi, data)
            replaced.add(name)

    subprocess.run([ZIPALIGN, '-f', '-p', '4', tmp_unsigned, tmp_aligned], check=True)
    os.unlink(tmp_unsigned)
    tmp_signed = args.out + '.signed.apk'
    ks = os.path.join(STAGE, 'debug.keystore')
    if not os.path.exists(ks):
        subprocess.run(['keytool', '-genkeypair', '-v', '-keystore', ks, '-storepass', 'android',
                        '-alias', 'kosuzu_debug', '-keypass', 'android', '-keyalg', 'RSA',
                        '-keysize', '2048', '-validity', '10000', '-dname', 'CN=Kosuzu Spike Debug'],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([APKSIGNER, 'sign', '--ks', ks, '--ks-pass', 'pass:android',
                    '--key-pass', 'pass:android', '--ks-key-alias', 'kosuzu_debug',
                    '--v1-signing-enabled', 'true', '--v2-signing-enabled', 'true', '--v3-signing-enabled', 'true',
                    '--out', tmp_signed, tmp_aligned], check=True)
    os.unlink(tmp_aligned)
    os.replace(tmp_signed, args.out)
    print('built', args.out, os.path.getsize(args.out), 'replaced:', sorted(replaced))

if __name__ == '__main__':
    main()
