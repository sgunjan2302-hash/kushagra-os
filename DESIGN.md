# Kushagra OS Design System (`DESIGN.md` — `v1.2.0` Architectural Glass)

> Canonical design system specification for **Kushagra OS 45** (`bootc` + `composefs`, KDE Plasma 6.8 Wayland).
> Generated & verified from single-source [`tokens.json`](files/system/usr/share/kushagra-os/tokens.json) via [`build_ui_tokens.py`](files/scripts/build_ui_tokens.py).
> All UI surfaces—KDE Plasma 6 shells, 3 Panel Colorizer presets, native C++ `KDecoration3` chrome, Qt6/Kirigami `.rcc` apps (`kushagra-control-center`, `k-ai-drawer`, `kushagra-this-pc`, `kushagra-installer`, `kushagra-oobe`), GTK3/GTK4 unified `@media` themes, and SVG iconography—MUST obey these locked tokens and invariants.

---

## 1. Visual Theme & Atmosphere

Kushagra OS **`v1.2.0` ("Architectural Glass")** replaces external OS tropes with an unmistakably original desktop architecture grounded in circadian dual-polarity clarity, **edge-pinned Fitts's Law Floating Liquid Glass dock ergonomics**, native C++ `KDecoration3` chrome, and strict **`0 MB` idle local AI**.

- **Circadian Dual Polarity (`KushagraLight` Daytime Default ↔ `KushagraDeep` Evening Mode):**
  - **Light Mode (Daytime Default, ≥250 lux circadian acuity):** Luminous alabaster-mist workspace interiors (`95%` opaque Mica `rgba(247,249,252,0.95)` + `#0F172A` text, **CR 15.21:1**, **APCA `|Lc| 93.7`**) paired with `84%` Liquid Glass shell chrome (`rgba(246,248,252,0.84)` + `#0B1120` text, **CR 12.22:1**, `|Lc| 78.0`, clarity slider floor `72%`), an **inner top specular bevel** (`rgba(255,255,255,0.88)`), a **crisp `1px` dark outer hairline stroke** (`rgba(11,17,32,0.12)`), and calibrated `1.04` OKLab saturation.
  - **Deep Mode (Scheduled Evening Mode / `07:00`–`19:00` Circadian Option):** Deep obsidian-indigo Mica content interiors (`94%` opaque `rgba(14,17,23,0.94)` + `#F2F5FA` text, **CR 15.11:1**, **APCA `|Lc| 99.2`**) paired with `80%` Liquid Glass shell chrome (`rgba(13,17,26,0.80)` + `#F6F9FD` text, **CR 9.71:1**, `|Lc| 93.7`, clarity slider floor `66%`), a **`1px` Fresnel top rim** (`rgba(255,255,255,0.20)`), and `1.15` saturation compensation.
- **High-Contrast & Opaque App Rules:** `KushagraLightHC` and `KushagraDeepHC` boost chrome opacity to `>= 92%` (`contrast=7`), while GTK4/libadwaita, Chromium, Electron, and Flatpak apps remain **100% opaque** (`kwinrulesrc`). Note: `k-ai.slice` caps AI memory pressure (`MemoryHigh=85%`) without disturbing compositor budgets.
- **Classic Breeze Foundation:** Built exclusively on classic **Breeze** (`widgetStyle=Breeze`, `org.kde.breeze.desktop`) with crisp `1px` outlines—never `Breeze (Union)`.

---

## 2. Color Palette & Roles

Compiled cleanly from `files/system/usr/share/kushagra-os/tokens.json` into `color-schemes/*.colors`, `panel-colorizer/presets/*/settings.json`, `konsole/*`, unified GTK3/4 `gtk.css`, `ui/KushagraTokens.qml`, and `desktoptheme/kushagra-spatial/tokens.js`.

### Original Kushagra Accents

