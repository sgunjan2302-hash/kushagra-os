#!/usr/bin/env python3
"""Kushagra OS Explorer (This PC) — Windows-style C:/D: Drives & File Explorer."""

from __future__ import annotations

import datetime
import json
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
os.environ.setdefault("QML_DISK_CACHE", "aot,qmlc-read")

from PyQt6.QtCore import QMimeDatabase, QObject, QResource, QThread, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QFont, QGuiApplication, QIcon
from PyQt6.QtQml import QQmlApplicationEngine

try:
    from PyQt6 import sip as _pyqt_sip
except ImportError:
    _pyqt_sip = None

THIS_DIR = Path(__file__).resolve().parent
QML_PATH = THIS_DIR / "Main.qml"
RCC_PATH = THIS_DIR / "this-pc.rcc"
UI_MODULE_DIR = THIS_DIR.parent / "ui"
MIME_DB = QMimeDatabase()


def _fmt_size(nbytes: int) -> str:
    if nbytes < 0:
        return ""
    if nbytes < 1024:
        return f"{nbytes} B"
    if nbytes < 1024 ** 2:
        return f"{nbytes / 1024:.0f} KB"
    if nbytes < 1024 ** 3:
        return f"{nbytes / (1024 ** 2):.1f} MB"
    gib = nbytes / (1024 ** 3)
    if gib >= 100.0:
        return f"{gib:.0f} GB"
    return f"{gib:.1f} GB"


def _count_visible_items(path: Path) -> str:
    try:
        if not path.is_dir():
            return "Folder"
        cnt = sum(1 for entry in os.scandir(path) if not entry.name.startswith("."))
        return f"{cnt} item" if cnt == 1 else f"{cnt} items"
    except OSError:
        return "Folder"


def _probe_folders() -> list[dict]:
    home = Path.home()
    specs = [
        ("Desktop", home / "Desktop", "folder-desktop", str(home / "Desktop")),
        ("Documents", home / "Documents", "folder-documents", str(home / "Documents")),
        ("Downloads", home / "Downloads", "folder-downloads", str(home / "Downloads")),
        ("Music", home / "Music", "folder-music", str(home / "Music")),
        ("Pictures", home / "Pictures", "folder-pictures", str(home / "Pictures")),
        ("Videos", home / "Videos", "folder-videos", str(home / "Videos")),
        ("Trash", home / ".local/share/Trash/files", "user-trash", "trash:/"),
    ]
    out: list[dict] = []
    for title, disk_path, icon, target_url in specs:
        if title == "Trash":
            sub = "Empty"
            if disk_path.is_dir():
                try:
                    tcnt = sum(1 for _ in os.scandir(disk_path))
                    sub = "Empty" if tcnt == 0 else (f"{tcnt} item" if tcnt == 1 else f"{tcnt} items")
                    if tcnt > 0:
                        icon = "user-trash-full"
                except OSError:
                    pass
        else:
            sub = _count_visible_items(disk_path)
        out.append({
            "name": title,
            "icon": icon,
            "subtitle": sub,
            "targetUrl": target_url,
            "isTrash": title == "Trash",
        })
    return out


def _flatten_lsblk(nodes: list[dict]) -> list[dict]:
    flat: list[dict] = []
    for node in nodes:
        flat.append(node)
        children = node.get("children") or []
        if children:
            flat.extend(_flatten_lsblk(children))
    return flat


