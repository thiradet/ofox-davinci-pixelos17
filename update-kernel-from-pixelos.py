#!/usr/bin/env python3
"""Extract kernel, dtb, and recovery dtbo from a davinci boot/recovery.img."""

import argparse
import gzip
import hashlib
import io
import os
import re
import struct
import sys


def align(size: int, page_size: int) -> int:
    return ((size + page_size - 1) // page_size) * page_size


def parse_args() -> argparse.Namespace:
    repo_dir = os.path.dirname(os.path.abspath(__file__))
    default_out = os.path.join(repo_dir, "prebuilt")
    parser = argparse.ArgumentParser(
        description="Extract kernel, dtb, and recovery dtbo from a davinci recovery.img."
    )
    parser.add_argument("recovery_img", help="Path to source recovery.img")
    parser.add_argument(
        "--out-dir",
        default=default_out,
        help=f"Output prebuilt directory (default: {default_out})",
    )
    parser.add_argument(
        "--allow-no-erofs",
        action="store_true",
        help="Warn instead of failing if EROFS symbols are not found in the kernel",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    src_path = args.recovery_img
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

    if k_size == 0 or dtbo_size == 0 or dtb_size == 0:
        print(f"Error: missing section in header (kernel={k_size}, dtbo={dtbo_size}, dtb={dtb_size})")
        return 1

    k_off = page_size
    r_off = k_off + align(k_size, page_size)
    s_off = r_off + align(r_size, page_size)
    calc_dtbo_off = s_off + align(s_size, page_size)
    dtb_off = calc_dtbo_off + align(dtbo_size, page_size)

    if dtbo_off != 0 and dtbo_off != calc_dtbo_off:
        print(f"Error: dtbo offset mismatch (header={dtbo_off}, calculated={calc_dtbo_off})")
        return 1

    for name, off, sz in (
        ("kernel", k_off, k_size),
        ("ramdisk", r_off, r_size),
        ("second", s_off, s_size),
        ("dtbo", calc_dtbo_off, dtbo_size),
        ("dtb", dtb_off, dtb_size),
    ):
        if off + sz > len(data):
            print(f"Error: {name} section exceeds input image size ({off + sz} > {len(data)})")
            return 1

    kernel = data[k_off : k_off + k_size]
    dtbo = data[calc_dtbo_off : calc_dtbo_off + dtbo_size]
    dtb = data[dtb_off : dtb_off + dtb_size]

    if len(kernel) != k_size or len(dtbo) != dtbo_size or len(dtb) != dtb_size:
        print("Error: extracted section sizes do not match header sizes")
        return 1

    if kernel[:2] != b"\x1f\x8b":
        print(f"Error: expected gzip-compressed kernel (got magic {kernel[:4].hex()})")
        return 1

    k_raw = gzip.GzipFile(fileobj=io.BytesIO(kernel)).read()
    has_erofs = (b"erofs_fill_super" in k_raw) or (b"erofs:" in k_raw)
    if not has_erofs:
        if args.allow_no_erofs:
            print("Warning: extracted kernel does not appear to include EROFS support")
        else:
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

    prebuilt_dir = os.path.abspath(args.out_dir)
    dtb_dir = os.path.join(prebuilt_dir, "dtb")
    os.makedirs(dtb_dir, exist_ok=True)

    outputs = [
        (os.path.join(prebuilt_dir, "Image.gz"), kernel),
        (os.path.join(dtb_dir, "davinci.dtb"), dtb),
        (os.path.join(prebuilt_dir, "dtbo.img"), dtbo),
    ]

    # Stage all files to temporary paths first, then atomically replace on success
    staged = []
    try:
        for dst, payload in outputs:
            tmp = f"{dst}.tmp.{os.getpid()}"
            with open(tmp, "wb") as f:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
            staged.append((tmp, dst, payload))

        for tmp, dst, _ in staged:
            os.replace(tmp, dst)
    except Exception:
        for tmp, _, _ in staged:
            if os.path.exists(tmp):
                os.remove(tmp)
        raise

    print(f"Kernel: {kernel_ver}")
    print(f"EROFS support detected: {has_erofs}")
    for _, dst, payload in staged:
        sha = hashlib.sha256(payload).hexdigest()
        print(f"Wrote {dst} ({len(payload)} bytes, sha256={sha})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
