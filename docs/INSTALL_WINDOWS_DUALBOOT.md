# Installing Kushagra OS Dual-Boot Alongside Windows (UEFI Guide)

This guide walks you through safely installing **Kushagra OS 45 (`v1.4.0` Public Beta)** alongside an existing **Windows 10 or Windows 11** installation without wiping Windows, BitLocker volumes, or the Windows Boot Manager.

> **ISO Size & Media:** `KushagraOS-45.iso` is **~5.09 GiB (~5.46 GB)** and requires an **8 GB or larger USB flash drive** (UEFI 64-bit x86_64).

---

## 1. Before You Start (Windows Preparation)

### Step A: Back Up & Suspend Windows BitLocker / Device Encryption
Shrinking the Windows volume or updating UEFI boot variables changes disk layout and TPM PCR measurements. Back up your recovery key and temporarily suspend BitLocker before partitioning:

1. **Back up your 48-digit BitLocker Recovery Key** at <https://aka.ms/myrecoverykey> (or save it to a separate USB drive / printout).
2. Open **Command Prompt as Administrator** (`Win+X` -> *Terminal (Admin)* or *Command Prompt (Admin)*) and check BitLocker status:
   ```cmd
   manage-bde -status
   ```
3. If `C:` shows **Protection On**, suspend BitLocker protection before shrinking or installing:
   ```cmd
   manage-bde -protectors -disable C:
   ```
   *(On Windows 11 Home with **Device Encryption**, go to **Settings -> Privacy & security -> Device encryption** and toggle it **Off**, or pause protection before continuing. You can re-enable BitLocker later with `manage-bde -protectors -enable C:` once dual-boot is verified.)*
4. **Disable Windows Fast Startup** so `C:` does not stay in a locked hibernation state:
   - Open **Control Panel -> Hardware and Sound -> Power Options -> Choose what the power buttons do -> Change settings that are currently unavailable**, uncheck **Turn on fast startup**, and save changes.

### Step B: Shrink Windows `C:` for `>= 40 GB` Unallocated Space
1. Press `Win+X` -> open **Disk Management** (`diskmgmt.msc`).
2. Right-click your primary Windows NTFS partition (`C:`) and choose **Shrink Volume...**.
3. Enter at least **`40960` MB (`40 GB`)** as the amount of space to shrink (**`>= 40 GB` unallocated space recommended**; `K-Installer` enforces a hard `20 GiB` floor, while `40 GB+` leaves room for Flatpaks, OS updates, and atomic `bootc` rollback deployments).
4. Click **Shrink** and leave the resulting region as **Unallocated** (black bar in Disk Management). **Do NOT format it or assign a drive letter.**

---

## 2. Download, Reassemble & Verify `KushagraOS-45.iso` on Windows

### Option A: Direct Single-File Download (Cloudflare R2 Mirror)
When a release includes a **Direct Single-File `.iso` Mirror** link in the GitHub Release notes, download `KushagraOS-45.iso` and `KushagraOS-45.iso-CHECKSUM` directly, then verify the SHA-256 hash in Command Prompt (`cmd.exe`):
```cmd
certutil -hashfile KushagraOS-45.iso SHA256
```
Compare the 64-character hex digest with the value inside `KushagraOS-45.iso-CHECKSUM`.

### Option B: Zero-Login GitHub Release Split Parts (`< 2 GiB` Each)
GitHub Releases enforces a `< 2 GiB` per-asset limit, so the release provides split parts (`KushagraOS-45.iso.part.00`, `KushagraOS-45.iso.part.01`, `KushagraOS-45.iso.part.02`, ...) alongside `KushagraOS-45.iso-CHECKSUM` and `SHA256SUMS`:

1. Download all `.part.*` files, `KushagraOS-45.iso-CHECKSUM`, and `SHA256SUMS` into the same folder (for example `C:\Users\<You>\Downloads\KushagraOS`).
2. Open **Command Prompt (`cmd.exe`)** — **do NOT use PowerShell**, because `copy` in PowerShell is an alias for `Copy-Item` and rejects `/b`:
   ```cmd
   copy /b KushagraOS-45.iso.part.00 + KushagraOS-45.iso.part.01 + KushagraOS-45.iso.part.02 KushagraOS-45.iso
   certutil -hashfile KushagraOS-45.iso SHA256
   ```
   *(Match the exact `.part.XX` filenames listed in the GitHub Release notes if a build splits into a different part count.)*
3. Confirm that the SHA-256 output from `certutil` matches `KushagraOS-45.iso-CHECKSUM` / `SHA256SUMS` byte-for-byte before flashing.

*(On Linux or macOS, reassemble and verify in one line: `cat KushagraOS-45.iso.part.* > KushagraOS-45.iso && sha256sum -c SHA256SUMS`, or `shasum -a 256 -c SHA256SUMS` on macOS.)*

---

## 3. Flash to an 8 GB+ USB Drive with Rufus (**DD Image Mode Only**)

