// Kushagra OS - macOS 27 "Golden Gate" Liquid Glass Layout (Default Desktop Mode)
// Plasma 6.8 Wayland Desktop Script
// 2-panel architecture:
//   1. Top Menu Bar (28px, full-width, Kushagra-GG27-Top / Kushagra-GG27-Top-Frosted + Global Menu)
//   2. Bottom Dock (68px, fit-content, dodgewindows, Kushagra-GG27-Dock, Kushagra G2 icons + divider + Trash)

var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    allPanels[i].remove();
}

function resolvePresetDir() {
    var dir = "";
    var injected = "__KUSHAGRA_PRESETS_DIR__";
    if (injected.indexOf("__KUSHAGRA_") !== 0 && injected.length > 0) {
        dir = injected;
    } else if (typeof userDataPath === "function") {
        dir = userDataPath("config", "panel-colorizer/presets/");
    }
    if (dir && dir.charAt(dir.length - 1) !== "/") {
        dir += "/";
    }
    return dir;
}

function resolveLaunchers(groups) {
    var out = [];
    var hasChecker = (typeof applicationExists === "function");
    for (var g = 0; g < groups.length; g++) {
        var candidates = groups[g];
        for (var c = 0; c < candidates.length; c++) {
            if (!hasChecker || applicationExists(candidates[c])) {
                out.push("applications:" + candidates[c]);
                break;
            }
        }
    }
    return out;
}

var presetDir = resolvePresetDir();
var topPreset = presetDir ? (presetDir + "Kushagra-GG27-Top") : "";
var topFrostedPreset = presetDir ? (presetDir + "Kushagra-GG27-Top-Frosted") : "";
var dockPreset = presetDir ? (presetDir + "Kushagra-GG27-Dock") : "";

// 1. Top macOS 27 Menu Bar (28px, transparent on desktop -> frosted on overlapping windows)
var topPanel = new Panel();
topPanel.location = "top";
topPanel.height = 28;
topPanel.lengthMode = "fill";
topPanel.alignment = "center";
topPanel.floating = false;
topPanel.hiding = "none";

topPanel.addWidget("org.kushagra.tophud");

var appMenu = topPanel.addWidget("org.kde.plasma.appmenu");
appMenu.currentConfigGroup = ["General"];
appMenu.writeConfig("compactView", false);

var topSpacer = topPanel.addWidget("org.kde.plasma.panelspacer");
topSpacer.currentConfigGroup = ["General"];
topSpacer.writeConfig("expanding", true);

var tray = topPanel.addWidget("org.kde.plasma.systemtray");
tray.currentConfigGroup = ["General"];
tray.writeConfig("showAllItems", false);
tray.writeConfig("iconSpacing", 2);
tray.writeConfig("scaleIconsToFit", false);
tray.writeConfig(
    "extraItems",
    "org.kde.plasma.networkmanagement,org.kde.plasma.volume,org.kde.plasma.battery,org.kde.plasma.notifications,org.kde.plasma.bluetooth,org.kde.plasma.brightness,org.kde.plasma.clipboard"
);
tray.writeConfig(
    "shownItems",
    "org.kde.plasma.battery,org.kde.plasma.networkmanagement,org.kde.plasma.volume"
);
tray.writeConfig(
    "hiddenItems",
    "org.kde.plasma.keyboardlayout,org.kde.plasma.manage-inputmethod,Fcitx,Xwayland Video Bridge"
);

topPanel.addWidget("org.kushagra.spotlight");
topPanel.addWidget("org.kushagra.aiorb");
topPanel.addWidget("org.kushagra.controlpill");

var clock = topPanel.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", true);
clock.writeConfig("dateDisplayFormat", 1);
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("customDateFormat", "ddd d MMM");
clock.writeConfig("showSeconds", 0);
clock.writeConfig("use24hFormat", 0);
clock.writeConfig("autoFontAndSize", false);
clock.writeConfig("fontFamily", "Inter");
clock.writeConfig("fontSize", 10);
clock.writeConfig("fontStyleName", "Regular");
clock.writeConfig("fontWeight", 400);

