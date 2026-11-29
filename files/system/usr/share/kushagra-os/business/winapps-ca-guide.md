# Kushagra OS Indian Business Productivity & CA Tier Guide (TallyPrime 7.2 & WinApps)

This guide defines the honest hardware tiers, workflow capabilities, USB Digital Signature Certificate (DSC) boundaries, and licensing rules for running **TallyPrime 7.2** and Indian Chartered Accountant (CA) / GST / Income Tax tooling on **Kushagra OS (Fedora Atomic Kinoite 45)**.

---

## 1. Two-Tier Hardware & Workflow Comparison

| Capability / Workflow | **8 GB Standard Tier** (`ujust setup-tally-bottles`) | **16 GB Pro CA Tier** (`ujust setup-winapps` + `kushagra-india-dpi`) |
| :--- | :--- | :--- |
| **Runtime Architecture** | **Bottles** (`com.usebottles.bottles` Flatpak, Wine `win64` prefix `TallyPrime-7.2`) | **WinApps** (Local KVM/QEMU Windows 10/11 Pro/Enterprise VM + FreeRDP 3 RemoteApp over `127.0.0.1:3389`) |
| **RAM Requirement** | **8 GB RAM** official baseline (non-blocking advisory below 8 GB) | **>= 12 GB RAM** minimum (**16 GB+ RAM** recommended), **>= 45 GB** free SSD |
| **Windows License Needed?** | **No** (runs natively on Linux via Wine/Bottles) | **Yes** — requires user-supplied genuine **Windows 10/11 Pro or Enterprise** license |
| **Offline Ledger Accounting & Daybooks** | **Works** (fast, low RAM footprint) | **Works** (native Windows behavior) |
| **GSTR-1 / GSTR-3B JSON Export** | **Works** (export JSON from TallyPrime, upload manually via browser) | **Works** (both manual JSON and online flows) |
| **CUPS Thermal & Laser Voucher Printing** | **Works** (`--socket=cups` bridge exposes host IPP/USB printers) | **Works** (RDP printer redirection or network IPP) |
| **Devanagari / Hindi & Invoice Fonts** | **Works** (`Liberation` + `Noto Sans Devanagari` + `corefonts` staged in prefix) | **Works** (native Windows font stack) |
| **Native Windows Excel COM Automation Export** | **DOES NOT WORK** (no Microsoft Excel OLE/COM in Wine) | **Works** (with user-licensed Microsoft Office/Excel in Windows VM) |
| **Connected GST / e-Invoicing (IRP) / Connected Banking** | **Fragile / Unreliable** (Chromium/WebView2 embedded auth often breaks in Wine) | **Works** (native Windows WebView2 & TLS stack) |
| **Microsoft Print to PDF + USB DSC PDF Signing** | **DOES NOT WORK** cleanly in Wine/Bottles | **Works** (via Windows VM USB DSC passthrough or Linux host `kushagra-india-dpi`) |

> **Honest Bottom Line:**
> - Choose **8 GB Standard Tier (`ujust setup-tally-bottles`)** for day-to-day offline TallyPrime accounting, voucher printing, and manual GST JSON filing without needing a Windows license.
> - Choose **16 GB Pro CA Tier (`ujust setup-winapps`)** if your CA practice depends on **Connected GST / e-Invoicing (IRP)**, **Connected Banking**, **native Excel COM export**, or **Microsoft Print to PDF + USB DSC PDF signing**.

---

## 2. 8 GB Standard Tier: TallyPrime 7.2 via Bottles

Kushagra OS ships `/usr/share/kushagra-os/business/tally-bottles-profile.yaml` and `/usr/bin/kushagra-tally-setup` (`ujust setup-tally-bottles`).

### What `kushagra-tally-setup` Configures
1. Validates `/usr/share/kushagra-os/business/tally-bottles-profile.yaml` (`Name: TallyPrime-7.2`, `Arch: win64`, `dxvk: false`, `renderer: gl`, `windows_version: win10`).
2. Grants CUPS printing socket access to Bottles (`flatpak override --user --socket=cups com.usebottles.bottles`) so thermal POS and A4 laser printers configured in Linux CUPS appear in TallyPrime.
3. Initializes the `TallyPrime-7.2` Bottles prefix and copies `Liberation` + `Noto Sans Devanagari` fonts into `drive_c/windows/Fonts`.
4. Tracks required Bottles dependencies (`vcrun2015`, `dotnet48`, `allfonts`, `corefonts`) — install any pending dependencies in **Bottles GUI -> TallyPrime-7.2 -> Dependencies** before launching your user-supplied `TallyPrime` `setup.exe`.

### Useful Commands
```bash
# Inspect hardware RAM tier, profile validity, Bottles Flatpak & CUPS status (offline-safe)
kushagra-tally-setup --check

# Preview setup actions and compatibility disclosure without making changes
kushagra-tally-setup --dry-run

# Configure TallyPrime-7.2 bottle and CUPS bridge
ujust setup-tally-bottles
```

