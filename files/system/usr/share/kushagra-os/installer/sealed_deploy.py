#!/usr/bin/env python3
"""Kushagra OS v0.8.0: Fresh-Install Sealed Verified Boot (composefs + systemd-boot + XBOOTLDR).

Preserves untouched Windows ESP cleanly at `/efi` (NEVER `/boot/efi`), creates a
dedicated 1.5 GiB VFAT XBOOTLDR partition at `/boot` (GPT GUID BC13C2FF-59E6-4262-A352-B275FD6F7172),
formats an fs-verity compatible root (`ext4 -O verity` with safe fallback), deploys
the OCI payload offline via `bootc install to-filesystem --composefs-backend --bootloader=systemd`
inside the Fedora 45 crun 1.31 `--rbind / /run/kushagra-podman-rootfs` workaround,
synthesizes a unified kernel image under `/boot/EFI/Linux/*.efi` via `ukify` when needed,
and leaves `/efi` as the sole ESP mountpoint while verifying Windows EFI byte-for-byte via SHA256.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

XBOOTLDR_GUID = "BC13C2FF-59E6-4262-A352-B275FD6F7172"
XBOOTLDR_SIZE_MIB = 1536  # 1.5 GiB VFAT per systemd 258.2+ XBOOTLDR contract
ESP_SIZE_MIB = 512
MIN_EXT4_BYTES = 16 * 1024 * 1024 * 1024
BIOS_FASTBOOT_WARNING = (
    "[ADVISORY] Some motherboard firmwares with UEFI/BIOS Fast Boot enabled skip non-ESP "
    "XBOOTLDR (/boot) partitions during early storage enumeration. Disable Fast Boot in UEFI "
    "setup if Kushagra OS entries do not appear in systemd-boot."
)


def plan_sealed_layout(target: dict, existing_esp: dict | None) -> dict:
    """Compute non-destructive GPT layout plan separating /efi (Windows ESP) and /boot (XBOOTLDR)."""
    esp_path = str(
        target.get("espPath")
        or (existing_esp.get("partPath") if isinstance(existing_esp, dict) else "")
        or ""
    ).strip()
    has_existing_esp = bool(esp_path)
    has_windows = bool(target.get("hasWindows")) or has_existing_esp
    timeout_sec = 4 if has_windows else 0
    return {
        "track": "sealed-uki",
        "bootloader": "systemd",
        "composefs_backend": True,
        "esp_mountpoint": "/efi",
        "esp_create_new": not has_existing_esp,
        "esp_existing_part": esp_path if has_existing_esp else None,
        "esp_touch_windows": False,
        "boot_mountpoint": "/boot",
        "boot_fstype": "vfat",
        "boot_size_mib": XBOOTLDR_SIZE_MIB,
        "boot_part_guid": XBOOTLDR_GUID,
        "boot_part_flags": ["bls_boot"],
        "root_mountpoint": "/",
        "root_fstype": "ext4",
        "root_mkfs_opts": ["-O", "verity"],
        "loader_conf": {
            "default": "@saved",
            "timeout": timeout_sec,
            "console_mode": "keep",
            "auto_entries": True,
        },
        "warnings": [BIOS_FASTBOOT_WARNING],
    }


def _lazy_import_base():
    import bootc_deploy as base  # noqa: WPS433

    return base


def _resolve_part_number(dev_path: str) -> int:
    res = subprocess.run(
        ["lsblk", "-no", "PARTN", dev_path],
        capture_output=True, text=True, check=False,
    )
    txt = (res.stdout or "").strip()
    if txt.isdigit():
        return int(txt)

    kname = os.path.basename(os.path.realpath(dev_path))
    part_sys = f"/sys/class/block/{kname}/partition"
    if os.path.isfile(part_sys):
        with open(part_sys, "r", encoding="utf-8") as fp:
            val = fp.read().strip()
        if val.isdigit():
            return int(val)

    match = re.search(r"(\d+)$", dev_path)
    if match:
        return int(match.group(1))
    raise RuntimeError(f"Could not determine partition number for {dev_path}")


def _apply_xbootldr_guid(disk_path: str, part_num: int, part_path: str) -> None:
    """Ensure GPT type GUID is strictly XBOOTLDR (BC13C2FF-59E6-4262-A352-B275FD6F7172)."""
    base = _lazy_import_base()
    base._run_checked(["parted", "-s", disk_path, "set", str(part_num), "bls_boot", "on"])
    if shutil.which("sfdisk"):
        subprocess.run(
            ["sfdisk", "--part-type", disk_path, str(part_num), XBOOTLDR_GUID],
            capture_output=True, text=True, check=False,
        )
    if shutil.which("partprobe"):
        subprocess.run(["partprobe", disk_path], capture_output=True, check=False)
    subprocess.run(["udevadm", "settle", "--timeout=10"], capture_output=True, check=False)

    res = subprocess.run(
        ["lsblk", "-no", "PARTTYPE", part_path],
        capture_output=True, text=True, check=False,
    )
    ptype = (res.stdout or "").strip().lower()
    if ptype != XBOOTLDR_GUID.lower():
        raise RuntimeError(f"XBOOTLDR GUID mismatch on {part_path}: got {ptype!r}, expected {XBOOTLDR_GUID.lower()!r}")


def _resolve_gap_bounds(target: dict, disk_path: str, emit) -> tuple[int, int]:
    base = _lazy_import_base()
    needs_init_gpt = bool(target.get("needsInitGpt"))
    if needs_init_gpt:
        if base._list_disk_partition_children(disk_path):
            raise RuntimeError(f"Refused to initialize GPT on {disk_path}: existing partition(s) detected.")
        base._emit(emit, 8, f"Initializing GPT partition table on blank disk {disk_path}...", [
            f"Running parted mklabel gpt on blank disk {disk_path}",
        ])
        base._run_checked(["parted", "-s", disk_path, "mklabel", "gpt"])
        subprocess.run(["udevadm", "settle", "--timeout=10"], capture_output=True, check=False)

    free_gaps, _ = base._list_parted_state(disk_path)
    if not free_gaps:
        raise RuntimeError(f"No unallocated free regions found on {disk_path}.")

    if needs_init_gpt:
        gap = max(free_gaps, key=lambda g: g["size"])
        bound_start = gap["start"]
        bound_end = gap["end"]
    else:
        raw_start = target.get("startBytes") if target.get("startBytes") is not None else target.get("gapStartBytes")
        req_start = int(raw_start)
        req_end = req_start + int(target["sizeBytes"]) - 1

        matching = [
            g for g in free_gaps
            if g["start"] <= req_end and g["end"] >= req_start and abs(g["start"] - req_start) <= base.MIB
        ]
        if not matching:
            matching = [
                g for g in free_gaps
                if g["start"] <= req_start and g["end"] >= req_end
            ]
        if not matching:
            raise RuntimeError(
                f"Requested unallocated region [{req_start}, {req_end}] on {disk_path} "
                "no longer matches live partition table; aborting without changes."
            )
        gap = max(matching, key=lambda g: g["size"])
        bound_start = max(gap["start"], req_start)
        bound_end = min(gap["end"], req_end)

    alloc_start = ((bound_start + base.MIB - 1) // base.MIB) * base.MIB
    alloc_end_excl = ((bound_end + 1) // base.MIB) * base.MIB
    if alloc_start < gap["start"] or (alloc_end_excl - 1) > gap["end"] or alloc_end_excl <= alloc_start:
        raise RuntimeError(
            f"Aligned bounds [{alloc_start}, {alloc_end_excl - 1}] exceed live free gap "
            f"[{gap['start']}, {gap['end']}] on {disk_path}."
        )
    return alloc_start, alloc_end_excl


def _prepare_sealed_storage(target: dict, emit) -> tuple[str, str, int, str, bool]:
    """Create 1.5 GiB VFAT XBOOTLDR (/boot) + ext4(-O verity) root keeping Windows ESP intact for /efi."""
    base = _lazy_import_base()
    disk_path = str(target["diskPath"]).strip()
    existing_esp = str(
        target.get("espPath")
        or ((target.get("existingEsp") or {}).get("partPath") if isinstance(target.get("existingEsp"), dict) else "")
        or ""
    ).strip()

    if target.get("kind") != "unallocated":
        raise RuntimeError(
            "Fresh-Install Sealed Verified Boot requires an unallocated GPT gap (>= 22 GiB) "
            "to allocate the dedicated 1.5 GiB VFAT XBOOTLDR partition alongside your untouched Windows ESP."
        )

    base._emit(emit, 6, "Inspecting GPT layout for XBOOTLDR + Sealed Verified Boot...", [
        BIOS_FASTBOOT_WARNING,
    ])
    alloc_start, alloc_end_excl = _resolve_gap_bounds(target, disk_path, emit)

    needed_mib = XBOOTLDR_SIZE_MIB + (0 if existing_esp else ESP_SIZE_MIB)
    available_bytes = alloc_end_excl - alloc_start
    if available_bytes - (needed_mib * base.MIB) < MIN_EXT4_BYTES:
        raise RuntimeError(
            f"Aligned free space ({available_bytes // (1024 ** 3)} GiB) is insufficient "
            "for EFI/1.5 GiB XBOOTLDR + >=16 GiB sealed root."
        )

    cursor = alloc_start
    if existing_esp:
        esp_dev = existing_esp
        base._ensure_partition_unmounted(esp_dev, "preserved EFI partition")
        base._emit(emit, 9, f"Preserving existing Windows ESP for /efi ({esp_dev})...", [
            f"Untouched Windows ESP {esp_dev} will mount strictly at /efi (NEVER overflowed with kernel/initrd).",
        ])
    else:
        esp_end = cursor + (ESP_SIZE_MIB * base.MIB) - 1
        esp_dev = base._create_gpt_partition(disk_path, "EFI", "fat32", cursor, esp_end, set_esp=True)
        cursor = esp_end + 1
        base._wipe_signatures(esp_dev)
        base._run_checked(["mkfs.fat", "-F", "32", "-n", "EFI", esp_dev])

    xboot_end = cursor + (XBOOTLDR_SIZE_MIB * base.MIB) - 1
    base._emit(emit, 12, "Creating dedicated 1.5 GiB VFAT XBOOTLDR partition for /boot...", [
        f"Allocating {XBOOTLDR_SIZE_MIB} MiB VFAT XBOOTLDR ({XBOOTLDR_GUID}) on {disk_path}...",
    ])
    # Mark temporarily as ESP during bootc 1.17.1 --bootloader=systemd deployment (which writes
    # initramfs/vmlinuz onto /boot/efi), then switch cleanly to XBOOTLDR before writing /efi.
    boot_dev = base._create_gpt_partition(disk_path, "kushagra_xboot", "fat32", cursor, xboot_end, set_esp=True)
    cursor = xboot_end + 1
    boot_num = _resolve_part_number(boot_dev)
    base._wipe_signatures(boot_dev)
    base._run_checked(["mkfs.fat", "-F", "32", "-n", "KUSHAGRA_XB", boot_dev])

    root_end = alloc_end_excl - 1
    base._emit(emit, 15, "Creating fs-verity compatible root filesystem...", [
        f"Allocating sealed ext4 root partition ({cursor}B..{root_end}B) on {disk_path}...",
    ])
    root_dev = base._create_gpt_partition(disk_path, "kushagra_os", "ext4", cursor, root_end)
    base._wipe_signatures(root_dev)

    verity_res = subprocess.run(
        ["mkfs.ext4", "-F", "-O", "verity", "-L", "kushagra_sealed_os", root_dev],
        capture_output=True, text=True, check=False,
    )
    verity_enabled = verity_res.returncode == 0
    if not verity_enabled:
        base._emit(emit, 17, "Falling back cleanly without ext4 verity feature flag...", [
            f"[WARN] mkfs.ext4 -O verity unavailable ({(verity_res.stderr or '').strip()}); formatting standard ext4 + --allow-missing-verity.",
        ])
        base._run_checked(["mkfs.ext4", "-F", "-L", "kushagra_sealed_os", root_dev])

    subprocess.run(["udevadm", "settle", "--timeout=10"], capture_output=True, check=False)
    return root_dev, boot_dev, boot_num, esp_dev, verity_enabled


def _mirror_esp_bootc_metadata(sysroot_efi: str, sysroot_boot: str, emit) -> None:
    """Mirror compact BLS Type1 metadata onto ESP for bootc 1.17+ status introspection.

    bootc 1.17.1 scans the GPT ESP for loader/entries/*.conf even when UKI/kernels live on
    XBOOTLDR (/boot). Using a zz-* filename keeps XBOOTLDR entries unshadowed and hidden in
    systemd-boot's menu while letting `bootc status --json` verify the composefs deployment.
    """
    base = _lazy_import_base()
    src_entries = os.path.join(sysroot_boot, "loader", "entries")
    dst_loader = os.path.join(sysroot_efi, "loader")
    dst_entries = os.path.join(dst_loader, "entries")
    os.makedirs(dst_entries, mode=0o755, exist_ok=True)
    src_srel = os.path.join(sysroot_boot, "loader", "entries.srel")
    if os.path.isfile(src_srel):
        shutil.copyfile(src_srel, os.path.join(dst_loader, "entries.srel"))
    if os.path.isdir(src_entries):
        confs = sorted(f for f in os.listdir(src_entries) if f.endswith(".conf"))
        if confs:
            shutil.copyfile(
                os.path.join(src_entries, confs[0]),
                os.path.join(dst_entries, "zz-bootc-composefs-meta.conf"),
            )
            base._emit(emit, 94, "Mirrored compact composefs BLS metadata to /efi/loader/entries...", [
                f"Staged zz-bootc-composefs-meta.conf ({confs[0]}) on ESP for bootc status compliance.",
            ])


def _write_loader_conf(
    sysroot_efi: str,
    dual_boot: bool,
    emit,
    default_entry: str = "@saved",
) -> None:
    base = _lazy_import_base()
    loader_dir = os.path.join(sysroot_efi, "loader")
    os.makedirs(loader_dir, mode=0o755, exist_ok=True)
    timeout_val = 4 if dual_boot else 0
    loader_txt = (
        "# Kushagra OS v0.8.0 systemd-boot configuration (XBOOTLDR + composefs)\n"
        f"timeout {timeout_val}\n"
        f"default {default_entry}\n"
        "console-mode keep\n"
        "auto-entries yes\n"
    )
    loader_path = os.path.join(loader_dir, "loader.conf")
    with open(loader_path, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(loader_txt)
    base._emit(emit, 95, "Configured systemd-boot loader.conf...", [
        f"Wrote {loader_path} (timeout={timeout_val}, default={default_entry}, dual_boot={dual_boot}).",
    ])


def _pe_sections(efi_path: str) -> list[str]:
    with open(efi_path, "rb") as fp:
        data = fp.read()
    if len(data) < 0x40 or data[:2] != b"MZ":
        return []
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if pe_off + 24 > len(data) or data[pe_off:pe_off + 4] != b"PE\x00\x00":
        return []
    num_sec = struct.unpack_from("<H", data, pe_off + 6)[0]
    opt_sz = struct.unpack_from("<H", data, pe_off + 20)[0]
    sec_off = pe_off + 24 + opt_sz
    names: list[str] = []
    for idx in range(num_sec):
        off = sec_off + idx * 40
        if off + 40 > len(data):
            break
        names.append(data[off:off + 8].split(b"\x00", 1)[0].decode("ascii", errors="replace"))
    return names


def _parse_bls_entry(conf_path: str) -> dict:
    entry: dict[str, object] = {"initrds": []}
    with open(conf_path, "r", encoding="utf-8", errors="replace") as fp:
        for raw_ln in fp:
            line = raw_ln.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            key = parts[0].lower()
            val = parts[1].strip() if len(parts) > 1 else ""
            if key == "linux":
                entry["linux"] = val
            elif key == "initrd":
                for tok in shlex.split(val):
                    cast_list = entry["initrds"]
                    assert isinstance(cast_list, list)
                    cast_list.append(tok)
            elif key == "options":
                entry["options"] = val
            elif key == "version":
                entry["version"] = val
            elif key == "title":
                entry["title"] = val
    return entry


def _resolve_boot_relpath(boot_root: str, rel: str) -> str:
    cleaned = rel.lstrip("/")
    cand = os.path.join(boot_root, cleaned)
    if os.path.isfile(cand):
        return cand
    if cleaned.startswith("boot/"):
        alt = os.path.join(boot_root, cleaned[5:])
        if os.path.isfile(alt):
            return alt
    raise FileNotFoundError(f"Missing kernel/initrd artifact under {boot_root}: {rel!r}")


def _ensure_xbootldr_uki(sysroot_boot: str, _unused_esp: str, installed_root: str, emit) -> None:
    """Synthesize UKI strictly under XBOOTLDR (/EFI/Linux/*.efi) from Type 1 BLS entries."""
    base = _lazy_import_base()
    boot_linux_dir = os.path.join(sysroot_boot, "EFI", "Linux")
    os.makedirs(boot_linux_dir, mode=0o755, exist_ok=True)

    existing_ukis = [
        os.path.join(boot_linux_dir, fn)
        for fn in sorted(os.listdir(boot_linux_dir))
        if fn.lower().endswith(".efi") and {".linux", ".cmdline"}.issubset(set(_pe_sections(os.path.join(boot_linux_dir, fn))))
    ]
    if existing_ukis:
        base._emit(emit, 88, "Verified existing XBOOTLDR UKI binary...", [
            f"Verified UKI PE sections (.linux + .cmdline): {existing_ukis[0]}",
        ])
        return

    ukify_bin = shutil.which("ukify")
    if not ukify_bin:
        raise RuntimeError("Cannot synthesize XBOOTLDR UKI: /usr/bin/ukify binary missing.")

    entries_dir = os.path.join(sysroot_boot, "loader", "entries")
    confs = [
        os.path.join(entries_dir, fn)
        for fn in sorted(os.listdir(entries_dir))
        if fn.endswith(".conf") and "rescue" not in fn.lower()
    ] if os.path.isdir(entries_dir) else []
    if not confs:
        raise RuntimeError(f"No BLS Type 1 entries found under {entries_dir} to construct XBOOTLDR UKI.")

    bls = _parse_bls_entry(confs[0])
    linux_rel = str(bls.get("linux") or "")
    initrd_rels = [str(x) for x in (bls.get("initrds") or [])]
    options = str(bls.get("options") or "")
    if not linux_rel or not initrd_rels:
        raise RuntimeError(f"Incomplete BLS entry {confs[0]}: {bls}")

    linux_abs = _resolve_boot_relpath(sysroot_boot, linux_rel)
    initrd_abs = [_resolve_boot_relpath(sysroot_boot, r) for r in initrd_rels]
    kver = str(bls.get("version") or "").strip()
    if not kver:
        match = re.search(r"(\d+\.\d+\.\d+[^\s/]*)", linux_rel)
        kver = match.group(1) if match else "6.x-kushagra"

    os_release_path = ""
    for cand in (
        os.path.join(os.path.realpath(installed_root), "usr", "lib", "os-release"),
        os.path.join(os.path.realpath(installed_root), "etc", "os-release"),
        "/usr/lib/os-release",
        "/etc/os-release",
    ):
        if os.path.isfile(cand):
            os_release_path = cand
            break

    out_efi = os.path.join(boot_linux_dir, f"kushagra-{kver}.efi")
    cmd = [
        ukify_bin,
        "build",
        f"--linux={linux_abs}",
        *[f"--initrd={p}" for p in initrd_abs],
        f"--cmdline={options}",
        f"--uname={kver}",
        f"--output={out_efi}",
    ]
    if os_release_path:
        cmd.append(f"--os-release=@{os_release_path}")
    stub_path = "/usr/lib/systemd/boot/efi/linuxx64.efi.stub"
    if os.path.isfile(stub_path):
        cmd.append(f"--stub={stub_path}")

    base._emit(emit, 88, "Synthesizing UKI into XBOOTLDR /boot/EFI/Linux...", [
        f"Building {out_efi} from BLS entry {os.path.basename(confs[0])}",
    ])
    base._run_checked(cmd)

    secs = _pe_sections(out_efi)
    if not {".linux", ".cmdline"}.issubset(set(secs)):
        raise RuntimeError(f"Generated UKI {out_efi} missing required PE sections: {secs}")
    base._emit(emit, 89, "Synthesized verified XBOOTLDR UKI...", [
        f"[PASS] UKI ready at {out_efi} (PE sections: {', '.join(secs)})",
    ])


def _relabel_sealed_sysroot(installed_root: str, emit) -> None:
    base = _lazy_import_base()
    real_installed = os.path.realpath(installed_root)
    file_contexts = os.path.join(real_installed, "etc", "selinux", "targeted", "contexts", "files", "file_contexts")
    if not (os.path.isfile(file_contexts) and os.access("/usr/sbin/setfiles", os.X_OK)):
        return

    candidate_rel = [
        os.path.join("etc", "fstab"),
        os.path.join("etc", "machine-id"),
        os.path.join("etc", "plasmalogin.conf"),
        os.path.join("etc", "plasmalogin.conf.d"),
        os.path.join("etc", "plasma-setup-done"),
        os.path.join("var", "lib", "kushagra-oobe-pending"),
        os.path.join("var", "lib", "flatpak"),
        os.path.join("var", "home"),
    ]
    targets = [
        os.path.join(real_installed, rel)
        for rel in candidate_rel
        if os.path.lexists(os.path.join(real_installed, rel))
    ]
    if targets:
        res = subprocess.run(
            ["/usr/sbin/setfiles", "-F", "-r", real_installed, file_contexts, *targets],
            capture_output=True, text=True, check=False,
        )
        if res.returncode != 0:
            detail = (res.stderr or res.stdout or f"exit {res.returncode}").strip()
            base._emit(emit, 86, "Warning during sealed sysroot SELinux relabeling...", [
                f"[WARN] setfiles returned {res.returncode}: {detail}",
            ])


def _resolve_esp_disk_and_part(sysroot_efi: str) -> tuple[str, int]:
    """Resolve parent block disk path and partition number for mounted ESP `sysroot_efi`."""
    src = ""
    for fm_cmd in (
        ["findmnt", "-n", "-o", "SOURCE", sysroot_efi],
        ["findmnt", "-n", "-o", "SOURCE", "-T", sysroot_efi],
    ):
        res = subprocess.run(fm_cmd, capture_output=True, text=True, check=False)
        first = next((ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip()), "")
        cand = re.sub(r"\[.*\]$", "", first).strip()
        if cand:
            src = cand
            break
    if not src:
        raise RuntimeError(f"Could not resolve block device source for ESP mount {sysroot_efi} via findmnt.")

    ls_res = subprocess.run(
        ["lsblk", "-no", "PKNAME,PARTN", src],
        capture_output=True, text=True, check=False,
    )
    pkname = ""
    part_num: int | None = None
    first_line = next((ln.strip() for ln in (ls_res.stdout or "").splitlines() if ln.strip()), "")
    tokens = first_line.split()
    if len(tokens) >= 2:
        pkname = tokens[0].strip()
        if tokens[1].strip().isdigit():
            part_num = int(tokens[1].strip())
    elif len(tokens) == 1:
        if tokens[0].isdigit():
            part_num = int(tokens[0])
        else:
            pkname = tokens[0]

    if part_num is None:
        part_num = _resolve_part_number(src)

    if not pkname:
        kname = os.path.basename(os.path.realpath(src))
        sys_block = f"/sys/class/block/{kname}"
        if os.path.exists(sys_block):
            parent_dir = os.path.basename(os.path.dirname(os.path.realpath(sys_block)))
            if parent_dir and parent_dir != "block":
                pkname = parent_dir

    if not pkname:
        base_name = os.path.basename(src)
        match = re.match(r"^(?:(.+?)p(\d+)|([a-zA-Z]+)(\d+))$", base_name)
        if match:
            pkname = match.group(1) or match.group(3) or ""

    if not pkname:
        raise RuntimeError(f"Could not determine parent disk for ESP partition {src}")

    disk_path = pkname if pkname.startswith("/dev/") else f"/dev/{os.path.basename(pkname)}"
    return disk_path, part_num


def _efibootmgr_query(efibootmgr_bin: str) -> tuple[bool, bool, str]:
    """Return (ok, verbose_mode, stdout) from `efibootmgr -v` or plain `efibootmgr` fallback."""
    res_v = subprocess.run([efibootmgr_bin, "-v"], capture_output=True, text=True, check=False)
    if res_v.returncode == 0:
        return True, True, (res_v.stdout or "")
    res_plain = subprocess.run([efibootmgr_bin], capture_output=True, text=True, check=False)
    if res_plain.returncode == 0:
        return True, False, (res_plain.stdout or "")
    return False, False, ""


def _efibootmgr_has_systemd_boot(efiboot_output: str, verbose_mode: bool) -> bool:
    """Detect whether UEFI NVRAM already contains an entry for systemd-bootx64.efi."""
    if "systemd-bootx64.efi" in efiboot_output.lower():
        return True
    if not verbose_mode and re.search(r"^Boot[0-9a-fA-F]{4}\*?\s+Kushagra OS\b", efiboot_output, re.MULTILINE):
        return True
    return False


def _install_systemd_boot(sysroot_efi: str, sysroot_boot: str, emit) -> None:
    base = _lazy_import_base()
    bootctl_bin = shutil.which("bootctl")
    if not bootctl_bin:
        return

    has_efivars = os.path.isdir("/sys/firmware/efi/efivars") and bool(os.listdir("/sys/firmware/efi/efivars"))
    bootctl_ok = False
    bootctl_err = ""
    if has_efivars:
        res = subprocess.run(
            [bootctl_bin, "install", f"--esp-path={sysroot_efi}", f"--boot-path={sysroot_boot}"],
            capture_output=True, text=True, check=False,
        )
        if res.returncode == 0:
            bootctl_ok = True
        else:
            bootctl_err = (res.stderr or res.stdout or f"exit {res.returncode}").strip()

    if not bootctl_ok:
        no_vars_res = subprocess.run(
            [bootctl_bin, "install", f"--esp-path={sysroot_efi}", f"--boot-path={sysroot_boot}", "--no-variables"],
            capture_output=True, text=True, check=False,
        )
        if no_vars_res.returncode != 0:
            detail = (no_vars_res.stderr or no_vars_res.stdout or f"exit {no_vars_res.returncode}").strip()
            base._emit(emit, 94, "Warning during systemd-boot EFI binary staging...", [
                f"[WARN] bootctl install --no-variables failed: {detail}",
            ])

    if not has_efivars:
        base._emit(emit, 94, "Staged systemd-boot EFI binaries (--no-variables; no efivars)...", [
            f"Staged systemd-boot across ESP={sysroot_efi} XBOOTLDR={sysroot_boot} without UEFI NVRAM access.",
        ])
        return

    efibootmgr_bin = shutil.which("efibootmgr")
    nvram_listed = False
    if efibootmgr_bin:
        ok_query, verbose_mode, nvram_out = _efibootmgr_query(efibootmgr_bin)
        if ok_query:
            nvram_listed = _efibootmgr_has_systemd_boot(nvram_out, verbose_mode)

    if bootctl_ok and (nvram_listed or not efibootmgr_bin):
        base._emit(emit, 94, "Installed systemd-boot & registered UEFI BootOrder...", [
            f"bootctl install succeeded across ESP={sysroot_efi} XBOOTLDR={sysroot_boot}",
        ])
        return

    if not efibootmgr_bin:
        base._emit(emit, 94, "Warning: efibootmgr unavailable for UEFI BootOrder registration...", [
            f"[WARN] bootctl install failed ({bootctl_err or 'missing NVRAM entry'}) and efibootmgr binary is missing.",
        ])
        return

    if nvram_listed:
        base._emit(emit, 94, "Verified existing systemd-boot UEFI NVRAM entry...", [
            f"efibootmgr already lists systemd-bootx64.efi (skipping duplicate Kushagra OS NVRAM entry).",
        ])
        return

    try:
        esp_disk, esp_part = _resolve_esp_disk_and_part(sysroot_efi)
    except Exception as exc:
        base._emit(emit, 94, "Warning: could not resolve ESP disk/partition for efibootmgr...", [
            f"[WARN] Failed to resolve ESP disk/partition for {sysroot_efi}: {exc}",
        ])
        return

    efi_res = subprocess.run(
        [
            efibootmgr_bin,
            "--create",
            "--disk", esp_disk,
            "--part", str(esp_part),
            "--label", "Kushagra OS",
            "--loader", r"\EFI\systemd\systemd-bootx64.efi",
        ],
        capture_output=True, text=True, check=False,
    )
    if efi_res.returncode == 0:
        base._emit(emit, 94, "Registered Kushagra OS systemd-boot in UEFI NVRAM...", [
            f"efibootmgr --create registered Kushagra OS on {esp_disk} part {esp_part} (\\EFI\\systemd\\systemd-bootx64.efi).",
        ])
    else:
        efi_err = (efi_res.stderr or efi_res.stdout or f"exit {efi_res.returncode}").strip()
        base._emit(emit, 94, "Warning: UEFI NVRAM registration via efibootmgr failed...", [
            f"[WARN] efibootmgr --create failed on {esp_disk} part {esp_part}: {efi_err}",
        ])


def _run_sealed_bootc_to_filesystem(
    root_uuid: str,
    boot_uuid: str,
    target_imgref: str,
    verity_enabled: bool,
    emit,
) -> None:
    base = _lazy_import_base()
    subprocess.run(["mount", "--make-rshared", base.SYSROOT_MNT], capture_output=True, check=False)

    if base._is_mounted(base.PODMAN_ROOTFS_MNT):
        base._unmount_recursive(base.PODMAN_ROOTFS_MNT)
    os.makedirs(base.PODMAN_ROOTFS_MNT, mode=0o755, exist_ok=True)
    base._run_checked(["mount", "--rbind", "/", base.PODMAN_ROOTFS_MNT])
    base._run_checked(["mount", "--make-rslave", base.PODMAN_ROOTFS_MNT])

    try:
        cmd = [
            "podman", "run", "--rm", "--privileged", "--pid=host", "--ipc=host",
            "-e", "SYSTEMD_RELAX_ESP_CHECKS=1",
            "-v", "/dev:/dev",
        ]
        if os.path.isdir("/sys/fs/selinux"):
            cmd.extend(["-v", "/sys/fs/selinux:/sys/fs/selinux"])
        if os.path.isdir("/sys/firmware/efi/efivars"):
            cmd.extend(["-v", "/sys/firmware/efi/efivars:/sys/firmware/efi/efivars"])
        cmd.extend([
            "-v", f"{base.SYSROOT_MNT}:{base.SYSROOT_MNT}:rshared",
            "-v", f"{base.OCI_SOURCE_DIR}:{base.OCI_SOURCE_DIR}:ro",
            "--security-opt", "label=type:unconfined_t",
            "--rootfs", base.PODMAN_ROOTFS_MNT,
            "/usr/bin/bootc", "install", "to-filesystem",
            f"--source-imgref=oci:{base.OCI_SOURCE_DIR}",
            "--target-transport=registry",
            f"--target-imgref={target_imgref}",
            "--enforce-container-sigpolicy",
            "--skip-fetch-check",
            "--composefs-backend",
            "--bootloader=systemd",
            f"--root-mount-spec=UUID={root_uuid}",
            f"--boot-mount-spec=UUID={boot_uuid}",
            "--skip-finalize",
        ])
        if not verity_enabled:
            cmd.append("--allow-missing-verity")
        for arg in base.SILENT_OEM_KARGS:
            cmd.append(f"--karg={arg}")
        cmd.append("--karg=enforcing=1")
        cmd.append(base.SYSROOT_MNT)

        base._emit(emit, 32, "Deploying composefs + systemd-boot sealed image...", [
            f"Running bootc install to-filesystem --composefs-backend --bootloader=systemd ({target_imgref})",
        ])
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        logs = [ln.strip() for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()]
        if proc.returncode != 0:
            detail = logs[-1] if logs else f"exit code {proc.returncode}"
            raise RuntimeError(f"Sealed bootc install failed (rc={proc.returncode}): {detail}\n" + "\n".join(logs[-15:]))
        base._emit(emit, 80, "Sealed composefs + systemd-boot payload deployed.", logs[-20:])
    finally:
        try:
            base._unmount_recursive(base.PODMAN_ROOTFS_MNT)
        except Exception:
            subprocess.run(["umount", "-l", "-R", base.PODMAN_ROOTFS_MNT], capture_output=True, check=False)
        try:
            if os.path.isdir(base.PODMAN_ROOTFS_MNT) and not base._is_mounted(base.PODMAN_ROOTFS_MNT):
                os.rmdir(base.PODMAN_ROOTFS_MNT)
        except OSError:
            pass


def deploy_sealed_system(target: dict, emit_progress=None) -> None:
    """Deploy Fresh-Install Sealed Verified Boot (composefs + systemd-boot + XBOOTLDR + /efi)."""
    base = _lazy_import_base()
    base._preflight_checks(target, emit_progress)
    for req_bin in ("mkfs.ext4", "mkfs.fat", "parted", "lsblk", "bootc"):
        if not shutil.which(req_bin):
            raise RuntimeError(f"Required sealed-boot utility missing: {req_bin}")

    os.makedirs(base.RUN_DIR, mode=0o755, exist_ok=True)
    target_imgref = base._detect_target_imgref()

    disk_path = str(target["diskPath"]).strip()
    root_dev, boot_dev, boot_num, esp_dev, verity_enabled = _prepare_sealed_storage(target, emit_progress)
    root_uuid = base._resolve_uuid(root_dev)
    boot_uuid = base._resolve_uuid(boot_dev)
    esp_uuid = base._resolve_uuid(esp_dev)
    existing_esp_path = str(
        target.get("espPath")
        or ((target.get("existingEsp") or {}).get("partPath") if isinstance(target.get("existingEsp"), dict) else "")
        or ""
    ).strip()
    esp_num = _resolve_part_number(esp_dev)
    esp_temp_masked = False

    ms_manifest: dict[str, str] = {}
    ms_efi_rel_name = "Microsoft"

    def _restore_esp_gpt_flag() -> None:
        nonlocal esp_temp_masked
        if not esp_temp_masked:
            return
        subprocess.run(["parted", "-s", disk_path, "set", str(esp_num), "esp", "on"], capture_output=True, check=False)
        if shutil.which("sfdisk"):
            subprocess.run(
                ["sfdisk", "--part-type", disk_path, str(esp_num), "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"],
                capture_output=True, text=True, check=False,
            )
        if shutil.which("partprobe"):
            subprocess.run(["partprobe", disk_path], capture_output=True, check=False)
        subprocess.run(["udevadm", "settle", "--timeout=10"], capture_output=True, check=False)
        esp_temp_masked = False

    try:
        # bootc 1.17.1 scans GPT for the first ESP partition when --bootloader=systemd runs;
        # temporarily mask existing Windows ESP flag (touching 0 filesystem bytes) so bootc writes
        # the 269+ MiB initramfs/vmlinuz strictly into our 1.5 GiB VFAT partition (boot_dev).
        if existing_esp_path or esp_dev != boot_dev:
            base._run_checked(["parted", "-s", disk_path, "set", str(esp_num), "esp", "off"])
            if shutil.which("partprobe"):
                subprocess.run(["partprobe", disk_path], capture_output=True, check=False)
            subprocess.run(["udevadm", "settle", "--timeout=10"], capture_output=True, check=False)
            esp_temp_masked = True

        os.makedirs(base.SYSROOT_MNT, mode=0o755, exist_ok=True)
        base._run_checked(["mount", root_dev, base.SYSROOT_MNT])

        sysroot_boot = os.path.join(base.SYSROOT_MNT, "boot")
        os.makedirs(sysroot_boot, mode=0o755, exist_ok=True)

        # Mount the 1.5 GiB VFAT partition temporarily at /boot/efi so bootc 1.17.1 writes the
        # 269+ MiB initramfs, vmlinuz, and BLS entries here without touching/overflowing Windows' 100 MiB ESP.
        sysroot_boot_efi = os.path.join(sysroot_boot, "efi")
        os.makedirs(sysroot_boot_efi, mode=0o755, exist_ok=True)
        base._run_checked(["mount", boot_dev, sysroot_boot_efi])

        _run_sealed_bootc_to_filesystem(root_uuid, boot_uuid, target_imgref, verity_enabled, emit_progress)

        os.makedirs(base.INSTALLED_MNT, mode=0o755, exist_ok=True)
        base._run_checked(["bootc", "install", "mount", "--sysroot", base.SYSROOT_MNT, "--latest", base.INSTALLED_MNT])
        try:
            etc_dir = os.path.join(base.INSTALLED_MNT, "etc")
            var_dir = os.path.join(base.INSTALLED_MNT, "var")
            os.makedirs(etc_dir, mode=0o755, exist_ok=True)
            os.makedirs(var_dir, mode=0o755, exist_ok=True)
            for sub in ("home", "lib", "log", "opt", "srv", "mnt", "spool", "cache"):
                os.makedirs(os.path.join(var_dir, sub), mode=0o755, exist_ok=True)
            var_tmp = os.path.join(var_dir, "tmp")
            os.makedirs(var_tmp, mode=0o1777, exist_ok=True)
            os.chmod(var_tmp, 0o1777)
            var_roothome = os.path.join(var_dir, "roothome")
            os.makedirs(var_roothome, mode=0o700, exist_ok=True)
            os.chmod(var_roothome, 0o700)

            etc_fstab = os.path.join(etc_dir, "fstab")
            fstab_lines = [
                "# Generated by Kushagra OS K-Installer (Sealed Verified Boot: composefs + XBOOTLDR)",
                f"UUID={boot_uuid} /boot vfat umask=0077,shortname=winnt 0 2",
                f"UUID={esp_uuid} /efi vfat umask=0077,shortname=winnt 0 2",
                "",
            ]
            with open(etc_fstab, "w", encoding="utf-8", newline="\n") as fp:
                fp.write("\n".join(fstab_lines))
            os.chmod(etc_fstab, 0o644)

            base._strip_livecd_artifacts(base.INSTALLED_MNT)
            oobe_done = os.path.join(etc_dir, "kushagra-oobe-done")
            if os.path.lexists(oobe_done):
                os.unlink(oobe_done)
            plasma_done = os.path.join(etc_dir, "plasma-setup-done")
            with open(plasma_done, "w", encoding="utf-8", newline="\n") as fp:
                fp.write("done\n")
            os.chmod(plasma_done, 0o644)
            oobe_pending = os.path.join(var_dir, "lib", "kushagra-oobe-pending")
            with open(oobe_pending, "w", encoding="utf-8", newline="\n") as fp:
                fp.write("pending\n")
            os.chmod(oobe_pending, 0o644)

            base._run_checked(["systemd-machine-id-setup", f"--root={base.INSTALLED_MNT}"])
            base._sync_offline_flatpaks(base.INSTALLED_MNT, emit_progress)
            _relabel_sealed_sysroot(base.INSTALLED_MNT, emit_progress)
            _ensure_xbootldr_uki(sysroot_boot_efi, "", base.INSTALLED_MNT, emit_progress)
        finally:
            base._unmount_recursive(base.INSTALLED_MNT)

        # bootc 1.17.1 `install finalize` only implements OSTree sysroot loading (`ostree/repo`),
        # so perform composefs finalize directly (sync + best-effort fstrim before /efi handoff).
        subprocess.run(["sync"], capture_output=True, check=False)
        if shutil.which("fstrim"):
            subprocess.run(["fstrim", "-v", base.SYSROOT_MNT], capture_output=True, check=False)

        # Migrate boot_dev cleanly from temp /boot/efi -> canonical XBOOTLDR /boot and restore Windows ESP GUID
        base._unmount_recursive(sysroot_boot_efi)
        try:
            if os.path.isdir(sysroot_boot_efi) and not os.listdir(sysroot_boot_efi):
                os.rmdir(sysroot_boot_efi)
        except OSError:
            pass

        subprocess.run(["parted", "-s", disk_path, "set", str(boot_num), "esp", "off"], capture_output=True, check=False)
        _apply_xbootldr_guid(disk_path, boot_num, boot_dev)
        _restore_esp_gpt_flag()

        base._run_checked(["mount", boot_dev, sysroot_boot])
        # Clean ESP-only systemd-boot loader files off XBOOTLDR /boot (they belong on /efi)
        for stale_dir in (
            os.path.join(sysroot_boot, "EFI", "systemd"),
            os.path.join(sysroot_boot, "EFI", "BOOT"),
        ):
            if os.path.isdir(stale_dir):
                shutil.rmtree(stale_dir, ignore_errors=True)
        stale_lconf = os.path.join(sysroot_boot, "loader", "loader.conf")
        if os.path.isfile(stale_lconf):
            os.unlink(stale_lconf)

        # Mount untouched Windows/system ESP strictly at /efi & back up Microsoft EFI BEFORE bootctl install
        sysroot_efi = os.path.join(base.SYSROOT_MNT, "efi")
        os.makedirs(sysroot_efi, mode=0o755, exist_ok=True)
        base._run_checked(["mount", esp_dev, sysroot_efi])

        ms_efi_dir = base._find_microsoft_efi_dir(sysroot_efi)
        if ms_efi_dir:
            ms_efi_rel_name = os.path.basename(ms_efi_dir)
            ms_manifest = base._backup_windows_efi(ms_efi_dir, base.EFI_BACKUP_DIR)

        _install_systemd_boot(sysroot_efi, sysroot_boot, emit_progress)
        os.makedirs(os.path.join(sysroot_efi, "EFI", "Linux"), mode=0o755, exist_ok=True)
        _mirror_esp_bootc_metadata(sysroot_efi, sysroot_boot, emit_progress)
        dual_boot_mode = bool(ms_manifest) or bool(existing_esp_path)
        uki_default = (
            "kushagra-45.efi"
            if os.path.isfile(os.path.join(sysroot_boot, "EFI", "Linux", "kushagra-45.efi"))
            else "@saved"
        )
        _write_loader_conf(
            sysroot_efi,
            dual_boot=dual_boot_mode,
            emit=emit_progress,
            default_entry=uki_default,
        )
        if ms_manifest:
            verify_dir = base._find_microsoft_efi_dir(sysroot_efi) or os.path.join(sysroot_efi, "EFI", ms_efi_rel_name)
            base._verify_or_restore_windows_efi(verify_dir, base.EFI_BACKUP_DIR, ms_manifest, emit_progress)

        base._unmount_recursive(base.SYSROOT_MNT)
    finally:
        for mp in (base.INSTALLED_MNT, base.SYSROOT_MNT):
            try:
                base._unmount_recursive(mp)
            except Exception:
                pass
        _restore_esp_gpt_flag()
        shutil.rmtree(base.EFI_BACKUP_DIR, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="Kushagra OS Sealed Verified Boot Deployment Helper")
    ap.add_argument("--plan", action="store_true", help="Print JSON partition/mount layout plan without modifying disk")
    ap.add_argument("--dual-boot", action="store_true", help="Simulate existing Windows ESP in --plan mode")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.plan:
        target = {"kind": "unallocated", "hasWindows": args.dual_boot}
        esp = {"partPath": "/dev/vda1"} if args.dual_boot else None
        print(json.dumps(plan_sealed_layout(target, esp), indent=2))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
