# Kushagra OS — India Digital Public Infrastructure (DPI) & DSC Subsystem

Kushagra OS provides a zero-friction native OpenSC / PC/SC stack for CCID USB
Digital Signature Certificate (DSC) tokens alongside an isolated Fedora 45
Podman/Distrobox sidecar for legacy/proprietary Indian portal signers.

## Quick Start

```bash
# 1. Enable pcscd.socket, user p11-kit-server.socket, and Flatpak browser bridges
ujust setup-india-dpi
# (or run directly: kushagra-india-dpi setup)

# 2. Run full diagnostic check (add --json for machine telemetry)
kushagra-india-dpi doctor

# 3. Import official CCA India Root CA certificates downloaded from https://cca.gov.in/
kushagra-india-dpi import-cca ~/Downloads/CCAIndia2022.cer

# 4. Provision isolated sidecar ONLY if you need Watchdata ProxKey, mToken,
#    emSigner, emBridge, or NICDSign
kushagra-india-dpi sidecar setup
```

---

## Hardware & Signer Compatibility Matrix

| Device / Software | Mode | Notes & Honest Boundaries |
| --- | --- | --- |
| **Feitian `ePass2003` / Hypersecu `HYP2003`** | **Host Native (Zero-Friction)** | Uses host `pcscd.socket` + `opensc` + `pcsc-lite-ccid` + `p11-kit-server.socket` (`/usr/lib64/opensc-pkcs11.so`). Works in native and Flatpak Firefox/Chromium via `p11-kit-client.so`. |
| **Watchdata `ProxKey`** | **Isolated Sidecar Only** | Proprietary `pcscd_wd` daemon clashes with host `pcscd` and requires writable `/usr` directories. Inside `kushagra-dpi-sidecar`, `pcscd_wd` is strictly confined to the container namespace and never touches host `/usr` or `/run/pcscd`. |
| **`mToken` (CryptoID)** | **Isolated Sidecar** | Proprietary vendor middleware staged in `~/.local/share/kushagra-dpi/vendors` (`/opt/dpi-vendors`) with `pcsc-lite`, `libusb1`, and `libusb-compat-0.1`. |
| **GST / MCA V3 `emSigner`** | **Isolated Sidecar (`--net=host`)** | Binds loopback ports `1585` (primary) and fallbacks `2095`, `2568`, `2868`, `4587`. Check port collisions with `kushagra-dpi-doctor`. |
| **Income Tax / DGFT `emBridge`** | **Isolated Sidecar (`--net=host`)** | Modern `emBridge` ships a **Java-free x64 Linux runtime**. Stage vendor archive under `~/.local/share/kushagra-dpi/vendors`. |
| **`NICDSign`** | **Isolated Sidecar** | Fedora 45 retired `java-1.8.0-openjdk-headless` (removed in Fedora 42+). Sidecar installs `java-25-openjdk-headless`; if a legacy `NICDSign` `.jar` requires Java 8 + JavaFX, stage a user-supplied JRE 8 + OpenJFX bundle in `/opt/dpi-vendors/jre8`. |
| **EPFO / MCA / GST / Income Tax Portals** | **Host Browser + Sidecar** | Requires CCA India Root CA trust (`cca.gov.in`), Chromium localhost TLS exemption (`chrome://flags/#allow-insecure-localhost`), and Private Network Access (PNA) allowance for `127.0.0.1`. |
| **Mantra MFS110 / Morpho 1300 E3 (L1 Aadhaar RD)** | **Not Supported** | L1 biometric Aadhaar RD vendors do not ship verified Fedora Atomic Linux drivers. |

---

## Upstream Bug Mitigations Applied

1. **Flatpak Bug `#6740` (`p11-kit-client.so` vs `p11-kit-proxy.so`):**
   - `p11-kit-flatpak-setup.sh` sets persistent Flatpak overrides:
     `flatpak override --user --filesystem=xdg-run/p11-kit/pkcs11` for `org.mozilla.firefox` and `org.chromium.Chromium`.
   - Configures `~/.config/pkcs11/modules/p11-kit-proxy.module` with `/usr/lib64/pkcs11/p11-kit-client.so` (`disable-in: p11-kit-server, p11-kit-remote`) and provides Firefox `pkcs11.txt` guidance targeting `/run/user/$UID/p11-kit/pkcs11`.

2. **Red Hat Bugzilla `RHBZ 1745920` (`opensc-onepin` Scoping):**
   - Multi-PIN Indian DSC tokens can be broken or locked out if `onepin-opensc-pkcs11.so` intercepts non-Firefox PKCS#11 lookups.
   - `p11-kit-flatpak-setup.sh` writes `~/.config/pkcs11/modules/opensc-onepin.module` with `enable-in: firefox` and separates full `/usr/lib64/opensc-pkcs11.so` in `~/.config/pkcs11/modules/opensc.module` with `disable-in: firefox`.

3. **KDE Bug `510008` (Flatpak Okular PDF DSC Validation):**
   - Flatpak `org.kde.okular` hits KDE Bug `510008` when validating DSC PDF signatures unless an NSS/Flatpak bridge or native Firefox / Acrobat-bridge / WinApps is used. Prefer Firefox's PDF viewer or WinApps when verifying or signing official MCA/GST/ITR PDFs.

---

## Sidecar Isolation Architecture

The sidecar image is built from `/usr/share/kushagra-os/dpi/Containerfile.dpi-sidecar` (`quay.io/fedora/fedora:45`) and runs rootless with:

- `--net=host` (so portal pages in your host browser reach `127.0.0.1:1585` and fallback ports directly)
- `--device /dev/bus/usb` (USB token passthrough; plug the token in before `sidecar start` if not hot-detected)
- `--security-opt label=disable`
- `-v ~/.local/share/kushagra-dpi/vendors:/opt/dpi-vendors:rw`
- **No host `/run/pcscd` mount**: prevents Watchdata `pcscd_wd` and host `pcscd` from colliding over the PC/SC Unix socket.

---

## Browser TLS & Localhost Signer Notes

- **Chromium / Chrome:** Local GST, MCA, Income Tax, and DGFT signing bridges serve self-signed TLS on `127.0.0.1`. Enable `chrome://flags/#allow-insecure-localhost` (or open `https://127.0.0.1:1585` once and accept the certificate warning) and allow **Private Network Access** prompts when HTTPS portals connect to `127.0.0.1`.
- **CCA India Root CA:** Download official `.cer` / `.crt` bundles directly from <https://cca.gov.in/> (*Root CA of India -> Root Certificate* / *CA Certificates*), verify SHA-256 fingerprints (`verifyroot@cca.gov.in`), and import them with `kushagra-india-dpi import-cca <file.cer>`.