def _probe_drives() -> list[dict]:
    drives: list[dict] = []
    home = Path.home()
    user_home_str = str(home)
    lsblk_cmd = [
        "lsblk", "-J", "-b", "-o",
        "NAME,LABEL,FSTYPE,SIZE,FSAVAIL,FSSIZE,FSUSED,MOUNTPOINT,HOTPLUG,RM,TRAN,TYPE,MODEL,PARTLABEL",
    ]
    raw_nodes: list[dict] = []
    try:
        res = subprocess.run(lsblk_cmd, capture_output=True, text=True, timeout=4, check=False)
        if res.returncode == 0 and res.stdout.strip():
            raw_nodes = json.loads(res.stdout).get("blockdevices") or []
    except Exception:
        raw_nodes = []

    flat = _flatten_lsblk(raw_nodes)
    next_letter_ord = ord("D")
    seen_devs: set[str] = set()

    def _add_drive(
        letter: str,
        title: str,
        subtitle: str,
        fstype: str,
        total_b: int,
        avail_b: int,
        used_b: int,
        mountpoint: str,
        open_target: str,
        dev_path: str,
        is_removable: bool,
        is_system: bool,
        icon: str,
        is_mtp: bool = False,
    ) -> None:
        ratio = 0.0
        if total_b > 0:
            ratio = max(0.0, min(1.0, used_b / total_b))
            cap_text = f"{_fmt_size(avail_b)} free of {_fmt_size(total_b)}"
        else:
            cap_text = "Portable phone storage" if is_mtp else ("Click to mount and open" if dev_path else "Connected drive")
        drives.append({
            "letter": letter,
            "displayName": f"{title} ({letter}:)" if letter else title,
            "subtitle": subtitle,
            "fstype": (fstype or "drive").upper(),
            "capacityText": cap_text,
            "usedRatio": round(ratio, 4),
            "mountpoint": mountpoint,
            "openTarget": open_target,
            "devPath": dev_path,
            "mounted": bool(mountpoint),
            "removable": is_removable,
            "isSystem": is_system,
            "isMtp": is_mtp,
            "icon": icon,
        })

    # Pass 1: Primary Kushagra OS / User storage -> Local Disk (C:)
    for dev in flat:
        name = str(dev.get("name") or "")
        if not name or name.startswith(("zram", "loop", "sr")):
            continue
        fstype = str(dev.get("fstype") or "").lower()
        size_b = int(dev.get("size") or 0)
        mp = str(dev.get("mountpoint") or "")
        if not fstype or fstype == "swap" or size_b <= 0:
            continue
        is_os_root = mp in ("/", "/sysroot", "/var", user_home_str) or str(dev.get("label") or "") == "kushagra_os"
        if not is_os_root:
            continue
        seen_devs.add(name)
        try:
            st = os.statvfs(user_home_str)
            total_b = st.f_blocks * st.f_frsize
            avail_b = st.f_bavail * st.f_frsize
            used_b = max(0, total_b - avail_b)
        except OSError:
            total_b = int(dev.get("fssize") or size_b)
            avail_b = int(dev.get("fsavail") or 0)
            used_b = int(dev.get("fsused") or max(0, total_b - avail_b))
        _add_drive(
            letter="C",
            title="Local Disk",
            subtitle="System & User Files",
            fstype=fstype,
            total_b=total_b,
            avail_b=avail_b,
            used_b=used_b,
            mountpoint=user_home_str,
            open_target=user_home_str,
            dev_path=f"/dev/{name}",
            is_removable=False,
            is_system=True,
            icon="drive-harddisk",
        )
        break

    # Pass 2: Other internal partitions, Windows NTFS volumes, USB / SD drives as D:, E:, ...
    for dev in flat:
        name = str(dev.get("name") or "")
        if not name or name in seen_devs or name.startswith(("zram", "loop")):
            continue
        dtype = str(dev.get("type") or "")
        fstype = str(dev.get("fstype") or "").lower()
        size_b = int(dev.get("size") or 0)
        mp = str(dev.get("mountpoint") or "")
        label = str(dev.get("label") or dev.get("partlabel") or "").strip()
        if size_b <= 0 or not fstype or fstype == "swap":
            continue
        if mp.startswith(("/boot", "/sysroot/boot", "/efi")) or (fstype == "vfat" and size_b <= 1024 * 1024 * 1024 and "efi" in label.lower()):
            continue
        if dtype == "disk" and any(ch.get("fstype") for ch in (dev.get("children") or [])):
            continue
        is_rm = bool(dev.get("rm") or dev.get("hotplug") or str(dev.get("tran") or "") == "usb")
        letter = chr(next_letter_ord) if next_letter_ord <= ord("Z") else ""
        if letter:
            next_letter_ord += 1
        total_b = int(dev.get("fssize") or size_b)
        avail_b = int(dev.get("fsavail") or 0)
        used_b = int(dev.get("fsused") or max(0, total_b - avail_b)) if mp else 0
        if not label:
            label = "USB Drive" if is_rm else ("Windows" if fstype == "ntfs" else "Local Disk")
        sub = f"Removable ({_fmt_size(size_b)})" if is_rm else f"Data Drive ({_fmt_size(size_b)})"
        _add_drive(
            letter=letter,
            title=label,
            subtitle=sub,
            fstype=fstype,
            total_b=total_b,
            avail_b=avail_b,
            used_b=used_b,
            mountpoint=mp,
            open_target=mp,
            dev_path=f"/dev/{name}",
            is_removable=is_rm,
            is_system=False,
            icon="drive-removable-media" if is_rm else "drive-harddisk",
        )

    # Pass 3: Connected MTP / gvfs phones if mounted
    gvfs_dir = Path(f"/run/user/{os.getuid()}/gvfs")
    if gvfs_dir.is_dir():
        try:
            for entry in os.scandir(gvfs_dir):
                if entry.name.startswith(("mtp:", "gphoto2:")):
                    pretty = entry.name.split("=", 1)[-1].replace("_", " ").strip() or "Phone Storage"
                    _add_drive(
                        letter="",
                        title=pretty,
                        subtitle="Portable Device",
                        fstype="MTP",
                        total_b=0,
                        avail_b=0,
                        used_b=0,
                        mountpoint=entry.path,
                        open_target=entry.path,
                        dev_path="",
                        is_removable=True,
                        is_system=False,
                        icon="smartphone",
                        is_mtp=True,
                    )
        except OSError:
            pass

    return drives


