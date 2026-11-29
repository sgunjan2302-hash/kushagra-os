# Kushagra OS Device Continuity (`scrcpy` + KDE Connect + OTP Watch)

Kushagra OS provides lightweight, privacy-first phone continuity using **`scrcpy`** (virtual-display Android mirroring) and **KDE Connect**, with an ephemeral in-memory OTP helper.

## 1. Primary Android Continuity: `kushagra-phone-mirror` (`ujust setup-phone-mirror`)

`kushagra-phone-mirror` wraps `scrcpy` as the primary universal Android continuity path:
- **Virtual Display:** Launches `--new-display=1920x1080/160` when supported by your `scrcpy` build (or mirrors the main display with `--no-virtual-display`).
- **Codecs & Battery Safety:** Uses `--video-codec=h264`, `--audio-codec=opus`, and `--turn-screen-off`.
- **Hardware Video Decode with SW Fallback:** Uses `--hwdec=vaapi` when a working VA-API render node (`/dev/dri/renderD*`) is available and falls back gracefully to software decoding (`--sw`) if needed.
- **Commands:**
  - `kushagra-phone-mirror --check [--json]` — non-destructive check (never fails if `scrcpy` is absent).
  - `kushagra-phone-mirror setup` — readiness diagnostics, KDE Connect pairing check, and install guidance.
  - `kushagra-phone-mirror mirror` — launch virtual-display mirror.

### Installing `scrcpy` on Fedora 45 / Kushagra OS
`scrcpy` is **not** packaged in base Fedora 45 RPM repositories. Recommended user-local setup (zero OS layering):
1. Download the official `scrcpy-linux-x86_64-vX.Y.Z.tar.gz` and `SHA256SUMS.txt` from `https://github.com/Genymobile/scrcpy/releases`.
2. Verify checksum and install into `~/.local/share/scrcpy/` with symlinks in `~/.local/bin/scrcpy` and `~/.local/bin/adb`.
3. Alternatively, install via Fedora COPR (`zeno/scrcpy`) inside a Fedora `distrobox` container or use a verified AppImage/community Flatpak.

## 2. Privacy-First OTP Notifications (`kushagra-otp-watch`)

`kushagra-otp-watch` (`/usr/libexec/kushagra-otp-watch`, managed by user unit `kushagra-otp-watch.service`) listens on the session D-Bus (`org.kde.kdeconnect.device.notifications` and `org.kde.kdeconnect.device.conversations`) for incoming 4–8 digit Indian bank, UPI, Aadhaar, and portal OTPs while filtering out dates, currency amounts, account masks, reference numbers, and postal PIN codes.

### Hard Privacy Guarantees
- **Strictly In-Memory Only:** Zero disk writes, zero SQLite databases, and zero file log handlers (`logging.FileHandler` is never used).
- **Zero Secret Echoing:** Raw SMS bodies, sender numbers, and OTP digits are never written to `stdout`, `stderr`, or `journald` (only anonymized metrics such as `otp_detected source=kdeconnect_notification len=6`).
- **Transient Plasma Notification + `wl-copy`:** Shows a transient (`transient=true`) notification with a 1-click **Copy OTP** action (or `--auto-copy` opt-in). Copying pipes the OTP to `wl-copy` via `stdin` (never via command-line arguments) and clears pending OTPs from RAM within 180 seconds or upon copy/close.

## 3. Opt-In Clipboard Policy

`/etc/xdg/kdeconnect/kushagra-continuity-defaults.conf` ships safe defaults (`autoShare=false`, `shareClipboardOnConnect=false`, `sendPassword=false`) so clipboard data is never automatically broadcast to shared devices. Enable clipboard auto-sync per trusted device in KDE Connect Settings.

## 4. Mandatory Banking & Developer Options Advisory

- `scrcpy` requires **Android Developer Options** (`USB Debugging` or `Wireless Debugging`).
- Indian banking and UPI apps (**Google Pay, PhonePe, Paytm, SBI YONO, BHIM**) actively detect Developer Options / USB Debugging and may **block access or refuse transactions** while enabled.
- **Always disable Developer Options / USB Debugging** on your Android phone before using banking or UPI apps.

## 5. Linux 7.4+ `rust_binder` & Waydroid Guardrail

- On Linux 7.4+ kernels transitioning to `rust_binder` (`CONFIG_ANDROID_BINDER_IPC_RUST`) and `/dev/binderfs`, as well as on **8 GB AMD/Intel laptops**, running a full Waydroid LXC container adds ~1.5–2.5 GiB RAM overhead and can hit kernel binder/transaction quirks.
- Waydroid also cannot pass hardware Google Play Integrity (`MEETS_STRONG_INTEGRITY`) required by Indian UPI/banking apps, and does not run in LiveCD (`rd.live.image`) mode.
- `kushagra-phone-mirror --check` reports `rust_binder` / `binder_linux` / `/dev/binderfs` status (waiting gracefully in LiveCD mode) and promotes `scrcpy` + KDE Connect as the primary universal Android continuity path.
