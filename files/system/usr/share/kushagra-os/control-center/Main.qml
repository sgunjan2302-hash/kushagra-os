import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../ui"

ApplicationWindow {
    id: root
    visible: true
    width: 1100
    height: 760
    minimumWidth: 860
    minimumHeight: 580
    title: "Kushagra Control Center"
    font.family: "Inter"

    Kirigami.Theme.inherit: false
    Kirigami.Theme.colorSet: Kirigami.Theme.Window

    property int currentPage: controlBackend.initialPage
    property bool isHindi: controlBackend.isHindi
    property bool showOutputDrawer: false
    property string uiWallpaper: controlBackend.uiStatus.wallpaper || "spatial"
    property string uiMode: controlBackend.uiStatus.mode || "unknown"
    property string uiMicaTheme: controlBackend.uiStatus.mica_theme || "light"
    property bool uiCircadian: Boolean(controlBackend.uiStatus.circadian_schedule)
    property string uiGlassTint: controlBackend.uiStatus.glass_tint || "tinted"
    property string uiGlassTierMode: controlBackend.uiStatus.glass_tier_mode || "auto"
    property string uiGlassTier: controlBackend.uiStatus.glass_tier || "tier2"
    property int uiLiquidGlassLevel: Number(controlBackend.uiStatus.liquid_glass_level ?? 50)
    property bool uiSoundMuted: Boolean(controlBackend.uiStatus.sound_muted)

    function t(en, hi) {
        return root.isHindi ? hi : en
    }

    readonly property var navItems: [
        { "title": root.t("Overview", "अवलोकन"), "subtitle": root.t("8-Pillar Dashboard", "8-स्तंभ डैशबोर्ड"), "icon": "view-grid" },
        { "title": root.t("Desktop & Glass", "डेस्कटॉप व ग्लास"), "subtitle": root.t("UI Mode, Mica & A11y", "लेआउट, माइका व सुगम्यता"), "icon": "preferences-desktop-theme" },
        { "title": root.t("Ai साथी (K-AI)", "Ai साथी (स्थानीय AI)"), "subtitle": root.t("Tier, RAM & Bench", "टियर, RAM व बेंचमार्क"), "icon": "applications-science" },
        { "title": root.t("Apps & Flathub", "ऐप्स व Flathub"), "subtitle": root.t("Bazaar & Remotes", "बाज़ार व रिमोट्स"), "icon": "system-software-install" },
        { "title": root.t("Android Continuity", "Android निरंतरता"), "subtitle": root.t("QR Pair, Files & OTP", "QR पेयर, फ़ाइल व OTP"), "icon": "phone" },
        { "title": root.t("India DPI & Tally", "India DPI व Tally"), "subtitle": root.t("DSC Tokens & Business", "DSC टोकन व व्यापार"), "icon": "security-high" },
        { "title": root.t("Containers", "कंटेनर्स"), "subtitle": root.t("Podman & Distrobox", "Podman व Distrobox"), "icon": "utilities-terminal" },
        { "title": root.t("System & Health", "सिस्टम व हेल्थ"), "subtitle": root.t("bootc, Checks & Dual-Boot", "अपडेट, जांच व डुअल-बूट"), "icon": "system-upgrade" }
    ]

    function cardBorderColor(accented) {
        if (controlBackend.highContrastEnabled) {
            return Kirigami.Theme.textColor
        }
        if (accented) {
            return Kirigami.Theme.activeTextColor
        }
        return Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.09)
    }

    readonly property bool isDark: Kirigami.Theme.backgroundColor.hslLightness < 0.5
    readonly property color accentIndigo: isDark ? KushagraTokens.deepAccent : KushagraTokens.lightAccent
    readonly property color accentSaffron: isDark ? KushagraTokens.deepBronze : KushagraTokens.lightBronze
    readonly property color chromeBg: isDark ? KushagraTokens.deepHeaderBg : KushagraTokens.lightHeaderBg
    readonly property color cardSurfaceBg: isDark ? KushagraTokens.deepViewBg : KushagraTokens.lightViewBg

    component AsyncPageLoader: Loader {
        property int pageIndex: 1
        property bool everActivated: false
        Layout.fillWidth: true
        Layout.fillHeight: true
        asynchronous: true
        active: everActivated || root.currentPage === pageIndex
        onActiveChanged: if (active) everActivated = true
    }

    function levelColor(level) {
        if (level === "pass") return Kirigami.Theme.positiveTextColor
        if (level === "warn") return Kirigami.Theme.neutralTextColor
        if (level === "fail") return Kirigami.Theme.negativeTextColor
        return Kirigami.Theme.highlightColor
    }

    function modeDisplayLabel(mode) {
        if (mode === "mac-glass") return root.t("Mac Glass (Top Bar + Dock)", "Mac Glass (टॉप बार + डॉक)")
        if (mode === "windows-11") return root.t("Windows 11 (Bottom Taskbar)", "Windows 11 (निचला टास्कबार)")
        if (mode === "probing" || mode === "unknown" || !mode) return root.t("Detecting layout...", "लेआउट जांचा जा रहा है...")
        return root.t("Auto / Custom Plasma Layout", "कस्टम प्लाज़्मा लेआउट")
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
            font.family: "sans-serif"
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
                color: Kirigami.Theme.textColor
                                opacity: 0.78
                font.family: "sans-serif"
                font.pixelSize: 11
                elide: Text.ElideRight
            }

            Label {
                Layout.fillWidth: true
                text: mbox.value
                color: mbox.valueColor
                font.family: "sans-serif"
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
                font.family: "sans-serif"
                font.pixelSize: 12
                font.weight: Font.Bold
                wrapMode: Text.WordWrap
            }

            Label {
                Layout.fillWidth: true
                text: banner.body
                color: Kirigami.Theme.textColor
                font.family: "sans-serif"
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        }
    }

    Dialog {
        id: windowsRebootDialog
        title: root.t("Confirm One-Time Reboot to Windows", "एक-बार Windows में रीबूट की पुष्टि")
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(root.width - Kirigami.Units.gridUnit * 4, Kirigami.Units.gridUnit * 28)

        ColumnLayout {
            implicitWidth: Math.max(280, windowsRebootDialog.availableWidth)
            spacing: Kirigami.Units.mediumSpacing

            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                font.family: "sans-serif"
                text: controlBackend.bootcStatus.windows_detected
                    ? root.t(
                        "Sets UEFI BootNext for a one-time reboot into Windows Boot Manager (" + controlBackend.bootcStatus.windows_detail + "). Kushagra OS remains your default BootOrder OS.",
                        "केवल एक बार Windows Boot Manager (" + controlBackend.bootcStatus.windows_detail + ") में बूट होने के लिए UEFI BootNext सेट होगा; मुख्य OS Kushagra ही रहेगा।"
                      )
                    : root.t(
                        "Windows Boot Manager was not detected on this host. Running confirmation will verify safely via kushagra-reboot-windows and abort without modifying UEFI NVRAM if absent.",
                        "इस पीसी पर Windows Boot Manager नहीं मिला। पुष्टि करने पर सुरक्षित जांच के बाद यदि अनुपस्थित हो तो UEFI नहीं बदला जाएगा।"
                      )
            }

            NoticeBanner {
                title: root.t("Polkit Authentication", "Polkit अनुमति आवश्यक")
                body: root.t("Requires administrator approval via pkexec before updating UEFI BootNext and rebooting.", "UEFI BootNext अपडेट व रीबूट से पहले एडमिन अनुमति आवश्यक होगी।")
                toneColor: Kirigami.Theme.neutralTextColor
            }
        }

        footer: DialogButtonBox {
            Button {
                text: root.t("Cancel", "रद्द करें")
                Accessible.name: text
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Button {
                text: root.t("Reboot to Windows Now", "अभी Windows पर रीबूट करें")
                Accessible.name: text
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
            color: root.chromeBg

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
                            font.family: "sans-serif"
                            font.pixelSize: 14
                            font.weight: Font.Bold
                            elide: Text.ElideRight
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 4

                            Label {
                                text: "नियंत्रण केंद्र"
                                color: Kirigami.Theme.textColor
                                opacity: 0.78
                                font.family: "Noto Sans Devanagari"
                                font.pixelSize: 10
                            }

                            Label {
                                Layout.fillWidth: true
                                text: "· Control Center"
                                color: Kirigami.Theme.textColor
                                opacity: 0.78
                                font.family: "sans-serif"
                                font.pixelSize: 10
                                elide: Text.ElideRight
                            }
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
                        Accessible.name: modelData.title + ": " + modelData.subtitle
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
                                    font.family: "sans-serif"
                                    font.pixelSize: 12
                                    font.weight: navBtn.highlighted ? Font.Bold : Font.Medium
                                    elide: Text.ElideRight
                                }

                                Label {
                                    Layout.fillWidth: true
                                    text: modelData.subtitle
                                    color: Kirigami.Theme.textColor
                                opacity: 0.78
                                    font.family: "sans-serif"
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
                    text: controlBackend.busy
                        ? root.t("Refreshing...", "ताज़ा हो रहा है...")
                        : root.t("Refresh All Probes", "सभी स्टेटस ताज़ा करें")
                    Accessible.name: text
                    icon.name: "view-refresh"
                    enabled: !controlBackend.busy
                    onClicked: {
                        controlBackend.refreshAll()
                    }
                }

                Button {
                    Layout.fillWidth: true
                    text: root.showOutputDrawer
                        ? root.t("Hide Command Log", "कमांड लॉग छुपाएं")
                        : root.t("Show Command Log", "कमांड लॉग देखें")
                    Accessible.name: text
                    icon.name: "utilities-log-viewer"
                    onClicked: {
                        root.showOutputDrawer = !root.showOutputDrawer
                    }
                }

                Label {
                    Layout.fillWidth: true
                    text: (controlBackend.bootcStatus.os_name || "Kushagra OS") + " · v" + (controlBackend.bootcStatus.os_version || "45")
                    color: Kirigami.Theme.textColor
                                opacity: 0.78
                    font.family: "sans-serif"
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

            // Top Header & Live Status Banner (seamlessly blends with Kushagra decoration header)
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: topBarRow.implicitHeight + Kirigami.Units.mediumSpacing * 2
                color: root.chromeBg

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
                            font.family: "sans-serif"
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
                            font.family: "sans-serif"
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

                    Button {
                        text: root.isHindi ? "EN" : "हिन्दी"
                        Accessible.name: root.isHindi ? "Switch interface to English" : "इंटरफ़ेस को हिन्दी में बदलें"
                        flat: false
                        onClicked: controlBackend.setHindi(!root.isHindi)
                    }

                    StatusPill {
                        text: root.uiMode === "mac-glass" ? "Mac Glass" : (root.uiMode === "windows-11" ? "Windows 11" : (root.uiMode === "probing" || root.uiMode === "unknown" ? "..." : "Plasma 6"))
                        badgeColor: Kirigami.Theme.activeTextColor
                    }

                    StatusPill {
                        text: controlBackend.kaiStatus.tier_name === "probing" ? "Probing..." : ("Tier " + (controlBackend.kaiStatus.tier || 1))
                        badgeColor: Kirigami.Theme.positiveTextColor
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
                                text: root.t("1-Click System Dashboard", "1-क्लिक सिस्टम डैशबोर्ड")
                                font.family: "sans-serif"
                            }

                            Label {
                                Layout.fillWidth: true
                                text: root.t(
                                    "Configure Kushagra OS desktop style, Liquid Glass, Ai साथी local inference, Bazaar apps, phone continuity, India DPI, containers, and bootc health.",
                                    "डेस्कटॉप स्टाइल, Liquid Glass, Ai साथी, बाज़ार ऐप्स, फ़ोन मिररिंग, India DPI, कंटेनर और bootc हेल्थ यहीं से नियंत्रित करें।"
                                )
                                color: Kirigami.Theme.textColor
                                opacity: 0.78
                                font.family: "sans-serif"
                                font.pixelSize: 12
                                wrapMode: Text.WordWrap
                            }
                        }

                        // 1-Click Hardware-Calibrated Recommended Profile Card
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            implicitHeight: recRow.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(true)

                            RowLayout {
                                id: recRow
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.largeSpacing

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing / 2

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Kirigami.Icon {
                                            source: "favorites"
                                            Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                                            Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
                                        }
                                        Kirigami.Heading {
                                            Layout.fillWidth: true
                                            level: 4
                                            text: root.isHindi
                                                ? (controlBackend.recommendedProfile.title_hi || "इस पीसी के लिए अनुशंसित सेटअप")
                                                : (controlBackend.recommendedProfile.title_en || "Recommended Setup for This PC")
                                            font.family: "sans-serif"
                                            elide: Text.ElideRight
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 })
                                        color: Kirigami.Theme.textColor
                                        opacity: 0.82
                                        text: root.isHindi
                                            ? (controlBackend.recommendedProfile.summary_hi || "हार्डवेयर के अनुसार ग्लास, टिंट व AI सेटिंग्स लागू करें")
                                            : (controlBackend.recommendedProfile.summary_en || "Apply optimal Glass, Tint, Low-RAM & AI tier settings for detected hardware")
                                    }
                                }

                                Button {
                                    highlighted: true
                                    enabled: !controlBackend.busy
                                    text: root.t("Apply Recommended Setup", "अनुशंसित सेटअप लागू करें")
                                    Accessible.name: text
                                    onClicked: controlBackend.applyRecommendedProfile()
                                }
                            }
                        }

                        GridLayout {
                            id: overviewGrid
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            columns: width >= Kirigami.Units.gridUnit * 40 ? 2 : 1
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
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: root.t("1. UI Style", "1. डेस्कटॉप स्टाइल"); font.family: "sans-serif" }
                                        StatusPill { text: root.uiMode === "mac-glass" ? "Mac Glass" : (root.uiMode === "windows-11" ? "Windows 11" : (root.uiMode === "probing" || root.uiMode === "unknown" ? "Detecting..." : "Custom")); badgeColor: Kirigami.Theme.activeTextColor }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        color: Kirigami.Theme.textColor
                                opacity: 0.78
                                        text: "Active: " + root.modeDisplayLabel(root.uiMode)
                                    }

                                    Item { Layout.fillHeight: true }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Mac Glass"
                                            Accessible.name: "Switch to Mac Glass UI mode"
                                            highlighted: root.uiMode === "mac-glass"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setUiMode("mac-glass")
                                        }
                                        Button {
                                            text: "Windows 11"
                                            Accessible.name: "Switch to Windows 11 UI mode"
                                            highlighted: root.uiMode === "windows-11"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setUiMode("windows-11")
                                        }
                                        Button { flat: true; text: "More →"; Accessible.name: "More Desktop and Glass settings"; onClicked: root.currentPage = 1 }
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
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: root.t("2. Glass, Wallpapers & A11y", "2. ग्लास, वॉलपेपर व सुगम्यता"); font.family: "Inter" }
                                        StatusPill { text: root.uiMicaTheme === "light" ? "Kushagra Light" : "Kushagra Deep"; badgeColor: root.accentIndigo }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "Inter"
                                        font.pixelSize: 12
                                        color: Kirigami.Theme.textColor
                                        opacity: 0.78
                                        text: "Wallpaper: " + root.uiWallpaper + " · Tier: " + root.uiGlassTier.toUpperCase() + " · Sound: " + (root.uiSoundMuted ? "Muted" : "On")
                                    }

                                    Item { Layout.fillHeight: true }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: controlBackend.uiStatus.reduce_transparency ? "Enable Glass" : "Reduce Transparency"
                                            Accessible.name: text
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setReduceTransparency(!controlBackend.uiStatus.reduce_transparency)
                                        }
                                        Button {
                                            text: controlBackend.uiStatus.low_ram_mode ? "Standard RAM" : "Low-RAM Mode"
                                            Accessible.name: text
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setLowRamMode(!controlBackend.uiStatus.low_ram_mode)
                                        }
                                        Button { flat: true; text: "Customize →"; Accessible.name: "Customize Wallpapers and Accessibility"; onClicked: root.currentPage = 1 }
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
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: root.t("3. Ai साथी Engine & Models", "3. Ai साथी इंजन व मॉडल्स"); font.family: "sans-serif" }
                                        StatusPill { text: (controlBackend.kaiStatus.rss_mb || 0).toFixed(1) + " MB RSS"; badgeColor: Kirigami.Theme.positiveTextColor }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                        color: Kirigami.Theme.textColor
                                opacity: 0.78
                                        text: controlBackend.kaiStatus.summary || "Probing K-AI hardware tier..."
                                    }

                                    Item { Layout.fillHeight: true }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Unload Model"
                                            Accessible.name: "Unload local K-AI model"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.unloadKaiModel()
                                        }
                                        Button {
                                            text: "AI Bench"
                                            Accessible.name: "Run synthetic AI benchmark"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.runAiBenchmark(true)
                                        }
                                        Button { flat: true; text: "Tune →"; Accessible.name: "Open K-AI tuning page"; onClicked: root.currentPage = 2 }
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
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: root.t("4. Install Apps (Flathub)", "4. ऐप्स इंस्टॉल (Flathub)"); font.family: "sans-serif" }
                                        StatusPill {
                                            text: controlBackend.flathubStatus.unfiltered ? "Unfiltered" : "Verified-Only"
                                            badgeColor: controlBackend.flathubStatus.unfiltered ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.positiveTextColor
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        color: Kirigami.Theme.textColor
                                opacity: 0.78
                                        text: controlBackend.flathubStatus.summary || "Bazaar Flatpak App Store"
                                    }

                                    Item { Layout.fillHeight: true }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Open Bazaar"
                                            Accessible.name: "Open Bazaar Flatpak Store"
                                            highlighted: true
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.launchBazaar()
                                        }
                                        Button {
                                            text: controlBackend.flathubStatus.unfiltered ? "Verified Only" : "Unfilter Flathub"
                                            Accessible.name: text
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.toggleUnfilteredFlathub()
                                        }
                                        Button { flat: true; text: "Details →"; Accessible.name: "Open Apps and Flathub details"; onClicked: root.currentPage = 3 }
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
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: root.t("5. Phone Mirror & OTP", "5. फ़ोन मिरर व OTP"); font.family: "sans-serif" }
                                        StatusPill {
                                            text: "OTP: " + (controlBackend.continuityStatus.otp_watch_status || "unknown")
                                            badgeColor: controlBackend.continuityStatus.otp_watch_status === "active" ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                        color: Kirigami.Theme.textColor
                                opacity: 0.78
                                        text: controlBackend.continuityStatus.summary || "scrcpy virtual display + zero-disk-log OTP toast"
                                    }

                                    Item { Layout.fillHeight: true }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Launch Phone Mirror"
                                            Accessible.name: "Launch Android Phone Mirror"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.launchPhoneMirror()
                                        }
                                        Button { flat: true; text: "Continuity →"; Accessible.name: "Open Phone and OTP Continuity settings"; onClicked: root.currentPage = 4 }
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
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: root.t("6. India DPI & TallyPrime", "6. India DPI व TallyPrime"); font.family: "sans-serif" }
                                        StatusPill {
                                            text: (controlBackend.dpiStatus.overall_status || "check").toUpperCase()
                                            badgeColor: controlBackend.dpiStatus.overall_status === "healthy" ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        color: Kirigami.Theme.textColor
                                opacity: 0.78
                                        text: "DSC PKCS#11 + Tally Bottles. Note: Android UPI/Banking apps inside Waydroid cannot pass Play Integrity."
                                    }

                                    Item { Layout.fillHeight: true }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Run DPI Doctor"
                                            Accessible.name: "Run India DPI Doctor diagnostics"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.runDpiDoctor()
                                        }
                                        Button {
                                            text: "Tally Setup"
                                            Accessible.name: "Launch TallyPrime Bottles Setup"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.launchTallySetup()
                                        }
                                        Button { flat: true; text: "Open →"; Accessible.name: "Open India DPI and Tally page"; onClicked: root.currentPage = 5 }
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
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: root.t("7. Podman & Distrobox", "7. Podman व Distrobox"); font.family: "sans-serif" }
                                        StatusPill {
                                            text: controlBackend.containerStatus.compat_status || "Check"
                                            badgeColor: Kirigami.Theme.highlightColor
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                        color: Kirigami.Theme.textColor
                                opacity: 0.78
                                        text: controlBackend.containerStatus.summary || "Toolbox & Distrobox container status"
                                    }

                                    Item { Layout.fillHeight: true }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Run Compat Self-Test"
                                            Accessible.name: "Run Podman Distrobox compatibility self-test"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.testPodmanCompat()
                                        }
                                        Button { flat: true; text: "Inspect →"; Accessible.name: "Open Containers compatibility page"; onClicked: root.currentPage = 6 }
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
                                        Kirigami.Heading { Layout.fillWidth: true; level: 4; text: root.t("8. System Update & Health", "8. सिस्टम अपडेट व हेल्थ"); font.family: "sans-serif" }
                                        StatusPill {
                                            text: controlBackend.healthSummary
                                            badgeColor: controlBackend.healthFailCount > 0 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.positiveTextColor
                                        }
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                        color: Kirigami.Theme.textColor
                                opacity: 0.78
                                        text: controlBackend.bootcStatus.booted_image || "bootc deployment & system health diagnostics"
                                    }

                                    Item { Layout.fillHeight: true }

                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing
                                        Button {
                                            text: "Run Health Check"
                                            Accessible.name: "Run Kushagra OS System Health Check"
                                            highlighted: true
                                            enabled: !controlBackend.busy
                                            onClicked: {
                                                controlBackend.runHealthCheck()
                                                root.currentPage = 7
                                            }
                                        }
                                        Button {
                                            text: "Windows Dry-Run"
                                            Accessible.name: "Test Windows BootNext reboot dry-run"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.rebootToWindows(false)
                                        }
                                        Button { flat: true; text: "Viewer →"; Accessible.name: "Open System and Health page"; onClicked: root.currentPage = 7 }
                                    }
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // PAGE 1: Desktop Style, Glass, Wallpapers & Accessibility (Async)
                // =============================================================
                AsyncPageLoader {
                    pageIndex: 1
                    sourceComponent: Component {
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

                                Kirigami.Heading { level: 4; text: "Desktop Layout Mode (kushagra-ui-mode)"; font.family: "sans-serif" }

                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    font.family: "sans-serif"
                                    font.pixelSize: 12
                                    color: Kirigami.Theme.textColor
                                opacity: 0.78
                                    text: "Switch instantly between Mac Glass (top bar + centered floating dock) and Windows 11 (familiar bottom taskbar). Current: " + root.modeDisplayLabel(root.uiMode)
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing

                                    Button {
                                        Layout.fillWidth: true
                                        text: "Mac Glass (mac-glass)"
                                        Accessible.name: text
                                        icon.name: "computer-laptop"
                                        highlighted: root.uiMode === "mac-glass"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setUiMode("mac-glass")
                                    }

                                    Button {
                                        Layout.fillWidth: true
                                        text: "Windows 11 (windows-11)"
                                        Accessible.name: text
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
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Kushagra Wallpapers"; font.family: "sans-serif" }
                                    StatusPill { text: root.uiWallpaper.toUpperCase(); badgeColor: Kirigami.Theme.activeTextColor }
                                }

                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: width >= Kirigami.Units.gridUnit * 32 ? 4 : 2
                                    columnSpacing: Kirigami.Units.mediumSpacing
                                    rowSpacing: Kirigami.Units.mediumSpacing

                                    Repeater {
                                        model: [
                                            { "id": "spatial", "name": "Kushagra Spatial", "c1": "#0E1117", "c2": "#3B82F6" },
                                            { "id": "aurora", "name": "Aurora", "c1": "#101B34", "c2": "#5B9CF6" },
                                            { "id": "sunrise", "name": "Sunrise", "c1": "#1E1938", "c2": "#D97706" },
                                            { "id": "forest", "name": "Forest", "c1": "#0F2420", "c2": "#2C7A68" },
                                            { "id": "silver", "name": "Silver", "c1": "#1A2234", "c2": "#7E92B5" }
                                        ]

                                        Button {
                                            Layout.fillWidth: true
                                            implicitHeight: Kirigami.Units.gridUnit * 3.8
                                            padding: 4
                                            enabled: !controlBackend.busy
                                            highlighted: root.uiWallpaper === modelData.id || (modelData.id === "spatial" && root.uiWallpaper === "goldengate")
                                            text: modelData.name
                                            Accessible.name: "Select wallpaper " + modelData.name
                                            onClicked: controlBackend.setWallpaper(modelData.id)

                                            contentItem: Item {
                                                Rectangle {
                                                    anchors.fill: parent
                                                    radius: Kirigami.Units.smallSpacing * 1.5
                                                    border.width: (root.uiWallpaper === modelData.id || (modelData.id === "spatial" && root.uiWallpaper === "goldengate")) ? 2 : 1
                                                    border.color: (root.uiWallpaper === modelData.id || (modelData.id === "spatial" && root.uiWallpaper === "goldengate"))
                                                                  ? root.accentIndigo
                                                                  : Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.18)
                                                    gradient: Gradient {
                                                        orientation: Gradient.Horizontal
                                                        GradientStop { position: 0.0; color: modelData.c1 }
                                                        GradientStop { position: 1.0; color: modelData.c2 }
                                                    }
                                                }

                                                Kirigami.Icon {
                                                    visible: root.uiWallpaper === modelData.id || (modelData.id === "spatial" && root.uiWallpaper === "goldengate")
                                                    anchors.top: parent.top
                                                    anchors.right: parent.right
                                                    anchors.margins: 8
                                                    width: 16
                                                    height: 16
                                                    source: "dialog-ok-apply"
                                                    isMask: true
                                                    color: "#F7F9FF"
                                                }

                                                Label {
                                                    anchors.left: parent.left
                                                    anchors.right: parent.right
                                                    anchors.bottom: parent.bottom
                                                    anchors.margins: 8
                                                    text: modelData.name
                                                    elide: Text.ElideRight
                                                    font.family: "Inter"
                                                    font.pixelSize: 12
                                                    font.weight: (root.uiWallpaper === modelData.id || (modelData.id === "spatial" && root.uiWallpaper === "goldengate")) ? Font.Bold : Font.Medium
                                                    color: "#F7F9FF"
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
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Mica Theme, Liquid Glass & Accessibility"; font.family: "sans-serif" }
                                    StatusPill { text: controlBackend.uiStatus.glass_backend || "stock-blur-fallback"; badgeColor: Kirigami.Theme.highlightColor }
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing

                                    RowLayout {
                                        spacing: Kirigami.Units.smallSpacing
                                        Label { text: "Theme Polarity:"; font.family: "Inter"; font.weight: Font.Medium }
                                        Button {
                                            text: "Kushagra Light"
                                            Accessible.name: "Select Kushagra Light theme"
                                            highlighted: root.uiMicaTheme === "light"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setMicaTheme("light")
                                        }
                                        Button {
                                            text: "Kushagra Deep"
                                            Accessible.name: "Select Kushagra Deep theme"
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
                                            Accessible.name: "Select Tinted Glass effect"
                                            highlighted: root.uiGlassTint === "tinted"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setGlassTint("tinted")
                                        }
                                        Button {
                                            text: "Clear"
                                            Accessible.name: "Select Clear Glass effect"
                                            highlighted: root.uiGlassTint === "clear"
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.setGlassTint("clear")
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing
                                    Label {
                                        text: "Glass GPU Tier:"
                                        font.family: "Inter"
                                        font.weight: Font.Medium
                                    }
                                    Button {
                                        text: "Auto"
                                        Accessible.name: "Set Glass Tier to Auto"
                                        highlighted: root.uiGlassTierMode === "auto"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setGlassTier("auto")
                                    }
                                    Button {
                                        text: "Tier 1 (Refractive)"
                                        Accessible.name: "Set Glass Tier 1 Full Refractive"
                                        highlighted: root.uiGlassTierMode === "tier1" || (root.uiGlassTierMode === "auto" && root.uiGlassTier === "tier1")
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setGlassTier("tier1")
                                    }
                                    Button {
                                        text: "Tier 2 (Balanced)"
                                        Accessible.name: "Set Glass Tier 2 Balanced Blur"
                                        highlighted: root.uiGlassTierMode === "tier2" || (root.uiGlassTierMode === "auto" && root.uiGlassTier === "tier2")
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setGlassTier("tier2")
                                    }
                                    Button {
                                        text: "Tier 3 (Opaque)"
                                        Accessible.name: "Set Glass Tier 3 Opaque Battery"
                                        highlighted: root.uiGlassTierMode === "tier3" || (root.uiGlassTierMode === "auto" && root.uiGlassTier === "tier3")
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setGlassTier("tier3")
                                    }
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: root.t("Circadian Light/Deep Schedule (07:00 Kushagra Light · 19:00 Kushagra Deep)", "सर्कैडियन लाइट/डीप शेड्यूल (07:00 लाइट · 19:00 डीप)")
                                    Accessible.name: text
                                    checked: root.uiCircadian
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setCircadianSchedule(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: root.t("Mute System & Notification Sounds (kushagra sound theme)", "सिस्टम व नोटिफिकेशन ध्वनि म्यूट करें")
                                    Accessible.name: text
                                    checked: root.uiSoundMuted
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setSoundMuted(checked)
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing
                                    Label {
                                        text: "Liquid Glass Intensity:"
                                        font.family: "sans-serif"
                                        font.weight: Font.Medium
                                    }
                                    Label {
                                        Layout.fillWidth: true
                                        text: (root.uiLiquidGlassLevel <= 20 ? "Ultra Clear" : (root.uiLiquidGlassLevel >= 80 ? "Tinted" : "Balanced")) + " (" + root.uiLiquidGlassLevel + "%)"
                                        font.family: "sans-serif"
                                        font.features: ({ "tnum": 1 })
                                        color: Kirigami.Theme.activeTextColor
                                    }
                                    Button {
                                        text: "Clear"
                                        Accessible.name: "Set Liquid Glass to Ultra Clear 0 percent"
                                        highlighted: root.uiLiquidGlassLevel <= 10
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setLiquidGlassLevel(0)
                                    }
                                    Button {
                                        text: "Balanced"
                                        Accessible.name: "Set Liquid Glass to Balanced 50 percent"
                                        highlighted: Math.abs(root.uiLiquidGlassLevel - 50) <= 10
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setLiquidGlassLevel(50)
                                    }
                                    Button {
                                        text: "Tinted"
                                        Accessible.name: "Set Liquid Glass to Tinted 100 percent"
                                        highlighted: root.uiLiquidGlassLevel >= 90
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setLiquidGlassLevel(100)
                                    }
                                }

                                Slider {
                                    id: ccLiquidGlassSlider
                                    Layout.fillWidth: true
                                    from: 0
                                    to: 100
                                    stepSize: 1
                                    value: root.uiLiquidGlassLevel
                                    enabled: !controlBackend.busy
                                    Accessible.name: "Liquid Glass Transparency Slider"
                                    onMoved: controlBackend.setLiquidGlassLevel(Math.round(value))
                                }

                                Rectangle { Layout.fillWidth: true; height: 1; color: root.cardBorderColor(false) }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "Reduce Transparency (disables KWin glass blur for sharp readability & battery)"
                                    Accessible.name: text
                                    checked: Boolean(controlBackend.uiStatus.reduce_transparency)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setReduceTransparency(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "Increase Contrast 1px (Breeze high-contrast palette, opaque surfaces & 1px borders)"
                                    Accessible.name: text
                                    checked: Boolean(controlBackend.uiStatus.high_contrast)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setHighContrast(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "Low-RAM Survival Mode (disables Baloo indexing, blur, halves animations)"
                                    Accessible.name: text
                                    checked: Boolean(controlBackend.uiStatus.low_ram_mode)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setLowRamMode(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "KWin Zoom Magnifier (Meta+= / Meta+- / Meta+0)"
                                    Accessible.name: text
                                    checked: Boolean(controlBackend.uiStatus.magnifier_enabled)
                                    enabled: !controlBackend.busy
                                    onToggled: controlBackend.setMagnifier(checked)
                                }

                                Switch {
                                    Layout.fillWidth: true
                                    text: "AT-SPI2 Screen Reader (Orca + speech-dispatcher, Meta+Alt+S)"
                                    Accessible.name: text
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
                }
                }

                // =============================================================
                // PAGE 2: K-AI Engine, Tuning & Benchmark (Async)
                // =============================================================
                AsyncPageLoader {
                    pageIndex: 2
                    sourceComponent: Component {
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
                                valueColor: (controlBackend.kaiStatus.rss_mb || 0) === 0 ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.activeTextColor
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

                                Kirigami.Heading { level: 4; text: "Lazy K-AI Supervisor & Model Controls"; font.family: "sans-serif" }

                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    font.family: "sans-serif"
                                    font.pixelSize: 12
                                    font.features: ({ "tnum": 1 }) // Tabular figures (tnum)
                                    text: "Recommended Model: " + (controlBackend.kaiStatus.recommended_model || "Cloud API")
                                          + "  |  Installed: "
                                          + ((controlBackend.kaiStatus.available_models && controlBackend.kaiStatus.available_models.length > 0)
                                             ? controlBackend.kaiStatus.available_models.length + " GGUF"
                                             : "0 (place GGUF in " + (controlBackend.kaiStatus.models_dir || "~/.local/share/k-ai/models") + ")")
                                          + "  |  Loaded: " + (controlBackend.kaiStatus.loaded_model || "None (0 MB idle)")
                                          + "  |  Cloud Key: " + (controlBackend.kaiStatus.cloud_configured ? controlBackend.kaiStatus.cloud_provider : "Not set")
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: "Unload Local Model (0 MB)"
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.unloadKaiModel()
                                    }
                                    Button {
                                        text: "Run Synthetic AI Benchmark"
                                        Accessible.name: text
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.runAiBenchmark(true)
                                    }
                                    Button {
                                        text: "Run Live Benchmark"
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.runAiBenchmark(false)
                                    }
                                    Button {
                                        text: "Open Ai साथी"
                                        Accessible.name: text
                                        onClicked: controlBackend.launchKaiDrawer()
                                    }
                                    Button {
                                        text: "Refresh"
                                        Accessible.name: "Refresh K-AI engine status"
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
                                    font.family: "sans-serif"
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
                                        Accessible.name: "AI and Voice Benchmark Output"
                                        placeholderText: "No benchmark run yet — click Run Synthetic AI Benchmark or Run Live Benchmark."
                                        text: controlBackend.kaiBenchOutput
                                    }
                                }
                            }
                        }
                    }
                }
                }
                }

                // =============================================================
                // PAGE 3: Install Apps & Flathub (Bazaar) (Async)
                // =============================================================
                AsyncPageLoader {
                    pageIndex: 3
                    sourceComponent: Component {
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
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Bazaar App Store & Flathub Remotes"; font.family: "sans-serif" }
                                    StatusPill {
                                        text: controlBackend.flathubStatus.unfiltered ? "Unfiltered Flathub" : "Verified Subset Active"
                                        badgeColor: controlBackend.flathubStatus.unfiltered ? Kirigami.Theme.neutralTextColor : Kirigami.Theme.positiveTextColor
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
                                    font.family: "sans-serif"
                                    font.pixelSize: 12
                                    color: Kirigami.Theme.textColor
                                opacity: 0.78
                                    text: "Kushagra OS defaults to Verified Flathub curation in Bazaar (io.github.kolunmi.Bazaar). Unfilter only if you need community-packaged apps such as Steam or older tools."
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: "Launch Bazaar Store"
                                        Accessible.name: text
                                        icon.name: "system-software-install"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.launchBazaar()
                                    }
                                    Button {
                                        text: controlBackend.flathubStatus.unfiltered ? "Restore Verified-Only Flathub" : "Enable Unfiltered Flathub (Polkit)"
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.toggleUnfilteredFlathub()
                                    }
                                    Button {
                                        text: "Refresh"
                                        Accessible.name: "Refresh Bazaar and Flathub status"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getFlathubStatus()
                                    }
                                }
                            }
                        }
                    }
                }
                }
                }

                // =============================================================
                // PAGE 4: Phone Mirror & In-Memory OTP (Async)
                // =============================================================
                AsyncPageLoader {
                    pageIndex: 4
                    sourceComponent: Component {
                        ScrollView {
                            id: sv4
                            implicitWidth: Kirigami.Units.gridUnit * 24
                            contentWidth: availableWidth
                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                            clip: true

                            ColumnLayout {
                                id: contPageCol
                                width: sv4.availableWidth
                                spacing: Kirigami.Units.largeSpacing
                                property bool showPairQr: false

                        Item { implicitHeight: Kirigami.Units.smallSpacing }

                        // Card 1: Paired Android Devices & Quick File Share
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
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
                                    Kirigami.Heading {
                                        Layout.fillWidth: true
                                        level: 4
                                        text: root.t("Android Continuity & Devices", "Android निरंतरता व डिवाइस")
                                        font.family: "sans-serif"
                                    }
                                    StatusPill {
                                        text: (controlBackend.continuityStatus.pause_continuity
                                            ? root.t("Paused", "रोका गया")
                                            : (root.t("OTP: ", "OTP: ") + (controlBackend.continuityStatus.otp_watch_status || "unknown")))
                                        badgeColor: controlBackend.continuityStatus.pause_continuity
                                            ? Kirigami.Theme.neutralTextColor
                                            : (controlBackend.continuityStatus.otp_watch_status === "active"
                                                ? Kirigami.Theme.positiveTextColor
                                                : Kirigami.Theme.neutralTextColor)
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    MetricBox {
                                        label: root.t("Paired Phones", "जुड़े फ़ोन")
                                        value: String(controlBackend.continuityStatus.paired_count || 0) + " (" + String(controlBackend.continuityStatus.reachable_count || 0) + " online)"
                                    }
                                    MetricBox {
                                        label: root.t("scrcpy Mirror", "स्क्रीन मिरर")
                                        value: controlBackend.continuityStatus.scrcpy_installed ? root.t("Ready", "तैयार") : root.t("Not Installed", "इंस्टॉल नहीं")
                                    }
                                    MetricBox {
                                        label: root.t("ADB Devices", "ADB डिवाइस")
                                        value: String(controlBackend.continuityStatus.adb_connected || 0)
                                    }
                                    MetricBox {
                                        label: root.t("OTP Bridge", "OTP ब्रिज")
                                        value: controlBackend.continuityStatus.otp_watch_status || "unknown"
                                    }
                                }

                                // Paired Device Cards
                                Repeater {
                                    model: controlBackend.continuityStatus.devices || []
                                    delegate: Rectangle {
                                        id: pairedDevRow
                                        required property var modelData
                                        Layout.fillWidth: true
                                        implicitHeight: devRowLayout.implicitHeight + Kirigami.Units.mediumSpacing * 2
                                        radius: Kirigami.Units.smallSpacing * 1.5
                                        color: Kirigami.Theme.backgroundColor
                                        border.width: 1
                                        border.color: root.cardBorderColor(Boolean(modelData.reachable))

                                        RowLayout {
                                            id: devRowLayout
                                            anchors.fill: parent
                                            anchors.margins: Kirigami.Units.mediumSpacing
                                            spacing: Kirigami.Units.mediumSpacing

                                            Kirigami.Icon {
                                                source: "smartphone"
                                                fallback: "phone"
                                                Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                                                Layout.preferredHeight: Kirigami.Units.iconSizes.medium
                                            }

                                            ColumnLayout {
                                                Layout.fillWidth: true
                                                spacing: 2

                                                Label {
                                                    Layout.fillWidth: true
                                                    text: String(modelData.name || modelData.id || "Android Device")
                                                    font.family: "sans-serif"
                                                    font.weight: Font.DemiBold
                                                    font.pixelSize: 13
                                                    elide: Text.ElideRight
                                                }

                                                RowLayout {
                                                    spacing: Kirigami.Units.smallSpacing
                                                    Label {
                                                        text: Boolean(modelData.reachable)
                                                            ? root.t("Connected · Nearby", "कनेक्टेड · पास उपलब्ध")
                                                            : root.t("Paired · Offline", "पेयर्ड · ऑफ़लाइन")
                                                        color: Boolean(modelData.reachable)
                                                            ? Kirigami.Theme.positiveTextColor
                                                            : Kirigami.Theme.textColor
                                                        opacity: Boolean(modelData.reachable) ? 1.0 : 0.70
                                                        font.family: "sans-serif"
                                                        font.pixelSize: 11
                                                    }
                                                    Label {
                                                        visible: Number(modelData.battery_pct ?? -1) >= 0
                                                        text: "· " + root.t("Battery ", "बैटरी ") + String(modelData.battery_pct) + "%" + (Boolean(modelData.charging) ? root.t(" (Charging)", " (चार्ज)") : "")
                                                        font.family: "sans-serif"
                                                        font.pixelSize: 11
                                                        font.features: ({ "tnum": 1 })
                                                    }
                                                }
                                            }

                                            Button {
                                                text: root.t("Send File", "फ़ाइल भेजें")
                                                Accessible.name: root.t("Send file to " + String(modelData.name || "phone"), "फ़ोन पर फ़ाइल भेजें")
                                                icon.name: "document-send"
                                                enabled: !controlBackend.busy && Boolean(modelData.reachable)
                                                onClicked: controlBackend.sendFileToPhone(String(modelData.id || ""), "")
                                            }
                                            Button {
                                                text: root.t("Ring", "रिंग करें")
                                                Accessible.name: text
                                                enabled: !controlBackend.busy && Boolean(modelData.reachable)
                                                onClicked: controlBackend.ringPhoneDevice(String(modelData.id || ""))
                                            }
                                            Button {
                                                flat: true
                                                text: root.t("Unpair", "हटाएँ")
                                                Accessible.name: text
                                                enabled: !controlBackend.busy
                                                onClicked: controlBackend.unpairPhoneDevice(String(modelData.id || ""))
                                            }
                                        }
                                    }
                                }

                                NoticeBanner {
                                    visible: (controlBackend.continuityStatus.devices || []).length === 0
                                    title: root.t("No Phone Paired Yet", "अभी कोई फ़ोन पेयर नहीं है")
                                    body: root.t(
                                        "Use 'Pair Phone (1-Click / QR)' below after opening KDE Connect on your Android phone on the same Wi-Fi network.",
                                        "समान Wi-Fi नेटवर्क पर अपने Android फ़ोन में KDE Connect खोलकर नीचे 'Pair Phone (1-Click / QR)' का उपयोग करें।"
                                    )
                                    toneColor: Kirigami.Theme.highlightColor
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: root.t("1-Click Pair Phone", "1-क्लिक फ़ोन पेयर")
                                        Accessible.name: text
                                        icon.name: "list-add"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: {
                                            contPageCol.showPairQr = true;
                                            controlBackend.scanNearbyPhones();
                                        }
                                    }
                                    Button {
                                        text: contPageCol.showPairQr ? root.t("Hide QR Code", "QR कोड छिपाएँ") : root.t("Show QR Code", "QR कोड दिखाएँ")
                                        Accessible.name: text
                                        onClicked: contPageCol.showPairQr = !contPageCol.showPairQr
                                    }
                                    Button {
                                        text: root.t("Launch Phone Mirror", "फ़ोन मिरर खोलें")
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.launchPhoneMirror()
                                    }
                                    Button {
                                        text: root.t("Refresh", "रिफ़्रेश")
                                        Accessible.name: "Refresh phone continuity and OTP status"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getContinuityStatus()
                                    }
                                }
                            }
                        }

                        // Card 2: 1-Click Pair Discovery & Scannable QR Flow
                        Rectangle {
                            visible: contPageCol.showPairQr || (controlBackend.continuityStatus.nearby_unpaired || []).length > 0
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            implicitHeight: pairCardCol.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(true)

                            ColumnLayout {
                                id: pairCardCol
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                RowLayout {
                                    Layout.fillWidth: true
                                    Kirigami.Heading {
                                        Layout.fillWidth: true
                                        level: 4
                                        text: root.t("1-Click Phone Pairing & QR Code", "1-क्लिक फ़ोन पेयरिंग व QR कोड")
                                        font.family: "sans-serif"
                                    }
                                    Button {
                                        text: root.t("Scan Nearby", "पास स्कैन करें")
                                        Accessible.name: text
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.scanNearbyPhones()
                                    }
                                }

                                Repeater {
                                    model: controlBackend.continuityStatus.nearby_unpaired || []
                                    delegate: RowLayout {
                                        required property var modelData
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.mediumSpacing

                                        Kirigami.Icon {
                                            source: "smartphone"
                                            Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                                            Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
                                        }
                                        Label {
                                            Layout.fillWidth: true
                                            text: String(modelData.name || modelData.id) + root.t(" · Ready to Pair", " · पेयरिंग के लिए तैयार")
                                            font.family: "sans-serif"
                                            font.pixelSize: 12
                                        }
                                        Button {
                                            text: root.t("Pair Now", "अभी पेयर करें")
                                            Accessible.name: text
                                            highlighted: true
                                            enabled: !controlBackend.busy
                                            onClicked: controlBackend.pairPhoneDevice(String(modelData.id || ""))
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.largeSpacing

                                    Rectangle {
                                        Layout.preferredWidth: 148
                                        Layout.preferredHeight: 148
                                        radius: Kirigami.Units.smallSpacing
                                        color: Kirigami.Theme.backgroundColor
                                        border.width: 1
                                        border.color: root.cardBorderColor(false)

                                        Image {
                                            anchors.fill: parent
                                            anchors.margins: 8
                                            source: controlBackend.continuityStatus.qr_data_uri || ""
                                            fillMode: Image.PreserveAspectFit
                                            smooth: false
                                            visible: (controlBackend.continuityStatus.qr_data_uri || "").length > 0
                                        }

                                        Label {
                                            anchors.centerIn: parent
                                            visible: (controlBackend.continuityStatus.qr_data_uri || "").length === 0
                                            text: "QR Preview"
                                            font.family: "sans-serif"
                                            font.pixelSize: 11
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: Kirigami.Units.smallSpacing

                                        Label {
                                            Layout.fillWidth: true
                                            wrapMode: Text.WordWrap
                                            font.family: "sans-serif"
                                            font.pixelSize: 12
                                            text: root.t(
                                                "1. Install KDE Connect on your Android phone and connect to the same Wi-Fi.\n2. Scan this QR or tap your PC name in the phone app.\n3. Allow Notification Access on Android for instant Top HUD OTP pills.",
                                                "1. अपने Android फ़ोन में KDE Connect इंस्टॉल कर उसी Wi-Fi से जुड़ें।\n2. यह QR स्कैन करें या फ़ोन ऐप में PC का नाम चुनें।\n3. टॉप HUD OTP पिल के लिए Notification Access की अनुमति दें।"
                                            )
                                        }

                                        Label {
                                            Layout.fillWidth: true
                                            wrapMode: Text.WrapAnywhere
                                            font.family: "monospace"
                                            font.pixelSize: 10
                                            opacity: 0.78
                                            text: controlBackend.continuityStatus.qr_uri || "kdeconnect://pair"
                                        }

                                        Button {
                                            text: root.t("Open KDE Connect App", "KDE Connect ऐप खोलें")
                                            Accessible.name: text
                                            onClicked: controlBackend.pairPhoneDevice("")
                                        }
                                    }
                                }
                            }
                        }

                        // Card 3: Privacy Toggles & OTP Guard
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.largeSpacing
                            Layout.rightMargin: Kirigami.Units.largeSpacing
                            Layout.bottomMargin: Kirigami.Units.largeSpacing
                            implicitHeight: privCol.implicitHeight + Kirigami.Units.largeSpacing * 2
                            radius: Kirigami.Units.smallSpacing * 2
                            color: Kirigami.Theme.alternateBackgroundColor
                            border.width: 1
                            border.color: root.cardBorderColor(false)

                            ColumnLayout {
                                id: privCol
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.largeSpacing
                                spacing: Kirigami.Units.mediumSpacing

                                Kirigami.Heading {
                                    Layout.fillWidth: true
                                    level: 4
                                    text: root.t("OTP & Clipboard Privacy Controls", "OTP व क्लिपबोर्ड गोपनीयता नियंत्रण")
                                    font.family: "sans-serif"
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        text: root.t("Auto-Copy OTPs to Wayland Clipboard (RAM only)", "OTP अपने-आप Wayland क्लिपबोर्ड में कॉपी करें (केवल RAM)")
                                    }
                                    Switch {
                                        Accessible.name: root.t("Auto-Copy OTPs to Wayland Clipboard", "OTP ऑटो-कॉपी")
                                        checked: Boolean(controlBackend.continuityStatus.auto_copy_otp)
                                        enabled: !controlBackend.busy
                                        onToggled: controlBackend.setContinuityPref("auto_copy_otp", checked)
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        text: root.t("Auto-Clear OTP from Clipboard (60s)", "60 सेकंड में क्लिपबोर्ड से OTP स्वतः साफ़ करें")
                                    }
                                    Switch {
                                        Accessible.name: root.t("Auto-Clear OTP from Clipboard (60s)", "60 सेकंड में OTP साफ़ करें")
                                        checked: Number(controlBackend.continuityStatus.auto_clear_otp_seconds ?? 60) > 0
                                        enabled: !controlBackend.busy
                                        onToggled: controlBackend.setContinuityPref("auto_clear_otp_seconds", checked ? 60 : 0)
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        text: root.t("Clipboard Sync across Paired Devices (Opt-In)", "पेयर्ड डिवाइस पर क्लिपबोर्ड सिंक (वैकल्पिक)")
                                    }
                                    Switch {
                                        Accessible.name: root.t("Clipboard Sync across Paired Devices", "क्लिपबोर्ड सिंक")
                                        checked: Boolean(controlBackend.continuityStatus.clipboard_sync)
                                        enabled: !controlBackend.busy
                                        onToggled: controlBackend.setContinuityPref("clipboard_sync", checked)
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.mediumSpacing
                                    Label {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        font.family: "sans-serif"
                                        font.pixelSize: 12
                                        text: root.t("Pause Continuity (Suppress OTP Pills & Auto-Copy)", "निरंतरता रोकें (OTP पिल व ऑटो-कॉपी रोकें)")
                                    }
                                    Switch {
                                        Accessible.name: root.t("Pause Continuity", "निरंतरता रोकें")
                                        checked: Boolean(controlBackend.continuityStatus.pause_continuity)
                                        enabled: !controlBackend.busy
                                        onToggled: controlBackend.setContinuityPref("pause_continuity", checked)
                                    }
                                }

                                NoticeBanner {
                                    title: root.t("Zero-Disk-Logging OTP Privacy Rule", "ज़ीरो-डिस्क-लॉगिंग OTP गोपनीयता नियम")
                                    body: controlBackend.continuityStatus.privacy_rule || "kushagra-otp-watch runs strictly in-memory with zero disk logging."
                                    toneColor: Kirigami.Theme.positiveTextColor
                                }

                                NoticeBanner {
                                    title: root.t("Indian Banking & Developer Options Advisory", "भारतीय बैंकिंग व डेवलपर विकल्प सलाह")
                                    body: controlBackend.continuityStatus.banking_advisory || "Disable Android Developer Options before opening Indian banking or UPI apps."
                                    toneColor: Kirigami.Theme.neutralTextColor
                                }

                                Flow {
                                    Layout.fillWidth: true
                                    spacing: Kirigami.Units.smallSpacing

                                    Button {
                                        text: controlBackend.continuityStatus.otp_watch_status === "active"
                                            ? root.t("Stop OTP Watcher", "OTP वॉचर बंद करें")
                                            : root.t("Start OTP Watcher", "OTP वॉचर चालू करें")
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.toggleOtpWatch(controlBackend.continuityStatus.otp_watch_status !== "active")
                                    }
                                    Button {
                                        text: root.t("Clear Active OTP Clipboard", "सक्रिय OTP क्लिपबोर्ड साफ़ करें")
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.clearOtpClipboardNow()
                                    }
                                }
                            }
                        }
                    }
                }
                }
                }

                // =============================================================
                // PAGE 5: India DPI & TallyPrime (Async)
                // =============================================================
                AsyncPageLoader {
                    pageIndex: 5
                    sourceComponent: Component {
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
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Zero-Friction India DPI (DSC) & TallyPrime 7.2"; font.family: "sans-serif" }
                                    StatusPill {
                                        text: (controlBackend.dpiStatus.overall_status || "check").toUpperCase()
                                        badgeColor: controlBackend.dpiStatus.overall_status === "healthy" ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.neutralTextColor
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
                                        Accessible.name: text
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.runDpiDoctor()
                                    }
                                    Button {
                                        text: "Setup PKCS#11 Bridge"
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.setupIndiaDpi()
                                    }
                                    Button {
                                        text: "Launch TallyPrime Bottles Setup"
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.launchTallySetup()
                                    }
                                    Button {
                                        text: "Refresh"
                                        Accessible.name: "Refresh India DPI and Tally status"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getDpiStatus()
                                    }
                                }
                            }
                        }
                    }
                }
                }
                }

                // =============================================================
                // PAGE 6: Podman, Distrobox & Toolbox Compat (Async)
                // =============================================================
                AsyncPageLoader {
                    pageIndex: 6
                    sourceComponent: Component {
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
                                    Kirigami.Heading { Layout.fillWidth: true; level: 4; text: "Podman, Distrobox & Toolbox Compatibility"; font.family: "sans-serif" }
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
                                        Accessible.name: text
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.testPodmanCompat()
                                    }
                                    Button {
                                        text: "Refresh Lists"
                                        Accessible.name: "Refresh Toolbox and Distrobox container lists"
                                        icon.name: "view-refresh"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.getContainerStatus()
                                    }
                                }

                                Label { text: "Toolbox & Distrobox Output:"; font.family: "sans-serif"; font.weight: Font.Bold }

                                ScrollView {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: Kirigami.Units.gridUnit * 12
                                    clip: true

                                    TextArea {
                                        readOnly: true
                                        wrapMode: TextArea.Wrap
                                        font.family: "monospace"
                                        font.pixelSize: 12
                                        Accessible.name: "Toolbox and Distrobox container output"
                                        text: "=== Toolbox ===\n" + (controlBackend.containerStatus.toolbox_output || "(none)")
                                              + "\n\n=== Distrobox ===\n" + (controlBackend.containerStatus.distrobox_output || "(none)")
                                    }
                                }
                            }
                        }
                    }
                }
                }
                }

                // =============================================================
                // PAGE 7: System Update (bootc), Health Check & Reboot Windows (Async)
                // =============================================================
                AsyncPageLoader {
                    pageIndex: 7
                    sourceComponent: Component {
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
                                valueColor: Kirigami.Theme.positiveTextColor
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

                                Kirigami.Heading { level: 4; text: "Immutable bootc Image, Health Check & Dual-Boot"; font.family: "sans-serif" }

                                Label {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    font.family: "sans-serif"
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
                                        Accessible.name: "Run Kushagra OS System Health Check"
                                        highlighted: true
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.runHealthCheck()
                                    }
                                    Button {
                                        text: "Check bootc Updates"
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.checkSystemUpdate()
                                    }
                                    Button {
                                        text: "Windows Dry-Run"
                                        Accessible.name: "Test Windows BootNext reboot dry-run"
                                        enabled: !controlBackend.busy
                                        onClicked: controlBackend.rebootToWindows(false)
                                    }
                                    Button {
                                        text: "Reboot to Windows..."
                                        Accessible.name: text
                                        enabled: !controlBackend.busy
                                        onClicked: windowsRebootDialog.open()
                                    }
                                    Button {
                                        text: "Refresh"
                                        Accessible.name: "Refresh bootc and health status"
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
                                        font.family: "sans-serif"
                                        font.weight: Font.Bold
                                    }
                                    StatusPill {
                                        text: controlBackend.healthSummary
                                        badgeColor: controlBackend.healthFailCount > 0 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.positiveTextColor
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
                                        Accessible.name: "Live kushagra-health-check output"
                                        placeholderText: "No health check output recorded yet — click Run Health Check."
                                        text: controlBackend.healthLog
                                    }
                                }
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
                visible: height > 1
                clip: true
                implicitHeight: root.showOutputDrawer ? Kirigami.Units.gridUnit * 10 : 0
                Behavior on implicitHeight {
                    enabled: !KushagraMotion.reducedMotion
                    SpringAnimation {
                        spring: KushagraMotion.tactileMorphSpring
                        damping: KushagraMotion.tactileMorphDamping
                        epsilon: KushagraMotion.pixelEpsilon
                    }
                }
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
                            text: root.t("Latest Command Output", "नवीनतम कमांड आउटपुट")
                            font.family: "sans-serif"
                            font.weight: Font.Bold
                            font.pixelSize: 12
                        }
                        Button {
                            flat: true
                            text: root.t("Close", "बंद करें")
                            Accessible.name: root.t("Close command log", "कमांड लॉग बंद करें")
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
                            Accessible.name: root.t("Latest command output log", "नवीनतम कमांड आउटपुट लॉग")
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
