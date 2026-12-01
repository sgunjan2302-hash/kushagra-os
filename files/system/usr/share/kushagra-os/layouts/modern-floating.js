// Kushagra OS - Modern Floating Layout (Legacy Alias for Mac-Glass / Studio Mode)
// Plasma 6 Wayland Desktop Script
// Top status bar + Centered floating bottom dock with auto-dodge
// Note: Global Menu (org.kde.plasma.appmenu) is intentionally omitted by default due to
// upstream Wayland GTK3/4, native Electron (VS Code, Discord), and Firefox menubar caveats.

var allPanels = panels();
for (var i = 0; i < allPanels.length; i++) {
    allPanels[i].remove();
}

// 1. Top Bar: Global launcher, pager, window list, centered spacer, and system tray + clock
var topBar = new Panel();
topBar.location = "top";
topBar.height = 38;
topBar.lengthMode = "fill"; // String lengthMode per Plasma 6 API
topBar.floating = false;
topBar.hiding = "none";

topBar.addWidget("org.kde.plasma.kickoff");
topBar.addWidget("org.kde.plasma.pager");
topBar.addWidget("org.kde.plasma.windowlist");
topBar.addWidget("org.kde.plasma.panelspacer");
topBar.addWidget("org.kde.plasma.systemtray");
topBar.addWidget("org.kde.plasma.digitalclock");

// 2. Bottom Floating Dock: Centered, auto-hides when windows overlap (dodgewindows)
var dock = new Panel();
dock.location = "bottom";
dock.height = 56;
dock.lengthMode = "fit"; // String lengthMode per Plasma 6 API
dock.alignment = "center";
dock.floating = true;
dock.hiding = "dodgewindows";

dock.addWidget("org.kde.plasma.icontasks");
