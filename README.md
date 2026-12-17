# OrangeFox Recovery R12.0 for Xiaomi Mi 9T / Redmi K20 (davinci) - PixelOS 17

Device tree for building OrangeFox Recovery **R12.0** (`fox_16.0`) tailored for **PixelOS 17** on `davinci` / `davinciin`, adapted from [20032773/ofox_device_xiaomi_davinci](https://github.com/20032773/ofox_device_xiaomi_davinci).

## PixelOS 17 Customizations

- **Kernel / DTB / DTBO**: Extracted from PixelOS 17 (`4.14.357-openela-VantomKernel`) with EROFS, `BLK_INLINE_ENCRYPTION`, and `RD_LZMA` support.
- **EROFS Dynamic Partitions & Safety**: Added `erofs` entries alongside `ext4` in `recovery/root/system/etc/twrp.flags` for `/system_root`, `/system_ext`, `/product`, `/vendor`, and `/odm` on `/dev/block/mapper/*`, omitted raw `/system_image` and `/vendor_image` entries (which map to retrofit super metadata), and removed `wipeingui` from `/metadata` to protect metadata encryption keys.
- **Display Pixel Format**: Set `TARGET_RECOVERY_PIXEL_FORMAT := RGBX_8888` in `BoardConfig.mk` to match PixelOS 17 (`ro.minui.pixel_format=RGBX_8888`).
- **Language & Magisk Addon**: Set default language to `en`, and the GitHub Actions workflow automatically bundles the latest official `topjohnwu/Magisk` release via `FOX_USE_SPECIFIC_MAGISK_ZIP` (updating both `Magisk.zip` and the menu version label).
- **Decryption & Format Data**: Uses Keymaster 4.1 (`wrappedkey_v0`, FBE v2, metadata encryption), `OF_USE_DMCTL := 1`, and `OF_USE_LZMA_COMPRESSION := 1`.
- **About Screen Build Card**: Added `patch-about-card.py` (invoked via `BOARD_RECOVERY_IMAGE_PREPARE` in `BoardConfig.mk` with XML validation) to add Card 5 (`ambnk` / `Build for PixelOS 17` / `with Gemini 4`) on the OrangeFox About screen and move the `More` button to the bottom card while preserving the upstream `minatok20` maintainer card.

## Push to GitHub and Build via GitHub Actions

Create a new **public** repository on GitHub (recommended so GitHub Actions minutes are unlimited and GPLv3 compliant), then push this `fox_16.0` branch:

```bash
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin fox_16.0
```

Then in your GitHub repository:

1. Open the **Actions** tab.
2. Select **Build OrangeFox R12.0 (PixelOS 17)**.
3. Click **Run workflow** (optionally set `fox_variant`, `maintainer`, `publish_release`, `build_jobs`, `sync_jobs`, and `allow_bundled_magisk`).
4. Download the `.img`, `.zip`, `BUILD_INFO.txt`, and `SHA256SUMS.txt` from the workflow artifacts (or Releases if `publish_release` was checked).

## Updating Kernel from Future PixelOS Releases

When a newer PixelOS `recovery.img` is released, extract its updated `Image.gz`, `davinci.dtb`, and `dtbo.img`:

```bash
python update-kernel-from-pixelos.py /path/to/recovery.img
```

Commit and push the updated `prebuilt/` files, then trigger the GitHub Actions workflow again.

## Testing and Flashing

Always test via temporary boot before flashing:

```bash
adb reboot bootloader
fastboot boot OrangeFox-R12.0_PixelOS17-Unofficial-davinci.img
```

Once decryption, EROFS mounts, touch, and colors are verified:

```bash
fastboot flash recovery OrangeFox-R12.0_PixelOS17-Unofficial-davinci.img
```

## Credits

- PixelOS 17 adaptation and GitHub Actions workflow: By Gemini 4
- Upstream `fox_16.0` device tree: [20032773/ofox_device_xiaomi_davinci](https://github.com/20032773/ofox_device_xiaomi_davinci) (`minatok20`)
- Original `twrp-12.1` device tree base: [DavinciRecoveries/twrp_device_xiaomi_davinci](https://github.com/DavinciRecoveries/twrp_device_xiaomi_davinci)
- Prebuilt kernel, DTB, and DTBO (`VantomKernel`): PixelOS `davinci` maintainers and VantomKernel contributors
- Keymaster 4.1, Gatekeeper, and QSEE vendor blobs: LineageOS and [TheMuppets/proprietary_vendor_xiaomi_sm6150-common](https://github.com/TheMuppets/proprietary_vendor_xiaomi_sm6150-common)
- OrangeFox Recovery Project (`fox_16.0`) and TeamWin Recovery Project (TWRP)
