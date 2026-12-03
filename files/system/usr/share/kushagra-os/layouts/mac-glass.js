// Kushagra OS - Mac Glass / Preview 02 Layout (Default)
// Plasma 6.8 Wayland Desktop Script
// Frosted 39px Top HUD + Centered 54px Floating Dock (auto-morph via Panel Colorizer) + Welcome Card
// Note: Global Menu (org.kde.plasma.appmenu) is intentionally omitted due to Wayland GTK/Electron caveats.

var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    allPanels[i].remove();
}

var presetDir = "";
if (typeof userDataPath === "function") {
    presetDir = userDataPath(".config/panel-colorizer/presets/");
}
var topHudPreset = presetDir ? (presetDir + "Kushagra-TopHud") : "";
var floatingPreset = presetDir ? (presetDir + "Kushagra-FloatingDock") : "";
var dockedPreset = presetDir ? (presetDir + "Kushagra-DockedBar") : "";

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

var clock = topBar.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", true);
clock.writeConfig("dateDisplayFormat", 1); // 1 = BesideTime (single-line HUD clock)
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("customDateFormat", "ddd, MMM d ·");
clock.writeConfig("showSeconds", 0);
clock.writeConfig("autoFontAndSize", false);
clock.writeConfig("fontFamily", "Inter");
clock.writeConfig("fontSize", 10);
clock.writeConfig("fontWeight", 600);

var topColorizer = topBar.addWidget("luisbocanegra.panel.colorizer");
topColorizer.currentConfigGroup = ["General"];
topColorizer.writeConfig("isEnabled", true);
topColorizer.writeConfig("hideWidget", true);
topColorizer.writeConfig("lastPreset", "");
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

dock.addWidget("org.kushagra.searchpill");
dock.addWidget("org.kde.plasma.marginsseparator");

var tasks = dock.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
var launchers = [
    "applications:org.mozilla.firefox.desktop",
    "applications:org.kde.dolphin.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:systemsettings.desktop",
    "applications:io.github.kolunmi.Bazaar.desktop",
    "applications:k-ai-drawer.desktop",
    "applications:kushagra-control-center.desktop"
];
tasks.writeConfig("launchers", launchers.join(","));
tasks.writeConfig("indicateActiveTasks", true);
tasks.writeConfig("showOnlyCurrentDesktop", true);

var dockColorizer = dock.addWidget("luisbocanegra.panel.colorizer");
dockColorizer.currentConfigGroup = ["General"];
dockColorizer.writeConfig("isEnabled", true);
dockColorizer.writeConfig("hideWidget", true);
dockColorizer.writeConfig("lastPreset", "");
dockColorizer.writeConfig(
    "presetAutoloading",
    JSON.stringify({
        enabled: Boolean(floatingPreset && dockedPreset),
        filterByScreen: true,
        filterByActive: false,
        trackLastActive: false,
        fullscreenWindow: dockedPreset,
        maximized: dockedPreset,
        touchingWindow: dockedPreset,
        normal: floatingPreset
    })
);

// 3. Configure Desktop Folder View proportions + dismissible Welcome Card
var desktopList = desktopsForActivity(currentActivity());
for (var dIdx = 0; dIdx < desktopList.length; dIdx++) {
    var d = desktopList[dIdx];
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
            d.addWidget("org.kushagra.welcome", Math.max(40, rightEdge - 394), topEdge + 66, 352, 228);
        }
    }
}
