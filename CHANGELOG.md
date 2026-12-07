# Kushagra OS Changelog

All notable releases and engineering milestones of Kushagra OS (Fedora Atomic Kinoite + BlueBuild).

---

## `v1.1.1` — Golden Gate Light Mode Parity, Unified Control Center Glass Slider & Hardware/Audit Polish

- **Full Light Mode (`KushagraGoldenGateLight`) Parity Across GG27 UI:**
  - Updated `org.kushagra.tophud`, `org.kushagra.controlpill`, `org.kushagra.spotlight`, `org.kushagra.aiorb`, and `org.kushagra.dockdivider` QML plasmoids with `Kirigami.Theme.textColor` / `lightSurface` polarity, monochrome `Kirigami.Icon` masking (`emblem.svg`, `spotlight.svg`, `sliders.svg`), contrast halo backing for `aiorb`, and crisp Light/Dark popups.
  - Added `--sync-theme` and automatic Light/Dark palette updates in `/usr/bin/kushagra-liquid-glass` so `Kushagra-GG27-Top`, `Kushagra-GG27-Top-Frosted`, and `Kushagra-GG27-Dock` Panel Colorizer presets switch cleanly between `#0F172A` Light glass and `#F8FAFC` Dark glass (including live D-Bus updates), while `kushagra-ui-mode` swaps `KushagraGoldenGate` light/dark wallpapers on theme switches.
- **Control Center & Glass Tooling Unification:**
  - Integrated the `0..100` `kushagra-liquid-glass` slider (`setLiquidGlassLevel`) into `kushagra-control-center` (`Main.qml` + `main.py`), synced fallback `BlurStrength` (`10..12`), fixed `AnimationDurationFactor` reset (`0.9` -> `1.0`), and removed deprecated `OutlineIntensity` writes to `breezerc` in both Control Center and `kushagra-glass-toggle`.
  - Updated `windows-11.js` / `windows-classic.js` to `KushagraGoldenGate` wallpaper + `Inter` Regular `400` clock, updated `oobe/Main.qml` Studio Mode preview art to Golden Gate Liquid Glass, bumped desktop seed version and `kai/main.py` fallback scheme (`KushagraGoldenGateDark`).
- **MacBookPro14,3 & Verification Polish:**
  - Updated `kushagra-s0ix-audit` to report native Intel ACPI S3 `[deep]` (without a `mem_sleep_default=deep` kernel override) as `INFO` rather than a spurious warning.
  - Updated `README.md`, `CHANGELOG.md`, `DESIGN.md`, `recipes/recipe*.yml` (`v1.1.1`), `docs/HARDWARE_MACBOOKPRO14_3.md` (iBridge `uvcvideo` / Touch Bar status), `docs/HONEST-COMPATIBILITY.md`, `kushagra-ux-migrate` (`TARGET_UX_VERSION="1.1.1"`), and added CWD auto-resolution + v1.1.1 contract guards in `tests/audit_repo.py` and `tests/e2e_v090_rc.py`.

---

## `v1.1.0` — macOS 27 "Golden Gate" Liquid Glass UI & Custom Kushagra G2 Icons

- **Golden Gate 2-Panel Architecture (`mac-glass`):**
  - Replaced legacy Top HUD + Spaces 3-panel chrome with a clean 2-panel Golden Gate desktop: a `28px` transparent-on-desktop -> frosted-on-maximize Top Menu Bar (`org.kushagra.tophud` + `org.kde.plasma.appmenu` + expanding spacer + filtered tray + `org.kushagra.spotlight` + `org.kushagra.aiorb` + `org.kushagra.controlpill` + tight `digitalclock`) and a `68px` centered `dodgewindows` bottom Liquid Glass dock (`icontasks` + `org.kushagra.dockdivider` + `org.kushagra.docktrash`).
  - Added `/usr/bin/kushagra-liquid-glass` (`0..100` Ultra Clear <-> Balanced <-> Tinted transparency, Konsole opacity & `BlurPlus` controller) wired dynamically without hardcoded user paths.
  - Promoted `KushagraSpatial` G2 squircle icons, `kushagra-spatial` zero-box `widgets/tasks.svgz`, `Kushagra-GoldenGate-27` Aurorae v2 window chrome (`ButtonsOnLeft=XIA`), `KushagraGoldenGateDark` / `Light` color schemes, `KushagraGG27` Konsole profile + toolbar-free `kxmlgui6` defaults, and `KushagraGoldenGate` dual dark/light wallpapers.
  - Enforced 19-field Qt6 `Inter` Regular (`400`) font strings + `ShowIconsInMenuItems=false` in `/etc/xdg/kdeglobals` and `kushagra-ux-migrate`, plus `v1.0.2 -> v1.1.0` upgrade migration (orphan Spaces panel cleanup + cache clear).

