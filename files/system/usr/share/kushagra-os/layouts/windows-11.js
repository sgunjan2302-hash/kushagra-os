// Kushagra OS - Windows 11 Centered Taskbar Layout (Familiar Mode)
// Plasma 6 Wayland Desktop Script
// Removes all panels (zero left vertical bar) and creates a centered bottom taskbar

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

var panel = new Panel();
panel.location = "bottom";
panel.height = 48;
panel.lengthMode = "fill";
panel.alignment = "center";
panel.hiding = "none";
panel.floating = false;

panel.addWidget("org.kde.plasma.panelspacer");

var kickoff = panel.addWidget("org.kde.plasma.kickoff");
if (kickoff) {
    kickoff.currentConfigGroup = ["General"];
    kickoff.writeConfig("icon", "kushagra-logo");
}

var tasks = panel.addWidget("org.kde.plasma.icontasks");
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

panel.addWidget("org.kde.plasma.panelspacer");
panel.addWidget("org.kde.plasma.pager");
panel.addWidget("org.kde.plasma.systemtray");

var clock = panel.addWidget("org.kde.plasma.digitalclock");
if (clock) {
    clock.currentConfigGroup = ["Appearance"];
    clock.writeConfig("showSeconds", 0);
    clock.writeConfig("showDate", true);
    clock.writeConfig("dateFormat", "shortDate");
}

// Apply KushagraAurora default wallpaper if currently unset or stock upstream default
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
