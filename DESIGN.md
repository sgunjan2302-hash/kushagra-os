# Kushagra OS Design System (`DESIGN.md` — `v1.1.1` Golden Gate)

> Canonical VoltAgent/awesome-design-md design system specification for **Kushagra OS 45** (`bootc` + `composefs`, KDE Plasma 6.8 Wayland).
> All UI surfaces—KDE Plasma 6 shells, Panel Colorizer presets, Qt6/Kirigami apps (`kushagra-control-center`, `k-ai-drawer`, `kushagra-setup`, `kushagra-installer`), and SVG iconography—MUST follow these locked tokens and invariants.

---

## 1. Visual Theme & Atmosphere

Kushagra OS **`v1.1.1` ("Golden Gate")** combines macOS 27 spatial Liquid Glass aesthetics with **"A calmer way to compute"**: high-signal, distraction-free desktop clarity grounded in bilingual English + Hindi (Devanagari) ergonomics and a strict `0 MB` idle local AI architecture.

- **Crisp Content Windows & Dark/Light Polarity:** Application interiors prioritize sustained reading over heavy washout. Native Qt/KDE workspaces render on **Golden Gate (`KushagraGoldenGateDark` / `KushagraGoldenGateLight`)** or **94–95% opaque Dark/Light Mica** (`KushagraMicaDark` / `KushagraMicaLight`), while GTK4, Chromium, Electron, and Flatpak apps remain **100% opaque** (`kwinrulesrc`).
- **Liquid Glass Floating Chrome (`80%/85%` Legible Contrast & APCA `|Lc| >= 80`):** Atmospheric depth is reserved for floating chrome—Top Bar frosted states, Liquid Glass bottom dock, Control Pill popup, Welcome card, and the `Ai साथी` drawer—tuned via `kwin-effects-glass` (`Effect-blurplus`) and `kushagra-liquid-glass` (`0..100`) to preserve **APCA `|Lc| >= 80`** legibility in both Dark and Light modes.
- **Classic Breeze Foundation:** Built exclusively on classic **Breeze** (`widgetStyle=Breeze`, `org.kde.breezedark.desktop` / `org.kde.breeze.desktop`) with crisp `1px` structural outlines—never `Breeze (Union)`.

---

## 2. Color Palette & Roles

Verified across `files/system/usr/share/color-schemes/*.colors`, `files/system/etc/xdg/kdeglobals`, `files/system/etc/xdg/kwinrulesrc`, `files/system/etc/skel/.config/panel-colorizer/presets/`, `files/system/usr/share/kushagra-os/kai/Main.qml`, and `assets/branding/`.

### Brand & Semantic Accents

| Token | Dark Surface HEX / RGB | Light Surface HEX / RGB | Usage Role |
| :--- | :--- | :--- | :--- |
| **Apple / Golden Gate Blue (Desktop Primary)** | `#0A84FF` (`10,132,255`) | `#007AFF` (`0,122,255`) | `AccentColor` (`accentColorFromWallpaper=false`), focus rings, active selection, sliders & primary controls |
| **Kushagra Saffron (OOBE / India Brand)** | `#FF9933` (`255,153,51`) | `#FF9933` / `#9A4400` text | Master shield brand mark, OOBE setup accents, progress badges |
| **Chakra Navy** | `#002244` / `#003366` | `#002244` / `#003366` | Brand master shield & wordmark ink |
| **Positive / Ready** | `#28C840` (`40,200,64`) / `#22C55E` | `#28C840` / `#107020` | Traffic-light maximize, pass states, active service indicators |
| **Link / Info Accent** | `#60A5FA` (`96,165,250`) | `#007AFF` / `#1D4ED8` | Links, RAG citation badges, info banners |
| **Warning / Neutral** | `#FEBC2E` / `#FBBF24` | `#FF9F0A` / `#92400E` | Traffic-light minimize, non-blocking advisories (`< 8 GiB` RAM) |
| **Negative / Destructive** | `#FF5F57` / `#F87171` | `#FF3B30` / `#B91C1C` | Traffic-light close, partition wipe warnings, `[FAIL]` states |

