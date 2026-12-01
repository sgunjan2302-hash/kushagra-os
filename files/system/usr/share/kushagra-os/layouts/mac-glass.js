// Kushagra OS - Mac-Glass Layout (v0.9.0 Default Studio / Liquid Glass Mode)
// Plasma 6 Wayland Desktop Script
// Top global bar (38px, opaque/clean) + Centered floating bottom dock (56px, dodgewindows)
// Note: Global Menu (org.kde.plasma.appmenu) is intentionally omitted due to Wayland
// GTK3/4, Electron, and Firefox menubar caveats; org.kde.plasma.windowlist provides HUD context.

function resolveLauncher(primary, fallbackDesktop, fallbackUri) {
    if (typeof applicationExists === "function") {
        if (applicationExists(primary)) {
            return "applications:" + primary;
        }
        if (fallbackDesktop && applicationExists(fallbackDesktop)) {
            return "applications:" + fallbackDesktop;
        }
    }
    return fallbackUri || ("applications:" + primary);
}

var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    allPanels[i].remove();
}

// 1. Top Global Bar: Kickoff launcher, pager, window list HUD, spacer, tray, tabular clock
var topBar = new Panel();
topBar.location = "top";
topBar.height = 38;
topBar.lengthMode = "fill";
topBar.floating = false;
topBar.hiding = "none";

var kickoff = topBar.addWidget("org.kde.plasma.kickoff");
if (kickoff) {
    kickoff.currentConfigGroup = ["General"];
    kickoff.writeConfig("icon", "kushagra-logo");
}
topBar.addWidget("org.kde.plasma.pager");
topBar.addWidget("org.kde.plasma.windowlist");
topBar.addWidget("org.kde.plasma.panelspacer");
topBar.addWidget("org.kde.plasma.systemtray");

var clock = topBar.addWidget("org.kde.plasma.digitalclock");
if (clock) {
    clock.currentConfigGroup = ["Appearance"];
    // showSeconds=0 disables seconds display for calm tabular clarity
    clock.writeConfig("showSeconds", 0);
    clock.writeConfig("showDate", true);
    clock.writeConfig("dateFormat", "shortDate");
}

// 2. Bottom Floating Dock: Centered fit-width pill with dodgewindows + Panel Colorizer autoloading
var dock = new Panel();
dock.location = "bottom";
dock.height = 56;
dock.lengthMode = "fit";
dock.alignment = "center";
dock.floating = true;
dock.hiding = "dodgewindows";

var homeDir = (typeof userDataPath === "function" && userDataPath()) ? userDataPath() : "$HOME";
var presetBase = homeDir + "/.config/panel-colorizer/presets";
var floatingPreset = presetBase + "/Kushagra-FloatingDock";
var dockedPreset = presetBase + "/Kushagra-DockedBar";

var colorizer = dock.addWidget("luisbocanegra.panel.colorizer");
if (colorizer) {
    colorizer.currentConfigGroup = ["General"];
    colorizer.writeConfig("isEnabled", true);
    colorizer.writeConfig("hideWidget", true);
    colorizer.writeConfig("lastPreset", floatingPreset);
    colorizer.writeConfig(
        "presetAutoloading",
        JSON.stringify({
            enabled: true,
            filterByActive: false,
            filterByScreen: true,
            trackLastActive: false,
            fullscreenWindow: dockedPreset,
            maximized: dockedPreset,
            floating: floatingPreset,
            normal: floatingPreset
        })
    );
    if (typeof colorizer.reloadConfig === "function") {
        colorizer.reloadConfig();
    }
}

var tasks = dock.addWidget("org.kde.plasma.icontasks");
if (tasks) {
    tasks.currentConfigGroup = ["General"];
    var launchers = [
        resolveLauncher("org.kde.dolphin.desktop", "", "preferred://filemanager"),
        resolveLauncher("org.mozilla.firefox.desktop", "firefox.desktop", "preferred://browser"),
        "applications:org.kde.konsole.desktop",
        "applications:io.github.kolunmi.Bazaar.desktop",
        "applications:kushagra-control-center.desktop",
        "applications:k-ai-drawer.desktop"
    ];
    tasks.writeConfig("launchers", launchers.join(","));
    if (typeof tasks.reloadConfig === "function") {
        tasks.reloadConfig();
    }
}

// 3. Apply KushagraAurora default wallpaper if currently unset or stock upstream default
var allDesktops = desktops();
for (var dIdx = 0; dIdx < allDesktops.length; dIdx++) {
    var d = allDesktops[dIdx];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    var curImage = String(d.readConfig("Image", "") || "");
    if (!curImage || curImage.indexOf("/usr/share/wallpapers/Next") !== -1 || curImage.indexOf("breeze") !== -1 || curImage.indexOf("fedora") !== -1) {
        d.writeConfig("Image", "/usr/share/wallpapers/KushagraAurora/");
    }
}
