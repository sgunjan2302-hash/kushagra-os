# Kushagra OS Changelog

All notable releases and engineering milestones of Kushagra OS (Fedora Atomic Kinoite + BlueBuild).

---

## `v1.4.0` (Public Beta, Pre-Tag) — Windows Dual-Boot ESP Hardening, Polkit Always-On-Top, GPU Matrix & Beta Docs

- **Windows Dual-Boot ESP/BLS Hardening (`kushagra-esp-guard` + `K-Installer` + Health Check `#41`):**
  - Added boot-time fail-safe root service `kushagra-esp-guard.service` -> `/usr/libexec/kushagra-esp-guard` verifying active `vfat`/`msdos` rw ESP mounts (`/boot/efi` or `/efi` via `findmnt`) and idempotently creating `<ESP>/EFI/Linux` while never altering `EFI/Microsoft` or `EFI/BOOT`.
  - Integrated `<ESP>/EFI/Linux` creation directly into `K-Installer` (`bootc_deploy.py`, `sealed_deploy.py`, `ks_builder.py`) and added Check `#41` to `/usr/bin/kushagra-health-check` (`PASS: 41 | WARN: 0 | FAIL: 0` target).
  - Removed hardcoded personal/host paths from repository tooling & tests, added `scripts/dev-bootstrap.sh`, and added repository-wide portability enforcement to `tests/audit_repo.py` and `tests/test_v140_beta.py`.
- **Multi-Hardware UX Polish:**
  - Added `[kushagra-polkit-auth]` to `/etc/xdg/kwinrulesrc` (`above=true`, `aboverule=2`, `acceptfocus=true`, `fsplevel=0`, `placement=5`, `count=5`) and bumped `kushagra-ux-migrate` + `kushagra-apply-user-layout` (`1.3.0 -> 1.4.0`, preserving `heal_missing_wallpapers` and `org.kde.desktopcontainment`).
  - Hardened `kushagra-glass-toggle` and `kushagra-glass-guard` multi-GPU detection (`amdgpu`/`radeon` `mem_info_vram_total`, Intel `i915`/`xe` iGPU UMA & `mem_info_lmem_total`, `nvidia-smi` fallback with zero secondary-card/sysfs errors) and cross-toolkit Light/Deep live syncing + fractional scaling safety in `kushagra-ui-mode`.
- **Public Beta Release Pipeline & Documentation:**
  - Upgraded `files/scripts/publish-iso-release.sh` and `.github/workflows/iso.yml` with Windows 1-step `copy /b` + `certutil -hashfile ... SHA256`, Linux/macOS `cat` + `sha256sum`, and Cloudflare R2 single-file ISO links.
  - Added `docs/INSTALL_WINDOWS_DUALBOOT.md`, `docs/HARDWARE_COMPATIBILITY.md`, `docs/INDIA_WORKFLOWS.md`, and refreshed root `README.md`.

---

## `v1.3.0` — Android Continuity Bridge, Super Command HUD (`Alt+Space`), OSD Craft & VRAM Governor

- **Android Continuity Bridge:** Added zero-disk-logging Indian/Global OTP parser (`kushagra_otp_parser.py`), `kushagra-otp-bridge` (`org.kushagra.OtpBridge`), Top HUD OTP pill with auto-clear timer & Wayland clipboard hygiene, and Control Center KDE Connect QR pairing.
- **Super Command HUD (`Alt+Space`) & Graphics:** Added `hud_engine.py` / `kushagra-hud-cli` (safe AST math, Indian GST/reverse-GST, unit conversion, `0 MB` idle RAG trigger), `14px`/`8px` OSD SVGs, and global `kushagra-vram-governor.service`.

---

## `v1.2.1` – `v1.2.2` — LiveCD ISO Slimming, Split Releases, Bug-Report Redaction & Installer Layout Fix