### Desktop & Window Surfaces

| Role | `KushagraGoldenGateDark` | `KushagraGoldenGateLight` | `KushagraMicaDark` | `KushagraMicaLight` |
| :--- | :--- | :--- | :--- | :--- |
| **Window Background** | `#1A1D24` (`26,29,36`) | `#F2F4F8` (`242,244,248`) | `#191D24` (`25,29,36`) | `#F3F5F8` (`243,245,248`) |
| **Window Alternate** | `#1F232C` (`31,35,44`) | `#ECEFF5` (`236,239,245`) | `#20252E` (`32,37,46`) | `#EAEEF4` (`234,238,244`) |
| **View / Content Interior** | `#14171D` (`20,23,29`) | `#FFFFFF` (`255,255,255`) | `#13161C` (`19,22,28`) | `#FFFFFF` (`255,255,255`) |
| **Header / Titlebar** | `#1A1D24` (`26,29,36`) | `#F2F4F8` (`242,244,248`) | `#1C212A` (`28,33,42`) | `#EEF1F6` (`238,241,246`) |
| **Button Surface** | `#232832` (`35,40,50`) | `#F0F2F7` (`240,242,247`) | `#262C36` (`38,44,54`) | `#FAFBFD` (`250,251,253`) |
| **Primary Text** | `#F5F7FA` (`245,247,250`) | `#111827` (`17,24,39`) | `#F1F5F9` (`241,245,249`) | `#181D27` (`24,29,39`) |
| **Inactive / Secondary Text** | `#98A1B2` (`152,161,178`) | `#64748B` (`100,116,139`) | `#9AA4B2` (`154,164,178`) | `#525D6D` (`82,93,109`) |

### Golden Gate Liquid Glass Floating Chrome (`80%/85%` Target & Continuous `0..100` Control)

- **Panel Colorizer Presets (`Kushagra-GG27-Top`, `Kushagra-GG27-Top-Frosted`, `Kushagra-GG27-Dock`):**
  - **Dark Defaults (Level `50`):** Top Transparent (`#0B1020`, `alpha: 0.09`), Top Frosted (`#161A24`, `alpha: 0.56`, `blurBehind: true`), Floating Dock (`#1A1E2A`, `alpha: 0.36`, rim `alpha: 0.26`), `80%`–`85%` popups (`#E80B1120` AI drawer, `#E61C212E` Control Pill), `#F8FAFC` foreground.
  - **Light Parity (`kushagra-liquid-glass --sync-theme`):** `#F4F7FC` frosted glass surfaces (`Top 0.18`, `Top-Frosted 0.56..0.90`, `Dock 0.40..0.84`) with crisp `#0F172A` foreground and specular `#FFFFFF` rim highlights.
- **APCA Contrast Floor:** All primary text and interactive labels on floating chrome MUST achieve **APCA `|Lc| >= 80`** (`#F8FAFC` / `#FFFFFF` on dark glass; `#0F172A` / `#111827` on light glass).
- **`BlurPlus` Calibration (`kushagra-liquid-glass` `0..100` ↔ `kushagra-glass-toggle`):**
  - Slider range: `BlurStrength=10..14` (`12` default Balanced `50%`), `DecorationBlurStrength=10`, `DockBlurStrength=10..14` (`12` default), `NoiseStrength=2`, `Contrast=1.14` (`1.02` Clear), `Brightness=0.98`, `Saturation=1.15`, `EdgeLighting=true`, `PhysicallyBasedRefraction=true`.
  - Stock `kwin4_effect_translucencyEnabled=false` always (prevents washed-out text interiors).

---

## 3. Typography Rules

Defined in `files/system/etc/fonts/conf.d/65-kushagra-typography.conf`, `files/system/etc/xdg/kdeglobals`, and QML UIs:

