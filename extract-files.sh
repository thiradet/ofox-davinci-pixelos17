#!/bin/bash
#
# Pull recovery decryption vendor blobs (and optionally kernel/dtb/dtbo) from LineageOS.
# Downloads and extracts everything into a temporary staging directory first,
# and only replaces files in the repository once all validations succeed.
#
# Note: The 3 vibrator files (recovery/root/system/bin/vendor.qti.hardware.vibrator.service,
#       recovery/root/vendor/lib64/libqtivibratoreffect.so, and
#       recovery/root/vendor/lib64/vendor.qti.hardware.vibrator.impl.so) are maintained
#       directly in-tree because they are not hosted in TheMuppets/proprietary_vendor_xiaomi_sm6150-common.
#
# Usage:
#   ./extract-files.sh                                  # pinned lineage-23.2 SHA + latest LOS 23.2 build
#   ./extract-files.sh lineage-24.0                     # LOS 24.0 ref + latest LOS 24.0 build
#   ./extract-files.sh <commit-or-branch> /path/rec.img # use a specific ref and local recovery.img
#
set -euo pipefail

DEFAULT_THEMUPPETS_REF="63e8971981653c51f7f1ac96985326a20b7edebc"
REF="${1:-$DEFAULT_THEMUPPETS_REF}"
RECOVERY_IMG="${2:-}"
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$HERE/recovery/root"
RAW="https://raw.githubusercontent.com/TheMuppets/proprietary_vendor_xiaomi_sm6150-common/$REF/proprietary"
CURL_OPTS=(--fail --silent --show-error --location --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 300)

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
    curl "${CURL_OPTS[@]}" "$RAW/$src" -o "$dst" || { echo "Download failed: $src ($REF)"; exit 1; }
    [ -s "$dst" ] || { echo "Empty file downloaded: $src"; exit 1; }
    echo "  $src"
}

echo "== Staging vendor blobs from TheMuppets $REF"
for b in "${BINS[@]}"; do
    fetch "$b" "$STAGE/root/system/bin/$(basename "$b")"
    chmod 0755 "$STAGE/root/system/bin/$(basename "$b")"
done
for l in "${LIBS[@]}"; do
    fetch "$l" "$STAGE/root/$l"
done

# ---- Kernel / DTB / DTBO ----
if [[ "$REF" == lineage-* ]]; then
    VER="${REF#lineage-}"
else
    VER="${LOS_VERSION:-23.2}"
fi
UPDATE_KERNEL=1
if [ -z "$RECOVERY_IMG" ]; then
    echo "== Querying LineageOS API for davinci $VER latest recovery.img"
    META="$(curl "${CURL_OPTS[@]}" https://download.lineageos.org/api/v2/devices/davinci/builds | python3 -c '
import json, sys
ver = sys.argv[1]
for b in json.load(sys.stdin):
    if b["version"] == ver:
        for f in b["files"]:
            if f["filename"] == "recovery.img":
                print(f["url"], f.get("sha256", ""))
                sys.exit(0)
' "$VER" || true)"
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
        curl "${CURL_OPTS[@]}" "$URL" -o "$RECOVERY_IMG"
        echo "  $URL"
        if [ -n "$EXPECTED_SHA" ]; then
            echo "$EXPECTED_SHA  $RECOVERY_IMG" | sha256sum -c -
        fi
    fi
fi

if [ "$UPDATE_KERNEL" -eq 1 ]; then
    python3 "$HERE/update-kernel-from-pixelos.py" --allow-no-erofs --out-dir "$STAGE/prebuilt" "$RECOVERY_IMG"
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
