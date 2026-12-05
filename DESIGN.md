# Kushagra OS v1.0 Design System (`DESIGN.md`)

> Canonical VoltAgent/awesome-design-md design system specification for **Kushagra OS** (Fedora Atomic 45 `bootc` + `composefs`, KDE Plasma 6.8 Wayland).
> All UI surfaces—KDE Plasma 6 shells, Panel Colorizer presets, Qt6/Kirigami apps (`kushagra-control-center`, `k-ai-drawer`, `kushagra-setup`, `kushagra-installer`), and SVG iconography—MUST follow these locked tokens and invariants.

---

## 1. Visual Theme & Atmosphere

Kushagra OS v1.0 embodies **"A calmer way to compute"**: high-signal, distraction-free desktop clarity grounded in bilingual English + Hindi (Devanagari) ergonomics and a strict `0 MB` idle local AI architecture.

- **Mica-First Content Windows:** Application interiors prioritize sustained reading and productivity over visual novelty. Native Qt/KDE workspaces render on **94–95% opaque Dark or Light Mica** (`KushagraMicaDark` / `KushagraMicaLight`), while GTK4, Chromium, Electron, and Flatpak apps remain **100% opaque** (`kwinrulesrc`).
- **Tinted Glass Floating Chrome:** Atmospheric depth is reserved strictly for floating system chrome—Top HUD, Floating Dock, Spaces capsule, Welcome card, and the `Ai साथी` drawer—rendered at **80%/85% opacity** over `kwin-effects-glass` (`Effect-blurplus`), maintaining **APCA `|Lc| >= 80`** legibility for all foreground text and controls.
- **Classic Breeze Foundation:** Built exclusively on classic **Breeze** (`widgetStyle=Breeze`, `org.kde.breezedark.desktop` / `org.kde.breeze.desktop`) with crisp `1px` structural outlines—never `Breeze (Union)`.

---

## 2. Color Palette & Roles

Verified across `files/system/usr/share/color-schemes/*.colors`, `files/system/etc/xdg/kdeglobals`, `files/system/etc/xdg/kwinrulesrc`, `files/system/usr/share/kushagra-os/kai/Main.qml`, and `assets/branding/`.

### Brand & Semantic Accents

| Token | Dark Surface HEX / RGB | Light Surface HEX / RGB | Usage Role |
| :--- | :--- | :--- | :--- |
| **Kushagra Saffron (Primary)** | `#FF9933` (`255,153,51`) | `#FF9933` (`255,153,51`) / `#9A4400` (`154,68,0`) text | `AccentColor` (`accentColorFromWallpaper=false`), focus rings, active selection, primary CTAs |
| **Saffron Hover** | `#FFAD52` (`255,173,82`) | `#EA841E` (`234,132,30`) | Button/control hover accent |
| **Chakra Navy** | `#002244` / `#003366` | `#002244` / `#003366` | Brand master shield & wordmark ink |
| **India Green / Positive** | `#22C55E` (`34,197,94`) / `#138808` | `#107020` (`16,112,32`) | Pass states, India Green motif, active service indicators |
| **Link / Info Accent** | `#60A5FA` (`96,165,250`) | `#1D4ED8` (`29,78,216`) | Links, RAG citation badges, info banners |
| **Warning / Neutral** | `#FF9933` / `#FBBF24` | `#92400E` (`146,64,14`) | Non-blocking advisories (`< 8 GiB` RAM, `< 35 MiB` ESP) |
| **Negative / Destructive** | `#F87171` (`248,113,113`) | `#B91C1C` (`185,28,28`) | Partition wipe warnings, validation errors, `[FAIL]` states |

### Mica Content Surfaces (94–95% Opaque Windows)