def _special_folder_icon(path: Path) -> str:
    home = Path.home()
    mapping = {
        home: "user-home",
        home / "Desktop": "folder-desktop",
        home / "Documents": "folder-documents",
        home / "Downloads": "folder-downloads",
        home / "Music": "folder-music",
        home / "Pictures": "folder-pictures",
        home / "Videos": "folder-videos",
    }
    return mapping.get(path, "folder")


class DriveProbeWorker(QThread):
    """Non-blocking background worker for storage and folder refreshes."""

    probeDone = pyqtSignal(object, object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

    def run(self) -> None:
        if self.isInterruptionRequested():
            return
        folders = _probe_folders()
        if self.isInterruptionRequested():
            return
        drives = _probe_drives()
        if not self.isInterruptionRequested():
            self.probeDone.emit(folders, drives)


class ThisPcBackend(QObject):
    stateChanged = pyqtSignal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._home_str = str(Path.home())
        self._folders: list[dict] = _probe_folders()
        self._drives: list[dict] = _probe_drives()
        self._current_path = ""  # Empty string = "This PC" root view
        self._history: list[str] = [""]
        self._hist_idx = 0
        self._show_hidden = False
        self._search_query = ""
        self._clipboard_path = ""
        self._clipboard_cut = False
        self._raw_entries: list[dict] = []
        self._filtered_entries: list[dict] = []
        self._status_message = ""
        self._status_level = "info"
        self._props_info: dict = {}
        self._workers: list[QThread] = []
        self._shutting_down = False

    def _track_worker(self, worker: QThread) -> None:
        self._workers.append(worker)

        def _drop() -> None:
            if worker in self._workers:
                self._workers.remove(worker)

        worker.finished.connect(_drop)
        worker.finished.connect(worker.deleteLater)

    @pyqtSlot()
    def shutdownWorkers(self) -> None:
        """Cooperatively interrupt and join any active background probe threads."""
        self._shutting_down = True
        workers = [
            w for w in list(self._workers)
            if _pyqt_sip is None or not _pyqt_sip.isdeleted(w)
        ]
        for worker in workers:
            try:
                worker.requestInterruption()
                worker.quit()
            except Exception:
                pass
        deadline = time.monotonic() + 0.6
        for worker in workers:
            try:
                if worker.isRunning():
                    rem_ms = max(50, int((deadline - time.monotonic()) * 1000))
                    worker.wait(rem_ms)
            except Exception:
                pass
        for worker in workers:
            try:
                if worker.isRunning():
                    worker.terminate()
                    worker.wait(400)
            except Exception:
                pass
        for worker in workers:
            try:
                if not worker.isRunning():
                    if worker in self._workers:
                        self._workers.remove(worker)
                    worker.setParent(None)
                    worker.deleteLater()
            except Exception:
                pass

    @pyqtProperty("QVariantList", notify=stateChanged)
    def folders(self) -> list[dict]:
        q = self._search_query.strip().lower()
        if not q:
            return self._folders
        return [f for f in self._folders if q in f["name"].lower()]

    @pyqtProperty("QVariantList", notify=stateChanged)
    def drives(self) -> list[dict]:
        q = self._search_query.strip().lower()
        if not q:
            return self._drives
        return [d for d in self._drives if q in d["displayName"].lower() or q in d["fstype"].lower()]

    @pyqtProperty("QVariantList", notify=stateChanged)
    def allDrives(self) -> list[dict]:
        return self._drives

    @pyqtProperty("QVariantList", notify=stateChanged)
    def entries(self) -> list[dict]:
        return self._filtered_entries

    @pyqtProperty("QVariantList", notify=stateChanged)
    def breadcrumbs(self) -> list[dict]:
        crumbs = [{"label": "This PC", "path": ""}]
        cur = self._current_path
        if not cur:
            return crumbs
        # Map active drive root nicely (C:, D:, or /)
        matched_drive = None
        for d in sorted(self._drives, key=lambda x: len(x.get("openTarget") or ""), reverse=True):
            root_p = d.get("openTarget") or ""
            if root_p and (cur == root_p or cur.startswith(root_p.rstrip("/") + "/")):
                matched_drive = d
                break
        if matched_drive:
            base = matched_drive["openTarget"].rstrip("/")
            crumbs.append({"label": matched_drive["displayName"], "path": matched_drive["openTarget"]})
            rel = cur[len(base):].strip("/")
            if rel:
                acc = base
                for part in rel.split("/"):
                    acc = f"{acc}/{part}"
                    crumbs.append({"label": part, "path": acc})
        else:
            crumbs.append({"label": "System Root (/)", "path": "/"})
            rel = cur.strip("/")
            if rel:
                acc = ""
                for part in rel.split("/"):
                    acc = f"{acc}/{part}"
                    crumbs.append({"label": part, "path": acc})
        return crumbs

    @pyqtProperty(str, notify=stateChanged)
    def currentPath(self) -> str:
        return self._current_path

    @pyqtProperty(bool, notify=stateChanged)
    def isThisPc(self) -> bool:
        return self._current_path == ""

    @pyqtProperty(bool, notify=stateChanged)
    def canGoBack(self) -> bool:
        return self._hist_idx > 0

    @pyqtProperty(bool, notify=stateChanged)
    def canGoForward(self) -> bool:
        return self._hist_idx < len(self._history) - 1

    @pyqtProperty(bool, notify=stateChanged)
    def canGoUp(self) -> bool:
        return self._current_path != ""

    @pyqtProperty(bool, notify=stateChanged)
    def showHidden(self) -> bool:
        return self._show_hidden

    @pyqtProperty(bool, notify=stateChanged)
    def hasClipboard(self) -> bool:
        return bool(self._clipboard_path and os.path.exists(self._clipboard_path))

    @pyqtProperty(str, notify=stateChanged)
    def statusMessage(self) -> str:
        return self._status_message

    @pyqtProperty(str, notify=stateChanged)
    def statusLevel(self) -> str:
        return self._status_level

    @pyqtProperty(str, notify=stateChanged)
    def summaryFooter(self) -> str:
        c_drive = next((d for d in self._drives if d.get("letter") == "C"), None)
        c_cap = c_drive["capacityText"] if c_drive else ""
        if self._current_path == "":
            return f"{len(self._folders)} folders, {len(self._drives)} drives" + (f"  |  C: {c_cap}" if c_cap else "")
        n = len(self._filtered_entries)
        lbl = f"{n} item" if n == 1 else f"{n} items"
        return f"{lbl}  |  {self._current_path}" + (f"  |  {c_cap}" if c_cap else "")

    @pyqtProperty("QVariantMap", notify=stateChanged)
    def propertiesInfo(self) -> dict:
        return self._props_info

    def _scan_dir(self, dir_path: str) -> None:
        p = Path(dir_path)
        if not p.is_dir():
            self._status_message = f"Folder does not exist: {dir_path}"
            self._status_level = "error"
            self._raw_entries = []
            self._filtered_entries = []
            return

        dirs_list: list[dict] = []
        files_list: list[dict] = []
        try:
            with os.scandir(p) as it:
                for entry in it:
                    name = entry.name
                    if not self._show_hidden and name.startswith("."):
                        continue
                    try:
                        is_dir = entry.is_dir(follow_symlinks=True)
                        st = entry.stat(follow_symlinks=False)
                        mtime = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
                        size_b = int(st.st_size)
                    except OSError:
                        continue

                    epath = entry.path
                    if is_dir:
                        dirs_list.append({
                            "name": name,
                            "path": epath,
                            "isDir": True,
                            "icon": _special_folder_icon(Path(epath)),
                            "thumbUrl": "",
                            "typeLabel": "File folder",
                            "sizeText": "",
                            "modifiedText": mtime,
                        })
                    else:
                        mt = MIME_DB.mimeTypeForFile(epath, QMimeDatabase.MatchMode.MatchExtension)
                        mname = mt.name()
                        thumb = ""
                        if mname.startswith("image/") and size_b <= 15 * 1024 * 1024:
                            thumb = QUrl.fromLocalFile(epath).toString()
                        files_list.append({
                            "name": name,
                            "path": epath,
                            "isDir": False,
                            "icon": mt.iconName() or "application-octet-stream",
                            "thumbUrl": thumb,
                            "typeLabel": mt.comment() or "File",
                            "sizeText": _fmt_size(size_b),
                            "modifiedText": mtime,
                        })
        except PermissionError:
            self._status_message = f"Permission denied reading {dir_path}"
            self._status_level = "error"
        except OSError as exc:
            self._status_message = f"Could not read folder: {exc}"
            self._status_level = "error"

        dirs_list.sort(key=lambda x: x["name"].lower())
        files_list.sort(key=lambda x: x["name"].lower())
        self._raw_entries = dirs_list + files_list
        self._apply_entry_filter()

    def _apply_entry_filter(self) -> None:
        q = self._search_query.strip().lower()
        if not q:
            self._filtered_entries = self._raw_entries
        else:
            self._filtered_entries = [e for e in self._raw_entries if q in e["name"].lower()]

    def _push_path(self, target: str, record_history: bool = True) -> None:
        self._status_message = ""
        self._status_level = "info"
        if target and not Path(target).is_dir():
            self._status_message = f"Location not found: {target}"
            self._status_level = "error"
            self.stateChanged.emit()
            return
        self._current_path = target
        self._search_query = ""
        if record_history:
            if self._hist_idx < len(self._history) - 1:
                self._history = self._history[: self._hist_idx + 1]
            if not self._history or self._history[-1] != target:
                self._history.append(target)
                self._hist_idx = len(self._history) - 1
        if target:
            self._scan_dir(target)
        else:
            self._folders = _probe_folders()
            self._drives = _probe_drives()
            self._raw_entries = []
            self._filtered_entries = []
        self.stateChanged.emit()

    @pyqtSlot()
    def refresh(self) -> None:
        self._status_message = ""
        if self._current_path:
            self._scan_dir(self._current_path)
            self.stateChanged.emit()
        if self._shutting_down or QGuiApplication.instance() is None:
            self._folders = _probe_folders()
            self._drives = _probe_drives()
            self.stateChanged.emit()
            return
        worker = DriveProbeWorker(parent=self)

        def _on_done(folders: list[dict], drives: list[dict]) -> None:
            if self._shutting_down:
                return
            self._folders = folders
            self._drives = drives
            self.stateChanged.emit()

        worker.probeDone.connect(_on_done)
        self._track_worker(worker)
        worker.start()

    @pyqtSlot()
    def navigateThisPc(self) -> None:
        self._push_path("")

    @pyqtSlot(str)
    def navigateTo(self, path_or_url: str) -> None:
        s = str(path_or_url or "").strip()
        if not s or s.lower() in ("this pc", "thispc", "computer:/"):
            self._push_path("")
            return
        if s == "trash:/":
            self.openInDolphin("trash:/")
            return
        # Support Windows-like C:, C:\, C:\Projects or D:/Data typed into path bar!
        if len(s) >= 2 and s[0].isalpha() and s[1] == ":" and (len(s) == 2 or s[2] in ("/", "\\")):
            letter = s[0].upper()
            rel = s[2:].lstrip("\\/").replace("\\", "/")
            for d in self._drives:
                if d.get("letter") == letter:
                    base = d.get("openTarget", "")
                    if not base:
                        self.openDrive(d.get("devPath", ""), "")
                        return
                    target = str(Path(base) / rel) if rel else base
                    self._push_path(target)
                    return
        self._push_path(os.path.expanduser(s))

    @pyqtSlot(str, str)
    def openDrive(self, dev_path: str, open_target: str) -> None:
        target = str(open_target or "").strip()
        dev = str(dev_path or "").strip()
        if not target and dev and shutil.which("udisksctl"):
            try:
                res = subprocess.run(
                    ["udisksctl", "mount", "--no-user-interaction", "-b", dev],
                    capture_output=True, text=True, timeout=8, check=False,
                )
                if res.returncode == 0:
                    out = res.stdout.strip()
                    if " at " in out:
                        target = out.split(" at ", 1)[1].rstrip(".").strip()
                    self._drives = _probe_drives()
                else:
                    self._status_message = res.stderr.strip() or f"Failed to mount {dev}"
                    self._status_level = "error"
                    self.stateChanged.emit()
                    return
            except Exception as exc:
                self._status_message = f"Mount error: {exc}"
                self._status_level = "error"
                self.stateChanged.emit()
                return
        if target:
            self._push_path(target)

    @pyqtSlot(str, bool, str)
    def openEntry(self, path_str: str, is_dir: bool, target_url: str) -> None:
        if target_url == "trash:/":
            self.openInDolphin("trash:/")
            return
        if is_dir:
            self._push_path(path_str)
            return
        try:
            subprocess.Popen(
                ["xdg-open", path_str],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except Exception as exc:
            self._status_message = f"Could not open file: {exc}"
            self._status_level = "error"
            self.stateChanged.emit()

    @pyqtSlot()
    def goBack(self) -> None:
        if self._hist_idx > 0:
            self._hist_idx -= 1
            self._push_path(self._history[self._hist_idx], record_history=False)

    @pyqtSlot()
    def goForward(self) -> None:
        if self._hist_idx < len(self._history) - 1:
            self._hist_idx += 1
            self._push_path(self._history[self._hist_idx], record_history=False)

    @pyqtSlot()
    def goUp(self) -> None:
        if not self._current_path:
            return
        for d in self._drives:
            if d.get("openTarget") and self._current_path.rstrip("/") == d["openTarget"].rstrip("/"):
                self._push_path("")
                return
        if self._current_path == "/":
            self._push_path("")
            return
        parent = str(Path(self._current_path).parent)
        self._push_path(parent)

    @pyqtSlot()
    def toggleHidden(self) -> None:
        self._show_hidden = not self._show_hidden
        if self._current_path:
            self._scan_dir(self._current_path)
        self.stateChanged.emit()

    @pyqtSlot(str)
    def setSearchQuery(self, q: str) -> None:
        self._search_query = str(q or "")
        if self._current_path:
            self._apply_entry_filter()
        self.stateChanged.emit()

    @pyqtSlot(str)
    def createFolder(self, name: str) -> None:
        if not self._current_path:
            return
        base_dir = Path(self._current_path)
        clean = str(name or "").strip().replace("/", "_")
        if not clean:
            clean = "New folder"
        target = base_dir / clean
        idx = 2
        while target.exists():
            target = base_dir / f"{clean} ({idx})"
            idx += 1
        try:
            target.mkdir(parents=False, exist_ok=False)
            self._status_message = f"Created '{target.name}'"
            self._status_level = "ok"
            self._scan_dir(self._current_path)
        except Exception as exc:
            self._status_message = f"Create folder error: {exc}"
            self._status_level = "error"
        self.stateChanged.emit()

    @pyqtSlot(str, str)
    def renameEntry(self, old_path: str, new_name: str) -> None:
        src = Path(old_path)
        clean = str(new_name or "").strip().replace("/", "_")
        if not clean or not src.exists():
            return
        dst = src.parent / clean
        if dst == src:
            return
        if dst.exists():
            self._status_message = f"'{clean}' already exists"
            self._status_level = "error"
            self.stateChanged.emit()
            return
        try:
            src.rename(dst)
            self._status_message = f"Renamed to '{clean}'"
            self._status_level = "ok"
            if self._current_path:
                self._scan_dir(self._current_path)
        except Exception as exc:
            self._status_message = f"Rename error: {exc}"
            self._status_level = "error"
        self.stateChanged.emit()

    @pyqtSlot(str)
    def trashEntry(self, path_str: str) -> None:
        p = Path(path_str)
        if not p.exists():
            return
        try:
            res = subprocess.run(["gio", "trash", str(p)], capture_output=True, text=True, timeout=6, check=False)
            if res.returncode != 0:
                self._status_message = res.stderr.strip() or "Could not move to Trash"
                self._status_level = "error"
            else:
                self._status_message = f"Moved '{p.name}' to Trash"
                self._status_level = "ok"
                if self._current_path:
                    self._scan_dir(self._current_path)
        except Exception as exc:
            self._status_message = f"Trash error: {exc}"
            self._status_level = "error"
        self.stateChanged.emit()

    @pyqtSlot(str, bool)
    def stageClipboard(self, path_str: str, is_cut: bool) -> None:
        self._clipboard_path = str(path_str or "")
        self._clipboard_cut = bool(is_cut)
        name = Path(self._clipboard_path).name if self._clipboard_path else ""
        self._status_message = f"{'Cut' if is_cut else 'Copied'} '{name}'"
        self._status_level = "info"
        self.stateChanged.emit()

    @pyqtSlot()
    def pasteHere(self) -> None:
        if not self._current_path or not self._clipboard_path:
            return
        src = Path(self._clipboard_path)
        if not src.exists():
            return
        dst_dir = Path(self._current_path)
        dst = dst_dir / src.name
        if dst.exists():
            stem, suf = (src.name, "") if src.is_dir() else (src.stem, src.suffix)
            n = 1
            while dst.exists():
                tag = "Copy" if n == 1 else f"Copy {n}"
                dst = dst_dir / f"{stem} - {tag}{suf}"
                n += 1
        try:
            if self._clipboard_cut:
                shutil.move(str(src), str(dst))
                self._clipboard_path = ""
                self._clipboard_cut = False
            elif src.is_dir():
                shutil.copytree(str(src), str(dst), symlinks=True)
            else:
                shutil.copy2(str(src), str(dst))
            self._status_message = f"Pasted '{dst.name}'"
            self._status_level = "ok"
            self._scan_dir(self._current_path)
        except Exception as exc:
            self._status_message = f"Paste error: {exc}"
            self._status_level = "error"
        self.stateChanged.emit()

    @pyqtSlot(str)
    def inspectProperties(self, path_str: str) -> None:
        p = Path(path_str)
        if not p.exists():
            return
        try:
            st = p.stat(follow_symlinks=False)
            is_dir = p.is_dir()
            mt = MIME_DB.mimeTypeForFile(str(p), QMimeDatabase.MatchMode.MatchExtension)
            self._props_info = {
                "name": p.name,
                "path": str(p),
                "kind": "File folder" if is_dir else (mt.comment() or "File"),
                "size": _count_visible_items(p) if is_dir else _fmt_size(int(st.st_size)),
                "modified": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                "mode": stat.filemode(st.st_mode),
            }
        except OSError as exc:
            self._props_info = {"name": p.name, "path": str(p), "kind": "Error", "size": str(exc), "modified": "", "mode": ""}
        self.stateChanged.emit()

    @pyqtSlot(str)
    def ejectDrive(self, dev_path: str) -> None:
        dev = str(dev_path or "").strip()
        if not dev or not shutil.which("udisksctl"):
            return
        try:
            res = subprocess.run(["udisksctl", "unmount", "--no-user-interaction", "-b", dev], capture_output=True, text=True, timeout=8, check=False)
            if res.returncode != 0:
                self._status_message = res.stderr.strip() or f"Busy: could not eject {dev}"
                self._status_level = "error"
            else:
                if self._current_path and any(d.get("devPath") == dev and d.get("mountpoint") and self._current_path.startswith(d["mountpoint"]) for d in self._drives):
                    self._current_path = ""
                self._status_message = f"Safely ejected {dev}"
                self._status_level = "ok"
                self._drives = _probe_drives()
        except Exception as exc:
            self._status_message = f"Eject error: {exc}"
            self._status_level = "error"
        self.stateChanged.emit()

    @pyqtSlot(str)
    def openInDolphin(self, target: str) -> None:
        t = str(target or "").strip() or self._current_path or self._home_str
        subprocess.Popen(["dolphin", t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot(str)
    def openTerminalHere(self, target: str) -> None:
        t = str(target or "").strip() or self._current_path or self._home_str
        if not Path(t).is_dir():
            t = self._home_str
        subprocess.Popen(["konsole", "--workdir", t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    @pyqtSlot(str)
    def launchTool(self, cmd: str) -> None:
        c = str(cmd or "").strip()
        if not c or not shutil.which(c):
            self._status_message = f"{c} is not available on this system"
            self._status_level = "error"
            self.stateChanged.emit()
            return
        subprocess.Popen([c], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def run_check(as_json: bool) -> int:
    folders = _probe_folders()
    drives = _probe_drives()
    payload = {
        "tool": "kushagra-this-pc",
        "status": "ready",
        "qml_exists": QML_PATH.is_file(),
        "folders_count": len(folders),
        "drives_count": len(drives),
        "drives": drives,
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"This PC ready: {len(folders)} folders, {len(drives)} drives")
    return 0 if QML_PATH.is_file() else 1


def main(argv: list[str]) -> int:
    if "--help" in argv or "-h" in argv:
        print("Usage: kushagra-this-pc [--check] [--json] [path]")
        return 0
    if "--check" in argv:
        return run_check("--json" in argv)

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
    os.environ.setdefault("QML_DISK_CACHE", "aot,qmlc-read")

    app = QGuiApplication(argv)
    app.setApplicationName("This PC")
    app.setOrganizationName("Kushagra OS")
    app.setDesktopFileName("kushagra-this-pc")
    app.setFont(QFont("Inter", 10))
    app.setWindowIcon(QIcon.fromTheme("computer"))

    eng = QQmlApplicationEngine()
    for import_path in (
        "/usr/lib64/qt6/qml",
        "/usr/lib/qt6/qml",
        "qrc:/kushagra-os/ui",
        "qrc:/kushagra-os",
        str(UI_MODULE_DIR),
        str(THIS_DIR.parent),
    ):
        if import_path.startswith("qrc:") or os.path.isdir(import_path):
            eng.addImportPath(import_path)

    backend = ThisPcBackend(parent=app)
    if len(argv) > 1 and not argv[1].startswith("-"):
        backend.navigateTo(argv[1])

    eng.rootContext().setContextProperty("thisPcBackend", backend)
    loaded_from_rcc = False
    if RCC_PATH.is_file() and QResource.registerResource(str(RCC_PATH)):
        eng.load(QUrl("qrc:/kushagra-os/this-pc/Main.qml"))
        loaded_from_rcc = bool(eng.rootObjects())
    if not loaded_from_rcc:
        eng.load(QUrl.fromLocalFile(str(QML_PATH)))
    if not eng.rootObjects():
        return 1

    app.aboutToQuit.connect(backend.shutdownWorkers)
    try:
        return int(app.exec())
    finally:
        backend.shutdownWorkers()
        del eng
        if _pyqt_sip is None or not _pyqt_sip.isdeleted(backend):
            backend.setParent(None)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