| Token | Light Surface HEX / RGB | Deep Surface HEX / RGB | Usage Role |
| :--- | :--- | :--- | :--- |
| **Indigo-Sapphire Primary** | `#3B82F6` (`59,130,246`) | `#5B9CF6` (`91,156,246`) | `AccentColor` (`accentColorFromWallpaper=false`), focus rings, active selection, sliders & primary CTAs |
| **Saffron-Bronze Micro-Accent** | `#D97706` (`217,119,6`) | `#E89B4C` (`232,155,76`) | Architectural highlights, OOBE milestones, progress & subtle badges |
| **Sapphire Secondary Link** | `#1D4ED8` | `#93C5FD` | Hyperlinks, RAG citations, active telemetry indicators |
| **Positive / Ready** | `#15803D` | `#34D399` | Pass indicators, ready services, hardware status |
| **Warning / Advisory** | `#B45309` | `#FBBF24` | Non-blocking advisories (`< 8 GiB` RAM, low battery) |
| **Negative / Destructive** | `#B91C1C` | `#F87171` | Partition wipe warnings, error banners, `[FAIL]` telemetry |

### Surface & Chrome Tokens (`95%` / `94%` Mica Content + `84%` / `80%` Shell Glass)

| Role | `KushagraLight` | `KushagraDeep` | Target Spec |
| :--- | :--- | :--- | :--- |
| **Mica Window Content** | `#F7F9FC` (`95%` opaque) | `#0E1117` (`94%` opaque) | `>= 94%` opaque (`95%` Light / `94%` Deep) |
| **Shell Glass Chrome** | `#F6F8FC` (`84%`, floor `72%`) | `#0D111A` (`80%`, floor `66%`) | APCA `|Lc| >= 80` target (`|Lc| >= 78` Light / `93+` Deep) |
| **View Interior** | `#FFFFFF` (`#0F172A` text) | `#12161E` (`#F2F5FA` text) | `CR > 15:1` |
| **Top HUD / Dock Preset** | `Kushagra-TopHUD` / `Kushagra-FloatingDock` | Unified Light & Deep synced | `kushagra-liquid-glass` `0..100` slider |

### BlurPlus & GPU VRAM Governor (`Tier 1` / `Tier 2` / `Tier 3`)

- **Slider Calibration:** `BlurStrength=10..14` (`12` balanced), `DecorationBlurStrength=10`, `NoiseStrength=2`, `EdgeLighting=true`, `PhysicallyBasedRefraction=true`. `kwin4_effect_translucencyEnabled=false` always.
- **VRAM Guardrails:** `kushagra-liquid-glass` & `kushagra-glass-guard` classify hardware into **Tier 1** (`<= 2 GiB` VRAM / iGPU: FP16/reduced `BlurStrength=8` / `--reduce-transparency` on `<3.5 GiB` RAM or `llvmpipe`/`lavapipe`), **Tier 2** (`3..6 GiB` VRAM: balanced `BlurStrength=12`), and **Tier 3** (`>= 8 GiB` dGPU/unified: full crispness `BlurStrength=14`).

---

## 3. Typography Rules

Defined in `files/system/etc/fonts/conf.d/65-kushagra-typography.conf`, `files/system/etc/xdg/kdeglobals`, and `KushagraTokens.qml`:

- **Font Stacks:**
  - `sans-serif` / `system-ui`: `Inter` -> `Noto Sans` -> `Noto Sans Devanagari` -> `Lohit Devanagari`
  - `monospace`: `Cascadia Code` -> `Cascadia Mono` -> `Noto Sans Mono` -> `Noto Sans Devanagari` -> `Lohit Devanagari`
  - Fontconfig rendering: `antialias=true`, `hinting=true`, `hintstyle=hintslight`, `rgba=rgb`, `lcdfilter=lcddefault`.
- **CRITICAL Qt6 19-Field `QFont` Lock:**
  - Qt6 clamps legacy 10-field strings to `Inter Black 900`. ALL configs (`kdeglobals`, `Kushagra*.profile`, `kushagra-ux-migrate`, `kushagra-ui-mode`) MUST emit full **19-field Qt6 strings**:
    - **Light Mode (Regular `400`):** `Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0` (`fixed`: `Cascadia Code,10.5,-1,5,400,...`)
    - **Deep Mode (Medium `500` Compensatory Nocturnal Weight):** `Inter,10,-1,5,500,0,0,0,0,0,0,0,0,0,0,1,,0,0` (`>= 10 pt` minimum UI/terminal sizing; `fixed`: `Cascadia Code,10.5,-1,5,500,...`)
    - **Window Titles (`600` SemiBold):** `[WM] activeFont=Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1,,0,0`
  - **Line Height (`1.45–1.6`):** Body prose and Devanagari strings MUST use `lineHeight: 1.45`–`1.6` so vowel signs (*matras*) never clip.
  - **Numeric Discipline:** All telemetry, clocks, and counters use `font.features: ({ "tnum": 1 })`.