| Role | `KushagraMicaDark` | `KushagraMicaLight` | `KushagraMicaDarkHC` | `KushagraMicaLightHC` |
| :--- | :--- | :--- | :--- | :--- |
| **Window Background** | `#191D24` (`25,29,36`) | `#F3F5F8` (`243,245,248`) | `#0E1117` (`14,17,23`) | `#EEF2F8` (`238,242,248`) |
| **Window Alternate / Sidebar** | `#20252E` (`32,37,46`) | `#EAEEF4` (`234,238,244`) | `#161B24` (`22,27,36`) | `#E2E8F0` (`226,232,240`) |
| **View / Content Interior** | `#13161C` (`19,22,28`) | `#FFFFFF` (`255,255,255`) | `#080A0E` (`8,10,14`) | `#FFFFFF` (`255,255,255`) |
| **Header / Titlebar** | `#1C212A` (`28,33,42`) | `#EEF1F6` (`238,241,246`) | `#12161E` (`18,22,30`) | `#E4E9F2` (`228,233,242`) |
| **Button Surface** | `#262C36` (`38,44,54`) | `#FAFBFD` (`250,251,253`) | `#1C222E` (`28,34,46`) | `#F8FAFC` (`248,250,252`) |
| **Primary Text** | `#F1F5F9` (`241,245,249`) | `#181D27` (`24,29,39`) | `#FFFFFF` (`255,255,255`) | `#090D16` (`9,13,22`) |
| **Inactive / Secondary Text** | `#9AA4B2` (`154,164,178`) | `#525D6D` (`82,93,109`) | `#C4CCDA` (`196,204,218`) | `#334155` (`51,65,85`) |

### Tinted Glass Floating Chrome (80%/85% Opaque, APCA `|Lc| >= 80`)

- **Floating Glass Opacity:** `80%` (`0xCC` / `#CC0F172A`) to `85%` (`0xD9` / `#D90F172A`) for floating dialogs/sidebars (`#E80B1120` drawer frame, `#E6FFFFFF` light panel, `#800E1629` Welcome card over desktop blur); Panel Colorizer Top HUD (`alpha: 0.82`, `#0C1323`, `blurBehind: true`), Spaces (`alpha: 0.82`, `#111A2D`, `blurBehind: true`), and Floating Dock (`alpha: 0.82`, `#121A2D`, `blurBehind: true`).
- **APCA Contrast Floor:** All primary text and interactive labels on Tinted Glass floating chrome MUST achieve **APCA `|Lc| >= 80`** (`#F7F9FF` / `#FFFFFF` on dark glass; `#0F172A` / `#181D27` on light glass).
- **Blur Shader Calibration (`kushagra-glass-toggle`):**
  - `Tinted` (default): `BlurStrength=6`, `NoiseStrength=2`, `Contrast=1.15`, `Brightness=0.96`, `Saturation=1.15`.
  - `Clear`: `BlurStrength=6`, `NoiseStrength=2`, `Contrast=1.02`, `Brightness=1.0`, `Saturation=1.02`.
  - Stock `kwin4_effect_translucencyEnabled=false` always (prevents unreadable washed-out text interiors).

---

## 3. Typography Rules

Defined in `files/system/etc/fonts/conf.d/65-kushagra-typography.conf`, `files/system/etc/xdg/kdeglobals`, and QML UIs:

- **Font Stacks:**
  - `sans-serif` / `system-ui`: `Inter` -> `Noto Sans` -> `Noto Sans Devanagari` -> `Lohit Devanagari`
  - `monospace`: `Cascadia Code` -> `Cascadia Mono` -> `Noto Sans Mono` -> `Noto Sans Devanagari` -> `Lohit Devanagari`
  - Fontconfig rendering: `antialias=true`, `hinting=true`, `hintstyle=hintslight`, `rgba=rgb`, `lcdfilter=lcddefault`.
- **Type Scale & Line Height:**
  - `font=sans-serif,10,-1,5,50,0,0,0,0,0` (`smallestReadableFont=sans-serif,8,-1,5,50,0,0,0,0,0`) resolving cleanly via Fontconfig (`55-kushagra-font-priority.conf` + `65-kushagra-typography.conf`) to `Inter` -> `Noto Sans Devanagari` (avoiding Qt HarfBuzz `script 11` warnings).
  - **Line Height (`1.45–1.6`):** All body copy, descriptions, error notices, and Devanagari text MUST use `lineHeight: 1.45` to `1.6` (e.g., `1.5` in Welcome prose) so Devanagari *matras* and vowel marks never clip.
  - **Numeric Discipline:** All telemetry, RAM/VRAM readouts, percentages, and clocks MUST enable tabular numerals (`font.features: ({ "tnum": 1 })`), and Plasma digital clock MUST set `autoFontAndSize=false`, `fontSize=10`, `fontWeight=600`.

---

## 4. Component Stylings & Brand Mark Geometry

### G2-Continuous `100×100` Squircle Icon Geometry (`r=22.5, s=0.6`)

