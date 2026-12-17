#!/bin/bash
#
# Pull recovery decryption vendor blobs (and optionally kernel/dtb/dtbo) from LineageOS.
# Downloads and extracts everything into a temporary staging directory first,
# and only replaces files in the repository once all validations succeed.
#
# Usage:
#   ./extract-files.sh                       # default lineage-23.2 + latest official build
#   ./extract-files.sh lineage-24.0          # LOS 24 vendor blobs + latest official build
#   ./extract-files.sh lineage-24.0 /path/recovery.img   # use a specific recovery.img
#
set -euo pipefail

BRANCH="${1:-lineage-23.2}"
RECOVERY_IMG="${2:-}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$HERE/recovery/root"
RAW="https://raw.githubusercontent.com/TheMuppets/proprietary_vendor_xiaomi_sm6150-common/$BRANCH/proprietary"

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

BINS=(
    vendor/bin/hw/android.hardware.keymaster@4.1-service-qti
    vendor/bin/hw/android.hardware.gatekeeper@1.0-service-qti
    vendor/bin/qseecomd
)

LIBS=(
    vendor/lib64/hw/android.hardware.gatekeeper@1.0-impl-qti.so
    vendor/lib64/libGPreqcancel.so
    vendor/lib64/libGPreqcancel_svc.so
    vendor/lib64/libQSEEComAPI.so
    vendor/lib64/libdiag.so
    vendor/lib64/libdrmfs.so
    vendor/lib64/libdrmtime.so
    vendor/lib64/libkeymasterdeviceutils.so
    vendor/lib64/libkeymasterutils.so
    vendor/lib64/libqcbor.so
    vendor/lib64/libqisl.so
    vendor/lib64/libqtikeymaster4.so
    vendor/lib64/librpmb.so
    vendor/lib64/libssd.so
    vendor/lib64/libtime_genoff.so
)

fetch() {
    local src="$1" dst="$2"
    mkdir -p "$(dirname "$dst")"
    curl -sfL "$RAW/$src" -o "$dst" || { echo "Download failed: $src ($BRANCH)"; exit 1; }
    [ -s "$dst" ] || { echo "Empty file downloaded: $src"; exit 1; }
    echo "  $src"
}

echo "== Staging vendor blobs from TheMuppets $BRANCH"
for b in "${BINS[@]}"; do
    fetch "$b" "$STAGE/root/system/bin/$(basename "$b")"
    chmod 0755 "$STAGE/root/system/bin/$(basename "$b")"
done
for l in "${LIBS[@]}"; do
    fetch "$l" "$STAGE/root/$l"
done

# ---- Kernel / DTB / DTBO ----
VER="${BRANCH#lineage-}"
UPDATE_KERNEL=1
if [ -z "$RECOVERY_IMG" ]; then
    echo "== Querying LineageOS API for davinci $VER latest recovery.img"
    META="$(curl -sf https://download.lineageos.org/api/v2/devices/davinci/builds | python3 -c "
import json, sys
for b in json.load(sys.stdin):
    if b['version'] == '$VER':
        for f in b['files']:
            if f['filename'] == 'recovery.img':
                print(f['url'], f.get('sha256', ''))
                sys.exit(0)
" || true)"
    URL="${META%% *}"
    EXPECTED_SHA="${META#* }"
    if [ "$EXPECTED_SHA" = "$URL" ]; then
        EXPECTED_SHA=""
    fi
    if [ -z "$URL" ]; then
        echo "No official LOS $VER build found; vendor blobs will be updated and prebuilt kernel kept unchanged."
        UPDATE_KERNEL=0
    else
        RECOVERY_IMG="$STAGE/recovery.img"
        curl -sfL "$URL" -o "$RECOVERY_IMG"
        echo "  $URL"
        if [ -n "$EXPECTED_SHA" ]; then
            echo "$EXPECTED_SHA  $RECOVERY_IMG" | sha256sum -c -
        fi
    fi
fi

if [ "$UPDATE_KERNEL" -eq 1 ]; then
    python3 -I - "$RECOVERY_IMG" "$STAGE/prebuilt" <<'EOF'
import os, struct, sys
img, out = sys.argv[1], sys.argv[2]
with open(img, 'rb') as f:
    d = f.read()
assert len(d) >= 4096 and d[:8] == b'ANDROID!', 'not a boot image'
ks, _, rs, _, ss, _, _, ps, hv, _ = struct.unpack_from('<10I', d, 8)
assert hv == 2 and ps == 4096, f'expected header v2/4096, got v{hv}/{ps}'
rdo_size, rdo_off = struct.unpack_from('<IQ', d, 1632)
dtb_size, = struct.unpack_from('<I', d, 1648)
assert ks > 0 and rdo_size > 0 and dtb_size > 0, 'missing section in header'
pg = lambda n: ((n + ps - 1) // ps) * ps
k_off = ps
r_off = k_off + pg(ks)
s_off = r_off + pg(rs)
calc_rdo_off = s_off + pg(ss)
dtb_off = calc_rdo_off + pg(rdo_size)
assert rdo_off in (0, calc_rdo_off), f'dtbo offset mismatch: {rdo_off} != {calc_rdo_off}'
assert dtb_off + dtb_size <= len(d), 'section exceeds image size'
kernel = d[k_off:k_off + ks]
rdtbo = d[calc_rdo_off:calc_rdo_off + rdo_size]
dtb = d[dtb_off:dtb_off + dtb_size]
assert kernel[:2] == b'\x1f\x8b', 'kernel is not gzip'
assert rdtbo[:4] == b'\xd7\xb7\xab\x1e' and rdo_size < 4 * 1024 * 1024, 'invalid recovery dtbo'
assert dtb[:4] == b'\xd0\x0d\xfe\xed', 'invalid dtb'
os.makedirs(os.path.join(out, 'dtb'), exist_ok=True)
with open(os.path.join(out, 'Image.gz'), 'wb') as f:
    f.write(kernel)
with open(os.path.join(out, 'dtbo.img'), 'wb') as f:
    f.write(rdtbo)
with open(os.path.join(out, 'dtb', 'davinci.dtb'), 'wb') as f:
    f.write(dtb)
print(f'  staged kernel {ks} bytes, recovery_dtbo {rdo_size} bytes, dtb {dtb_size} bytes')
EOF
fi

echo "== Committing staged files into repository"
for b in "${BINS[@]}"; do
    bn="$(basename "$b")"
    mkdir -p "$ROOT/system/bin"
    mv -f "$STAGE/root/system/bin/$bn" "$ROOT/system/bin/$bn"
done
for l in "${LIBS[@]}"; do
    mkdir -p "$(dirname "$ROOT/$l")"
    mv -f "$STAGE/root/$l" "$ROOT/$l"
done
if [ "$UPDATE_KERNEL" -eq 1 ]; then
    mkdir -p "$HERE/prebuilt/dtb"
    mv -f "$STAGE/prebuilt/Image.gz" "$HERE/prebuilt/Image.gz"
    mv -f "$STAGE/prebuilt/dtbo.img" "$HERE/prebuilt/dtbo.img"
    mv -f "$STAGE/prebuilt/dtb/davinci.dtb" "$HERE/prebuilt/dtb/davinci.dtb"
    zcat "$HERE/prebuilt/Image.gz" | strings | grep -m1 "Linux version" || true
fi
echo "== Done"