- **Font Stacks:**
  - `sans-serif` / `system-ui`: `Inter` -> `Noto Sans` -> `Noto Sans Devanagari` -> `Lohit Devanagari`
  - `monospace`: `Cascadia Code` -> `Cascadia Mono` -> `Noto Sans Mono` -> `Noto Sans Devanagari` -> `Lohit Devanagari`
  - Fontconfig rendering: `antialias=true`, `hinting=true`, `hintstyle=hintslight`, `rgba=rgb`, `lcdfilter=lcddefault`.
- **CRITICAL Qt6 19-Field QFont Lock:**
  - Qt6 clamps legacy 10-field `Inter,...,400,...` strings into `Inter Black 900`. ALL persistent config files (`/etc/xdg/kdeglobals`, Konsole `KushagraGG27.profile`, `kushagra-ux-migrate`, `kushagra-ui-mode`) MUST write full **19-field Qt6 strings**:
    - `font=Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0` (`desktopFont`, `menuFont`, `toolBarFont` identical)
    - `smallestReadableFont=Inter,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0`
    - `fixed=Cascadia Code,10.5,-1,5,400,0,0,0,0,0,0,0,0,0,0,1,,0,0`
    - `[WM] activeFont=Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1,,0,0`
  - **Line Height (`1.45–1.6`):** All body copy, descriptions, error notices, and Devanagari text MUST use `lineHeight: 1.45` to `1.6` (e.g., `1.5` in Welcome prose) so Devanagari *matras* and vowel marks never clip.
  - **Numeric Discipline:** Telemetry and readouts enable tabular numerals (`font.features: ({ "tnum": 1 })`); Plasma top-bar clock uses `Inter`, `fontSize=10`, `fontStyleName="Regular"`, `fontWeight=400`, `customDateFormat="ddd d MMM"`.

---

## 4. Component Stylings & Brand Mark Geometry

### G2-Continuous `100×100` Squircle Icon Geometry (`r=22.5, s=0.6`)

- Custom `KushagraSpatial` G2 squircle icons (`files/system/usr/share/icons/KushagraSpatial/`) and app brand tiles follow **G2-continuous `100×100` squircle geometry (`r=22.5`, smoothing factor `s=0.6`)** with a crisp `1.2px` specular rim, scaled cleanly to `128×128` (`8px` safe margin) or `512×512` SVGs under `files/system/usr/share/icons/hicolor/scalable/apps/`.
- Never embed `<feDropShadow>` SVG filter elements in icon masters consumed by QtSvg (`QIcon` / QML `Image`), which renders filters inconsistently.

### Flat Hindi `क` Brand Mark Rules

- The Kushagra OS / `Ai साथी` Hindi **`क`** brand mark MUST be rendered **flat** with uniform high-contrast geometry (`#FFFFFF` on Chakra Navy `#003366`/`#002244` or Saffron `#FF9933` accent pill), zero bevels, zero multi-stop AI purple-pink gradients, and clean stroke weights legible down to `16×16` and `20×20` top-bar chips.

### Classic Breeze Enforcement (Never `Breeze (Union)`)

- `kdeglobals`: `LookAndFeelPackage=org.kde.breezedark.desktop` (Dark) or `org.kde.breeze.desktop` (Light), `widgetStyle=Breeze`, `ShowIconsInMenuItems=false`.
- Qt6 Quick Controls: `QT_QUICK_CONTROLS_STYLE=org.kde.desktop` in `control-center/main.py`; `QT_QUICK_CONTROLS_STYLE=Basic` in standalone frameless/kiosk apps (`kai`, `oobe`, `installer`).
- **STRICT PROHIBITION:** Never write or assign `Union` or `Breeze (Union)` in `kdeglobals`, `Main.qml`, or `main.py` (enforced in `tests/audit_repo.py` and `tests/e2e_v090_rc.py`).

