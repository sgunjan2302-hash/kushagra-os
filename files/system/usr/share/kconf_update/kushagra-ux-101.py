#!/usr/bin/env python3
"""KDE kconf_update v6 helper for Kushagra OS v1.0.1 UX alignment."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))


def migrate_kdeglobals(path: Path) -> None:
    if not path.is_file():
        return
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
    changed = False
    out: list[str] = []
    for ln in lines:
        new_ln = ln
        for key in ("font", "desktopFont", "menuFont", "toolBarFont"):
            if ln.startswith(f"{key}=Inter,"):
                new_ln = f"{key}=sans-serif," + ln.split(",", 1)[1]
                break
        if ln.startswith("smallestReadableFont=Inter,"):
            new_ln = "smallestReadableFont=sans-serif," + ln.split(",", 1)[1]
        if new_ln != ln:
            changed = True
        out.append(new_ln)
    if changed:
        path.write_text("".join(out), encoding="utf-8")


def refresh_presets(skel_dir: Path, user_dir: Path) -> None:
    if not skel_dir.is_dir():
        return
    for name in ("Kushagra-TopHud", "Kushagra-FloatingDock", "Kushagra-DockedBar", "Kushagra-Spaces"):
        src = skel_dir / name / "settings.json"
        dst = user_dir / name / "settings.json"
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)


def main() -> int:
    migrate_kdeglobals(CONFIG_DIR / "kdeglobals")
    refresh_presets(
        Path("/etc/skel/.config/panel-colorizer/presets"),
        CONFIG_DIR / "panel-colorizer" / "presets",
    )
    liveinst_shortcut = Path.home() / "Desktop" / "liveinst.desktop"
    if liveinst_shortcut.exists():
        try:
            liveinst_shortcut.unlink()
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
