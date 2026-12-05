// Kushagra OS - Mac Glass / Preview 02 Layout (Default)
// Plasma 6.8 Wayland Desktop Script
// Frosted 39px Top HUD + Centered 54px Floating Dock + Bottom-Left Spaces Pill + Welcome Card
// Note: Global Menu (org.kde.plasma.appmenu) is intentionally omitted due to Wayland GTK/Electron caveats.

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
var topHudPreset = presetDir ? (presetDir + "Kushagra-TopHud") : "";
var floatingPreset = presetDir ? (presetDir + "Kushagra-FloatingDock") : "";
var dockedPreset = presetDir ? (presetDir + "Kushagra-DockedBar") : "";
var spacesPreset = presetDir ? (presetDir + "Kushagra-Spaces") : "";

// 1. Frosted Top HUD Bar (Preview 02 .menubar)
var topBar = new Panel();
topBar.location = "top";
topBar.height = 39;
topBar.lengthMode = "fill";
topBar.floating = false;
topBar.hiding = "none";

topBar.addWidget("org.kushagra.tophud");
topBar.addWidget("org.kde.plasma.panelspacer");
topBar.addWidget("org.kushagra.statuspill");

var tray = topBar.addWidget("org.kde.plasma.systemtray");
tray.currentConfigGroup = ["General"];
tray.writeConfig("showAllItems", false);
tray.writeConfig("hiddenItems", "org.kde.plasma.keyboardlayout,org.kde.plasma.manage-inputmethod,Fcitx,Xwayland Video Bridge");

var clock = topBar.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", true);
clock.writeConfig("dateDisplayFormat", 1); // 1 = BesideTime (single-line HUD clock)
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("customDateFormat", "ddd, MMM d ·");
clock.writeConfig("showSeconds", 0);
clock.writeConfig("autoFontAndSize", false);
clock.writeConfig("fontFamily", "sans-serif");
clock.writeConfig("fontSize", 10);
clock.writeConfig("fontWeight", 600);

var topColorizer = topBar.addWidget("luisbocanegra.panel.colorizer");
topColorizer.currentConfigGroup = ["General"];
topColorizer.writeConfig("isEnabled", true);
topColorizer.writeConfig("hideWidget", true);
topColorizer.writeConfig("lastPreset", "");
topColorizer.writeConfig("configurationOverrides", JSON.stringify({ overrides: {}, associations: [] }));
topColorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(topHudPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        fullscreenWindow: topHudPreset,
        maximized: topHudPreset,
        touchingWindow: topHudPreset,
        activeWindow: topHudPreset,
        visibleWindows: topHudPreset,
        floating: topHudPreset,
        normal: topHudPreset
    })
);

// 2. Centered Floating Dock (Preview 02 .taskbar)
var dock = new Panel();
dock.location = "bottom";
dock.height = 54;
dock.lengthMode = "fit";
dock.alignment = "center";
dock.floating = true;
dock.hiding = "dodgewindows";

var launcher = dock.addWidget("org.kde.plasma.kickerdash");
launcher.currentConfigGroup = ["General"];
launcher.writeConfig("icon", "kushagra-logo");
launcher.writeConfig("useExtraRunners", true);

dock.addWidget("org.kde.plasma.marginsseparator");

var tasks = dock.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
var launchers = resolveLaunchers([
    ["org.mozilla.firefox.desktop", "firefox.desktop"],
    ["org.kde.dolphin.desktop"],
    ["org.kde.konsole.desktop"],
    ["systemsettings.desktop", "kdesystemsettings.desktop"],
    ["io.github.kolunmi.Bazaar.desktop", "org.kde.discover.desktop"],
    ["k-ai-drawer.desktop"],
    ["kushagra-control-center.desktop"]
]);
tasks.writeConfig("launchers", launchers.join(","));
tasks.writeConfig("indicateActiveTasks", true);
tasks.writeConfig("showOnlyCurrentDesktop", true);

var dockColorizer = dock.addWidget("luisbocanegra.panel.colorizer");
dockColorizer.currentConfigGroup = ["General"];
dockColorizer.writeConfig("isEnabled", true);
dockColorizer.writeConfig("hideWidget", true);
dockColorizer.writeConfig("lastPreset", "");
dockColorizer.writeConfig("configurationOverrides", JSON.stringify({ overrides: {}, associations: [] }));
dockColorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(floatingPreset && dockedPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        fullscreenWindow: dockedPreset,
        maximized: dockedPreset,
        normal: floatingPreset
    })
);

// 3. Bottom-Left Floating Spaces Switcher (Preview 02 .workspace-switcher: SPACES 1 2 3 +)
var spacesPanel = new Panel();
spacesPanel.location = "bottom";
spacesPanel.height = 36;
spacesPanel.lengthMode = "fit";
spacesPanel.alignment = "left";
spacesPanel.floating = true;
spacesPanel.hiding = "dodgewindows";

spacesPanel.addWidget("org.kushagra.spaces");

var spacesColorizer = spacesPanel.addWidget("luisbocanegra.panel.colorizer");
spacesColorizer.currentConfigGroup = ["General"];
spacesColorizer.writeConfig("isEnabled", true);
spacesColorizer.writeConfig("hideWidget", true);
spacesColorizer.writeConfig("lastPreset", "");
spacesColorizer.writeConfig("configurationOverrides", JSON.stringify({ overrides: {}, associations: [] }));
spacesColorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(spacesPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        fullscreenWindow: spacesPreset,
        maximized: spacesPreset,
        touchingWindow: spacesPreset,
        activeWindow: spacesPreset,
        visibleWindows: spacesPreset,
        floating: spacesPreset,
        normal: spacesPreset
    })
);

// 4. Configure Desktop Folder View proportions + dismissible Welcome Card
var desktopList = desktopsForActivity(currentActivity());
for (var dIdx = 0; dIdx < desktopList.length; dIdx++) {
    var d = desktopList[dIdx];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "file:///usr/share/wallpapers/KushagraAurora/contents/images/3840x2160.svg");
    d.currentConfigGroup = ["General"];
    d.writeConfig("arrangement", 1); // Columns on left side
    d.writeConfig("alignment", 0);   // Left aligned
    d.writeConfig("iconSize", 2);    // 48px icons
    d.writeConfig("labelWidth", 1);  // Medium labels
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
