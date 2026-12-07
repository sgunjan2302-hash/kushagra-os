# Hardware Quirks & Optional Bring-Up Guide: Apple MacBook Pro (MacBookPro14,3)

Kushagra OS strictly avoids bundling proprietary non-redistributable Apple/Broadcom firmware blobs or unverified out-of-tree kernel modules into the base OCI image. Below are the verified findings and safe user-local steps for `MacBookPro14,3` (`Apple Inc.`, Board `Mac-551B86E5744E2388`):

## 1. AMD Polaris 11 (`0x1002`) KWin Atomic Modeset (`RA24`)
- **Symptom:** Older `kwin_wayland` builds on dual-GPU Intel HD 630 + AMD Polaris 11 systems can hit frequent `Modeset failed: Invalid argument` (`RA24`) errors.
- **Verification:** Check `journalctl --user -b -u plasma-kwin_wayland.service` (`grep -c 'Modeset failed'`).
- **A/B Test:** Do **not** force software cursors globally. If `kwin-6.8.4+` still exhibits cursor plane `EINVAL` on your unit, test locally:
  ```bash
  printf 'KWIN_FORCE_SW_CURSOR=1\n' > ~/.config/environment.d/90-kushagra-amdgpu-ra24-test.conf
  ```
- **Local K-AI VRAM Cap:** On `2.0 GiB` discrete Polaris 11 VRAM (`~990 MiB` free under compositor load), `k-ai-detect` caps recommended local GGUFs to `Qwen2.5-3B-Instruct-Q4_K_M.gguf` (`ctx=4096`, `20` Vulkan layers via `k-ai-engine`) to prevent VRAM thrashing.

## 2. Broadcom BCM43602 Wi-Fi & Bluetooth (`BCM.hcd`)
- **Symptom:** Without machine-specific NVRAM/CLM blobs (`brcmfmac43602-pcie.Apple Inc.-MacBookPro14,3.txt`, `clm_blob`, `txcap_blob`), `wlp3s0` operates with generic regulatory defaults (`err=-2`) and Bluetooth reports `hci0: BCM: 'brcm/BCM.hcd'`.
- **Optional Local Extraction:** Copy NVRAM (`brcmfmac43602-pcie.txt`) and `BCM.hcd` extracted from your own macOS recovery/partition into `/etc/firmware/brcm/` (`chmod 0644`, `restorecon -RF /etc/firmware`) and set regulatory domain cleanly via `iw reg set IN`.

## 3. Cirrus Logic `CS8409` Internal Audio & Apple `iBridge` (`05ac:8600`)
- **Audio:** Upstream Linux `snd_hda_codec_cs8409` logs `speaker_outs=0` on MacBookPro14,3 (internal speakers stay silent while HDMI/USB/headphone jack work natively). External community out-of-tree DKMS/build (`snd_hda_macbookpro`) is required for internal amps and is intentionally not baked into the immutable image.
- **Audio Resilience:** `wireplumber.service` ships with `Restart=always` (`10-kushagra-restart.conf`) for clean hotplug recovery across DisplayPort/HDMI/USB audio switches.
- **Camera / Touch Bar (`05ac:8600` iBridge):** HID keyboard/sensor-hub interfaces bind cleanly via `hid-generic` / `hid-sensor-hub` (`39-usbmuxd.rules` included). However, on mainline/Fedora signed kernels without out-of-tree `apple-ibridge` / `apple-ib-tb` / `facetimehd` modules, `uvcvideo` reports `No streaming interface found for terminal 32770` (no `/dev/video*` webcam node) and the Touch Bar DFR display remains uninitialized.
- **ACPI Sleep (`S3 deep` vs `S0ix`):** Kaby Lake `MacBookPro14,3` uses firmware ACPI S3 `[deep]` sleep natively; `kushagra-s0ix-audit` reports this cleanly as `INFO` rather than a spurious warning when no `mem_sleep_default=deep` kernel override is set.

## 4. Thermals & Thunderbolt Power (`d3cold=1`)
- Thunderbolt/xHCI controllers settle cleanly into `control=auto` / `d3cold=1` under `tuned` `balanced` profile (`lm_sensors` CLI `sensors` included for local inspection).