var topColorizer = topPanel.addWidget("luisbocanegra.panel.colorizer");
topColorizer.currentConfigGroup = ["General"];
topColorizer.writeConfig("isEnabled", true);
topColorizer.writeConfig("hideWidget", true);
topColorizer.writeConfig("enableDBusService", true);
topColorizer.writeConfig("blacklistSpacers", true);
topColorizer.writeConfig("lastPreset", "");
topColorizer.writeConfig("configurationOverrides", JSON.stringify({ overrides: {}, associations: [] }));
topColorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(topPreset && topFrostedPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        normal: topPreset,
        floating: topPreset,
        activeWindow: topPreset,
        visibleWindows: topPreset,
        fullscreenWindow: topFrostedPreset,
        maximized: topFrostedPreset,
        touchingWindow: topFrostedPreset
    })
);

// 2. Bottom Floating Liquid Glass Dock (68px fit-content, dodgewindows, Kushagra G2 icons + Divider + Trash)
var dock = new Panel();
dock.location = "bottom";
dock.height = 68;
dock.lengthMode = "fit";
dock.alignment = "center";
dock.floating = false;
dock.hiding = "dodgewindows";

var tasks = dock.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
var launchers = resolveLaunchers([
    ["org.mozilla.firefox.desktop", "firefox.desktop"],
    ["org.kde.dolphin.desktop"],
    ["org.kde.konsole.desktop"],
    ["antigravity.desktop"],
    ["io.github.kolunmi.Bazaar.desktop", "org.kde.discover.desktop"],
    ["systemsettings.desktop", "kdesystemsettings.desktop"]
]);
tasks.writeConfig("launchers", launchers.join(","));
tasks.writeConfig("iconSpacing", 0);
tasks.writeConfig("indicateActiveTasks", true);
tasks.writeConfig("showOnlyCurrentDesktop", false);
tasks.writeConfig("sortingStrategy", 1);

dock.addWidget("org.kushagra.dockdivider");
dock.addWidget("org.kushagra.docktrash");

var dockColorizer = dock.addWidget("luisbocanegra.panel.colorizer");
dockColorizer.currentConfigGroup = ["General"];
dockColorizer.writeConfig("isEnabled", true);
dockColorizer.writeConfig("hideWidget", true);
dockColorizer.writeConfig("enableDBusService", true);
dockColorizer.writeConfig("blacklistSpacers", true);
dockColorizer.writeConfig("lastPreset", "");
dockColorizer.writeConfig("configurationOverrides", JSON.stringify({ overrides: {}, associations: [] }));
dockColorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(dockPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        fullscreenWindow: dockPreset,
        maximized: dockPreset,
        touchingWindow: dockPreset,
        activeWindow: dockPreset,
        visibleWindows: dockPreset,
        floating: dockPreset,
        normal: dockPreset
    })
);

// 3. Configure Desktop Folder View proportions + dismissible Welcome Card on Golden Gate wallpaper
var desktopList = desktopsForActivity(currentActivity());
for (var dIdx = 0; dIdx < desktopList.length; dIdx++) {
    var d = desktopList[dIdx];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "file:///usr/share/wallpapers/KushagraGoldenGate/contents/images/3840x2160.png");
    d.currentConfigGroup = ["General"];
    d.writeConfig("arrangement", 1);
    d.writeConfig("alignment", 0);
    d.writeConfig("iconSize", 2);
    d.writeConfig("labelWidth", 1);
    d.writeConfig("textColor", "white");

    if (dIdx === 0) {
        var hasWelcome = false;
        var existingWidgets = d.widgets();
        for (var wIdx = 0; wIdx < existingWidgets.length; wIdx++) {
            if (existingWidgets[wIdx].type === "org.kushagra.welcome") {
                hasWelcome = true;
                break;
            }
        }
        if (!hasWelcome) {
            var scr = (typeof d.screen === "number" && d.screen >= 0) ? d.screen : 0;
            var sg = screenGeometry(scr);
            var rightEdge = (sg && sg.width > 0) ? (sg.x + sg.width) : 1280;
            var topEdge = (sg && sg.height > 0) ? sg.y : 0;
            d.addWidget("org.kushagra.welcome", Math.max(40, rightEdge - 394), topEdge + 77, 352, 268);
        }
    }
}