### Native Icons & Accessibility Labels

- Use `Kirigami.Icon` (`isMask: true` for monochrome top-bar SVGs) or `Button { icon.name: ... }` for all UI icons—**never** raw emoji characters (`📄`, `📋`, `🔊`, `🔇`, `🌐`, `🎙`, `⏹`, `🔒`, `⚙`) as UI icons.
- Every interactive control (`Button`, `Switch`, `Slider`, `CheckBox`, `ComboBox`, `TextField`, `TextArea`, `ItemDelegate`, clickable `MouseArea`) MUST define `Accessible.name` (and `Accessible.role` on custom `MouseArea` buttons).

---

## 5. Layout Principles

- **Kirigami Spacing Scale:** Use `Kirigami.Units.smallSpacing`, `Kirigami.Units.mediumSpacing`, `Kirigami.Units.largeSpacing`, `Kirigami.Units.gridUnit`, and `Kirigami.Units.iconSizes` across Qt6/Kirigami views.
- **Desktop Layouts (`kushagra-ui-mode`):**
  - `mac-glass` (**Default**): strict 2-panel Golden Gate architecture with `Containment=org.kde.desktopcontainment`:
    1. `28px` Top Menu Bar (`org.kushagra.tophud`, `org.kde.plasma.appmenu`, expanding spacer, filtered `systemtray` with subtle chevron, `org.kushagra.spotlight`, `org.kushagra.aiorb`, `org.kushagra.controlpill`, `org.kde.plasma.digitalclock`).
    2. `68px` Bottom Floating Liquid Glass Dock (`dodgewindows`, `Kushagra-GG27-Dock`, manual `icontasks` `sortingStrategy=1` + `org.kushagra.dockdivider` + `org.kushagra.docktrash`). Legacy 3rd Spaces panel is pruned on migration.
  - `windows-11`: `54px` full-width docked bottom taskbar (`Kushagra-DockedBar`), centered launcher + `org.kushagra.searchpill` + pinned tasks, `statuspill`, pager, tray, clock (`Inter` Regular `400`).
- **Desktop Ergonomics:** `SingleClick=false`, `Edit Tiles=Meta+T`, `org.kde.dolphin.desktop` titled `Name=Files`, `KushagraGoldenGate` dual dark/light wallpaper default alongside 4 bundled 4K SVG wallpapers (`KushagraAurora`, `KushagraSunrise`, `KushagraForest`, `KushagraSilver`).

---

## 6. Depth & Elevation

- **Single-Container Hierarchy:** Keep cards flat at **1–2 container levels max**—never triple-nested cards (`card > card > card`).
- **Window Chrome & Radii:**
  - `kwinrc` `[org.kde.kdecoration2]`: `library=org.kde.kwin.aurorae.v2`, `theme=__aurorae__svg__Kushagra-GoldenGate-27`, `ButtonsOnLeft=XIA`, `ButtonsOnRight=` (12px macOS traffic lights, 13px top/bottom radii).
  - `breezerc`: `OutlineEnabled=true` (NEVER `OutlineIntensity`), `RoundedCorners=true`, `BorderSize=BorderNone`, `ShadowSize=ShadowVeryLarge`, `ShadowStrength=185`, `MenuOpacity=88`, `SidePanelDrawFrame=false`, `TitleAlignment=AlignCenterFullWidth`.
  - `kwinrc` `[Effect-blurplus]`: `DockCornerRadius=20`, `MenuCornerRadius=12`, `TopCornerRadius=13`, `BottomCornerRadius=13`, `UseDeclaredCornerRadius=true`, `DynamicCorners=true`, `RoundCornersOfMaximizedWindows=false`, `AnimationDurationFactor=1.0`.
  - Floating cards: `Kirigami.ShadowedRectangle` (`radius: 23`, `shadow.size: 28`, `yOffset: 10`) or `1px` border (`Qt.rgba(..., 0.16–0.28)`).

