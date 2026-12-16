#!/usr/bin/env python3
"""Extract kernel, dtb, and recovery dtbo from a PixelOS davinci recovery.img."""

import gzip
import io
import os
import re
import struct
import sys


def align(size: int, page_size: int) -> int:
    return ((size + page_size - 1) // page_size) * page_size


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {os.path.basename(sys.argv[0])} <path-to-pixelos-recovery.img>")
        return 1

    src_path = sys.argv[1]
    if not os.path.isfile(src_path):
        print(f"Error: file not found: {src_path}")
        return 1

    with open(src_path, "rb") as f:
        data = f.read()

    if len(data) < 4096 or data[:8] != b"ANDROID!":
        print("Error: input is not a valid ANDROID! boot/recovery image")
        return 1

    (
        k_size,
        _k_addr,
        r_size,
        _r_addr,
        s_size,
        _s_addr,
        _tags_addr,
        page_size,
        hdr_ver,
        _os_ver,
    ) = struct.unpack("<10I", data[8:48])

    if hdr_ver != 2 or page_size != 4096:
        print(f"Error: expected boot header v2 with 4096 page size (got v{hdr_ver}, page={page_size})")
        return 1

    dtbo_size, dtbo_off, _hdr_size = struct.unpack("<IQI", data[1632:1648])
    dtb_size, _dtb_addr = struct.unpack("<IQ", data[1648:1660])

    k_off = page_size
    r_off = k_off + align(k_size, page_size)
    s_off = r_off + align(r_size, page_size)
    calc_dtbo_off = s_off + align(s_size, page_size)
    dtb_off = calc_dtbo_off + align(dtbo_size, page_size)

    if dtbo_off != 0 and dtbo_off != calc_dtbo_off:
        print(f"Error: dtbo offset mismatch (header={dtbo_off}, calculated={calc_dtbo_off})")
        return 1

    kernel = data[k_off : k_off + k_size]
    dtbo = data[calc_dtbo_off : calc_dtbo_off + dtbo_size]
    dtb = data[dtb_off : dtb_off + dtb_size]

    if kernel[:2] != b"\x1f\x8b":
        print(f"Error: expected gzip-compressed kernel (got magic {kernel[:4].hex()})")
        return 1

    k_raw = gzip.GzipFile(fileobj=io.BytesIO(kernel)).read()
    has_erofs = (b"erofs_fill_super" in k_raw) or (b"erofs:" in k_raw)
    if not has_erofs:
        print("Error: extracted kernel does not appear to include EROFS support")
        return 1

    m = re.search(rb"Linux version [^\x00\n]{10,160}", k_raw)
    kernel_ver = m.group(0).decode("utf-8", "replace") if m else "unknown"

    if dtbo[:4] != b"\xd7\xb7\xab\x1e":
        print(f"Error: invalid dtbo magic {dtbo[:4].hex()} (expected d7b7ab1e)")
        return 1
    if dtbo_size >= 4 * 1024 * 1024:
        print(f"Error: dtbo is too large ({dtbo_size} bytes); expected compact recovery dtbo < 4 MiB")
        return 1

    if dtb[:4] != b"\xd0\x0d\xfe\xed":
        print(f"Error: invalid dtb magic {dtb[:4].hex()} (expected d00dfeed)")
        return 1

    repo_dir = os.path.dirname(os.path.abspath(__file__))
    prebuilt_dir = os.path.join(repo_dir, "prebuilt")
    dtb_dir = os.path.join(prebuilt_dir, "dtb")
    os.makedirs(dtb_dir, exist_ok=True)

    out_kernel = os.path.join(prebuilt_dir, "Image.gz")
    out_dtb = os.path.join(dtb_dir, "davinci.dtb")
    out_dtbo = os.path.join(prebuilt_dir, "dtbo.img")

    with open(out_kernel, "wb") as f:
        f.write(kernel)
    with open(out_dtb, "wb") as f:
        f.write(dtb)
    with open(out_dtbo, "wb") as f:
        f.write(dtbo)

    print(f"Kernel: {kernel_ver}")
    print(f"EROFS support detected: {has_erofs}")
    print(f"Wrote {out_kernel} ({len(kernel)} bytes)")
    print(f"Wrote {out_dtb} ({len(dtb)} bytes)")
    print(f"Wrote {out_dtbo} ({len(dtbo)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