1. Plug in an **8 GB or larger** USB flash drive (all existing data on the USB stick will be erased).
2. Download and launch **Rufus** (<https://rufus.ie/>).
3. Under **Device**, select your USB drive. Under **Boot selection**, click **SELECT** and pick `KushagraOS-45.iso`.
4. Click **START**. When Rufus pops up the *ISOHybrid image detected* prompt:
   - **Select: `Write in DD Image mode`**
   - > ⚠️ **CRITICAL:** **Do NOT choose ISO Image mode.** ISO mode alters the GRUB/EFI partition chain and breaks atomic boot validation.
5. Wait for Rufus to finish and safely eject the USB drive.
   *(Alternative verified flashers: **Fedora Media Writer** or **Ventoy** — see [HONEST-COMPATIBILITY.md](HONEST-COMPATIBILITY.md).)*

---

## 4. Boot from USB via UEFI Boot Menu

1. Fully shut down Windows (`Shift + Shut down` or restart cleanly after disabling Fast Startup).
2. Power on and tap your PC's one-time **UEFI Boot Menu** key:
   - **Dell / Lenovo / Acer / Gigabyte:** `F12`
   - **HP:** `Esc` then `F9`
   - **MSI / ASRock:** `F11`
   - **ASUS:** `F8` or `Esc`
   - **Apple Mac (Intel):** Hold `Option` (`⌥`) at chime
3. Choose the **UEFI** entry for your USB drive (never Legacy/CSM).
   - *Storage note:* If your Windows laptop uses **Intel RST / VMD RAID** and the internal NVMe SSD does not appear in Linux, switch SATA/VMD mode to **AHCI** in UEFI after configuring Windows Safe Boot so Windows continues booting cleanly.
   - *Troubleshooting boot:* If graphics fail to initialize on older GPUs, tap `Esc` within 1 second at the silent LiveCD boot prompt and select **Start Kushagra OS 45 Live (Verbose / Troubleshooting)** (`nomodeset`).

---

## 5. Guided Dual-Boot Installation (`K-Installer`)

Once the LiveCD loads, **K-Installer** (`/usr/bin/kushagra-installer`) opens automatically (or choose **Try Live Desktop** first and launch **Install Kushagra OS** or `ujust install-to-disk` later):

1. **Select Target Storage:**
   - Windows `NTFS`/`BitLocker` partitions, Microsoft Reserved/Recovery partitions, the existing **EFI System Partition (ESP)**, and the booted Live USB stick are **automatically locked** against accidental wipe.
   - Select the green **Unallocated free space (`>= 40 GB`)** slot you created in Step 1B.
   - Check the ESP free-space indicator: `K-Installer` preserves your existing Windows ESP (`--noformat`) and warns if less than `35 MiB` free space remains on the ESP.
2. **Offline `bootc` Deployment:**
   - `K-Installer` creates a `1 GiB` `ext4` `/boot` partition and a compressed `Btrfs` (`compress=zstd:1`) root with `var/home` subvolume, then deploys the signed offline OCI payload (`/run/initramfs/live/kushagra-oci`) directly via `bootc install to-filesystem`.
3. **Automatic Windows Boot Manager & ESP Hardening:**
   - **Windows `EFI/Microsoft` Protection:** Before deploying, `K-Installer` backs up `EFI/Microsoft` to RAM and verifies every file byte-for-byte via SHA-256 after `bootc` installation and `finalize` (automatically restoring from RAM if anything alters it).
   - **`EFI/Linux` ESP Guard (`kushagra-esp-guard`):** Protects `EFI/Linux` and dual-boot ESP state cleanly across bootloader operations and system updates.
   - **Update-Safe GRUB2 Menu (`kushagra-dualboot-grub`):** Writes strictly `/boot/grub2/custom.cfg` (`timeout_style=menu`, `timeout=4`, chainloading `bootmgfw.efi` by FAT32 EFI UUID) sourced by `bootupd`'s `41_custom.cfg` so **Windows Boot Manager** remains in your GRUB menu even after atomic OS updates.
4. **Reboot into Stage 2 Setup (`kushagra-setup`):**
   - Remove the USB drive when prompted and reboot into **Stage 2 OOBE (`kushagra-setup`)** to create your user account, pick English (`en_IN`) or हिन्दी (`hi_IN`), and choose your desktop mode (`mac-glass` or `windows-11`).
   - Need to jump back into Windows once from Kushagra OS without touching UEFI `BootOrder`? Run:
     ```bash
     ujust reboot-windows
     ```

---

## 6. Atomic Updates & Rollback Recovery

Kushagra OS is an immutable `bootc` operating system—every update stages as a complete, signed OS deployment:

```bash
# Inspect active and previous OS deployments
sudo bootc status

# Apply atomic updates (reboot when ready)
sudo bootc upgrade && sudo systemctl reboot

# Instant atomic rollback to the previous working OS image
sudo bootc rollback && sudo systemctl reboot
```

- **GRUB Menu Recovery:** If an interrupted power cut or regression ever stops boot, select the **previous OSTree/bootc deployment** in the GRUB2 boot menu (Kushagra OS also ships offline `greenboot-rs` health checks that automatically roll back after `2` failed boots).
- **Diagnostics:** Run `sudo kushagra-health-check` or generate a redacted beta report with `kushagra-bug-report`.