---

## 4. Component Stylings & Brand Mark Geometry

### G2-Continuous `100×100` Squircle Icons & Flatpak Shadowing Protection

- `KushagraSpatial` (`Inherits=Papirus-Dark,breeze-dark,hicolor`) & `KushagraSpatialLight` (`Inherits=Papirus-Light,breeze,hicolor`) standardize launcher tiles on **G2-continuous `100×100` squircle geometry (`r=22.5`, smoothing `s=0.6`)** with **reverse-DNS Flatpak IDs** (`org.mozilla.firefox`, `com.visualstudio.code`, `org.onlyoffice.desktopeditors`, etc.) and `.ColorScheme-Text` monochrome symbolic icons.
- No `<feDropShadow>` SVG filter elements (incompatible with QtSvg).

### Flat Hindi `क` & Distinct `Ai साथी` Mark

- **`क` System Mark (`emblem.svg`):** Strictly reserved for Kushagra OS entrypoints (Top HUD left launcher mark & Plymouth splash). Rendered **flat**, high-contrast monochrome (`#0B1120` Light / `#F6F9FD` Deep / `#FFFFFF` boot splash).
- **`Ai साथी` Mark (`kai-mark.svg`):** Dedicated sparkle/neural geometric glyph paired with **`0 MB` idle status** in Top HUD & Launchpad—distinct from the OS `क` emblem.

### Classic Breeze & Native Icons / Accessibility

- `LookAndFeelPackage=org.kde.breeze.desktop`, `widgetStyle=Breeze`, `ShowIconsInMenuItems=false` (`Union` strictly banned).
- `QT_QUICK_CONTROLS_STYLE=org.kde.desktop` in `control-center`, `Basic` in frameless apps (`kai`, `oobe`, `installer`, `this-pc`).
- Use `Kirigami.Icon` (`isMask: true` for monochrome panel glyphs)—never raw Unicode pictographs/emojis—and attach `Accessible.name` (plus `Accessible.role` on clickable `MouseArea`s) to every interactive element.

---

## 5. Layout Principles & 4 Consolidated Plasmoids