- All Kushagra OS app icons and brand tiles follow **G2-continuous `100×100` squircle geometry (`r=22.5`, smoothing factor `s=0.6`)**, scaled cleanly to `128×128` (`8px` safe margin, `112×112` bounds) or `512×512` (`32px` safe margin, `448×448` bounds) SVGs under `files/system/usr/share/icons/hicolor/scalable/apps/`.
- Smooth tangent-continuous corner transitions avoid abrupt circular-arc jumps.
- Never embed `<feDropShadow>` SVG filter elements in icon masters consumed by QtSvg (`QIcon` / QML `Image`), which renders filters inconsistently; use crisp vector strokes or subtle offset fills instead (`logo-symbol.svg`).

### Flat Hindi `क` Brand Mark Rules

- The Kushagra OS / `Ai साथी` Hindi **`क`** brand mark MUST be rendered **flat** with uniform high-contrast geometry (`#FFFFFF` on Chakra Navy `#003366`/`#002244` or Saffron `#FF9933` accent pill), zero bevels, zero multi-stop AI purple-pink gradients, and clean stroke weights legible down to `16×16` and `20×20` Top HUD chips.

### Classic Breeze Enforcement (Never `Breeze (Union)`)

- `kdeglobals`: `LookAndFeelPackage=org.kde.breezedark.desktop` (Dark) or `org.kde.breeze.desktop` (Light), `widgetStyle=Breeze`.
- Qt6 Quick Controls: `QT_QUICK_CONTROLS_STYLE=org.kde.desktop` in `control-center/main.py`; `QT_QUICK_CONTROLS_STYLE=Basic` in standalone frameless/kiosk apps (`kai`, `oobe`, `installer`).
- **STRICT PROHIBITION:** Never write or assign `Union` or `Breeze (Union)` in `kdeglobals`, `Main.qml`, or `main.py` (prevents Plasma 6.8.3 System Settings crashes; enforced in `tests/audit_repo.py` and `tests/e2e_v090_rc.py`).

### Native Icons & Accessibility Labels

- Use `Kirigami.Icon` (`Papirus-Dark` / `Papirus-Light` fallback) or `Button { icon.name: ... }` for all UI icons—**never** raw emoji characters (`📄`, `📋`, `🔊`, `🔇`, `🌐`, `🎙`, `⏹`, `🔒`, `⚙`) as UI icons.
- Every interactive control (`Button`, `Switch`, `CheckBox`, `ComboBox`, `TextField`, `TextArea`, `ItemDelegate`, clickable `MouseArea`) MUST define `Accessible.name` (and `Accessible.role` on custom `MouseArea` buttons).

---

## 5. Layout Principles

- **Kirigami Spacing Scale:** Use `Kirigami.Units.smallSpacing`, `Kirigami.Units.mediumSpacing`, `Kirigami.Units.largeSpacing`, `Kirigami.Units.gridUnit`, and `Kirigami.Units.iconSizes` across Qt6/Kirigami views.
- **Desktop Layouts (`kushagra-ui-mode`):**
  - `mac-glass` (**Default**): `39px` full-width Top HUD (`Kushagra-TopHud` with `org.kushagra.tophud`, `org.kushagra.statuspill`, tray, single-line clock), `54px` centered floating bottom dock (`dodgewindows`, `Kushagra-FloatingDock` -> `Kushagra-DockedBar` on maximize), `36px` bottom-left floating `SPACES` pill (`Kushagra-Spaces`, 3 virtual desktops), dismissible Welcome card, `org.kde.plasma.appmenu` omitted.
  - `windows-11`: `54px` full-width docked bottom taskbar (`Kushagra-DockedBar`), centered launcher + `org.kushagra.searchpill` + pinned tasks, `statuspill`, pager, tray, clock.
- **Desktop Ergonomics:** `SingleClick=false`, `Edit Tiles=Meta+T`, `org.kde.dolphin.desktop` titled `Name=Files`, 4 bundled 4K SVG wallpapers (`KushagraAurora` default, `KushagraSunrise`, `KushagraForest`, `KushagraSilver`).

---

## 6. Depth & Elevation

