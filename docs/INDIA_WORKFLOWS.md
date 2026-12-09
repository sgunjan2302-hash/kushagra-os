# Kushagra OS India Workflows, Continuity, AI & Lab Fleet Guide (`v1.4.0`)

Kushagra OS is engineered for daily Indian desktop workflows—combining privacy-first Android continuity, an `Alt+Space` command & GST launcher, `0 MB` idle local AI, phonetic Devanagari typing, TallyPrime / WinApps CA guidance, USB DSC smart-card tooling, and reproducible lab/SMB fleet management.

---

## 1. Android Continuity & Zero-Log OTP Bridge (`kushagra-otp-watch` / `kushagra-otp-bridge`)

### Pairing Your Android Phone (QR in Control Center)
1. Install **KDE Connect** on your Android phone and connect to the same Wi-Fi network (Kushagra OS's `kushagra-workstation` `firewalld` zone permits `kdeconnect` TCP/UDP `1714–1764` and `mdns` automatically).
2. Open **Control Center -> Android Continuity** (`kushagra-control-center --page continuity`, or press `Alt+Space` and run `Pair Android Phone`).
3. Click **Pair via QR** (rendered locally with `qrencode`) or scan nearby devices to pair.
   - *Clipboard Safety:* Automatic clipboard broadcast (`clipboard_sync=false`, `shareClipboardOnConnect=false` in `/etc/xdg/kdeconnect/kushagra-continuity-defaults.conf`) is **disabled by default** so shared devices never sniff copied passwords.

### Zero-Log In-Memory OTP Bridge
`kushagra-otp-watch.service` (`/usr/libexec/kushagra-otp-watch`) and D-Bus bridge `/usr/libexec/kushagra-otp-bridge` (`org.kushagra.OtpBridge`) detect incoming **4–8 digit** Indian bank, UPI, Aadhaar, and portal OTPs (English, Hinglish, and Devanagari digits) from KDE Connect notifications/conversations while filtering out phone numbers, `₹`/Rs. currency amounts, dates, UPI reference numbers, and postal PINs.

- **Zero Plaintext Disk or Log Storage:**
  - Strictly **in-memory only**: zero disk writes, zero SQLite databases, and zero file log handlers.
  - Raw SMS text, sender numbers, and OTP digits are **never** written to `stdout`, `stderr`, or `journald`.
  - Ephemeral nonces expire from RAM in **60 seconds**; copying pipes to Wayland `wl-copy` via `stdin` (never command-line arguments) with conditional **60-second clipboard auto-wipe** (`auto_clear_otp_seconds=60`).
  - Verify locally anytime:
    ```bash
    /usr/libexec/kushagra-otp-watch --self-test "HDFC Bank: 482910 is your OTP for UPI." --json
    ```

### Virtual Display Mirroring (`ujust setup-phone-mirror`)
- Launch Android screen/virtual-display mirroring over `scrcpy` with `kushagra-phone-mirror` (`ujust setup-phone-mirror`).
- **Banking / UPI Honesty Reminder:** `scrcpy` requires Android **Developer Options / USB Debugging**; Indian UPI and banking apps (**GPay, PhonePe, Paytm, BHIM, SBI YONO**) actively block transactions while Developer Options are on. Always disable Developer Options before banking, and note that Waydroid **cannot** pass hardware Google Play Integrity (`MEETS_STRONG_INTEGRITY`).

---

## 2. `Alt+Space` Super Command HUD (`kushagra-hud-cli` / `hud_engine.py`)

Press **`Alt+Space`** (bound to `org.kushagra.launchpad` in `mac-glass` and `kglobalshortcutsrc`) to launch the Super Command HUD:

- **Safe AST Calculator:** Strict Python `ast.parse` whitelisted arithmetic (`+`, `-`, `*`, `/`, `//`, `%`, bounded `**` — zero `eval()`/`exec()`).
- **Indian GST & Reverse-GST:**
  - Add GST with CGST/SGST split: `15000 + 18%` (or `15000 + 18% gst`) -> `17700` (`CGST 1350 + SGST 1350`).
  - Reverse-GST extraction: `11800 - 18% gst` -> `10000` (`GST 1800`).
  - Percentage discount: `15000 - 18%` -> `12300`.
- **Instant Unit & Indian Numbering Conversions:** Storage (`2 gb to mb`, `GiB`), length, mass, temperature (`100 c to f`), time, and Indian currency units (`paise`, `INR`/`Rs`, `lakh`, `crore`).
- **Fuzzy Apps, Control Center & Quick Actions:** Jump straight to Control Center pages (`continuity`, `kai`, `india`, `desktop`, `system`), `Switch Light/Deep Mode`, `Toggle Glass`, `Health Check`, or `Lock Screen`.
- **`0 MB` Idle Local RAG Search (`? <query>`):** Opening the HUD or running math/app/action searches **never** contacts or wakes `k-ai-ragd`. Only an explicit **`? <query>`** prefix (or `--mode rag`) queries `127.0.0.1:11437/v1/query` (`k-ai-ragd.socket`).

---

## 3. `Ai साथी` Offline Local AI (`0 MB` Idle & Study Mode)

Open **Ai साथी** via **`Meta+Space`** (`k-ai-drawer`) or the Top HUD sparkle icon:

- **Strict `0 MB` Idle Architecture:** `k-ai-engine.socket` (`127.0.0.1:11435`), `k-ai-voice.socket` (`127.0.0.1:11436`), and `k-ai-ragd.socket` (`127.0.0.1:11437`) remain inactive at `0 MB` RSS until explicitly invoked, and auto-unload after idle timeout (`k-ai.slice` memory ceiling + VRAM governor auto-stepping glass to Tier 2 during inference).
- **Hardware-Tiered Models (`ujust k-ai-status` / `ujust ai-bench`):**
  - `<= 6.5 GiB` RAM: `Tier 1 (cloud_only)` (`0 MB` local model RAM; optional KWallet-stored Cloud key).
  - `8 GB` class (`< 14.5 GiB`): `Tier 2 (local_medium)` (`Qwen2.5-3B-Instruct-Q4_K_M.gguf`, `ctx=4096`, Vulkan offload).
  - `16 GB+` class (`>= 14.5 GiB`): `Tier 3 (local_large)` (`Qwen2.5-7B-Instruct-Q4_K_M.gguf`, `ctx=8192`; caps to `3B` on `< 3.5 GiB` VRAM).
  - *Policy:* `sarvam-1` base weights are never shipped as a conversational assistant.
- **Socratic Study Mode (`अध्ययन मोड`):** Defined in `/usr/share/kushagra-os/kai/modes/socratic-tutor.md` with byte-stable `kv_cache_prefix_invariant: true` for fast llama.cpp KV-cache reuse, 0–5 skill mapping, one-question-at-a-time mastery checks, and inline local RAG citations (`[filename · p.N]`) across English, हिन्दी (Devanagari), and Hinglish.
- **Local Document RAG & Offline Voice:** Index opt-in `~/Documents` and `~/Notes` (SQLite FTS5 `remove_diacritics 0` preserving Devanagari *matras* + `sqlite-vec`) via `ujust rag-reindex` / `ujust rag-status`, and manage offline Hindi/Hinglish voice models with `ujust voice-models` / `ujust voice-bench` or capture screen text via `k-ai-ocr` (`Ctrl+Shift+A`).

---

## 4. Fcitx5 + m17n Wayland Indic Typing

- Pre-configured with **`fcitx5`**, **`fcitx5-m17n`**, **`m17n-db`**, **`kcm-fcitx5`**, and **`lohit-devanagari-fonts`** (`keyboard-in-eng` + `m17n_hi_itrans` phonetic Devanagari in `/etc/skel/.config/fcitx5/profile`).
- **Plasma 6 Wayland Input Fix:** KWin launches Fcitx5 via the native Wayland Virtual Keyboard protocol (`InputMethod[$i]` locked in `kwinrc`) and exports **only** `XMODIFIERS=@im=fcitx` in `/etc/environment` (never global `GTK_IM_MODULE` or `QT_IM_MODULE`) so Electron, Firefox, and Dolphin never hit candidate-popup freezes.
- The Top HUD displays a live **`अ/A`** keyboard layout indicator.

---

## 5. TallyPrime 7.2, WinApps & Windows App Launching (`kushagra-tally-setup`, `kushagra-winrun`)

| Workflow | **8 GB Standard Tier (`ujust setup-tally-bottles`)** | **16 GB Pro CA Tier (`ujust setup-winapps`)** |
| :--- | :--- | :--- |
| **Stack** | **Bottles** (`com.usebottles.bottles` Flatpak, Wine `win64` prefix `TallyPrime-7.2`, CUPS socket bridge, `Liberation` + `Noto Sans Devanagari`) | **WinApps** local KVM/QEMU Windows 10/11 Pro/Ent VM + FreeRDP 3 RemoteApp (`127.0.0.1:3389`, user-owned license) |
| **Supported Tasks** | Offline ledgers, daybooks, inventory, GSTR-1/GSTR-3B JSON export, CUPS thermal/laser voucher printing | Connected GST, e-Invoicing (IRP), Connected Banking, native Microsoft Excel COM export, MS Print to PDF + USB DSC PDF signing |

- **Double-Click `.exe` / `.msi` Launcher (`/usr/bin/kushagra-winrun`):** Automatically dispatches local Windows installers/apps via `umu-run` or your configured `Bottles` prefix (`KushagraApps`), while safely blocking remote `smb://` / `mtp://` URIs until copied locally.
- **No Piracy:** Kushagra OS never bundles or activates Windows, Office, or TallyPrime binaries. See `/usr/share/kushagra-os/business/winapps-ca-guide.md` (`kushagra-tally-setup winapps-guide`).

---

## 6. PKCS#11 USB DSC Tokens & India DPI (`ujust check-dsc-token`, `ujust setup-india-dpi`)

```bash
# Diagnose connected smart-card readers and PKCS#11 slots
ujust check-dsc-token

# Enable pcscd.socket, p11-kit-server.socket & Flatpak browser bridges
ujust setup-india-dpi
kushagra-india-dpi doctor
kushagra-india-dpi import-cca ~/Downloads/CCAIndia2022.cer
```

- **Feitian `ePass2003` / Hypersecu `HYP2003`:** Works natively on the host via `pcscd.socket` + `opensc` + `pcsc-lite-ccid` + `p11-kit-server.socket` (with `Flatpak #6740` and `RHBZ 1745920` `opensc-onepin` Firefox scoping pre-applied).
- **Watchdata `ProxKey` / `mToken` / `emSigner` / `emBridge` / `NICDSign`:** Isolated rootless Podman Fedora 45 sidecar (`kushagra-india-dpi sidecar setup`) keeps proprietary `pcscd_wd` and vendor binaries strictly outside the host OS.
- **Mantra MFS110 / Morpho MSO 1300 E3 (L1 Aadhaar Biometric RD):** **Not supported** — no verified public L1 biometric RD service exists for immutable Fedora Atomic Linux.

---

## 7. Reproducible College Lab & SMB `bootc` Fleet Deployment

Kushagra OS is designed for reproducible lab and small-office rollouts where every workstation runs the identical signed OS image:

1. **Zero-Internet Offline Imaging:** Flash `KushagraOS-45.iso` (`5.09 GiB`, offline seekable OCI payload `/run/initramfs/live/kushagra-oci`) and deploy identically across lab PCs using `K-Installer` (`Btrfs` + atomic `bootc` + `cosign.pub` signature enforcement).
2. **Local LAN Digest-Pinned Update Mirror (`ujust setup-lan-mirror`):** Point lab/office seats to a single local OCI cache/mirror without weakening security:
   ```bash
   sudo /usr/libexec/kushagra-lan-mirror set 192.168.1.50:5000
   # Writes /etc/containers/registries.conf.d/90-kushagra-lan-mirror.conf
   # Strictly scoped to ghcr.io/sgunjan2302-hash/kushagra-os with pull-from-mirror = "digest-only"
   ```
   Upstream `ghcr.io` remains authoritative for tags and `cosign` signatures, while bulk layer blobs pull at LAN speed.
3. **Lab Resilience & Security Defaults:**
   - **Self-Healing Updates:** `greenboot-rs` automatically rolls back after `2` failed boots (offline checks only).
   - **Captive-Portal-Safe DNS:** Quad9 (`9.9.9.9`) with `DNSOverTLS=opportunistic` (and `ujust kavach-dns off` bypass for restrictive portals).
   - **USB BadUSB Protection:** Opt-in `ujust usb-lock lock` / `ujust setup-usbguard` protecting active HID keyboards/mice.
