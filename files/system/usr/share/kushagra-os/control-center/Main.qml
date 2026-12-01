import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ApplicationWindow {
    id: root
    visible: true
    width: 1100
    height: 760
    minimumWidth: 860
    minimumHeight: 580
    title: "Kushagra Control Center"
    font.families: ["Inter", "Noto Sans Devanagari"]

    Kirigami.Theme.inherit: false
    Kirigami.Theme.colorSet: Kirigami.Theme.Window

    property int currentPage: 0
    property bool showOutputDrawer: false
    property string uiWallpaper: controlBackend.uiStatus.wallpaper || "aurora"
    property string uiMode: controlBackend.uiStatus.mode || "unknown"
    property string uiMicaTheme: controlBackend.uiStatus.mica_theme || "dark"
    property string uiGlassTint: controlBackend.uiStatus.glass_tint || "tinted"

    readonly property var navItems: [
        { "title": "Overview", "subtitle": "8-Pillar Dashboard", "icon": "view-grid" },
        { "title": "Desktop & Glass", "subtitle": "UI Mode, Mica & A11y", "icon": "preferences-desktop-theme" },
        { "title": "K-AI Engine", "subtitle": "Tier, RAM & Bench", "icon": "applications-science" },
        { "title": "Apps & Flathub", "subtitle": "Bazaar & Remotes", "icon": "system-software-install" },
        { "title": "Phone & OTP", "subtitle": "scrcpy & In-Memory OTP", "icon": "phone" },
        { "title": "India DPI & Tally", "subtitle": "DSC Tokens & Business", "icon": "security-high" },
        { "title": "Containers", "subtitle": "Podman & Distrobox", "icon": "utilities-terminal" },
        { "title": "System & Health", "subtitle": "bootc, Checks & Dual-Boot", "icon": "system-upgrade" }
    ]

    function cardBorderColor(accented) {
        if (controlBackend.highContrastEnabled) {
            return Kirigami.Theme.textColor
        }
        if (accented) {
            return "#FF9933"
        }
        return Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.16)
    }

    function levelColor(level) {
        if (level === "pass") return Kirigami.Theme.positiveTextColor
        if (level === "warn") return Kirigami.Theme.neutralTextColor
        if (level === "fail") return Kirigami.Theme.negativeTextColor
        return Kirigami.Theme.highlightColor
    }

    function modeDisplayLabel(mode) {
        if (mode === "mac-glass") return "Mac Glass (Top Bar + Dock)"
        if (mode === "windows-11") return "Windows 11 (Bottom Taskbar)"
        return "Auto / Custom Plasma Layout"
    }

    component StatusPill: Rectangle {
        id: pill
        property string text: ""
        property color badgeColor: Kirigami.Theme.highlightColor
        implicitWidth: pillLbl.implicitWidth + Kirigami.Units.largeSpacing * 1.5
        implicitHeight: pillLbl.implicitHeight + Kirigami.Units.smallSpacing * 1.5
        radius: height / 2
        color: Qt.rgba(badgeColor.r, badgeColor.g, badgeColor.b, 0.14)
        border.width: 1
        border.color: controlBackend.highContrastEnabled
            ? Kirigami.Theme.textColor
            : Qt.rgba(badgeColor.r, badgeColor.g, badgeColor.b, 0.45)

        Label {
            id: pillLbl
            anchors.centerIn: parent
            text: pill.text
            color: pill.badgeColor
            font.family: "Inter"
            font.pixelSize: 11
            font.weight: Font.DemiBold
            font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
        }
    }

    component MetricBox: Rectangle {
        id: mbox
        property string label: ""
        property string value: ""
        property color valueColor: Kirigami.Theme.textColor
        Layout.fillWidth: true
        implicitHeight: metricCol.implicitHeight + Kirigami.Units.mediumSpacing * 2
        radius: Kirigami.Units.smallSpacing * 1.5
        color: Kirigami.Theme.backgroundColor
        border.width: 1
        border.color: root.cardBorderColor(false)

        ColumnLayout {
            id: metricCol
            anchors.fill: parent
            anchors.margins: Kirigami.Units.mediumSpacing
            spacing: Kirigami.Units.smallSpacing / 2

            Label {
                Layout.fillWidth: true
                text: mbox.label
                color: Kirigami.Theme.disabledTextColor
                font.family: "Inter"
                font.pixelSize: 11
                elide: Text.ElideRight
            }

            Label {
                Layout.fillWidth: true
                text: mbox.value
                color: mbox.valueColor
                font.family: "Inter"
                font.pixelSize: 15
                font.weight: Font.Bold
                font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                elide: Text.ElideRight
            }
        }
    }

    component NoticeBanner: Rectangle {
        id: banner
        property string title: ""
        property string body: ""
        property color toneColor: Kirigami.Theme.neutralTextColor
        Layout.fillWidth: true
        implicitHeight: bannerCol.implicitHeight + Kirigami.Units.mediumSpacing * 2
        radius: Kirigami.Units.smallSpacing * 1.5
        color: Qt.rgba(toneColor.r, toneColor.g, toneColor.b, 0.10)
        border.width: 1
        border.color: controlBackend.highContrastEnabled
            ? Kirigami.Theme.textColor
            : Qt.rgba(toneColor.r, toneColor.g, toneColor.b, 0.40)

        ColumnLayout {
            id: bannerCol
            anchors.fill: parent
            anchors.margins: Kirigami.Units.mediumSpacing
            spacing: Kirigami.Units.smallSpacing / 2

            Label {
                Layout.fillWidth: true
                visible: banner.title.length > 0
                text: banner.title
                color: banner.toneColor
                font.family: "Inter"
                font.pixelSize: 12
                font.weight: Font.Bold
                wrapMode: Text.WordWrap
            }

            Label {
                Layout.fillWidth: true
                text: banner.body
                color: Kirigami.Theme.textColor
                font.family: "Inter"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        }
    }

    Dialog {
        id: windowsRebootDialog
        title: "Confirm One-Time Reboot to Windows"
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - Kirigami.Units.gridUnit * 4, Kirigami.Units.gridUnit * 28)

        ColumnLayout {
            width: parent.width
            spacing: Kirigami.Units.mediumSpacing

            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.family: "Inter"
                text: controlBackend.bootcStatus.windows_detected
                    ? "Sets UEFI BootNext for a one-time reboot into Windows Boot Manager (" + controlBackend.bootcStatus.windows_detail + "). Kushagra OS remains your default BootOrder OS."
                    : "Windows Boot Manager was not detected on this host. Running confirmation will verify safely via kushagra-reboot-windows and abort without modifying UEFI NVRAM if absent."
            }

            NoticeBanner {
                title: "Polkit Authentication"
                body: "Requires administrator approval via pkexec before updating UEFI BootNext and rebooting."
                toneColor: Kirigami.Theme.neutralTextColor
            }
        }

        footer: DialogButtonBox {
            Button {
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Button {
                text: "Reboot to Windows Now"
                highlighted: true
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }

        onAccepted: {
            controlBackend.rebootToWindows(true)
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        // =====================================================================
        // Left Navigation Sidebar (Desktop Preview 02 layout, Breeze Theme)
        // =====================================================================
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 14
            Layout.minimumWidth: Kirigami.Units.gridUnit * 12
            color: Kirigami.Theme.alternateBackgroundColor

            Rectangle {
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                anchors.right: parent.right
                width: 1
                color: root.cardBorderColor(false)
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Kirigami.Units.mediumSpacing
                spacing: Kirigami.Units.smallSpacing

                // Brand Header
                RowLayout {
                    Layout.fillWidth: true
                    Layout.bottomMargin: Kirigami.Units.smallSpacing
                    spacing: Kirigami.Units.smallSpacing

                    Image {
                        source: kushagraLogoUrl
                        Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                        Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                        visible: status === Image.Ready
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0

                        Label {
                            Layout.fillWidth: true
                            text: "Kushagra OS"
                            font.family: "Inter"
                            font.pixelSize: 14
                            font.weight: Font.Bold
                            elide: Text.ElideRight
                        }

                        Label {
                            Layout.fillWidth: true
                            text: "नियंत्रण केंद्र · Control Center"
                            color: Kirigami.Theme.disabledTextColor
                            font.family: "Inter"
                            font.pixelSize: 10
                            elide: Text.ElideRight
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: root.cardBorderColor(false)
                }

                // Navigation List
                ListView {
                    id: sidebarList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: Kirigami.Units.smallSpacing / 2
                    model: root.navItems

                    delegate: ItemDelegate {
                        id: navBtn
                        width: sidebarList.width
                        highlighted: root.currentPage === index
                        onClicked: {
                            root.currentPage = index
                        }

                        contentItem: RowLayout {
                            spacing: Kirigami.Units.smallSpacing

                            Kirigami.Icon {
                                source: modelData.icon
                                fallback: "applications-system"
                                Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                                Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0

                                Label {
                                    Layout.fillWidth: true
                                    text: modelData.title
                                    font.family: "Inter"
                                    font.pixelSize: 12
                                    font.weight: navBtn.highlighted ? Font.Bold : Font.Medium
                                    elide: Text.ElideRight
                                }

                                Label {
                                    Layout.fillWidth: true
                                    text: modelData.subtitle
                                    color: Kirigami.Theme.disabledTextColor
                                    font.family: "Inter"
                                    font.pixelSize: 10
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: root.cardBorderColor(false)
                }

                Button {
                    Layout.fillWidth: true
                    text: controlBackend.busy ? "Refreshing..." : "Refresh All Probes"
                    icon.name: "view-refresh"
                    enabled: !controlBackend.busy
                    onClicked: {
                        controlBackend.refreshAll()
                    }
                }

                Button {
                    Layout.fillWidth: true
                    text: root.showOutputDrawer ? "Hide Command Log" : "Show Command Log"
                    icon.name: "utilities-log-viewer"
                    onClicked: {
                        root.showOutputDrawer = !root.showOutputDrawer
                    }
                }

                Label {
                    Layout.fillWidth: true
                    text: (controlBackend.bootcStatus.os_name || "Kushagra OS") + " · v" + (controlBackend.bootcStatus.os_version || "45")
                    color: Kirigami.Theme.disabledTextColor
                    font.family: "Inter"
                    font.pixelSize: 10
                    font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                }
            }
        }

        // =====================================================================
        // Right Main Viewport + Status Banner + Optional Live Log
        // =====================================================================
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0

            // Top Header & Live Status Banner
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: topBarRow.implicitHeight + Kirigami.Units.mediumSpacing * 2
                color: Kirigami.Theme.alternateBackgroundColor

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: root.cardBorderColor(false)
                }

                RowLayout {
                    id: topBarRow
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.mediumSpacing
                    spacing: Kirigami.Units.mediumSpacing

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0

                        Kirigami.Heading {
                            Layout.fillWidth: true
                            level: 2
                            text: root.navItems[root.currentPage].title
                            font.family: "Inter"
                            elide: Text.ElideRight
                        }

                        Label {
                            Layout.fillWidth: true
                            text: controlBackend.busy && controlBackend.activeTask.length > 0
                                ? controlBackend.activeTask
                                : controlBackend.statusBanner
                            color: controlBackend.busy
                                ? Kirigami.Theme.highlightColor
                                : root.levelColor(controlBackend.statusLevel)
                            font.family: "Inter"
                            font.pixelSize: 12
                            font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                            elide: Text.ElideRight
                        }
                    }

                    BusyIndicator {
                        running: controlBackend.busy
                        visible: controlBackend.busy
                        implicitWidth: Kirigami.Units.iconSizes.medium
                        implicitHeight: Kirigami.Units.iconSizes.medium
                    }

                    StatusPill {
                        text: root.uiMode === "mac-glass" ? "Mac Glass" : (root.uiMode === "windows-11" ? "Windows 11" : "Plasma 6")
                        badgeColor: "#FF9933"
                    }

                    StatusPill {
                        text: "Tier " + (controlBackend.kaiStatus.tier || 1)
                        badgeColor: "#138808"
                    }
                }
            }

            // Scrollable Page Stack
            StackLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: root.currentPage

                // =============================================================
                // PAGE 0: Overview — All 8 1-Click Cards
                // =============================================================
                ScrollView {
                    id: sv0
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: sv0.availableWidth
                        spacing: Kirigami.Units.largeSpacing

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            spacing: Kirigami.Units.smallSpacing / 2

                            Kirigami.Heading {
                                level: 3
                                text: "1-Click System Dashboard"
                                font.family: "Inter"
                            }

                            Label {
                                Layout.fillWidth: true
                                text: "Configure Kushagra OS desktop style, Liquid Glass, K-AI local inference, Bazaar apps, phone continuity, India DPI, containers, and bootc health."
                                color: Kirigami.Theme.disabledTextColor
                                font.family: "Inter"
                                font.pixelSize: 12
                                wrapMode: Text.WordWrap
                            }
                        }

                        GridLayout {
                            id: overviewGrid
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            columns: width >= Kirigami.Units.gridUnit * 48 ? 2 : 1
                            columnSpacing: Kirigami.Units.largeSpacing
                            rowSpacing: Kirigami.Units.largeSpacing

                            // Card 1: UI Style
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                implicitHeight: c1Col.implicitHeight + Kirigami.Units.largeSpacing * 2
                                radius: Kirigami.Units.smallSpacing * 2
                                color: Kirigami.Theme.alternateBackgroundColor
                                border.width: 1
                                border.color: root.cardBorderColor(false)

                                ColumnLayout {
                                    id: c1Col
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.largeSpacing
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon { source: "preferences-desktop-display"; Layout.preferredWidth: Kirigami.Units.iconSizes.medium; Layout.preferredHeight: Kirigami.Units.iconSizes.medium }
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "1. UI Style"; font.family: "Inter" }
                                        StatusPill { text: root.uiMode === "mac-glass" ? "Mac Glass" : (root.uiMode === "windows-11" ? "Windows 11" : "Custom"); badgeColor: "#FF9933" }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        color: Kirigami.Theme.disabledTextColor
                                        text: "Active: " + root.modeDisplayLabel(root.uiMode)
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Mac Glass"
                                            highlighted: root.uiMode === "mac-glass"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setUiMode("mac-glass")
                                        }
                                        Button {
                                            text: "Windows 11"
                                            highlighted: root.uiMode === "windows-11"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setUiMode("windows-11")
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button { flat: true; text: "More →"; onClicked: root.currentPage = 1 }
                                    }
                                }
                            }

                            // Card 2: Glass, Wallpapers & Accessibility
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                implicitHeight: c2Col.implicitHeight + Kirigami.Units.largeSpacing * 2
                                radius: Kirigami.Units.smallSpacing * 2
                                color: Kirigami.Theme.alternateBackgroundColor
                                border.width: 1
                                border.color: root.cardBorderColor(false)

                                ColumnLayout {
                                    id: c2Col
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.largeSpacing
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon { source: "preferences-desktop-theme"; Layout.preferredWidth: Kirigami.Units.iconSizes.medium; Layout.preferredHeight: Kirigami.Units.iconSizes.medium }
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "2. Glass, Wallpapers & A11y"; font.family: "Inter" }
                                        StatusPill { text: root.uiMicaTheme === "light" ? "Light Mica" : "Dark Mica"; badgeColor: Kirigami.Theme.highlightColor }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        color: Kirigami.Theme.disabledTextColor
                                        text: "Wallpaper: " + root.uiWallpaper + " · Tint: " + root.uiGlassTint + " · Low-RAM: " + (controlBackend.uiStatus.low_ram_mode ? "ON" : "OFF")
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: controlBackend.uiStatus.reduce_transparency ? "Enable Glass" : "Reduce Transparency"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setReduceTransparency(!controlBackend.uiStatus.reduce_transparency)
                                        }
                                        Button {
                                            text: controlBackend.uiStatus.low_ram_mode ? "Standard RAM" : "Low-RAM Mode"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setLowRamMode(!controlBackend.uiStatus.low_ram_mode)
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button { flat: true; text: "Customize →"; onClicked: root.currentPage = 1 }
                                    }
                                }
                            }

                            // Card 3: K-AI Engine & Models
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                implicitHeight: c3Col.implicitHeight + Kirigami.Units.largeSpacing * 2
                                radius: Kirigami.Units.smallSpacing * 2
                                color: Kirigami.Theme.alternateBackgroundColor
                                border.width: 1
                                border.color: root.cardBorderColor(false)

                                ColumnLayout {
                                    id: c3Col
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.largeSpacing
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon { source: "applications-science"; Layout.preferredWidth: Kirigami.Units.iconSizes.medium; Layout.preferredHeight: Kirigami.Units.iconSizes.medium }
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "3. K-AI Engine & Models"; font.family: "Inter" }
                                        StatusPill { text: (controlBackend.kaiStatus.rss_mb || 0).toFixed(1) + " MB RSS"; badgeColor: "#138808" }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                        color: Kirigami.Theme.disabledTextColor
                                        text: controlBackend.kaiStatus.summary || "Probing K-AI hardware tier..."
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Unload Model"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.unloadKaiModel()
                                        }
                                        Button {
                                            text: "AI Bench"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.runAiBenchmark(true)
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button { flat: true; text: "Tune →"; onClicked: root.currentPage = 2 }
                                    }
                                }
                            }

                            // Card 4: Install Apps (Flathub)
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                implicitHeight: c4Col.implicitHeight + Kirigami.Units.largeSpacing * 2
                                radius: Kirigami.Units.smallSpacing * 2
                                color: Kirigami.Theme.alternateBackgroundColor
                                border.width: 1
                                border.color: root.cardBorderColor(false)

                                ColumnLayout {
                                    id: c4Col
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.largeSpacing
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon { source: "system-software-install"; Layout.preferredWidth: Kirigami.Units.iconSizes.medium; Layout.preferredHeight: Kirigami.Units.iconSizes.medium }
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "4. Install Apps (Flathub)"; font.family: "Inter" }
                                        StatusPill {
                                            text: controlBackend.flathubStatus.unfiltered ? "Unfiltered" : "Verified-Only"
                                            badgeColor: controlBackend.flathubStatus.unfiltered ? Kirigami.Theme.neutralTextColor : "#138808"
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        color: Kirigami.Theme.disabledTextColor
                                        text: controlBackend.flathubStatus.summary || "Bazaar Flatpak App Store"
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Open Bazaar"
                                            highlighted: true
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.launchBazaar()
                                        }
                                        Button {
                                            text: controlBackend.flathubStatus.unfiltered ? "Verified Only" : "Unfilter Flathub"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.toggleUnfilteredFlathub()
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button { flat: true; text: "Details →"; onClicked: root.currentPage = 3 }
                                    }
                                }
                            }

                            // Card 5: Phone Mirror & In-Memory OTP
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                implicitHeight: c5Col.implicitHeight + Kirigami.Units.largeSpacing * 2
                                radius: Kirigami.Units.smallSpacing * 2
                                color: Kirigami.Theme.alternateBackgroundColor
                                border.width: 1
                                border.color: root.cardBorderColor(false)

                                ColumnLayout {
                                    id: c5Col
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.largeSpacing
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon { source: "phone"; Layout.preferredWidth: Kirigami.Units.iconSizes.medium; Layout.preferredHeight: Kirigami.Units.iconSizes.medium }
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "5. Phone Mirror & OTP"; font.family: "Inter" }
                                        StatusPill {
                                            text: "OTP: " + (controlBackend.continuityStatus.otp_watch_status || "unknown")
                                            badgeColor: controlBackend.continuityStatus.otp_watch_status === "active" ? "#138808" : Kirigami.Theme.neutralTextColor
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                        color: Kirigami.Theme.disabledTextColor
                                        text: controlBackend.continuityStatus.summary || "scrcpy virtual display + zero-disk-log OTP toast"
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Launch Phone Mirror"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.launchPhoneMirror()
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button { flat: true; text: "Continuity →"; onClicked: root.currentPage = 4 }
                                    }
                                }
                            }

                            // Card 6: India DPI & TallyPrime
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                implicitHeight: c6Col.implicitHeight + Kirigami.Units.largeSpacing * 2
                                radius: Kirigami.Units.smallSpacing * 2
                                color: Kirigami.Theme.alternateBackgroundColor
                                border.width: 1
                                border.color: root.cardBorderColor(false)

                                ColumnLayout {
                                    id: c6Col
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.largeSpacing
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon { source: "security-high"; Layout.preferredWidth: Kirigami.Units.iconSizes.medium; Layout.preferredHeight: Kirigami.Units.iconSizes.medium }
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "6. India DPI & TallyPrime"; font.family: "Inter" }
                                        StatusPill {
                                            text: (controlBackend.dpiStatus.overall_status || "check").toUpperCase()
                                            badgeColor: controlBackend.dpiStatus.overall_status === "healthy" ? "#138808" : Kirigami.Theme.neutralTextColor
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        color: Kirigami.Theme.disabledTextColor
                                        text: "DSC PKCS#11 + Tally Bottles. Note: Android UPI/Banking apps inside Waydroid cannot pass Play Integrity."
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Run DPI Doctor"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.runDpiDoctor()
                                        }
                                        Button {
                                            text: "Tally Setup"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.launchTallySetup()
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button { flat: true; text: "Open →"; onClicked: root.currentPage = 5 }
                                    }
                                }
                            }

                            // Card 7: Podman / Distrobox Compat
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                implicitHeight: c7Col.implicitHeight + Kirigami.Units.largeSpacing * 2
                                radius: Kirigami.Units.smallSpacing * 2
                                color: Kirigami.Theme.alternateBackgroundColor
                                border.width: 1
                                border.color: root.cardBorderColor(false)

                                ColumnLayout {
                                    id: c7Col
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.largeSpacing
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon { source: "utilities-terminal"; Layout.preferredWidth: Kirigami.Units.iconSizes.medium; Layout.preferredHeight: Kirigami.Units.iconSizes.medium }
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "7. Podman & Distrobox"; font.family: "Inter" }
                                        StatusPill {
                                            text: controlBackend.containerStatus.compat_status || "Check"
                                            badgeColor: Kirigami.Theme.highlightColor
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                        color: Kirigami.Theme.disabledTextColor
                                        text: controlBackend.containerStatus.summary || "Toolbox & Distrobox container status"
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Run Compat Self-Test"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.testPodmanCompat()
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button { flat: true; text: "Inspect →"; onClicked: root.currentPage = 6 }
                                    }
                                }
                            }

                            // Card 8: System Update & Health Check
                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                implicitHeight: c8Col.implicitHeight + Kirigami.Units.largeSpacing * 2
                                radius: Kirigami.Units.smallSpacing * 2
                                color: Kirigami.Theme.alternateBackgroundColor
                                border.width: 1
                                border.color: root.cardBorderColor(false)

                                ColumnLayout {
                                    id: c8Col
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.largeSpacing
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon { source: "system-upgrade"; Layout.preferredWidth: Kirigami.Units.iconSizes.medium; Layout.preferredHeight: Kirigami.Units.iconSizes.medium }
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "8. System Update & Health"; font.family: "Inter" }
                                        StatusPill {
                                            text: controlBackend.healthSummary
                                            badgeColor: controlBackend.healthFailCount > 0 ? Kirigami.Theme.negativeTextColor : "#138808"
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                        color: Kirigami.Theme.disabledTextColor
                                        text: controlBackend.bootcStatus.booted_image || "bootc deployment & system health diagnostics"
                                    }

                                    Item { Layout.fillHeight: true }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Run Health Check"
                                            highlighted: true
                                            enabled: !controlBackend.busy
                                            onClicked: {
                                                controlBackend.runHealthCheck()
                                                root.currentPage = 7
                                            }
                                        }
                                        Button {
                                            text: "Windows Dry-Run"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.rebootToWindows(false)
                                        }
                                        Item { Layout.fillWidth: true }
                                        Button { flat: true; text: "Viewer →"; onClicked: root.currentPage = 7 }
                                    }
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // PAGE 1: Desktop Style, Glass, Wallpapers & Accessibility
                // =============================================================
                ScrollView {
                    id: sv1
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: sv1.availableWidth
                        spacing: Kirigami.Units.largeSpacing

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        // UI Mode Section
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            implicitHeight: uiModeSec.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: uiModeSec
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                Kirigami.Heading { level: 4; text: "Desktop Layout Mode (kushagra-ui-mode)"; font.family: "Inter" }

                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    font.family: "Inter"
                                    font.pixelSize: 12
                                    color: Kirigami.Theme.disabledTextColor
                                    text: "Switch instantly between Mac Glass (top bar + centered floating dock) and Windows 11 (familiar bottom taskbar). Current: " + root.modeDisplayLabel(root.uiMode)
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing

                                    Button {
                                        Layout.fillWidth: true
                                        text: "Mac Glass (mac-glass)"
                                        icon.name: "computer-laptop"
                                        highlighted: root.uiMode === "mac-glass"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setUiMode("mac-glass")
                                    }

                                    Button {
                                        Layout.fillWidth: true
                                        text: "Windows 11 (windows-11)"
                                        icon.name: "preferences-desktop-display"
                                        highlighted: root.uiMode === "windows-11"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setUiMode("windows-11")
                                    }
                                }
                            }
                        }

                        // Wallpapers Section
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            implicitHeight: wpSec.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: wpSec
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                RowLayout {
                                    Layout.fillWidth: true
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Kushagra Wallpapers"; font.family: "Inter" }
                                    StatusPill { text: root.uiWallpaper.toUpperCase(); badgeColor: "#FF9933" }
                                }

                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: width >= Kirigami.Units.gridUnit * 32 ? 4 : 2
                                    columnSpacing: Kirigami.Units.mediumSpacing
                                    rowSpacing: Kirigami.Units.mediumSpacing

                                    Repeater {
                                        model: [
                                            { "id": "aurora", "name": "Aurora", "accent": "#38BDF8" },
                                            { "id": "sunrise", "name": "Sunrise", "accent": "#FF9933" },
                                            { "id": "forest", "name": "Forest", "accent": "#138808" },
                                            { "id": "silver", "name": "Silver", "accent": "#94A3B8" }
                                        ]

                                        Button {
                                            Layout.fillWidth: true
                                            enabled: !controlBackend.busy
                                            highlighted: root.uiWallpaper === modelData.id
                                            text: modelData.name
                                            onClicked: controlBackend.setWallpaper(modelData.id)

                                            contentItem: RowLayout {
                                                spacing: Kirigami.Units.smallSpacing
                                                Rectangle {
                                                    Layout.preferredWidth: Kirigami.Units.gridUnit * 0.85
                                                    Layout.preferredHeight: Kirigami.Units.gridUnit * 0.85
                                                    radius: Kirigami.Units.gridUnit * 0.425
                                                    color: modelData.accent
                                                    border.width: 1
                                                    border.color: Kirigami.Theme.textColor
                                                }
                                                Label {
                                                    Layout.fillWidth: true
                                                    text: modelData.name
                                                    font.family: "Inter"
                                                    font.weight: root.uiWallpaper === modelData.id ? Font.Bold : Font.Medium
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // Liquid Glass, Mica & Accessibility Section
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            implicitHeight: glassSec.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: glassSec
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                RowLayout {
                                    Layout.fillWidth: true
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Mica Theme, Liquid Glass & Accessibility"; font.family: "Inter" }
                                    StatusPill { text: controlBackend.uiStatus.glass_backend || "stock-blur-fallback"; badgeColor: Kirigami.Theme.highlightColor }
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        spacing: Kirigami.Units.smallSpacing
                                        Label { text: "Mica Theme:"; font.family: "Inter"; font.weight: Font.Medium }
                                        Button {
                                            text: "Light Mica"
                                            highlighted: root.uiMicaTheme === "light"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setMicaTheme("light")
                                        }
                                        Button {
                                            text: "Dark Mica"
                                            highlighted: root.uiMicaTheme === "dark"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setMicaTheme("dark")
                                        }
                                    }

                                    RowLayout {
                                        spacing: Kirigami.Units.smallSpacing
                                        Label { text: "Glass Tint:"; font.family: "Inter"; font.weight: Font.Medium }
                                        Button {
                                            text: "Tinted"
                                            highlighted: root.uiGlassTint === "tinted"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setGlassTint("tinted")
                                        }
                                        Button {
                                            text: "Clear"
                                            highlighted: root.uiGlassTint === "clear"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setGlassTint("clear")
                                        }
                                    }
                                }

                                Rectangle { Layout.fillWidth: true; height: 1; color: root.cardBorderColor(false) }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "Reduce Transparency (disables KWin glass blur for sharp readability & battery)"
                                    checked: Boolean(controlBackend.uiStatus.reduce_transparency)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setReduceTransparency(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "Increase Contrast 1px (Breeze high-contrast palette, opaque surfaces & 1px borders)"
                                    checked: Boolean(controlBackend.uiStatus.high_contrast)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setHighContrast(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "Low-RAM Survival Mode (disables Baloo indexing, blur, halves animations)"
                                    checked: Boolean(controlBackend.uiStatus.low_ram_mode)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setLowRamMode(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "KWin Zoom Magnifier (Meta+= / Meta+- / Meta+0)"
                                    checked: Boolean(controlBackend.uiStatus.magnifier_enabled)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setMagnifier(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "AT-SPI2 Screen Reader (Orca + speech-dispatcher, Meta+Alt+S)"
                                    checked: Boolean(controlBackend.uiStatus.screen_reader_enabled)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setScreenReader(checked)
                                }

                                NoticeBanner {
                                    title: "Accessibility Stack"
                                    body: "Uses Qt6 / KDE Plasma 6 Wayland AT-SPI2 today; Kushagra OS does not ship or rely on the unreleased Newton protocol."
                                    toneColor: Kirigami.Theme.highlightColor
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // PAGE 2: K-AI Engine, Tuning & Benchmark
                // =============================================================
                ScrollView {
                    id: sv2
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: sv2.availableWidth
                        spacing: Kirigami.Units.largeSpacing

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            spacing: Kirigami.Units.mediumSpacing

                            MetricBox {
                                label: "Hardware Tier"
                                value: "Tier " + (controlBackend.kaiStatus.tier || 1) + " (" + (controlBackend.kaiStatus.tier_name || "probing") + ")"
                            }
                            MetricBox {
                                label: "System RAM / VRAM"
                                value: (controlBackend.kaiStatus.ram_gib || 0).toFixed(1) + " GiB / " + (controlBackend.kaiStatus.vram_gib || 0).toFixed(1) + " GiB"
                            }
                            MetricBox {
                                label: "Loaded Model RSS"
                                value: (controlBackend.kaiStatus.rss_mb || 0).toFixed(1) + " MB"
                                valueColor: (controlBackend.kaiStatus.rss_mb || 0) === 0 ? "#138808" : "#FF9933"
                            }
                            MetricBox {
                                label: "Active Backend"
                                value: controlBackend.kaiStatus.backend || "idle"
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            implicitHeight: kaiCard.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: kaiCard
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                Kirigami.Heading { level: 4; text: "Lazy K-AI Supervisor & Model Controls"; font.family: "Inter" }

                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    font.family: "Inter"
                                    font.pixelSize: 12
                                    font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                    text: "Recommended Model: " + (controlBackend.kaiStatus.recommended_model || "Cloud API")
                                          + "  |  Currently Loaded: " + (controlBackend.kaiStatus.loaded_model || "None (0 MB idle)")
                                          + "  |  Cloud Key: " + (controlBackend.kaiStatus.cloud_configured ? controlBackend.kaiStatus.cloud_provider : "Not set")
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: "Unload Local Model (0 MB)"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.unloadKaiModel()
                                    }
                                    Button {
                                        text: "Run Synthetic AI Benchmark"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.runAiBenchmark(true)
                                    }
                                    Button {
                                        text: "Run Live Benchmark"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.runAiBenchmark(false)
                                    }
                                    Button {
                                        text: "Open K-AI Drawer"
                                        onClicked: controlBackend.launchKaiDrawer()
                                    }
                                    Button {
                                        text: "Refresh"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getKaiStatus()
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            implicitHeight: Kirigami.Units.gridUnit * 16
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.smallSpacing

                                Label {
                                    text: "AI / Voice Benchmark Output (" + (controlBackend.kaiStatus.bench_tool || "kushagra-ai-bench") + ")"
                                    font.family: "Inter"
                                    font.weight: Font.Bold
                                }

                                ScrollView {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    clip: true

                                    TextArea {
                                        readOnly: true
                                        wrapMode: TextArea.Wrap
                                        font.family: "monospace"
                                        font.pixelSize: 12
                                        text: controlBackend.kaiBenchOutput
                                    }
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // PAGE 3: Install Apps & Flathub (Bazaar)
                // =============================================================
                ScrollView {
                    id: sv3
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: sv3.availableWidth
                        spacing: Kirigami.Units.largeSpacing

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            implicitHeight: flathubCard.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: flathubCard
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                RowLayout {
                                    Layout.fillWidth: true
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Bazaar App Store & Flathub Remotes"; font.family: "Inter" }
                                    StatusPill {
                                        text: controlBackend.flathubStatus.unfiltered ? "Unfiltered Flathub" : "Verified Subset Active"
                                        badgeColor: controlBackend.flathubStatus.unfiltered ? Kirigami.Theme.neutralTextColor : "#138808"
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    MetricBox {
                                        label: "Bazaar Flatpak"
                                        value: controlBackend.flathubStatus.bazaar_installed ? "Installed" : "Not Installed"
                                    }
                                    MetricBox {
                                        label: "Flathub Policy"
                                        value: controlBackend.flathubStatus.unfiltered ? "Unfiltered (All)" : "Verified-Only"
                                    }
                                    MetricBox {
                                        label: "Configured Remotes"
                                        value: String((controlBackend.flathubStatus.remotes || []).length)
                                    }
                                }

                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    font.family: "Inter"
                                    font.pixelSize: 12
                                    color: Kirigami.Theme.disabledTextColor
                                    text: "Kushagra OS defaults to Verified Flathub curation in Bazaar (io.github.kolunmi.Bazaar). Unfilter only if you need community-packaged apps such as Steam or older tools."
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: "Launch Bazaar Store"
                                        icon.name: "system-software-install"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.launchBazaar()
                                    }
                                    Button {
                                        text: controlBackend.flathubStatus.unfiltered ? "Restore Verified-Only Flathub" : "Enable Unfiltered Flathub (Polkit)"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.toggleUnfilteredFlathub()
                                    }
                                    Button {
                                        text: "Refresh"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getFlathubStatus()
                                    }
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // PAGE 4: Phone Mirror & In-Memory OTP
                // =============================================================
                ScrollView {
                    id: sv4
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: sv4.availableWidth
                        spacing: Kirigami.Units.largeSpacing

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            implicitHeight: contCard.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: contCard
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                RowLayout {
                                    Layout.fillWidth: true
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Android Phone Mirror (scrcpy) & In-Memory OTP"; font.family: "Inter" }
                                    StatusPill {
                                        text: "OTP Watch: " + (controlBackend.continuityStatus.otp_watch_status || "unknown")
                                        badgeColor: controlBackend.continuityStatus.otp_watch_status === "active" ? "#138808" : Kirigami.Theme.neutralTextColor
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    MetricBox {
                                        label: "scrcpy Mirror"
                                        value: controlBackend.continuityStatus.scrcpy_installed ? "Ready" : "Not Installed"
                                    }
                                    MetricBox {
                                        label: "ADB Devices"
                                        value: String(controlBackend.continuityStatus.adb_connected || 0)
                                    }
                                    MetricBox {
                                        label: "KDE Connect Paired"
                                        value: String(controlBackend.continuityStatus.paired_count || 0) + " (" + String(controlBackend.continuityStatus.reachable_count || 0) + " online)"
                                    }
                                    MetricBox {
                                        label: "OTP Watcher"
                                        value: controlBackend.continuityStatus.otp_watch_status || "unknown"
                                    }
                                }

                                NoticeBanner {
                                    title: "Zero-Disk-Logging OTP Privacy Rule"
                                    body: controlBackend.continuityStatus.privacy_rule || "kushagra-otp-watch runs strictly in-memory with zero disk logging."
                                    toneColor: "#138808"
                                }

                                NoticeBanner {
                                    title: "Indian Banking & Developer Options Advisory"
                                    body: controlBackend.continuityStatus.banking_advisory || "Disable Android Developer Options before opening Indian banking or UPI apps."
                                    toneColor: Kirigami.Theme.neutralTextColor
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: "Launch Phone Mirror"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.launchPhoneMirror()
                                    }
                                    Button {
                                        text: controlBackend.continuityStatus.otp_watch_status === "active" ? "Stop OTP Watcher" : "Start OTP Watcher"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.toggleOtpWatch(controlBackend.continuityStatus.otp_watch_status !== "active")
                                    }
                                    Button {
                                        text: "Refresh"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getContinuityStatus()
                                    }
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // PAGE 5: India DPI & TallyPrime
                // =============================================================
                ScrollView {
                    id: sv5
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: sv5.availableWidth
                        spacing: Kirigami.Units.largeSpacing

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            implicitHeight: dpiCard.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: dpiCard
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                RowLayout {
                                    Layout.fillWidth: true
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Zero-Friction India DPI (DSC) & TallyPrime 7.2"; font.family: "Inter" }
                                    StatusPill {
                                        text: (controlBackend.dpiStatus.overall_status || "check").toUpperCase()
                                        badgeColor: controlBackend.dpiStatus.overall_status === "healthy" ? "#138808" : Kirigami.Theme.neutralTextColor
                                    }
                                }

                                NoticeBanner {
                                    title: "Mandatory Waydroid & Indian UPI / Banking Disclaimer"
                                    body: controlBackend.dpiStatus.play_integrity_notice
                                          || "Android UPI & Indian banking apps (GPay, PhonePe, Paytm, DigiLocker) inside Waydroid CANNOT pass Google Play Integrity. Use your phone directly for payments."
                                    toneColor: Kirigami.Theme.negativeTextColor
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    MetricBox {
                                        label: "pcscd.socket"
                                        value: controlBackend.dpiStatus.pcscd_active || "unknown"
                                    }
                                    MetricBox {
                                        label: "p11-kit User Socket"
                                        value: controlBackend.dpiStatus.p11_socket_active || "unknown"
                                    }
                                    MetricBox {
                                        label: "DSC Readers"
                                        value: String(controlBackend.dpiStatus.readers_detected || 0)
                                    }
                                    MetricBox {
                                        label: "Tally Bottles Status"
                                        value: controlBackend.dpiStatus.tally_bottles_status || "unknown"
                                    }
                                }

                                NoticeBanner {
                                    title: "TallyPrime 7.2 Tier Boundary (" + (controlBackend.dpiStatus.tally_ram_tier || "Standard") + ")"
                                    body: controlBackend.dpiStatus.tally_honest_note || ""
                                    toneColor: Kirigami.Theme.neutralTextColor
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: "Run DPI Doctor"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.runDpiDoctor()
                                    }
                                    Button {
                                        text: "Setup PKCS#11 Bridge"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setupIndiaDpi()
                                    }
                                    Button {
                                        text: "Launch TallyPrime Bottles Setup"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.launchTallySetup()
                                    }
                                    Button {
                                        text: "Refresh"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getDpiStatus()
                                    }
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // PAGE 6: Podman, Distrobox & Toolbox Compat
                // =============================================================
                ScrollView {
                    id: sv6
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: sv6.availableWidth
                        spacing: Kirigami.Units.largeSpacing

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            implicitHeight: contCompatCard.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: contCompatCard
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                RowLayout {
                                    Layout.fillWidth: true
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Podman, Distrobox & Toolbox Compatibility"; font.family: "Inter" }
                                    StatusPill { text: controlBackend.containerStatus.compat_status || "Check"; badgeColor: Kirigami.Theme.highlightColor }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    MetricBox {
                                        label: "Podman"
                                        value: controlBackend.containerStatus.podman_version || "Unavailable"
                                    }
                                    MetricBox {
                                        label: "Toolbox Containers"
                                        value: String(controlBackend.containerStatus.toolbox_count || 0)
                                    }
                                    MetricBox {
                                        label: "Distrobox Containers"
                                        value: String(controlBackend.containerStatus.distrobox_count || 0)
                                    }
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: "Run Podman Compat Self-Test"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.testPodmanCompat()
                                    }
                                    Button {
                                        text: "Refresh Lists"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getContainerStatus()
                                    }
                                }

                                Label { text: "Toolbox & Distrobox Output:"; font.family: "Inter"; font.weight: Font.Bold }

                                ScrollView {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: Kirigami.Units.gridUnit * 12
                                    clip: true

                                    TextArea {
                                        readOnly: true
                                        wrapMode: TextArea.Wrap
                                        font.family: "monospace"
                                        font.pixelSize: 12
                                        text: "=== Toolbox ===\n" + (controlBackend.containerStatus.toolbox_output || "(none)")
                                              + "\n\n=== Distrobox ===\n" + (controlBackend.containerStatus.distrobox_output || "(none)")
                                    }
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // PAGE 7: System Update (bootc), Health Check & Reboot Windows
                // =============================================================
                ScrollView {
                    id: sv7
                    contentWidth: availableWidth
                    clip: true

                    ColumnLayout {
                        width: sv7.availableWidth
                        spacing: Kirigami.Units.largeSpacing

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            spacing: Kirigami.Units.mediumSpacing

                            MetricBox {
                                label: "Health PASS"
                                value: String(controlBackend.healthPassCount)
                                valueColor: "#138808"
                            }
                            MetricBox {
                                label: "Health WARN"
                                value: String(controlBackend.healthWarnCount)
                                valueColor: Kirigami.Theme.neutralTextColor
                            }
                            MetricBox {
                                label: "Health FAIL"
                                value: String(controlBackend.healthFailCount)
                                valueColor: controlBackend.healthFailCount > 0 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
                            }
                            MetricBox {
                                label: "Staged bootc Update"
                                value: controlBackend.bootcStatus.staged_update || "None"
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            implicitHeight: bootcCard.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: bootcCard
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                Kirigami.Heading { level: 4; text: "Immutable bootc Image, Health Check & Dual-Boot"; font.family: "Inter" }

                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    font.family: "Inter"
                                    font.pixelSize: 12
                                    font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                    text: "Booted Image: " + (controlBackend.bootcStatus.booted_image || "unknown")
                                          + "  |  Digest: " + (controlBackend.bootcStatus.booted_digest || "n/a")
                                          + "\nDual-Boot Windows: " + (controlBackend.bootcStatus.windows_detail || "Checking...")
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: "Run Health Check"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.runHealthCheck()
                                    }
                                    Button {
                                        text: "Check bootc Updates"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.checkSystemUpdate()
                                    }
                                    Button {
                                        text: "Windows Dry-Run"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.rebootToWindows(false)
                                    }
                                    Button {
                                        text: "Reboot to Windows..."
                                        enabled: !controlBackend.busy
                                        onClicked: windowsRebootDialog.open()
                                    }
                                    Button {
                                        text: "Refresh"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getBootcStatus()
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            implicitHeight: Kirigami.Units.gridUnit * 18
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.smallSpacing

                                RowLayout {
                                    Layout.fillWidth: true
                                    Label {
                                        Layout.fillWidth: true
                                        text: "Live kushagra-health-check Output"
                                        font.family: "Inter"
                                        font.weight: Font.Bold
                                    }
                                    StatusPill {
                                        text: controlBackend.healthSummary
                                        badgeColor: controlBackend.healthFailCount > 0 ? Kirigami.Theme.negativeTextColor : "#138808"
                                    }
                                }

                                ScrollView {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    clip: true

                                    TextArea {
                                        readOnly: true
                                        wrapMode: TextArea.Wrap
                                        font.family: "monospace"
                                        font.pixelSize: 12
                                        text: controlBackend.healthLog
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Optional Collapsible Live Command Output Drawer
            Rectangle {
                Layout.fillWidth: true
                visible: root.showOutputDrawer
                implicitHeight: visible ? Kirigami.Units.gridUnit * 10 : 0
                color: Kirigami.Theme.alternateBackgroundColor

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    height: 1
                    color: root.cardBorderColor(false)
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.mediumSpacing
                    spacing: Kirigami.Units.smallSpacing

                    RowLayout {
                        Layout.fillWidth: true
                        Label {
                            Layout.fillWidth: true
                            text: "Latest Command Output"
                            font.family: "Inter"
                            font.weight: Font.Bold
                            font.pixelSize: 12
                        }
                        Button {
                            flat: true
                            text: "Close"
                            onClicked: root.showOutputDrawer = false
                        }
                    }

                    ScrollView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true

                        TextArea {
                            readOnly: true
                            wrapMode: TextArea.Wrap
                            font.family: "monospace"
                            font.pixelSize: 11
                            text: controlBackend.liveOutput.length > 0
                                ? controlBackend.liveOutput
                                : "No command output recorded yet."
                        }
                    }
                }
            }
        }
    }
}