---

## `v1.0.1` – `v1.0.2` — Containment Self-Healing, Idle AI/VRAM Fixes & Visual Hygiene

- **`v1.0.2`:** Switched Plasma containment defaults and `kushagra-ux-migrate --pre-shell` self-healing strictly to `org.kde.desktopcontainment`.
- **`v1.0.1`:** Converted `k-ai-ragd` to lazy `127.0.0.1:11437` socket activation (`0 MB` idle RSS) with lazy document parser imports; capped `k-ai-detect`/`k-ai-engine` GGUF recommendations safely on 2 GiB VRAM GPUs (e.g., Radeon Polaris 11); enforced APCA `>= 0.80` Panel Colorizer scrims, tray `hiddenItems`, `StartupWMClass`, and `Asia/Kolkata` (IST) OOBE timezone default.

---

## `v1.0.0` — Initial Production Release

- Adopted `DESIGN.md` design system tokens, offline Socratic Tutor **Study Mode** (`kv_cache_prefix_invariant: true`), QML A11y/quality CI gates, Control Center QThread clean shutdown on exit, and F45 Vulkan `spirv-tools-libs`/`glslc` alignment.

---

## `v0.9.0` (`v1.0-RC`) — World-Class Desktop UX, Option 5 Local AI Tuning & Distrobox Podman 6.2 Compat

### Pillar 1: Desktop UX (`kushagra-ui-mode` + `kushagra-control-center`)
- Introduced `mac-glass` and `windows-11` Plasma 6 Wayland layout scripts, built `luisbocanegra/plasma-panel-colorizer` `v8.2.0` (`files/scripts/10-build-panel-colorizer.sh`), added SVG wallpapers and Mica/HC color schemes preserving classic Breeze (`widgetStyle=Breeze`, zero `Union`), and shipped `/usr/bin/kushagra-control-center`.

### Pillar 2: Option 5 — OS-Level Local AI Performance Tuning
- Added persistent bootc kernel arguments (`20-kushagra-ai-tuning.toml`: `transparent_hugepage=madvise`, `amdgpu.lockup_timeout=600000`), `k-ai.slice`, `/usr/libexec/k-ai-gpu-profile`, `llama-bench`, dynamic Vulkan/RAM tiering, and `kushagra-ai-bench`.

### Pillar 3 & 4: Real-PC `distrobox` Podman 6.2 Fix, UEFI NVRAM Fallback & Verification Gates
- Added `:ro:rslave` -> `:ro,rslave` compatibility wrappers (`files/scripts/11-fix-distrobox-podman6.sh`), `efibootmgr` dual-boot fallback in `sealed_deploy.py`, and `tests/e2e_v090_rc.py`.

---

## Earlier Releases
- **`v0.8.0`:** Sealed Verified Boot (`composefs` + `ukify` UKI + `systemd-boot` `XBOOTLDR` `/efi`), `systemd-pcrlock` + Recovery QR, `IndicVoices-R` (CC-BY-4.0) offline Hindi TTS + `kushagra-voice-bench`, DPDP privacy scrubber.
- **`v0.7.0`:** India DPI PKCS#11 USB DSC sidecar (`ePass2003` / `ProxKey` / `emSigner`), TallyPrime via Bottles/WinApps, `scrcpy` + KDE Connect in-memory OTP watch, S0ix/HDMI battery tuning.
- **`v0.6.0`:** Fedora 45 Kinoite rebase, GCC 16 native `kwin-effects-glass` (`BlurPlus`) & Vulkan `llama-server`/`whisper-cli`, offline Hindi voice (`k-ai-voice`), local semantic RAG (`k-ai-ragd`), Podman 6 SQLite migration.
- **`v0.1.0` – `v0.5.0`:** Initial Universal Blue Kinoite base, Fcitx5 Indic IME, OOBE & K-Installer, Liquid Glass prototyping, and signed OCI/ISO CI pipelines.