- **Single-Container Hierarchy:** Keep cards flat at **1–2 container levels max**—never triple-nested cards (`card > card > card`). Group inner sections with `Kirigami.Units` spacing, `1px` hairlines, or list rows instead.
- **Borders & Radii:**
  - `breezerc`: `OutlineEnabled=true`, `RoundedCorners=true`, `BorderSize=BorderNone`, `ShadowSize=ShadowLarge`, `ShadowStrength=195`, `MenuOpacity=94`, `TitleAlignment=AlignCenterFullWidth`.
  - `kwinrc`: `DockCornerRadius=19`, `MenuCornerRadius=12`, `TopCornerRadius=10`, `BottomCornerRadius=10`, `UseDeclaredCornerRadius=true`, `DynamicCorners=true`, `RoundCornersOfMaximizedWindows=false`, `AnimationDurationFactor=0.9`.
  - Floating cards: `Kirigami.ShadowedRectangle` (`radius: 23`, `shadow.size: 28`, `yOffset: 10`) or `1px` border (`Qt.rgba(..., 0.16–0.28)`).

---

## 7. Do's and Don'ts

### Do
- Keep `k-ai-engine.socket` and `k-ai-voice.socket` lazy (`0 MB` idle RSS; `statuspill` queries `systemctl --user is-active`, never waking port `11435`).
- Pair every dynamic list/async view with explicit **empty** and **error** states.
- Use `Kirigami.Icon` + `Accessible.name` + tabular `"tnum": 1` numerals + bilingual EN/HI strings.
- Respect `kushagra-glass-guard` (`< 3.5 GiB` / `3670016 KiB` RAM or `llvmpipe`/`lavapipe` software GPU auto-disables blur).

### Don't
- Never use `Breeze (Union)` / `Union` anywhere in Qt or Plasma configs.
- Never enable `kwin4_effect_translucencyEnabled` or drop window content opacity below `94–95%`.
- Never use raw emoji pictographs as UI icons instead of `Kirigami.Icon`.
- Never nest cards three levels deep (`triple-nested cards`).
- Never use generic purple-pink "AI slop" gradients or fabricated placeholder statistics (`invented-stat`).
- Never set global `GTK_IM_MODULE` or `QT_IM_MODULE` in `/etc/environment` (`XMODIFIERS=@im=fcitx` + KWin `InputMethod[$i]` only).

---

## 8. Responsive Behavior & Accessibility

- **Responsive Grids:** Control Center overview switches `columns: width >= Kirigami.Units.gridUnit * 40 ? 2 : 1`; wallpaper picker adapts `4 : 2` (`Kirigami.Units.gridUnit * 32`); `k-ai-drawer` scales `min(460, max(360, 0.30 * availableWidth))`.
- **Accessibility Modes (`kushagra-ui-mode`, `kushagra-glass-toggle`, `kushagra-accessibility`):**
  - `--reduce-transparency on`: disables KWin blur and locks `opacityactive=100` / `opacityinactive=100` in `kwinrulesrc`.
  - `--high-contrast on`: switches to `KushagraMicaDarkHC` / `KushagraMicaLightHC`, sets `contrast=7` in `kdeglobals`, and `OutlineIntensity=OutlineHigh` (`1px` crisp outlines) in `breezerc`.
  - `Low-RAM Mode`: disables Baloo indexing, disables blur, halves animation duration.
  - Screen Reader & Zoom: Plasma 6 Wayland **AT-SPI2** (`Orca` + `speech-dispatcher`, `Meta+Alt+S`) and KWin Zoom Magnifier (`Meta+=` / `Meta+-` / `Meta+0`).

---

## 9. Agent Prompt Guide

When creating or modifying Kushagra OS UI files (`*.qml`, `*.colors`, `*.js`, `*.svg`), follow this checklist:

1. **Theme & Surface:** Import `org.kde.kirigami as Kirigami`; use `KushagraMicaDark`/`Light` (`94–95%` window opacity) or `80–85%` Tinted Glass floating chrome (`APCA |Lc| >= 80`). Never reference `Union`.
2. **Icons & A11y:** Replace any emoji icon with `Kirigami.Icon { source: "..."; Accessible.name: "..." }` and attach `Accessible.name` to all interactive controls.
3. **Typography:** Use `Inter` + `Noto Sans Devanagari` fallback, `lineHeight: 1.45–1.6` for prose, and `font.features: ({ "tnum": 1 })` for numbers/telemetry.
4. **Geometry & Containers:** Use `Kirigami.Units` spacing, `100×100` (`r=22.5, s=0.6`) G2 squircle icon geometry + flat `क` mark, max 1–2 container levels (zero triple-nested cards), and explicit empty + error states.
5. **Verification:** Compile all `.qml` files with offscreen `QQmlComponent` and pass `python3 tests/audit_repo.py` + `python3 tests/e2e_v090_rc.py --unit-only`.
