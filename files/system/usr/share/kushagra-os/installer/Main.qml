import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../ui"

Window {
    id: root
    visible: false
    flags: Qt.Window
    color: KushagraTokens.deepViewBg
    title: "Kushagra OS Installer"

    onClosing: function(close) {
        if (!isPreviewMode && !installerBackend.launchingDesktop) {
            close.accepted = false
        }
    }

    property int currentStep: 0 // 0=Welcome, 1=Storage, 2=Confirm, 3=Progress
    property string uiLang: "en_IN" // "en_IN" | "hi_IN"
    property bool isHindi: uiLang === "hi_IN"
    property var selectedTarget: null
    property bool confirmChecked: false
    property bool sealedBootEnabled: false
    property bool logsExpanded: false

    readonly property color accentIndigo: KushagraTokens.deepAccent
    readonly property color accentSaffron: KushagraTokens.deepBronze

    palette.windowText: KushagraTokens.deepMicaText
    palette.text: KushagraTokens.deepMicaText
    palette.buttonText: KushagraTokens.deepMicaText
    palette.button: KushagraTokens.deepButtonBg

    component AsyncStepLoader: Loader {
        property int stepIndex: 1
        property bool everActivated: false
        Layout.fillWidth: true
        Layout.fillHeight: true
        asynchronous: true
        active: everActivated
        Component.onCompleted: if (root.currentStep === stepIndex) everActivated = true
        Connections {
            target: root
            function onCurrentStepChanged() {
                if (!everActivated && root.currentStep === stepIndex) {
                    everActivated = true
                }
            }
        }
    }

    component GlassButton: Button {
        id: btn
        Accessible.name: btn.text
        implicitWidth: Math.max(64, btnLabel.implicitWidth + leftPadding + rightPadding)
        implicitHeight: 40
        leftPadding: KushagraTokens.space4
        rightPadding: KushagraTokens.space4
        topPadding: KushagraTokens.space2
        bottomPadding: KushagraTokens.space2
        font.family: "Inter"
        font.pixelSize: 13
        font.weight: btn.highlighted ? Font.Bold : Font.Medium
        opacity: btn.enabled ? 1.0 : 0.45

        background: Rectangle {
            radius: KushagraTokens.radiusSm
            color: btn.highlighted
                   ? (btn.down ? KushagraTokens.deepAccentPressed : (btn.hovered ? KushagraTokens.deepAccentHover : KushagraTokens.deepAccent))
                   : (btn.down ? "#2B3A55" : (btn.hovered ? "#28FFFFFF" : "#18FFFFFF"))
            border.color: btn.highlighted ? KushagraTokens.deepAccentSoft : "#38FFFFFF"
            border.width: btn.highlighted ? 1.5 : 1
        }

        contentItem: Text {
            id: btnLabel
            text: btn.text
            font: btn.font
            color: btn.enabled ? "#FFFFFF" : KushagraTokens.deepSecondaryText
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
    }

    component GlassCheckBox: CheckBox {
        id: cb
        Accessible.name: cb.text
        spacing: KushagraTokens.space3
        font.family: "Inter"
        font.pixelSize: 13

        indicator: Rectangle {
            implicitWidth: 22
            implicitHeight: 22
            x: cb.leftPadding
            y: parent.height / 2 - height / 2
            radius: 6
            color: cb.checked ? KushagraTokens.deepAccent : KushagraTokens.deepButtonBg
            border.color: cb.checked ? KushagraTokens.deepAccent : (cb.hovered ? KushagraTokens.deepAccent : "#64748B")
            border.width: 2

            Kirigami.Icon {
                anchors.centerIn: parent
                visible: cb.checked
                width: 14
                height: 14
                source: "dialog-ok-apply"
                isMask: true
                color: "#FFFFFF"
            }
        }

        contentItem: Text {
            text: cb.text
            font: cb.font
            color: KushagraTokens.deepMicaText
            wrapMode: Text.WordWrap
            verticalAlignment: Text.AlignVCenter
            leftPadding: cb.indicator.width + cb.spacing
        }
    }

    Connections {
        target: installerBackend
        function onRecommendedTargetIdChanged() {
            root.pickRecommendedTarget()
        }
        function onDisksChanged() {
            root.pickRecommendedTarget()
        }
        function onInstallErrorChanged() {
            if (installerBackend.installError.length > 0) {
                root.logsExpanded = true
            }
        }
    }

    function pickRecommendedTarget() {
        var recId = installerBackend.recommendedTargetId
        if (!recId) {
            root.selectedTarget = null
            return
        }
        var ds = installerBackend.disks
        for (var i = 0; i < ds.length; i++) {
            var segs = ds[i].segments || []
            for (var j = 0; j < segs.length; j++) {
                if (segs[j].id === recId && segs[j].selectable) {
                    root.selectedTarget = segs[j]
                    return
                }
            }
        }
        root.selectedTarget = null
    }

    function segmentColor(seg) {
        if (seg.isEsp) return "#38BDF8"
        if (seg.isWindows) return "#6366F1"
        if (seg.isLive) return "#EF4444"
        if (seg.kind === "unallocated" && seg.selectable) return "#22C55E"
        if (seg.selectable) return "#F59E0B"
        return "#475569"
    }

    // Ambient dark-glass backdrop matching Kushagra Deep tokens
    Item {
        anchors.fill: parent
        Rectangle {
            anchors.fill: parent
            z: -2
            gradient: Gradient {
                GradientStop { position: 0.0; color: KushagraTokens.deepViewBg }
                GradientStop { position: 0.55; color: KushagraTokens.deepMicaWindowBg }
                GradientStop { position: 1.0; color: KushagraTokens.deepHeaderBg }
            }
        }
        Rectangle {
            width: 580; height: 580; radius: 290
            x: -160; y: -180
            color: Qt.rgba(KushagraTokens.deepAccent.r, KushagraTokens.deepAccent.g, KushagraTokens.deepAccent.b, 0.12)
        }
        Rectangle {
            width: 540; height: 540; radius: 270
            x: parent.width - 360; y: parent.height - 340
            color: Qt.rgba(KushagraTokens.deepBronze.r, KushagraTokens.deepBronze.g, KushagraTokens.deepBronze.b, 0.09)
        }
    }

    Item {
        id: glassCard
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 980)
        height: Math.min(parent.height - 48, 720)

        Rectangle {
            anchors.fill: parent
            z: -1
            radius: KushagraTokens.radiusCard
            color: Qt.rgba(KushagraTokens.deepChromeGlassBg.r, KushagraTokens.deepChromeGlassBg.g, KushagraTokens.deepChromeGlassBg.b, 0.88)
            border.color: KushagraTokens.hairlineColor(true)
            border.width: 1
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: KushagraTokens.space6
            spacing: KushagraTokens.space3

            // Top Header
            RowLayout {
                Layout.fillWidth: true
                spacing: 14

                Image {
                    source: kushagraLogoUrl
                    Layout.preferredWidth: 42
                    Layout.preferredHeight: 42
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                }

                ColumnLayout {
                    spacing: 2
                    Text {
                        text: "KUSHAGRA OS · K-INSTALLER"
                        color: "#FFFFFF"
                        font.pixelSize: 18
                        font.weight: Font.Bold
                        font.letterSpacing: 1.6
                    }
                    Text {
                        text: isHindi ? "स्टेज 1 इंस्टॉलर · ऑफ़लाइन bootc + Btrfs + UEFI ड्यूल-बूट सुरक्षित" : "STAGE 1 OEM INSTALLER · OFFLINE BOOTC + BTRFS + UEFI"
                        color: "#94A3B8"
                        font.pixelSize: 11
                        font.letterSpacing: 1.1
                    }
                }

                Item { Layout.fillWidth: true }

                Row {
                    spacing: 6
                    GlassButton {
                        implicitHeight: 34
                        text: "EN"
                        highlighted: root.uiLang === "en_IN"
                        onClicked: root.uiLang = "en_IN"
                    }
                    GlassButton {
                        implicitHeight: 34
                        text: "हिन्दी"
                        highlighted: root.uiLang === "hi_IN"
                        onClicked: root.uiLang = "hi_IN"
                    }
                }

                Row {
                    spacing: KushagraTokens.space2
                    Repeater {
                        model: 4
                        Rectangle {
                            width: index === root.currentStep ? 28 : 10
                            height: 8
                            radius: 4
                            color: index === root.currentStep ? root.accentIndigo : (index < root.currentStep ? KushagraTokens.deepPositive : "#33FFFFFF")
                            Behavior on width {
                                enabled: !KushagraMotion.reducedMotion
                                SpringAnimation {
                                    spring: KushagraMotion.snappyMicroSpring
                                    damping: KushagraMotion.snappyMicroDamping
                                    epsilon: KushagraMotion.pixelEpsilon
                                }
                            }
                        }
                    }
                }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: "#1FFFFFFF" }

            // Dynamic Views
            StackLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: root.currentStep

                // =============================================================
                // SCREEN 0: LiveCD Welcome (Install vs Try Live Desktop)
                // =============================================================
                ScrollView {
                    id: welcomeScroll
                    objectName: "welcomeScroll"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    contentWidth: availableWidth
                    ScrollBar.vertical.policy: ScrollBar.AsNeeded

                    ColumnLayout {
                        width: Math.max(200, welcomeScroll.availableWidth)
                        height: Math.max(welcomeScroll.availableHeight, implicitHeight)
                        spacing: 14

                        Text {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: isHindi ? "कुशाग्र ओएस (Live Environment)" : "Welcome to Kushagra OS"
                            color: "#FFFFFF"; font.pixelSize: 28; font.weight: Font.Bold
                        }
                        Text {
                            text: isHindi
                                  ? "आप अभी लाइव USB से चल रहे हैं। हार्ड ड्राइव पर सुरक्षित ऑफ़लाइन bootc इंस्टॉल शुरू करें, या पहले लाइव डेस्कटॉप आज़माएं।"
                                  : "You are running the live USB environment. Deploy Kushagra OS offline via bootc safely alongside Windows, or explore the desktop first."
                            color: "#CBD5E1"; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true
                        }

                        // Non-blocking Legacy RAM Advisory (< ~7.2 GiB / under 8 GB baseline)
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.max(40, legacyBanner0Lbl.implicitHeight + 16)
                            radius: 10
                            visible: installerBackend.legacyRamAdvisory
                            color: "#33F59E0B"
                            border.color: "#F59E0B"
                            Text {
                                id: legacyBanner0Lbl
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 12
                                wrapMode: Text.WordWrap
                                color: "#FDE68A"; font.pixelSize: 12
                                text: isHindi
                                      ? ("लेगेसी हार्डवेयर सलाह (" + installerBackend.ramGib.toFixed(1) + " GiB RAM मिली): बेहतर मल्टीटास्किंग और लोकल AI के लिए 8 GB+ RAM की सलाह दी जाती है। ZRAM और लो-रैम मोड के साथ इंस्टॉलेशन पूरी तरह अनुमत है।")
                                      : ("Legacy Advisory (" + installerBackend.ramGib.toFixed(1) + " GiB RAM detected): Kushagra OS recommends 8 GB+ RAM for full multitasking & local AI. Installation remains fully allowed with ZRAM + Low-RAM optimizations.")
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.topMargin: 2
                            spacing: 20

                            // Install Card
                            Rectangle {
                                id: installCard
                                objectName: "installCard"
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: Math.max(installCardCol.implicitHeight + 40, tryLiveCardCol.implicitHeight + 40)
                                radius: KushagraTokens.radiusLg
                                color: Qt.rgba(root.accentIndigo.r, root.accentIndigo.g, root.accentIndigo.b, 0.14)
                                border.color: root.accentIndigo
                                border.width: 2

                                ColumnLayout {
                                    id: installCardCol
                                    anchors.fill: parent
                                    anchors.margins: KushagraTokens.space5
                                    spacing: KushagraTokens.space2
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: isHindi ? "सुझाया गया · चरण 1" : "RECOMMENDED · STAGE 1"; color: root.accentSaffron; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.Bold }
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: isHindi ? "Install Kushagra OS (इंस्टॉल करें)" : "Install Kushagra OS"; color: "#FFFFFF"; font.pixelSize: 24; font.weight: Font.Bold }
                                    Text {
                                        text: isHindi
                                              ? "• खाली जगह (Unallocated Space) या चुने हुए गैर-Windows पार्टीशन में इंस्टॉल करें।\n• मौजूदा Windows NTFS और EFI पार्टीशन लॉक व सुरक्षित रहते हैं।\n• इंस्टॉल के बाद रीस्टार्ट पर आपका Setup Wizard (kushagra-setup) खुलेगा।"
                                              : "• Installs into Unallocated free space or a single chosen non-Windows partition.\n• Windows NTFS, BitLocker, Live USB & EFI partitions are automatically protected.\n• Reboots straight into Kushagra Setup Wizard (kushagra-setup) to create your account."
                                        color: "#E2E8F0"; font.pixelSize: 13; lineHeight: 1.32; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                    }
                                    Item { Layout.fillHeight: true }
                                    GlassButton {
                                        objectName: "installCardBtn"
                                        text: isHindi ? "ड्राइव चयन पर जाएं →" : "Install Kushagra OS →"
                                        highlighted: true
                                        enabled: !installerBackend.launchingDesktop
                                        Layout.fillWidth: true
                                        onClicked: {
                                            root.currentStep = 1
                                            installerBackend.scanDrives()
                                        }
                                    }
                                }
                            }

                            // Try Live Card
                            Rectangle {
                                id: tryLiveCard
                                objectName: "tryLiveCard"
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: installCard.Layout.minimumHeight
                                radius: KushagraTokens.radiusLg
                                color: "#12FFFFFF"
                                border.color: "#2EFFFFFF"
                                border.width: 1

                                ColumnLayout {
                                    id: tryLiveCardCol
                                    anchors.fill: parent
                                    anchors.margins: KushagraTokens.space5
                                    spacing: KushagraTokens.space2
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: isHindi ? "लाइव टेस्टिंग" : "EXPLORE LIVE"; color: "#38BDF8"; font.pixelSize: 12; font.weight: Font.Bold }
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: isHindi ? "Try Live Desktop (डेस्कटॉप आज़माएं)" : "Try Live Desktop"; color: "#FFFFFF"; font.pixelSize: 24; font.weight: Font.Bold }
                                    Text {
                                        text: isHindi
                                              ? "• बिना हार्ड डिस्क बदले KDE Plasma 6 (Wayland), Wi-Fi, और हार्डवेयर टेस्ट करें।\n• आप बाद में डेस्कटॉप पर मौजूद 'Install Kushagra OS' आइकन से कभी भी इंस्टॉल शुरू कर सकते हैं।"
                                              : "• Test KDE Plasma 6 Wayland, Wi-Fi, Fcitx5 Hindi typing & hardware without touching your drive.\n• Launch the installer anytime using the desktop icon."
                                        color: "#CBD5E1"; font.pixelSize: 13; lineHeight: 1.32; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                    }
                                    Item { Layout.fillHeight: true }
                                    GlassButton {
                                        objectName: "tryLiveCardBtn"
                                        text: isHindi ? "लाइव डेस्कटॉप पर जाएं" : "Try Live Desktop"
                                        enabled: !installerBackend.launchingDesktop
                                        Layout.fillWidth: true
                                        onClicked: installerBackend.tryLiveDesktop()
                                    }
                                }
                            }
                        }

                        RowLayout {
                            objectName: "anacondaHintRow"
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                text: isHindi
                                      ? "नोट: यदि आप कस्टम LVM/LUKS एन्क्रिप्शन चाहते हैं, तो क्लासिक Fedora Anaconda खोलें।"
                                      : "Need custom LVM/LUKS layout? Use Classic Fedora Anaconda."
                                color: "#94A3B8"; font.pixelSize: 12
                            }
                            GlassButton {
                                text: isHindi ? "क्लासिक Anaconda खोलें (liveinst)" : "Classic Anaconda (liveinst)"
                                enabled: !installerBackend.launchingDesktop
                                onClicked: installerBackend.launchClassicAnaconda()
                            }
                        }
                    }
                }

                // =============================================================
                // SCREEN 1: Visual Drive & Partition Selector (Async Loader)
                // =============================================================
                AsyncStepLoader {
                    stepIndex: 1
                    sourceComponent: Component {
                        ColumnLayout {
                            spacing: KushagraTokens.space3

                    RowLayout {
                        Layout.fillWidth: true
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                text: isHindi ? "सुरक्षित ड्राइव और पार्टीशन चुनें" : "Select Installation Target"
                                color: "#FFFFFF"; font.pixelSize: 24; font.weight: Font.Bold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: isHindi
                                      ? "Windows NTFS, EFI और Live USB स्वचालित रूप से लॉक हैं। केवल हरे (Unallocated) या गैर-Windows स्लॉट ही चुने जा सकते हैं।"
                                      : "Windows NTFS, EFI & Live USB are locked against wipe. Pick Unallocated free space (recommended) or an eligible non-Windows partition."
                                color: "#94A3B8"; font.pixelSize: 12; wrapMode: Text.WordWrap
                            }
                        }
                        GlassButton {
                            text: installerBackend.scanning ? (isHindi ? "स्कैन..." : "Scanning...") : (isHindi ? "रीफ्रेश ड्राइव" : "Refresh Drives")
                            enabled: !installerBackend.scanning
                            onClicked: installerBackend.scanDrives()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.max(38, scanErrLabel.implicitHeight + 16)
                        radius: 10
                        visible: installerBackend.scanError.length > 0
                        color: "#33F59E0B"
                        border.color: "#F59E0B"
                        Text {
                            id: scanErrLabel
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 12
                            wrapMode: Text.WordWrap
                            color: "#FDE68A"; font.pixelSize: 12
                            text: installerBackend.scanError
                        }
                    }

                    // Non-blocking Legacy RAM Advisory (< ~7.2 GiB / under 8 GB baseline)
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.max(38, legacyBanner1Lbl.implicitHeight + 14)
                        radius: 10
                        visible: installerBackend.legacyRamAdvisory
                        color: "#33F59E0B"
                        border.color: "#F59E0B"
                        Text {
                            id: legacyBanner1Lbl
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 12
                            wrapMode: Text.WordWrap
                            color: "#FDE68A"; font.pixelSize: 12
                            text: isHindi
                                  ? ("लेगेसी हार्डवेयर सलाह (" + installerBackend.ramGib.toFixed(1) + " GiB RAM): 8 GB+ RAM अनुशंसित है; ZRAM के साथ 4 GB+ सिस्टम पर भी इंस्टॉल जारी रख सकते हैं।")
                                  : ("Legacy Advisory (" + installerBackend.ramGib.toFixed(1) + " GiB RAM): 8 GB+ RAM is recommended; you may proceed cleanly with ZRAM + Low-RAM survival tuning.")
                        }
                    }

                    ScrollView {
                        id: diskScrollView
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true

                        ColumnLayout {
                            width: Math.max(200, diskScrollView.availableWidth)
                            spacing: 14

                            Repeater {
                                model: installerBackend.disks

                                delegate: Rectangle {
                                    id: diskCard
                                    property real diskTotalBytes: Math.max(1, Number(modelData.sizeBytes || 1))
                                    Layout.fillWidth: true
                                    implicitHeight: diskCol.implicitHeight + 24
                                    radius: 14
                                    color: modelData.isLiveMedia ? "#12EF4444" : "#12FFFFFF"
                                    border.color: modelData.isLiveMedia ? "#55EF4444" : "#26FFFFFF"

                                    ColumnLayout {
                                        id: diskCol
                                        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                                        anchors.margins: 12
                                        spacing: 10

                                        RowLayout {
                                            Layout.fillWidth: true
                                            Text {
                                                Layout.fillWidth: true
                                                elide: Text.ElideRight
                                                text: (modelData.model || "Local Disk") + " · " + modelData.path + " (" + modelData.sizeLabel + ", " + (modelData.pttype || "unknown").toUpperCase() + ")"
                                                color: "#FFFFFF"; font.pixelSize: 14; font.weight: Font.Bold
                                            }
                                            Rectangle {
                                                visible: modelData.isLiveMedia
                                                radius: 6; color: "#44EF4444"; border.color: "#EF4444"
                                                implicitWidth: liveLockRow.implicitWidth + 14; implicitHeight: 24
                                                RowLayout {
                                                    id: liveLockRow
                                                    anchors.centerIn: parent
                                                    spacing: 4
                                                    Kirigami.Icon {
                                                        Layout.preferredWidth: 12
                                                        Layout.preferredHeight: 12
                                                        source: "lock"
                                                        isMask: true
                                                        color: "#FCA5A5"
                                                    }
                                                    Text { id: liveLockLbl; text: modelData.lockedReason; color: "#FCA5A5"; font.pixelSize: 11; font.weight: Font.Bold }
                                                }
                                            }
                                        }

                                        // Proportional Partition Map Bar
                                        RowLayout {
                                            Layout.fillWidth: true
                                            visible: !modelData.isLiveMedia && (modelData.segments || []).length > 0
                                            spacing: 3
                                            Repeater {
                                                model: modelData.segments || []
                                                delegate: Rectangle {
                                                    Layout.fillWidth: true
                                                    Layout.minimumWidth: 18
                                                    Layout.preferredWidth: Math.max(24, Math.min(480, Math.round(((modelData.sizeBytes || 0) / diskCard.diskTotalBytes) * 760)))
                                                    height: 16
                                                    radius: 4
                                                    color: root.segmentColor(modelData)
                                                    opacity: (root.selectedTarget && root.selectedTarget.id === modelData.id) ? 1.0 : 0.72
                                                    border.color: (root.selectedTarget && root.selectedTarget.id === modelData.id) ? "#FFFFFF" : "transparent"
                                                    border.width: 2
                                                }
                                            }
                                        }

                                        // Clickable Partition / Free-Space List Rows
                                        Repeater {
                                            model: modelData.segments || []
                                            delegate: Item {
                                                Layout.fillWidth: true
                                                height: 54
                                                property bool isSelected: root.selectedTarget !== null && root.selectedTarget.id === modelData.id

                                                Rectangle {
                                                    anchors.fill: parent
                                                    radius: 10
                                                    color: isSelected ? Qt.rgba(root.accentIndigo.r, root.accentIndigo.g, root.accentIndigo.b, 0.18) : (modelData.selectable ? "#14FFFFFF" : "#0AFFFFFF")
                                                    border.color: isSelected ? root.accentIndigo : "transparent"
                                                    border.width: isSelected ? 2 : 0
                                                }

                                                RowLayout {
                                                    anchors.fill: parent
                                                    anchors.leftMargin: 12; anchors.rightMargin: 12
                                                    spacing: 10

                                                    Rectangle {
                                                        width: 10; height: 28; radius: 5
                                                        color: root.segmentColor(modelData)
                                                    }

                                                    ColumnLayout {
                                                        spacing: 2
                                                        Layout.fillWidth: true
                                                        Text {
                                                            Layout.fillWidth: true
                                                            elide: Text.ElideRight
                                                            text: modelData.displayName + " — " + modelData.sizeLabel
                                                            color: modelData.selectable ? "#FFFFFF" : "#94A3B8"
                                                            font.pixelSize: 13; font.weight: Font.Medium
                                                        }
                                                        RowLayout {
                                                            Layout.fillWidth: true
                                                            spacing: 4
                                                            Kirigami.Icon {
                                                                visible: modelData.isLocked || modelData.recommended
                                                                Layout.preferredWidth: 11
                                                                Layout.preferredHeight: 11
                                                                source: modelData.isLocked ? "lock" : "favorite"
                                                                isMask: true
                                                                color: modelData.recommended ? "#4ADE80" : "#94A3B8"
                                                            }
                                                            Text {
                                                                Layout.fillWidth: true
                                                                elide: Text.ElideRight
                                                                text: ((modelData.isLocked || modelData.recommended) ? "" : "• ")
                                                                      + modelData.badgeText
                                                                      + (modelData.fstype && modelData.fstype !== "free" ? (" (" + modelData.fstype + ")") : "")
                                                                      + (modelData.isEsp && modelData.espFreeMib !== null && modelData.espFreeMib !== undefined ? (" · " + modelData.espFreeMib + " MiB free") : "")
                                                                color: modelData.recommended ? "#4ADE80" : (modelData.isEsp && modelData.espLowSpace ? "#FBBF24" : "#94A3B8")
                                                                font.pixelSize: 11
                                                            }
                                                        }
                                                    }

                                                    RowLayout {
                                                        visible: isSelected
                                                        spacing: 4
                                                        Kirigami.Icon {
                                                            Layout.preferredWidth: 14
                                                            Layout.preferredHeight: 14
                                                            source: "dialog-ok-apply"
                                                            isMask: true
                                                            color: root.accentIndigo
                                                        }
                                                        Text {
                                                            text: isHindi ? "चयनित" : "Selected"
                                                            color: root.accentIndigo; font.family: "Inter"; font.pixelSize: 12; font.weight: Font.Bold
                                                        }
                                                    }
                                                }

                                                MouseArea {
                                                    anchors.fill: parent
                                                    enabled: modelData.selectable
                                                    cursorShape: modelData.selectable ? Qt.PointingHandCursor : Qt.ForbiddenCursor
                                                    Accessible.role: Accessible.Button
                                                    Accessible.name: (modelData.displayName || "Partition") + " " + (modelData.sizeLabel || "") + (modelData.isLocked ? " locked" : "")
                                                    onClicked: {
                                                        root.selectedTarget = modelData
                                                        root.confirmChecked = false
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // Explicit Empty / Scanning State for Drive List
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: emptyDiskCol.implicitHeight + 32
                                visible: installerBackend.disks.length === 0
                                radius: 14
                                color: "#12FFFFFF"
                                border.color: "#26FFFFFF"

                                ColumnLayout {
                                    id: emptyDiskCol
                                    anchors.centerIn: parent
                                    width: parent.width - 48
                                    spacing: 10
                                    Text {
                                        Layout.fillWidth: true
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.WordWrap
                                        color: "#FFFFFF"
                                        font.pixelSize: 14
                                        font.weight: Font.Bold
                                        text: installerBackend.scanning
                                            ? (isHindi ? "स्टोरेज ड्राइव स्कैन किए जा रहे हैं..." : "Scanning storage drives...")
                                            : (isHindi ? "कोई उपयुक्त स्टोरेज ड्राइव नहीं मिली" : "No eligible storage drives detected")
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.WordWrap
                                        color: "#94A3B8"
                                        font.pixelSize: 12
                                        text: installerBackend.scanning
                                            ? (isHindi ? "कृपया प्रतीक्षा करें..." : "Checking internal NVMe/SATA disks and Windows partitions...")
                                            : (isHindi ? "ड्राइव दोबारा जांचने के लिए 'रीफ्रेश ड्राइव' दबाएं।" : "Ensure an internal disk is attached and click Refresh Drives.")
                                    }
                                }
                            }
                        }
                    }

                    // ESP Low Free Space Warning Banner (< 35 MiB)
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.max(46, espWarnLbl.implicitHeight + 16)
                        radius: 10
                        visible: root.selectedTarget !== null && root.selectedTarget.espLowSpace === true
                        color: "#33F59E0B"
                        border.color: "#F59E0B"
                        Text {
                            id: espWarnLbl
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 12
                            wrapMode: Text.WordWrap
                            color: "#FDE68A"; font.pixelSize: 12
                            text: root.selectedTarget
                                  ? (isHindi
                                     ? ("चेतावनी: मौजूदा EFI पार्टीशन (" + (root.selectedTarget.espPath || "") + ") में केवल " + (root.selectedTarget.espFreeMib !== null && root.selectedTarget.espFreeMib !== undefined ? root.selectedTarget.espFreeMib : "?") + " MiB खाली है (< 35 MiB)। ड्यूल-बूट बूटलोडर के लिए ~35 MiB खाली जगह ज़रूरी होती है।")
                                     : ("Warning: Preserved EFI partition (" + (root.selectedTarget.espPath || "") + ") only has " + (root.selectedTarget.espFreeMib !== null && root.selectedTarget.espFreeMib !== undefined ? root.selectedTarget.espFreeMib : "?") + " MiB free (< 35 MiB recommended). Dual-boot bootloader entries may fail if EFI runs full."))
                                  : ""
                        }
                    }
                }
                }
                }

                // =============================================================
                // SCREEN 2: Review & Explicit Confirmation (Async Loader)
                // =============================================================
                AsyncStepLoader {
                    stepIndex: 2
                    sourceComponent: Component {
                        ScrollView {
                            id: confirmScroll
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            contentWidth: availableWidth
                            ScrollBar.vertical.policy: ScrollBar.AsNeeded

                            ColumnLayout {
                                width: Math.max(200, confirmScroll.availableWidth)
                                height: Math.max(confirmScroll.availableHeight, implicitHeight)
                                spacing: KushagraTokens.space3

                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: isHindi ? "इंस्टॉलेशन सारांश व पुष्टि" : "Review & Confirm Installation"
                                    color: "#FFFFFF"; font.pixelSize: 28; font.weight: Font.Bold
                                }

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: Math.max(210, summaryCol.implicitHeight + 44)
                                    radius: 16
                                    color: "#14FFFFFF"
                                    border.color: "#2EFFFFFF"

                                    ColumnLayout {
                                        id: summaryCol
                                        anchors.fill: parent
                                        anchors.margins: 22
                                        spacing: 10

                                        Text {
                                            text: isHindi ? "लक्ष्य स्थान (Install Target):" : "Target Storage Slot:"
                                            color: "#94A3B8"; font.pixelSize: 12
                                        }
                                        Text {
                                            Layout.fillWidth: true
                                            wrapMode: Text.WordWrap
                                            text: root.selectedTarget ? (root.selectedTarget.displayName + " (" + root.selectedTarget.sizeLabel + ")") : "-"
                                            color: "#FFFFFF"; font.pixelSize: 18; font.weight: Font.Bold
                                        }
                                        Text {
                                            text: root.selectedTarget && root.selectedTarget.kind === "partition"
                                                  ? (isHindi ? "• मोड: केवल चुना हुआ सिंगल पार्टीशन Btrfs (var/home सबवॉल्यूम) में फॉर्मेट होगा और ऑफ़लाइन bootc इमेज डिप्लॉय होगी। अन्य सभी पार्टीशन सुरक्षित रहेंगे।" : "• Mode: Reclaim ONLY this single partition as Btrfs (var/home subvolume) with offline native bootc deployment. All neighboring partitions untouched.")
                                                  : (isHindi ? "• मोड: खाली जगह (Unallocated) में 1 GiB ext4 /boot + Btrfs (var/home सबवॉल्यूम) बनेगा और ऑफ़लाइन bootc इमेज डिप्लॉय होगी। Windows व अन्य डेटा सुरक्षित रहेंगे।" : "• Mode: Automatic 1 GiB ext4 /boot + Btrfs (var/home subvolume) inside Unallocated space with offline native bootc deployment. Existing OS partitions preserved.")
                                            color: "#CBD5E1"; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                        }
                                        Text {
                                            text: root.selectedTarget && root.selectedTarget.espPath
                                                  ? (isHindi
                                                     ? ("• EFI सिस्टम पार्टीशन: " + root.selectedTarget.espPath + " (फॉर्मेट नहीं होगा · Windows Boot Manager SHA256 सत्यापन के साथ सुरक्षित)")
                                                     : ("• EFI System Partition: " + root.selectedTarget.espPath + " (preserved · Windows Boot Manager SHA256-verified + GRUB2 custom.cfg)"))
                                                  : (isHindi
                                                     ? "• EFI सिस्टम पार्टीशन: नया 512 MiB FAT32 EFI पार्टीशन बनेगा"
                                                     : "• EFI System Partition: New 512 MiB FAT32 EFI partition will be created")
                                            color: "#38BDF8"; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                        }
                                        Text {
                                            text: isHindi
                                                  ? "• रीबूट के बाद: Stage 2 Kushagra Setup Wizard (kushagra-setup) आपका यूज़र अकाउंट बनाएगा।"
                                                  : "• Post-Install Handoff: System boots directly into kushagra-setup (OOBE) to create your admin user."
                                            color: "#4ADE80"; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                        }
                                    }
                                }

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: Math.max(52, cautionLbl.implicitHeight + 18)
                                    radius: 12
                                    visible: root.selectedTarget !== null && root.selectedTarget.kind === "partition"
                                    color: "#28EF4444"
                                    border.color: "#EF4444"
                                    Text {
                                        id: cautionLbl
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 14
                                        color: "#FCA5A5"; font.pixelSize: 12; wrapMode: Text.WordWrap
                                        text: root.selectedTarget
                                              ? (isHindi
                                                 ? ("चेतावनी: केवल " + (root.selectedTarget.partPath || "") + " पर मौजूद डेटा मिटाकर Btrfs बनाया जाएगा। Windows NTFS व EFI नहीं छेड़े जाएंगे।")
                                                 : ("Caution: Only " + (root.selectedTarget.partPath || "") + " will be formatted for Kushagra OS. Windows NTFS and EFI remain untouched."))
                                              : ""
                                    }
                                }

                                GlassCheckBox {
                                    id: sealedBootBox
                                    Layout.fillWidth: true
                                    visible: root.selectedTarget !== null && root.selectedTarget.kind === "unallocated"
                                    checked: root.sealedBootEnabled
                                    text: isHindi
                                          ? "Sealed Verified Boot चुनें (v0.8.0 प्रीव्यू: composefs + XBOOTLDR 1.5 GiB /boot + systemd-boot)"
                                          : "Enable Sealed Verified Boot (v0.8.0 opt-in: composefs + XBOOTLDR 1.5 GiB /boot + systemd-boot)"
                                    onToggled: root.sealedBootEnabled = checked
                                }

                                Text {
                                    visible: sealedBootBox.visible && root.sealedBootEnabled
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    color: "#FDE68A"
                                    font.pixelSize: 12
                                    text: isHindi
                                          ? "सलाह: यदि आपका BIOS 'Fast Boot' चालू है और वह XBOOTLDR (/boot) को छोड़ देता है, तो UEFI सेटअप में Fast Boot बंद करें ताकि systemd-boot विकल्प दिखाई दें।"
                                          : "Advisory: Some motherboards with UEFI/BIOS Fast Boot skip XBOOTLDR (/boot) partitions during early storage enumeration. Disable Fast Boot in UEFI if Kushagra OS entries do not appear."
                                }

                                GlassCheckBox {
                                    id: confirmBox
                                    Layout.fillWidth: true
                                    checked: root.confirmChecked
                                    text: root.selectedTarget && root.selectedTarget.kind === "partition"
                                          ? (isHindi ? ("मैं पुष्टि करता हूँ कि केवल " + (root.selectedTarget.partPath || "") + " फॉर्मेट हो और इंस्टॉलेशन शुरू हो।") : ("I confirm formatting ONLY " + (root.selectedTarget.partPath || "") + " while preserving all other partitions."))
                                          : (isHindi ? "मैं जांच किए गए खाली स्थान पर Kushagra OS इंस्टॉल करने की पुष्टि करता हूँ।" : "I confirm installing Kushagra OS into the selected unallocated free space.")
                                    onToggled: root.confirmChecked = checked
                                }

                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }

                // =============================================================
                // SCREEN 3: Live Progress + Expandable Log Drawer (Async Loader)
                // =============================================================
                AsyncStepLoader {
                    stepIndex: 3
                    sourceComponent: Component {
                        ColumnLayout {
                            spacing: KushagraTokens.space3

                            Text {
                                text: installerBackend.installSucceeded
                                      ? (isHindi ? "इंस्टॉलेशन सफलतापूर्वक पूरा हुआ!" : "Kushagra OS Installed Successfully!")
                                      : (installerBackend.installError.length > 0
                                         ? (isHindi ? "इंस्टॉलेशन में त्रुटि आई" : "Installation Encountered an Error")
                                         : (isHindi ? "Kushagra OS ऑफ़लाइन डिप्लॉय हो रहा है (bootc + Btrfs)..." : "Deploying Kushagra OS Offline (bootc + Btrfs)..."))
                                color: installerBackend.installSucceeded ? "#4ADE80" : (installerBackend.installError.length > 0 ? "#F87171" : "#FFFFFF")
                                font.family: "Inter"
                                font.pixelSize: 26; font.weight: Font.Bold
                            }

                            Text {
                                text: installerBackend.installStage.length > 0 ? installerBackend.installStage : "..."
                                color: "#CBD5E1"; font.family: "Inter"; font.pixelSize: 14; wrapMode: Text.WordWrap; Layout.fillWidth: true
                            }

                            // Progress Bar
                            Rectangle {
                                Layout.fillWidth: true
                                height: 18
                                radius: 9
                                color: KushagraTokens.deepButtonBg
                                border.color: "#33FFFFFF"

                                Rectangle {
                                    height: parent.height
                                    radius: 9
                                    width: Math.max(18, Math.round(parent.width * (installerBackend.installPercent / 100.0)))
                                    color: installerBackend.installError.length > 0 ? "#EF4444" : (installerBackend.installSucceeded ? "#22C55E" : root.accentIndigo)
                                    Behavior on width {
                                        enabled: !KushagraMotion.reducedMotion
                                        SpringAnimation {
                                            spring: KushagraMotion.criticallyDampedSpring
                                            damping: KushagraMotion.criticallyDampedDamping
                                            epsilon: KushagraMotion.pixelEpsilon
                                        }
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                Text {
                                    text: installerBackend.installPercent + "%"
                                    color: "#94A3B8"; font.family: "Inter"; font.pixelSize: 13; font.weight: Font.Bold; font.features: ({ "tnum": 1 })
                                }
                                Item { Layout.fillWidth: true }
                                GlassButton {
                                    text: root.logsExpanded
                                          ? (isHindi ? "लॉग छुपाएं" : "Hide Installation Logs")
                                          : (isHindi ? "इंस्टॉलेशन लॉग देखें" : "View Installation Logs")
                                    onClicked: root.logsExpanded = !root.logsExpanded
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.preferredHeight: Math.max(46, installErrLbl.implicitHeight + 16)
                                radius: 10
                                visible: installerBackend.installError.length > 0
                                color: "#33EF4444"
                                border.color: "#EF4444"
                                Text {
                                    id: installErrLbl
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 12
                                    color: "#FCA5A5"; font.pixelSize: 12; wrapMode: Text.WordWrap
                                    text: installerBackend.installError
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                visible: root.logsExpanded
                                radius: 10
                                color: KushagraTokens.deepViewBg
                                border.color: "#33FFFFFF"

                                ScrollView {
                                    anchors.fill: parent
                                    anchors.margins: 8
                                    TextArea {
                                        readOnly: true
                                        Accessible.name: isHindi ? "इंस्टॉलेशन लॉग आउटपुट" : "Installation log output"
                                        text: installerBackend.installLogsText
                                        color: "#CBD5E1"
                                        font.family: "monospace"
                                        font.pixelSize: 11
                                        wrapMode: TextEdit.Wrap
                                        background: Item {}
                                    }
                                }
                            }

                            Item { Layout.fillHeight: true; visible: !root.logsExpanded }
                        }
                    }
                }
            }

            Rectangle { visible: root.currentStep > 0; Layout.fillWidth: true; height: 1; color: "#1FFFFFFF" }

            // Bottom Navigation Bar
            RowLayout {
                visible: root.currentStep > 0
                Layout.fillWidth: true
                spacing: KushagraTokens.space3

                GlassButton {
                    visible: (root.currentStep === 1 || root.currentStep === 2) && !installerBackend.installing
                    text: isHindi ? "पीछे" : "Back"
                    onClicked: root.currentStep -= 1
                }

                GlassButton {
                    visible: root.currentStep === 3 && installerBackend.installError.length > 0 && !installerBackend.installing
                    text: isHindi ? "वापस ड्राइव चुनें" : "Return to Target Selection"
                    onClicked: {
                        root.confirmChecked = false
                        if (typeof installerBackend !== "undefined" && installerBackend) {
                            installerBackend.scanDrives()
                        }
                        root.currentStep = 1
                    }
                }

                Item { Layout.fillWidth: true }

                GlassButton {
                    visible: root.currentStep === 1
                    highlighted: true
                    enabled: root.selectedTarget !== null && !installerBackend.scanning
                    text: isHindi ? "आगे बढ़ें" : "Next"
                    onClicked: root.currentStep = 2
                }

                GlassButton {
                    visible: root.currentStep === 2
                    highlighted: true
                    enabled: root.selectedTarget !== null && root.confirmChecked
                    text: isHindi ? "इंस्टॉल शुरू करें" : "Install Kushagra OS"
                    onClicked: {
                        if (!root.selectedTarget) return
                        root.currentStep = 3
                        installerBackend.startInstall(
                            root.selectedTarget.id,
                            root.selectedTarget.kind === "unallocated" && root.sealedBootEnabled
                        )
                    }
                }

                GlassButton {
                    visible: root.currentStep === 3 && installerBackend.installSucceeded
                    enabled: !installerBackend.launchingDesktop
                    text: isHindi ? "लाइव डेस्कटॉप पर जाएं" : "Continue Live Desktop"
                    onClicked: installerBackend.tryLiveDesktop()
                }

                GlassButton {
                    visible: root.currentStep === 3 && installerBackend.installSucceeded
                    enabled: !installerBackend.launchingDesktop
                    highlighted: true
                    text: isHindi ? "अभी रीस्टार्ट करें" : "Restart System Now"
                    onClicked: installerBackend.rebootNow()
                }
            }
        }

        // Crisp non-blocking loading state while LiveCD Plasma desktop & panel start underneath
        Item {
            anchors.fill: parent
            z: 20
            visible: installerBackend.launchingDesktop

            Rectangle {
                anchors.fill: parent
                radius: KushagraTokens.radiusCard
                color: "#D9060913"
            }

            MouseArea {
                anchors.fill: parent
                hoverEnabled: true
                Accessible.role: Accessible.Pane
                Accessible.name: isHindi ? "लाइव डेस्कटॉप लोड हो रहा है" : "Opening Live Desktop loading overlay"
            }

            Rectangle {
                anchors.centerIn: parent
                width: Math.min(parent.width - 64, 400)
                height: launchOverlayCol.implicitHeight + 48
                radius: KushagraTokens.radiusLg
                color: KushagraTokens.deepMicaWindowBg
                border.color: root.accentIndigo
                border.width: 1

                ColumnLayout {
                    id: launchOverlayCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.margins: 24
                    spacing: 14

                    Kirigami.Icon {
                        Layout.preferredWidth: 32
                        Layout.preferredHeight: 32
                        Layout.alignment: Qt.AlignHCenter
                        source: "view-refresh"
                        isMask: true
                        color: root.accentIndigo

                        RotationAnimation on rotation {
                            from: 0
                            to: 360
                            duration: KushagraMotion.effectiveDuration(1000)
                            loops: Animation.Infinite
                            running: installerBackend.launchingDesktop && !KushagraMotion.reducedMotion
                        }
                    }

                    Text {
                        text: isHindi ? "लाइव डेस्कटॉप खुल रहा है..." : "Opening Live Desktop..."
                        color: "#FFFFFF"
                        font.family: "Inter"
                        font.pixelSize: 17
                        font.weight: Font.Bold
                        horizontalAlignment: Text.AlignHCenter
                        Layout.fillWidth: true
                    }

                    Text {
                        text: isHindi
                              ? "कृपया प्रतीक्षा करें, KDE Plasma डेस्कटॉप और पैनल तैयार हो रहे हैं..."
                              : "Starting KDE Plasma desktop & taskbar seamlessly..."
                        color: "#94A3B8"
                        font.family: "Inter"
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                        Layout.fillWidth: true
                    }
                }
            }
        }
    }
}