### Alternatives to Excel COM on 8 GB Systems
Because **native Microsoft Excel COM automation does not work under Wine/Bottles**, configure TallyPrime's **Export Format** to **Excel (Spreadsheet / `.xlsx`)** or **CSV / XML** without invoking live Excel COM, then open exported sheets in pre-installed **OnlyOffice Desktop Editors** (`org.onlyoffice.desktopeditors`).

---

## 3. 16 GB Pro CA Tier: WinApps KVM + FreeRDP 3 + `kushagra-india-dpi`

For CA firms and tax practitioners on **16 GB+ RAM** systems (with Intel VT-x / AMD-V enabled in UEFI), Kushagra OS combines:
- **`ujust setup-winapps`** (`/usr/libexec/kushagra-winapps-setup`): Local KVM/QEMU + FreeRDP 3 RemoteApp bridge bound strictly to loopback (`127.0.0.1:3389`, never exposed on LAN).
- **`kushagra-india-dpi` (`ujust setup-india-dpi`)**: Host-side PKCS#11 USB DSC (`ePass2003` / `HYP2003`), `p11-kit-server.socket`, CCA India Root CA trust, and containerized `Watchdata ProxKey` / `emSigner` / `emBridge` sidecar.

### Step-by-Step WinApps Setup
1. **Verify host KVM, RAM (>= 12 GB floor, 16 GB recommended), disk (>= 45 GB), and FreeRDP 3:**
   ```bash
   ujust setup-winapps check
   ```
2. **Stage the Windows VM with your genuine Windows 10/11 Pro or Enterprise ISO:**
   ```bash
   ujust setup-winapps install --iso /path/to/Windows11_Pro_x64.iso
   ```
   *(Allocate 8192 MiB guest RAM on 20 GB+ hosts, or 4096–6144 MiB on 16 GB hosts via `--ram-mb`.)*
3. **Inside Windows Pro/Enterprise VM:**
   - Complete Windows installation with your valid product key.
   - Enable **Remote Desktop** and apply WinApps `RDPApps.reg` so individual RemoteApp windows work.
   - Install your licensed **TallyPrime 7.2** and (if Excel COM export is needed) your licensed **Microsoft Office / Excel**.
   - Keep company Tally data on a backed-up shared folder (for example via RDP drive redirection to `~/Documents/TallyData`) so books remain accessible from Linux.

---

## 4. USB DSC Tokens, Connected GST, IRP e-Invoicing & PDF Signing

Indian tax workflows involve two distinct DSC paths. **Never allow both the Linux host `pcscd` and the Windows KVM guest to claim the same physical USB DSC device simultaneously.**

### Path A: Linux-Native GST / MCA / Income Tax / EPFO Signing (`kushagra-india-dpi`)
- Use `ujust setup-india-dpi` (and `ujust check-dsc-token`) for **Feitian ePass2003 / HYP2003** via host `pcscd.socket` + `p11-kit-server.socket` + CCA India Root CA, or the isolated `kushagra-india-dpi` sidecar for **Watchdata ProxKey** (`pcscd_wd`), **emSigner**, and **emBridge**.
- Best when using **TallyPrime Bottles** to export GSTR JSON and signing/uploading directly on GST, MCA V3, Income Tax, or EPFO portals from Firefox/Chromium on Kushagra OS.

### Path B: Windows VM USB DSC Passthrough (Microsoft Print to PDF + PDF Signing & Tally Connected GST)
1. Identify your USB DSC token Vendor/Product ID on the host:
   ```bash
   lsusb
   ```
2. Ensure no host signer (`emSigner` / active browser PKCS#11 lock) holds the token, then attach the USB device ID to the QEMU/KVM Windows VM launch arguments (`-device usb-host,vendorid=0x...,productid=0x...`).
3. Inside the WinApps Windows Pro/Enterprise session, install the official token driver / signer (e.g., ePass2003, ProxKey, emSigner) to run:
   - **Connected GST** and **e-Invoicing (IRP)** inside TallyPrime 7.2
   - **Connected Banking** via Windows WebView2
   - **Microsoft Print to PDF** followed by **USB DSC PDF signing** (e.g., emSigner / Adobe Reader / Java PDF signer)
   - **Native Windows Excel COM export** directly from TallyPrime reports

---

## 5. Licensing & Compatibility Honesty Policy

Kushagra OS strictly adheres to these principles:
1. **Zero Piracy or Activation Bypass:** Kushagra OS **never** bundles, downloads, fabricates, or activates Microsoft Windows, Microsoft Office, Adobe Acrobat, or proprietary TallyPrime binaries.
2. **Windows Edition Requirement:** WinApps RemoteApp requires **Windows 10/11 Pro, Enterprise, or Education** (supplied by the user with a genuine license). **Windows Home editions lack a RemoteApp RDP server.**
3. **No False Wine Promises:** Kushagra OS explicitly discloses that Wine/Bottles **cannot** provide Microsoft Excel COM automation, Microsoft Print to PDF + USB DSC PDF signing, or reliable WebView2 Connected GST/Banking. Use **WinApps Pro CA Tier** (or a clean dual-boot via `ujust reboot-windows`) when those Windows-native workflows are mandatory.