- **Kirigami Spacing Scale & Motion Tokens:** `Kirigami.Units.*` + [`KushagraMotion.qml`](files/system/usr/share/kushagra-os/ui/KushagraMotion.qml) (`micro 100ms`, `popup 150ms`, `panel 220ms`, `spatial 280ms`, zero arbitrary timings).
- **Consolidated Shell Architecture (`13 -> 4` Plasmoids):**
  1. `org.kushagra.tophud`: **32px Original Top HUD** (`Kushagra-TopHUD`, `क` mark -> Launchpad, spatial workspace pills `1 · 2 · 3`, focused app title, `tabular-nums` centered clock, `0 MB` idle / Active `Ai साथी` trigger, `अ/A` Fcitx5 indicator, filtered monochrome tray, Control Pill trigger). Zero fake macOS "Finder" bar.
  2. `org.kushagra.dock`: **Floating Liquid Glass Bottom Dock** (`Kushagra-FloatingDock`, `68px` visual capsule, `dodgewindows`, **Fitts's Law `0 px` bottom hit strip** flush to `y = screenBottom`, `46–48 px` hit targets, `<= 1.08x` vertical lift without lateral wave displacement, `4×4 px` luminous running dots, internal `1px` divider + Downloads & Trash).
  3. `org.kushagra.controlpill`: Unified Control Center popup (Light/Deep toggle, Auto Circadian `07:00`/`19:00` toggle, Clarity slider `66%`/`72%` APCA-clamped floor, Tier 1/2/3 GPU selector, Kushagra Sound Mute toggle).
  4. `org.kushagra.launchpad`: Full-screen G2 squircle launcher + KRunner instant search + embedded `0 MB` idle `Ai साथी` quick bar.
- **Familiar Mode (`windows-11`):** `54px` full-width docked bar (`Kushagra-DockedBar`) + `org.kde.desktopcontainment` (`Meta+T`, `SingleClick=false`, `Name=Files`, `KushagraSpatial` default dual-polarity Light/Deep wallpapers).

---

## 6. Native C++ `KDecoration3`, Depth, Audio & Boot Continuity

- **Compiled C++ `KDecoration3` (`org.kushagra.decoration.so`):** Replaces Aurorae SVG themes cleanly under `/usr/lib64/qt6/plugins/org.kde.kdecoration3/` (`files/src/kushagra-decoration/`), delivering `1.25x` HiDPI pixel snapping, `14px` unmaximized / `0px` maximized corners, `1px` crisp structural border, and monochrome geometric Kushagra window buttons (`M` left / `IAX` right: `—`, `▢`, `×`).
- **PyQt6 AOT Bytecode (`.qmlc` / `.rcc`) & Clean Window Rules:** `compile_qml_rcc.sh` + `13-compile-qml-rcc.sh` precompile all 5 apps for sub-300ms cold starts.
- **Unified GTK3/GTK4 `@media` & Flatpak/Wayland Hygiene:** Single `gtk.css` with `@media (prefers-color-scheme: light/dark)` updates running GTK4/libadwaita apps immediately on toggle; `/etc/flatpak/overrides/global` & `/etc/environment.d/50-kushagra-wayland.conf` (`ELECTRON_OZONE_PLATFORM_HINT=auto`, zero `GTK_IM_MODULE`).
- **Architectural Acoustic Theme (`kushagra`):** 13 subtle 48kHz Vorbis cues (`<= -18 LUFS`, `<= 280 ms`, muted globally via Control Pill/Notification config).
- **Boot Continuity:** Matching Light-Mode `kushagra-spatial-light.png` wallpaper across Plymouth `क` HiDPI splash (`--retain-splash` handoff) -> `plasmalogin` -> Plasma desktop.

---

## 7. Do's and Don'ts

### Do
- Source ALL colors, alphas, typography, and motion durations from `tokens.json` -> `KushagraTokens` / `ThemeTokens.js` / `KushagraMotion`.
- Keep `k-ai-engine.socket`, `k-ai-ragd.socket`, and `k-ai-voice.socket` socket-activated (`0 MB` idle RSS).
- Pair dynamic lists with **empty** & **error** states, `Accessible.name`, `Kirigami.Icon`, and `tnum`.
- Enforce `Containment=org.kde.desktopcontainment` and `kushagra-ux-migrate --pre-shell` safety.

### Don't
- Never hardcode raw `#RRGGBB` literals in shell plasmoid QML, `Union` / `Breeze (Union)`, deprecated `OutlineIntensity`, 10-field `Inter` fonts, `<feDropShadow>` SVG filters, Aurorae SVGs, or `/home/<user>` / `/var/home/<user>` paths.
- Never drop window content opacity below `94–95%` or Liquid Glass below `66%` Deep / `72%` Light APCA readability floors.
- Never place raw emoji pictographs in UI controls or allow `GTK_IM_MODULE` / `QT_IM_MODULE` in `/etc/environment`.

---

## 8. Responsive Behavior & Verification Gate

- **Responsive Grids & Clamped Glass:** Wallpaper cards & Control Center columns adapt dynamically; `kushagra-liquid-glass` clamps Light (`>=0.72`) and Deep (`>=0.66`) alpha floors.
- **Verification Gate (`5` Tools):**
  1. `python3 files/scripts/build_ui_tokens.py --compile-repo --check` (APCA & WCAG contrast + token schema parity)
  2. `bash files/scripts/compile_qml_rcc.sh --check` + `g++` CMake `KDecoration3` build (`-Wall -Wextra -Werror`)
  3. `python3 tests/audit_repo.py`
  4. `bash tests/check_bash.sh`
  5. `python3 tests/e2e_v090_rc.py --unit-only`
