# Kushagra OS Hardware Compatibility & Beta Diagnostics (`v1.4.0`)

This reference covers verified GPU, memory, laptop, Secure Boot, and diagnostic tooling support for **Kushagra OS 45 (`v1.4.0` Public Beta)**. For VM testing runbooks, Waydroid UPI limits, printers, and anti-cheat boundaries, also see [HONEST-COMPATIBILITY.md](HONEST-COMPATIBILITY.md).

---

## 1. GPU Matrix & 3-Tier Multi-GPU VRAM Governor

Kushagra OS ships a hardware-aware **3-Tier Liquid Glass VRAM Governor** (`kushagra-glass-guard`, `kushagra-glass-toggle`, and `kushagra-vram-governor.service`) so desktop effects never starve VRAM during local AI inference, battery saver, or 4 GB GPU workloads.

| GPU Vendor / Class | Kernel & Userspace Stack | Recommended Image Variant | Liquid Glass Governor & K-AI Behavior |
| :--- | :--- | :--- | :--- |
| **AMD Radeon** (`amdgpu` + RADV Vulkan, incl. **4 GB RX 570** class) | Mainline `amdgpu`, Mesa RADV, VA-API, `amdgpu.lockup_timeout=600000` (`20-kushagra-ai-tuning.toml`) | `kushagra-os:45` or `kushagra-os-dx:45` | `<= 4096 MiB` GPUs (e.g. 4 GB RX 570) select **Tier 2** (`Balanced Frost RGBA8`, `~23.7 MiB` @ 1080p) automatically (`low_or_shared_vram`), while `k-ai-detect` runs hybrid Vulkan+CPU (`gpu_layers=20`). `> 4 GiB` GPUs unlock **Tier 1** (`FP16`) on AC and step down to **Tier 2** while `k-ai-engine.service` is active. |
| **Intel Integrated** (UHD / Iris Xe / Arc, `i915` / `xe` + ANV Vulkan) | Mainline `i915` / `xe`, Mesa ANV, Intel VA-API | `kushagra-os:45` or `kushagra-os-dx:45` | Automatically runs **Tier 2** (`Balanced Frost RGBA8`, shared RAM) with hardware-accelerated Vulkan `gpu_layers=16`/`24` offload in `k-ai-detect` (`8 GB` / `16 GB` tiers). |
| **NVIDIA GeForce / RTX** (Turing+ open kernel modules) | Signed `akmods` `nvidia-open` (`recipes/recipe-nvidia.yml`), `rd.driver.blacklist=nouveau`, `nvidia-drm.modeset=1` (`10-kushagra-nvidia.toml`) | `kushagra-os-nvidia:45` or `kushagra-os-dx-nvidia:45` | Switch existing installs cleanly with `sudo bootc switch ghcr.io/sgunjan2302-hash/kushagra-os-nvidia:45`. Enroll the MOK key via `ujust enroll-secure-boot-key` (`kushagra-mok-enroll`) when UEFI Secure Boot is enabled. Waydroid uses SwiftShader fallback on NVIDIA (`ujust setup-waydroid`). |
| **Software / VM Fallback** (`llvmpipe`, `softpipe`, `lavapipe`, `swrast`) | CPU software rasterizer | Any variant | `kushagra-glass-guard` automatically drops to **Tier 3** (`Crisp Mica Opaque`, `0.0 MiB` glass overhead) so VMs and headless nodes stay responsive. |

### 3-Tier Glass Governor Quick Commands
```bash
# Inspect current VRAM tier, precision (FP16 / RGBA8 / Opaque), and reason
kushagra-glass-toggle status --json

# Switch desktop mode, polarity, or glass tier manually
kushagra-ui-mode status
kushagra-liquid-glass 75 --tier auto
ujust toggle-glass [on|off|auto|status]
```

---

## 2. RAM Baseline & 4 GB Low-RAM Survival Stack

Per Kushagra OS's 2026 hardware baseline:
- **Standard Tier (`>= 8 GB RAM`, 64-bit x86_64, `>= 40 GB` SSD):** Full desktop experience, offline `3B` `Ai साथी` local inference (`k-ai-detect` Tier 2 `local_medium`), TallyPrime via Bottles (`ujust setup-tally-bottles`), and smooth Wayland multitasking.
- **Pro / Creator / CA Tier (`>= 16 GB RAM`):** Local `7B` AI (`k-ai-detect` Tier 3 `local_large`), `768`-dim local RAG (`k-ai-ragd`), and KVM/FreeRDP 3 WinApps (`ujust setup-winapps`).

### 4 GB Low-RAM Survival Stack
If you install on a **4 GB–6 GB laptop**, `K-Installer` displays a non-blocking legacy RAM advisory (`< ~7.2 GiB`) and ships the survival stack pre-configured:
- **ZRAM (`zram-generator.conf`):** `zram-size = ram`, `compression-algorithm = zstd`, `swap-priority = 100`.
- **Proactive Paging (`99-zram.conf`):** `vm.swappiness = 133` to prioritize compressed RAM-speed ZRAM swap.
- **Desktop OOM Protection (`earlyoom.service`):** Enabled by default to prevent browser/memory freezes.
- **On-Demand ClamAV & 0 MB Idle AI:** Background `clamd` is never run (use `ujust scan-path`), and `k-ai-detect` automatically enforces `Tier 1 (cloud_only)` (`0 MB` local model RAM) at `<= 6.5 GiB` RAM.
- **Optional Low-RAM Visual Toggle:**
  ```bash
  ujust low-ram-mode enable   # Disables Baloo indexing, disables KWin blur/glass, speeds animations
  ujust low-ram-mode status
  ```