- **`v1.2.2`:** Slimmed Titanoboa LiveCD ISO (`mksquashfs -comp zstd -Xcompression-level 22 -b 1M` options ordered before `-e`), added split `<2 GiB` release publisher, zero-PII `kushagra-bug-report`, `abi-canary.yml`, `heal_missing_wallpapers`, and `tests/kvm_iso_smoke.sh`.
- **`v1.2.1`:** Prevented K-Installer / OOBE card button overflow at `1280x800` and fixed `AsyncStepLoader` binding loops.

---

## `v1.2.0` — Architectural Glass, Fitts's Law Floating Dock, Native C++ `KDecoration3` & Dual-Polarity Circadian UI

- **Single-Source Token Compiler & Dual-Polarity Palette (`build_ui_tokens.py` + `tokens.json`):**
  - Replaced legacy Blue/Golden-Gate tropes with original Kushagra Indigo-Sapphire (`#3B82F6` Light / `#5B9CF6` Deep) + Saffron-Bronze (`#D97706` / `#E89B4C`) tokens and APCA-verified Light Daytime Default (`95%` Mica / `84%` chrome, `|Lc| >= 78–93`) and Scheduled Circadian Deep Mode (`94%` Mica / `80%` chrome, compensatory `500` Medium UI/terminal weight, `07:00`/`19:00` `kushagra-circadian.timer`).
  - Consolidated 8 color schemes & 7 presets into `KushagraLight`, `KushagraDeep`, `KushagraLightHC`, `KushagraDeepHC`, 3 Panel Colorizer presets (`Kushagra-TopHUD`, `Kushagra-FloatingDock`, `Kushagra-DockedBar`), unified live-switching `@media (prefers-color-scheme: ...)` GTK3/GTK4 CSS, `/etc/flatpak/overrides/global`, `/etc/environment.d/50-kushagra-wayland.conf` (`ELECTRON_OZONE_PLATFORM_HINT=auto`), `KushagraLight`/`KushagraDeep` Konsole profiles, and 4K-supersampled dual-polarity `KushagraSpatial` architectural wallpapers.
- **Shell Consolidation (`13 -> 4` Plasmoids) & Fitts's Law Floating Liquid Glass Dock:**
  - Consolidated 9 single-purpose legacy applets into 4 token-driven plasmoids (`org.kushagra.tophud`, `org.kushagra.dock`, `org.kushagra.controlpill`, `org.kushagra.launchpad`), removing fake macOS "Finder" menu bar copy while preserving the floating Liquid Glass bottom dock upgraded with a `0 px` bottom hit strip (`MouseArea` flush to `screenBottom`), `<= 1.08x` vertical lift without neighbor shift, `4×4 px` luminous running dots, and `ThemeTokens.js`.
  - Standardized `KushagraSpatial` & `KushagraSpatialLight` G2 squircle icons (`Papirus-Dark`/`Papirus-Light` inheritance + complete reverse-DNS Flatpak IDs + `.ColorScheme-Text` symbolic glyphs).
- **Native C++ `KDecoration3` & 3-Tier Glass VRAM Governor:**
  - Built compiled C++ `org.kushagra.decoration.so` (`files/src/kushagra-decoration/` + `12-build-kushagra-decoration.sh`) replacing legacy Aurorae SVG decorations (`14px` unmaximized / `0px` maximized corners, `1.25x` HiDPI snapping, Kushagra geometric caption controls).
  - Upgraded `kushagra-liquid-glass`, `kushagra-glass-toggle`, and `kushagra-glass-guard` with deterministic 3-tier VRAM budgeting (`tier1`/`tier2`/`tier3`), clamped `66%`/`72%` APCA clarity floors, and `kushagra-ux-migrate` (`1.2.0`).
- **AOT `.qmlc`/`.rcc` Cold-Start, Motion Tokens, Sound Theme & Seamless Boot:**
  - Precompiled QML/JS `.qmlc` + `.rcc` bundles across all 5 PyQt6 apps (`13-compile-qml-rcc.sh`), added shared `KushagraMotion.qml` curves, generated 13 subtle 48kHz Vorbis cues (`kushagra` sound theme + global mute), and aligned Plymouth `क` splash (`--retain-splash`) -> `plasmalogin` -> Light Mode desktop continuity.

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