---

## 7. Do's and Don'ts

### Do
- Keep `k-ai-engine.socket`, `k-ai-ragd.socket`, and `k-ai-voice.socket` lazy (`0 MB` idle RSS).
- Pair every dynamic list/async view with explicit **empty** and **error** states.
- Use `Kirigami.Icon`, `lightSurface` polarity, `Accessible.name`, tabular `"tnum": 1` numerals, and bilingual EN/HI strings.
- Respect `kushagra-glass-guard` (`< 3.5 GiB` RAM or `llvmpipe`/`lavapipe` software GPU auto-disables blur).

### Don't
- Never use `Breeze (Union)` / `Union` or deprecated `OutlineIntensity` anywhere in Qt/Plasma configs.
- Never write 10-field `Inter,...,400,...` font strings or hardcode `/home/<user>` / `/var/home/<user>` paths in committed runtime files.
- Never use `Containment=org.kde.plasma.desktop` in Plasma defaults.
- Never enable `kwin4_effect_translucencyEnabled` or drop window content opacity below `94–95%`.
- Never use raw emoji pictographs, triple-nested cards, generic purple-pink AI gradients, or global `GTK_IM_MODULE` / `QT_IM_MODULE` in `/etc/environment`.

---

## 8. Responsive Behavior & Accessibility

- **Responsive Grids:** Control Center overview switches `columns: width >= Kirigami.Units.gridUnit * 40 ? 2 : 1`; wallpaper picker adapts `4 : 2`; `k-ai-drawer` scales `min(460, max(360, 0.30 * availableWidth))`.
- **Accessibility Modes (`kushagra-ui-mode`, `kushagra-glass-toggle`, `kushagra-accessibility`, `kushagra-control-center`):**
  - `--reduce-transparency on`: disables KWin blur and locks `opacityactive=100` / `opacityinactive=100` in `kwinrulesrc`.
  - `--high-contrast on`: switches to `KushagraMicaDarkHC` / `KushagraMicaLightHC`, sets `contrast=7` in `kdeglobals`, and `OutlineEnabled=true` in `breezerc`.
  - `Low-RAM Mode`: disables Baloo indexing, disables blur, halves animation duration (`0.5`; restores `1.0`).
  - Screen Reader & Zoom: Plasma 6 Wayland **AT-SPI2** (`Orca` + `speech-dispatcher`, `Meta+Alt+S`) and KWin Zoom Magnifier (`Meta+=` / `Meta+-` / `Meta+0`).

---

## 9. Agent Prompt Guide

When creating or modifying Kushagra OS UI files (`*.qml`, `*.colors`, `*.js`, `*.svg`), follow this checklist:

1. **Theme & Polarity:** Import `org.kde.kirigami as Kirigami`; derive `lightSurface: Kirigami.Theme.textColor.r <= 0.5` on desktop chrome so Dark (`#F8FAFC`) and Light (`#0F172A`) maintain `APCA |Lc| >= 80`. Never reference `Union`.
2. **Icons & A11y:** Use `Kirigami.Icon { isMask: true }` for monochrome panel SVGs (zero raw emoji icons) and attach `Accessible.name` to all interactive controls.
3. **Typography:** Use 19-field Qt6 `Inter` Regular (`400`) + `Noto Sans Devanagari` fallback, `lineHeight: 1.45–1.6` for prose, and `font.features: ({ "tnum": 1 })` for numbers/telemetry.
4. **Geometry & Containers:** Use `Kirigami.Units` spacing, `100×100` (`r=22.5, s=0.6`) G2 squircle icon geometry + flat `क` mark, max 1–2 container levels (zero triple-nested cards), and explicit empty + error states.
5. **Verification:** Compile all `.qml` files with offscreen `QQmlComponent` and pass `python3 tests/audit_repo.py`, `bash tests/check_bash.sh`, and `python3 tests/e2e_v090_rc.py --unit-only`.