---

## 3. Indian Laptops, Wi-Fi, Power & Apple MacBookPro14,3

- **Realtek `rtw89` Wi-Fi (`RTL8852BE` etc.):** Ships `/etc/modprobe.d/rtw89.conf` (`disable_clkreq=y`, `disable_aspm_l1=y`, `disable_aspm_l1ss=y`, `disable_ps_mode=y`) and NetworkManager `wifi.powersave = 2` to prevent drops on budget laptops.
- **Laptop Sleep & Battery Health:** Inspect Modern Standby (`S0ix`) vs ACPI `S3 [deep]` sleep and configure battery charge-limit persistence:
  ```bash
  kushagra-s0ix-audit
  ujust tune-laptop-battery
  ```
- **Apple `MacBookPro14,3` Caveats:** Upstream mainline/Fedora signed kernels do not include proprietary Broadcom (`BCM43602` / `BCM.hcd`) blobs, out-of-tree `CS8409` internal speaker amp drivers (HDMI/USB/jack work), or `iBridge` webcam/Touch Bar modules; Polaris 11 (`2.0 GiB` VRAM) is capped to `3B Q4_K_M` (`20` Vulkan layers) in `k-ai-detect`. See full notes in **[HARDWARE_MACBOOKPRO14_3.md](HARDWARE_MACBOOKPRO14_3.md)**.

---

## 4. UEFI Secure Boot & NVIDIA MOK Enrollment

- **Base / DX Variants:** Use Fedora's officially signed `shimx64.efi`, `grubx64.efi`, and signed kernels—Secure Boot works out of the box with zero extra steps.
- **NVIDIA Variants (`kushagra-os-nvidia` / `kushagra-os-dx-nvidia`):** After installing to disk (disabled in LiveCD `rd.live.image`), enroll the Universal Blue `akmods` signing certificate into UEFI NVRAM:
  ```bash
  ujust enroll-secure-boot-key
  # (Runs /usr/bin/kushagra-mok-enroll; inspect first with --check or --dry-run)
  ```
  - Uses a **US-QWERTY-safe numeric PIN (`12345678`)** so Indian/non-US keyboard layouts never mistype at the blue UEFI MOK Manager screen (`Enroll MOK -> Continue -> Yes -> 12345678 -> Reboot`).
  - **BitLocker / LUKS PCR 7 Notice:** Enrolling a MOK key changes TPM PCR 7 measurements; back up your 48-digit Windows BitLocker recovery key (<https://aka.ms/myrecoverykey>) and Linux LUKS recovery passphrase before rebooting.
- **Optional Sealed Verified Boot (`--sealed-uki`):** Supports `systemd-boot` + XBOOTLDR `/boot` + `composefs`, update-resilient TPM2 LUKS2 unlock via `ujust setup-tpm-unlock` (`systemd-pcrlock`), and offline recovery QR via `ujust recovery-qr`.

---

## 5. Reporting Beta Issues (`kushagra-bug-report`)

If you hit a hardware, graphics, installer, or desktop issue during the Public Beta, generate a sanitized diagnostic archive before opening a GitHub Issue:

```bash
# 1. Optional: run built-in redaction self-test (offline unit check)
kushagra-bug-report --self-test

# 2. Collect system, GPU/DRM, health-check & capped boot journal bundle
kushagra-bug-report
# (Saves /tmp/kushagra-bug-report-<YYYYMMDD-HHMMSS>.tar.gz; use --output <path> to customize)

# 3. Inspect bundle entries anytime before sharing
tar -tzf /tmp/kushagra-bug-report-*.tar.gz
```

### Strict Zero-PII Redaction Guarantee
`kushagra-bug-report` scrubs personal identifiers automatically before writing the archive:
- **Usernames & Home Paths:** Replaced with `[REDACTED_USER]` and `[REDACTED_HOME]`, and non-generic machine hostnames with `[REDACTED_HOST]`.
- **Network & Wi-Fi:** Non-loopback IPv4 (`[REDACTED_IPV4]`), all IPv6 (`[REDACTED_IPV6]`), MAC addresses (`[REDACTED_MAC]`), and Wi-Fi SSIDs / NetworkManager connection names (`[REDACTED_SSID]`) are scrubbed (`127.0.0.1` and `0.0.0.0` are preserved).
- **Credentials:** Bearer headers, API keys, PATs, and key-value secrets (`[REDACTED_TOKEN]`).
- **Technical Telemetry Preserved:** Image digests (`sha256:...`), PCI/USB vendor IDs, display modes/scaling, systemd unit states, `kushagra-health-check`, and `kushagra-ui-mode` JSON remain intact for fast debugging.
