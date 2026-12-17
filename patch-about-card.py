#!/usr/bin/env python3
"""Patch OrangeFox twres XMLs to add Card 5 on the About page and move the More button."""

import os
import sys
import xml.etree.ElementTree as ET


CARD5_XML = """\t\t\t<!-- Custom Build Card -->
\t\t\t<image>
\t\t\t\t<image resource="maintainer_img"/>
\t\t\t\t<placement x="%card_img_x%" y="%card_img5_y%"/>
\t\t\t</image>

\t\t\t<image>
\t\t\t\t<image resource="card"/>
\t\t\t\t<placement x="0" y="%card5_y%"/>
\t\t\t</image>

\t\t\t<text style="about_name">
\t\t\t\t<placement x="%card_txt_x%" y="%card_img5_y%"/>
\t\t\t\t<text>ambnk</text>
\t\t\t</text>

\t\t\t<text style="about_info">
\t\t\t\t<placement x="%card_txt_x%" y="%cardtxt_9%"/>
\t\t\t\t<text>Build for PixelOS 17</text>
\t\t\t</text>

\t\t\t<text style="about_info">
\t\t\t\t<placement x="%card_txt_x%" y="%cardtxt_10%"/>
\t\t\t\t<text>with Gemini 4</text>
\t\t\t</text>
"""


def write_atomic_lf(path: str, text: str) -> None:
    """Validate XML text, then write atomically with UTF-8 and LF endings."""
    normalized = text.replace("\r\n", "\n")
    ET.fromstring(normalized.encode("utf-8"))
    tmp_path = f"{path}.tmp.{os.getpid()}"
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(normalized)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def patch_vars_xml(vars_path: str) -> bool:
    """Add Card 5 layout coordinate variables to vars.xml (idempotent)."""
    with open(vars_path, "r", encoding="utf-8") as f:
        txt = f.read()

    ET.fromstring(txt.encode("utf-8"))
    if 'name="card5_y"' in txt:
        return False

    anchors = (
        '<variable name="cardtxt_8" value="1642+%cutout_w%"/>',
        '<variable name="card4_btn_y" value="1604+%cutout_w%"/>',
        '<variable name="card_img4_y" value="1512+%cutout_w%"/>',
    )
    for anchor in anchors:
        if anchor not in txt:
            raise RuntimeError(f"Missing expected anchor in vars.xml: {anchor}")

    txt = txt.replace(
        anchors[0],
        f"{anchors[0]}\n"
        '\t\t<variable name="cardtxt_9" value="1870+%cutout_w%"/>\n'
        '\t\t<variable name="cardtxt_10" value="1930+%cutout_w%"/>',
        1,
    )
    txt = txt.replace(
        anchors[1],
        f"{anchors[1]}\n"
        '\t\t<variable name="card5_y" value="1728+%cutout_w%"/>\n'
        '\t\t<variable name="card5_btn_y" value="1892+%cutout_w%"/>',
        1,
    )
    txt = txt.replace(
        anchors[2],
        f"{anchors[2]}\n"
        '\t\t<variable name="card_img5_y" value="1800+%cutout_w%"/>',
        1,
    )

    write_atomic_lf(vars_path, txt)
    return True


def patch_settings_xml(settings_path: str) -> bool:
    """Insert Card 5 on the About page and move More button to Card 5 (idempotent)."""
    with open(settings_path, "r", encoding="utf-8") as f:
        txt = f.read()

    ET.fromstring(txt.encode("utf-8"))
    if "%card5_y%" in txt:
        return False

    anchor = "<!-- Credits button when maintainer is OrangeFox developer -->"
    btn_old = '<placement x="752" y="%card4_btn_y%"/>'
    btn_new = '<placement x="752" y="%card5_btn_y%"/>'

    if anchor not in txt:
        raise RuntimeError(f"Missing expected anchor in settings.xml: {anchor}")
    if txt.count(btn_old) != 1:
        raise RuntimeError(f"Expected exactly 1 occurrence of {btn_old} in settings.xml")

    txt = txt.replace(anchor, f"{CARD5_XML}\n\t\t\t{anchor}", 1)
    txt = txt.replace(btn_old, btn_new, 1)

    write_atomic_lf(settings_path, txt)
    return True


def main() -> int:
    if len(sys.argv) != 2:
        print(f"Usage: {os.path.basename(sys.argv[0])} <target_recovery_root_out>", file=sys.stderr)
        return 1

    root_out = sys.argv[1]
    vars_path = os.path.join(root_out, "twres", "resources", "vars.xml")
    settings_path = os.path.join(root_out, "twres", "pages", "settings.xml")

    for p in (vars_path, settings_path):
        if not os.path.isfile(p):
            print(f"Error: expected file not found: {p}", file=sys.stderr)
            return 1

    vars_changed = patch_vars_xml(vars_path)
    settings_changed = patch_settings_xml(settings_path)
    print(f"patch-about-card: vars.xml={'patched' if vars_changed else 'already-patched'}, settings.xml={'patched' if settings_changed else 'already-patched'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
