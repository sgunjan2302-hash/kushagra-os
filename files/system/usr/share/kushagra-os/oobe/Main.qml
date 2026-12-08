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
    title: "Kushagra OS Setup"

    onClosing: function(close) {
        if (!isPreviewMode && !root.setupDoneBanner) {
            close.accepted = false
        }
    }

    property int currentStep: 0 // 0=Welcome, 1=Network, 2=Workspace, 3=Account
    property string selectedLanguage: "en_IN" // "en_IN" | "hi_IN"
    property string selectedWorkspace: "mac-glass" // "mac-glass" | "windows-11"
    property string selectedSsid: ""
    property bool selectedSsidSecured: false
    property bool usernameManuallyEdited: false
    property bool showPassword: false
    property bool setupDoneBanner: false
    property bool isHindi: selectedLanguage === "hi_IN"

    property string accountFullName: ""
    property string accountUsername: ""
    property string accountPassword: ""
    property string accountConfirmPassword: ""
    property bool autoLoginEnabled: true

    readonly property color accentIndigo: KushagraTokens.deepAccent
    readonly property color accentSaffron: KushagraTokens.deepBronze

    property string currentUsernameError: (oobeBackend && accountUsername.trim().length > 0)
        ? oobeBackend.validateUsername(accountUsername)
        : ""
    property var passwordStatus: (oobeBackend && accountPassword.length > 0)
        ? oobeBackend.validatePassword(accountPassword, accountUsername)
        : ({
            "valid": false,
            "score": 0,
            "level": "empty",
            "label": "Empty",
            "labelHi": "खाली",
            "error": "",
            "errorHi": "",
            "checks": {
                "minLength": false,
                "mixedClasses": false,
                "noForbiddenChars": true,
                "notUsername": true,
                "notDictionary": true
            }
        })
    property bool isAccountReady: Boolean(
        oobeBackend
        && !oobeBackend.applyBusy
        && !root.setupDoneBanner
        && accountUsername.trim().length > 0
        && root.currentUsernameError.length === 0
        && accountPassword.length >= 8
        && root.passwordStatus.valid === true
        && accountConfirmPassword === accountPassword
    )

    function strengthColor(level) {
        if (level === "strong") return "#22C55E"
        if (level === "good") return KushagraTokens.deepAccent
        if (level === "fair") return KushagraTokens.deepBronze
        if (level === "weak") return "#EF4444"
        return "#334155"
    }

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

    component GlassCheckBox: CheckBox {
        id: cbControl
        Accessible.name: cbControl.text
        implicitHeight: 32
        spacing: KushagraTokens.space2
        hoverEnabled: true
        indicator: Rectangle {
            implicitWidth: 20
            implicitHeight: 20
            x: cbControl.leftPadding
            y: parent.height / 2 - height / 2
            radius: 5
            color: cbControl.checked ? KushagraTokens.deepAccent : (cbControl.hovered ? "#28FFFFFF" : "#1AFFFFFF")
            border.color: cbControl.checked ? KushagraTokens.deepAccent : (cbControl.activeFocus ? KushagraTokens.deepAccent : "#66FFFFFF")
            border.width: 1.5
            Kirigami.Icon {
                anchors.centerIn: parent
                visible: cbControl.checked
                width: 13
                height: 13
                source: "dialog-ok-apply"
                isMask: true
                color: "#FFFFFF"
            }
        }
        contentItem: Text {
            text: cbControl.text
            font.family: "Inter"
            font.pixelSize: 13
            color: cbControl.enabled ? "#FFFFFF" : "#64748B"
            verticalAlignment: Text.AlignVCenter
            leftPadding: cbControl.indicator.width + cbControl.spacing
        }
    }

    component GlassSwitch: Switch {
        id: swControl
        Accessible.name: swControl.text
        implicitHeight: 32
        spacing: KushagraTokens.space2
        hoverEnabled: true
        indicator: Rectangle {
            implicitWidth: 44
            implicitHeight: 24
            x: swControl.leftPadding
            y: parent.height / 2 - height / 2
            radius: 12
            color: swControl.checked ? KushagraTokens.deepAccent : (swControl.hovered ? "#2EFFFFFF" : KushagraTokens.deepButtonBg)
            border.color: swControl.checked ? KushagraTokens.deepAccent : (swControl.activeFocus ? KushagraTokens.deepAccent : "#64748B")
            border.width: 1

            Rectangle {
                x: swControl.checked ? parent.width - width - 3 : 3
                anchors.verticalCenter: parent.verticalCenter
                width: 18
                height: 18
                radius: 9
                color: "#FFFFFF"
                Behavior on x {
                    enabled: !KushagraMotion.reducedMotion
                    SpringAnimation {
                        spring: KushagraMotion.snappyMicroSpring
                        damping: KushagraMotion.snappyMicroDamping
                        epsilon: KushagraMotion.pixelEpsilon
                    }
                }
            }
        }
        contentItem: Text {
            text: swControl.text
            font.family: "Inter"
            font.pixelSize: 13
            color: swControl.enabled ? "#FFFFFF" : "#64748B"
            verticalAlignment: Text.AlignVCenter
            leftPadding: swControl.indicator.width + swControl.spacing
        }
    }

    component GlassButton: Button {
        id: btnControl
        Accessible.name: btnControl.text
        implicitHeight: 38
        leftPadding: KushagraTokens.space4
        rightPadding: KushagraTokens.space4
        topPadding: KushagraTokens.space2
        bottomPadding: KushagraTokens.space2
        hoverEnabled: true
        background: Rectangle {
            implicitWidth: 88
            implicitHeight: 38
            radius: KushagraTokens.radiusSm
            color: {
                if (!btnControl.enabled) {
                    return btnControl.highlighted ? Qt.rgba(KushagraTokens.deepAccent.r, KushagraTokens.deepAccent.g, KushagraTokens.deepAccent.b, 0.30) : "#10FFFFFF"
                }
                if (btnControl.highlighted) {
                    return btnControl.down ? KushagraTokens.deepAccentPressed : (btnControl.hovered ? KushagraTokens.deepAccentHover : KushagraTokens.deepAccent)
                }
                return btnControl.down ? "#33FFFFFF" : (btnControl.hovered ? "#24FFFFFF" : "#16FFFFFF")
            }
            border.color: {
                if (!btnControl.enabled) return "#22FFFFFF"
                if (btnControl.highlighted) return btnControl.activeFocus ? "#FFFFFF" : KushagraTokens.deepAccentSoft
                return btnControl.activeFocus ? KushagraTokens.deepAccent : "#38FFFFFF"
            }
            border.width: 1
        }
        contentItem: Text {
            text: btnControl.text
            font.family: "Inter"
            font.pixelSize: 13
            font.weight: btnControl.highlighted ? Font.Bold : Font.Medium
            color: {
                if (!btnControl.enabled) return "#94A3B8"
                return "#FFFFFF"
            }
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
    }

    Connections {
        target: oobeBackend
        function onSetupCompleted() {
            root.setupDoneBanner = true
        }
    }

    // Ambient dark-glass backdrop with Kushagra Deep Indigo-Sapphire & Saffron accents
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
            width: 560; height: 560; radius: 280
            x: -140; y: -160
            color: Qt.rgba(KushagraTokens.deepAccent.r, KushagraTokens.deepAccent.g, KushagraTokens.deepAccent.b, 0.12)
        }

        Rectangle {
            width: 520; height: 520; radius: 260
            x: parent.width - 360; y: parent.height - 340
            color: Qt.rgba(KushagraTokens.deepBronze.r, KushagraTokens.deepBronze.g, KushagraTokens.deepBronze.b, 0.09)
        }
    }

    // Center Frosted Dark-Glass Card (Item wrapper avoids 3-level nested card Rectangles)
    Item {
        id: glassCard
        objectName: "glassCard"
        anchors.centerIn: parent
        width: Math.min(parent.width - 64, 900)
        height: Math.min(parent.height - 48, 700)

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

            // Top Brand Header + Step Indicator Pills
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
                        text: "KUSHAGRA OS"
                        color: "#FFFFFF"
                        font.pixelSize: 18
                        font.weight: Font.Bold
                        font.letterSpacing: 1.8
                    }
                    Text {
                        text: isHindi ? "फ़ेडोरा एटॉमिक 45 · अपरिवर्तनीय डेस्कटॉप" : "FEDORA ATOMIC 45 · IMMUTABLE DESKTOP"
                        color: "#94A3B8"
                        font.pixelSize: 11
                        font.letterSpacing: 1.2
                    }
                }

                Item { Layout.fillWidth: true }

                Row {
                    spacing: KushagraTokens.space2
                    Repeater {
                        model: 4
                        Rectangle {
                            width: index === root.currentStep ? 30 : 10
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

            // Dynamic Step Viewport
            StackLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                currentIndex: Math.min(3, Math.max(0, root.currentStep))

                // =============================================================
                // SCREEN 1: Welcome & Language
                // =============================================================
                ScrollView {
                    id: oobeWelcomeScroll
                    objectName: "oobeWelcomeScroll"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    contentWidth: availableWidth
                    ScrollBar.vertical.policy: ScrollBar.AsNeeded

                    ColumnLayout {
                        width: Math.max(200, oobeWelcomeScroll.availableWidth)
                        height: Math.max(oobeWelcomeScroll.availableHeight, implicitHeight)
                        spacing: 18

                        Text {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: isHindi ? "कुशाग्र ओएस में आपका स्वागत है" : "Welcome to Kushagra OS"
                            color: "#FFFFFF"
                            font.pixelSize: 30
                            font.weight: Font.Bold
                        }

                        Text {
                            text: isHindi
                                  ? "अपनी पसंदीदा भाषा चुनें। Fcitx5 हिंदी टाइपिंग और स्मार्ट कीबोर्ड पहले से तैयार हैं।"
                                  : "Choose your primary language. Native Indic typing via Fcitx5 (Wayland) is built in."
                            color: "#CBD5E1"
                            font.pixelSize: 14
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.topMargin: 10
                            spacing: 16

                            // English (India) Card
                            Rectangle {
                                objectName: "enLangCard"
                                Layout.fillWidth: true
                                Layout.minimumHeight: 150
                                Layout.preferredHeight: Math.max(150, enLangCol.implicitHeight + 40, hiLangCol.implicitHeight + 40)
                                radius: KushagraTokens.radiusLg
                                color: root.selectedLanguage === "en_IN" ? Qt.rgba(root.accentIndigo.r, root.accentIndigo.g, root.accentIndigo.b, 0.18) : "#12FFFFFF"
                                border.color: root.selectedLanguage === "en_IN" ? root.accentIndigo : "#26FFFFFF"
                                border.width: root.selectedLanguage === "en_IN" ? 2 : 1

                                ColumnLayout {
                                    id: enLangCol
                                    anchors.fill: parent
                                    anchors.margins: KushagraTokens.space5
                                    spacing: KushagraTokens.space2
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "EN (IN)"; color: root.accentIndigo; font.family: "Inter"; font.pixelSize: 13; font.weight: Font.Bold }
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "English (India)"; color: "#FFFFFF"; font.family: "Inter"; font.pixelSize: 20; font.weight: Font.Bold }
                                    Text {
                                        text: "Default system UI in English with Rupee, IST timezone & optional Hindi phonetic typing."
                                        color: "#94A3B8"; font.family: "Inter"; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                    }
                                    Item { Layout.fillHeight: true }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Select English (India) language"
                                    onClicked: root.selectedLanguage = "en_IN"
                                }
                            }

                            // Hindi (India) Card
                            Rectangle {
                                objectName: "hiLangCard"
                                Layout.fillWidth: true
                                Layout.minimumHeight: 150
                                Layout.preferredHeight: Math.max(150, enLangCol.implicitHeight + 40, hiLangCol.implicitHeight + 40)
                                radius: KushagraTokens.radiusLg
                                color: root.selectedLanguage === "hi_IN" ? Qt.rgba(root.accentSaffron.r, root.accentSaffron.g, root.accentSaffron.b, 0.18) : "#12FFFFFF"
                                border.color: root.selectedLanguage === "hi_IN" ? root.accentSaffron : "#26FFFFFF"
                                border.width: root.selectedLanguage === "hi_IN" ? 2 : 1

                                ColumnLayout {
                                    id: hiLangCol
                                    anchors.fill: parent
                                    anchors.margins: KushagraTokens.space5
                                    spacing: KushagraTokens.space2
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "हिन्दी (भारत)"; color: root.accentSaffron; font.family: "Inter"; font.pixelSize: 13; font.weight: Font.Bold }
                                    Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: "हिन्दी · Fcitx5 Inscript / ITRANS"; color: "#FFFFFF"; font.family: "Inter"; font.pixelSize: 20; font.weight: Font.Bold }
                                    Text {
                                        text: "हिंदी सिस्टम लोकल (hi_IN.UTF-8) और Fcitx5 Devanagari इनपुट सक्रिय।"
                                        color: "#94A3B8"; font.family: "Inter"; font.pixelSize: 12; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                    }
                                    Item { Layout.fillHeight: true }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Select Hindi (India) language"
                                    onClicked: root.selectedLanguage = "hi_IN"
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.max(54, oobeBannerTxt.implicitHeight + 22)
                            radius: KushagraTokens.radiusMd
                            color: "#12138808"
                            border.color: "#4422C55E"
                            RowLayout {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.leftMargin: KushagraTokens.space4
                                anchors.rightMargin: KushagraTokens.space4
                                spacing: KushagraTokens.space2
                                Kirigami.Icon {
                                    Layout.preferredWidth: 16
                                    Layout.preferredHeight: 16
                                    source: "dialog-ok-apply"
                                    isMask: true
                                    color: "#86EFAC"
                                }
                                Text {
                                    id: oobeBannerTxt
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: isHindi
                                          ? "Fcitx5 Wayland + ZRAM (zstd) + Atomic Rollback सुरक्षा सक्रिय"
                                          : "Fcitx5 Wayland Indic IME + ZRAM (zstd) + Atomic Rollback protection ready"
                                    color: "#86EFAC"
                                    font.family: "Inter"
                                    font.pixelSize: 13
                                }
                            }
                        }

                        Item { Layout.fillHeight: true }
                    }
                }

                // =============================================================
                // SCREEN 2: Network (Optional Wi-Fi via nmcli) (Async Loader)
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
                            spacing: 4
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                text: isHindi ? "इंटरनेट से जुड़ें (वैकल्पिक)" : "Connect to Wi-Fi (Optional)"
                                color: "#FFFFFF"; font.pixelSize: 26; font.weight: Font.Bold
                            }
                            Text {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                text: (oobeBackend && oobeBackend.wifiStatus.length > 0)
                                      ? oobeBackend.wifiStatus
                                      : (isHindi ? "आप इंटरनेट के बिना भी सेटअप पूरा कर सकते हैं।" : "Connect to Wi-Fi via NetworkManager or skip to finish setup offline.")
                                color: "#94A3B8"; font.pixelSize: 13
                            }
                        }
                        Item { Layout.fillWidth: true }
                        GlassButton {
                            text: (oobeBackend && oobeBackend.wifiBusy) ? (isHindi ? "स्कैन..." : "Scanning...") : (isHindi ? "रीफ्रेश" : "Refresh")
                            enabled: Boolean(oobeBackend && !oobeBackend.wifiBusy)
                            onClicked: if (oobeBackend) oobeBackend.scanWifi()
                        }
                    }

                    Rectangle {
                        objectName: "wifiListCard"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 160
                        radius: 14
                        color: "#10FFFFFF"
                        border.color: "#22FFFFFF"
                        clip: true

                        ListView {
                            id: wifiListView
                            anchors.fill: parent
                            anchors.margins: 8
                            spacing: 6
                            model: oobeBackend ? oobeBackend.wifiList : []

                            delegate: Rectangle {
                                width: wifiListView.width
                                height: 48
                                radius: 10
                                color: modelData.ssid === root.selectedSsid ? Qt.rgba(root.accentIndigo.r, root.accentIndigo.g, root.accentIndigo.b, 0.22) : (modelData.connected ? "#1E138808" : "#12FFFFFF")
                                border.color: modelData.ssid === root.selectedSsid ? root.accentIndigo : "transparent"

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 14
                                    anchors.rightMargin: 14
                                    Text {
                                        text: modelData.ssid
                                        color: "#FFFFFF"; font.pixelSize: 14; font.weight: Font.Medium
                                        Layout.fillWidth: true
                                    }
                                    Text {
                                        text: modelData.connected ? (isHindi ? "कनेक्टेड" : "Connected") : modelData.security
                                        color: modelData.connected ? "#4ADE80" : "#94A3B8"
                                        font.pixelSize: 12
                                    }
                                    Text {
                                        text: modelData.signal + "%"
                                        color: "#CBD5E1"; font.pixelSize: 12; font.weight: Font.Bold
                                    }
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Select Wi-Fi network " + (modelData.ssid || "")
                                    onClicked: {
                                        root.selectedSsid = modelData.ssid
                                        root.selectedSsidSecured = modelData.secured
                                        if (!modelData.secured && oobeBackend) {
                                            oobeBackend.connectWifi(modelData.ssid, "")
                                        }
                                    }
                                }
                            }
                        }

                        Text {
                            anchors.centerIn: parent
                            width: parent.width - 32
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.WordWrap
                            visible: Boolean(oobeBackend && oobeBackend.wifiList.length === 0 && !oobeBackend.wifiBusy)
                            text: isHindi
                                  ? "कोई Wi-Fi नेटवर्क नहीं मिला (Ethernet पहले से जुड़ा हो सकता है या बिना नेटवर्क आगे बढ़ें)"
                                  : "No Wi-Fi networks found (Ethernet may already be connected, or click Skip for now)."
                            color: "#94A3B8"; font.pixelSize: 13
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        visible: root.selectedSsid.length > 0 && root.selectedSsidSecured
                        spacing: 10
                        TextField {
                            id: wifiPasswordField
                            Layout.fillWidth: true
                            Accessible.name: isHindi ? "Wi-Fi पासवर्ड" : "Wi-Fi Password"
                            placeholderText: isHindi ? (root.selectedSsid + " का पासवर्ड डालें") : ("Enter password for " + root.selectedSsid)
                            placeholderTextColor: "#94A3B8"
                            echoMode: TextInput.Password
                            color: "#FFFFFF"
                            background: Rectangle {
                                radius: 8
                                color: "#1AFFFFFF"
                                border.color: wifiPasswordField.activeFocus ? root.accentIndigo : "#33FFFFFF"
                                border.width: 1
                            }
                            onAccepted: {
                                if (root.selectedSsid.length > 0 && oobeBackend && !oobeBackend.wifiBusy) {
                                    oobeBackend.connectWifi(root.selectedSsid, wifiPasswordField.text)
                                }
                            }
                        }
                        GlassButton {
                            text: isHindi ? "कनेक्ट करें" : "Connect"
                            enabled: Boolean(oobeBackend && !oobeBackend.wifiBusy)
                            onClicked: if (oobeBackend) oobeBackend.connectWifi(root.selectedSsid, wifiPasswordField.text)
                        }
                    }
                }
                }
                }

                // =============================================================
                // SCREEN 3: Choose Your Workspace Style (Async Loader)
                // =============================================================
                AsyncStepLoader {
                    stepIndex: 2
                    sourceComponent: Component {
                        ScrollView {
                            id: oobeStyleScroll
                            objectName: "oobeStyleScroll"
                            clip: true
                            contentWidth: availableWidth
                            ScrollBar.vertical.policy: ScrollBar.AsNeeded

                            ColumnLayout {
                                width: Math.max(200, oobeStyleScroll.availableWidth)
                                height: Math.max(oobeStyleScroll.availableHeight, implicitHeight)
                                spacing: KushagraTokens.space4

                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: isHindi ? "अपना डेस्कटॉप स्टाइल चुनें" : "Choose Your Workspace Style"
                                    color: "#FFFFFF"; font.family: "Inter"; font.pixelSize: 28; font.weight: Font.Bold
                                }
                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: isHindi
                                          ? "बाद में आप कभी भी 'ujust switch-layout' से इसे बदल सकते हैं।"
                                          : "Pick the desktop layout you feel most at home in. You can switch anytime via 'ujust switch-layout'."
                                    color: "#CBD5E1"; font.family: "Inter"; font.pixelSize: 14
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    spacing: KushagraTokens.space5

                                    // Familiar Mode (Windows 11 Centered Bottom Taskbar)
                                    Rectangle {
                                        objectName: "familiarModeCard"
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.minimumHeight: Math.max(familiarCol.implicitHeight + 36, studioCol.implicitHeight + 36)
                                        implicitHeight: Math.max(familiarCol.implicitHeight + 36, studioCol.implicitHeight + 36)
                                        radius: KushagraTokens.radiusLg
                                        color: (root.selectedWorkspace === "windows-11" || root.selectedWorkspace === "classic") ? Qt.rgba(root.accentIndigo.r, root.accentIndigo.g, root.accentIndigo.b, 0.16) : "#10FFFFFF"
                                        border.color: (root.selectedWorkspace === "windows-11" || root.selectedWorkspace === "classic") ? root.accentIndigo : "#28FFFFFF"
                                        border.width: (root.selectedWorkspace === "windows-11" || root.selectedWorkspace === "classic") ? 2 : 1

                                        ColumnLayout {
                                            id: familiarCol
                                            anchors.fill: parent
                                            anchors.margins: KushagraTokens.space5
                                            spacing: KushagraTokens.space3

                                            // Visual Mock Desktop Preview (Windows 11 Centered Taskbar)
                                            Item {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 150

                                                Rectangle {
                                                    anchors.fill: parent
                                                    radius: KushagraTokens.radiusMd
                                                    color: "#0A1224"
                                                    border.color: "#33FFFFFF"
                                                }

                                                Item {
                                                    anchors.centerIn: parent
                                                    anchors.verticalCenterOffset: -12
                                                    width: 140; height: 82
                                                    Rectangle {
                                                        anchors.fill: parent; radius: 8
                                                        color: "#1E293B"; border.color: "#475569"
                                                    }
                                                }
                                                Item {
                                                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                                                    height: 24
                                                    Rectangle {
                                                        anchors.fill: parent; radius: 4
                                                        color: "#E61E293B"
                                                    }
                                                    Row {
                                                        anchors.centerIn: parent; spacing: 6
                                                        Kirigami.Icon { width: 12; height: 12; source: "start-here-kde"; isMask: true; color: root.accentSaffron }
                                                        Kirigami.Icon { width: 12; height: 12; source: "system-file-manager"; isMask: true; color: root.accentIndigo }
                                                        Kirigami.Icon { width: 12; height: 12; source: "utilities-terminal"; isMask: true; color: "#94A3B8" }
                                                        Kirigami.Icon { width: 12; height: 12; source: "preferences-system"; isMask: true; color: "#64748B" }
                                                    }
                                                }
                                            }

                                            Text {
                                                Layout.fillWidth: true
                                                wrapMode: Text.WordWrap
                                                text: isHindi ? "फ़ैमिलियर मोड (Familiar Mode · Windows 11)" : "Familiar Mode (Windows 11)"
                                                color: "#FFFFFF"; font.family: "Inter"; font.pixelSize: 19; font.weight: Font.Bold
                                            }
                                            Text {
                                                text: isHindi
                                                      ? "Windows 11 जैसा सेंटर्ड बॉटम टास्कबार, स्टार्ट मेन्यू और सिस्टम ट्रे।"
                                                      : "Centered bottom taskbar, clean launcher, and familiar system tray workflows."
                                                color: "#94A3B8"; font.family: "Inter"; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                            }
                                            Item { Layout.fillHeight: true }
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            Accessible.role: Accessible.Button
                                            Accessible.name: "Select Familiar Mode (Windows 11 layout)"
                                            onClicked: root.selectedWorkspace = "windows-11"
                                        }
                                    }

                                    // Studio Mode (Mac-Glass Top Bar + Floating Dock - Default)
                                    Rectangle {
                                        objectName: "studioModeCard"
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.minimumHeight: Math.max(familiarCol.implicitHeight + 36, studioCol.implicitHeight + 36)
                                        implicitHeight: Math.max(familiarCol.implicitHeight + 36, studioCol.implicitHeight + 36)
                                        radius: KushagraTokens.radiusLg
                                        color: (root.selectedWorkspace === "mac-glass" || root.selectedWorkspace === "floating") ? Qt.rgba(root.accentIndigo.r, root.accentIndigo.g, root.accentIndigo.b, 0.16) : "#10FFFFFF"
                                        border.color: (root.selectedWorkspace === "mac-glass" || root.selectedWorkspace === "floating") ? root.accentIndigo : "#28FFFFFF"
                                        border.width: (root.selectedWorkspace === "mac-glass" || root.selectedWorkspace === "floating") ? 2 : 1

                                        ColumnLayout {
                                            id: studioCol
                                            anchors.fill: parent
                                            anchors.margins: KushagraTokens.space5
                                            spacing: KushagraTokens.space3

                                            // Visual Mock Desktop Preview (Kushagra Spatial 28px Top Bar + Floating Liquid Glass Dock)
                                            Item {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 150

                                                Rectangle {
                                                    anchors.fill: parent
                                                    radius: KushagraTokens.radiusMd
                                                    color: KushagraTokens.deepViewBg
                                                    border.color: "#33FFFFFF"
                                                }

                                                Item {
                                                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
                                                    height: 16
                                                    Rectangle {
                                                        anchors.fill: parent; radius: 4
                                                        color: "#CC161A24"
                                                    }
                                                    Row {
                                                        anchors.left: parent.left; anchors.leftMargin: 8; anchors.verticalCenter: parent.verticalCenter
                                                        spacing: 5
                                                        Kirigami.Icon { width: 10; height: 10; source: "start-here-kde"; isMask: true; color: "#F8FAFC" }
                                                        Text { text: "क"; color: "#CBD5E1"; font.pixelSize: 8; font.weight: Font.DemiBold }
                                                    }
                                                    Row {
                                                        anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
                                                        spacing: 4
                                                        Kirigami.Icon { width: 9; height: 9; source: "network-wireless"; isMask: true; color: root.accentIndigo }
                                                        Text { text: "10:08"; color: "#E2E8F0"; font.pixelSize: 8 }
                                                    }
                                                }
                                                Item {
                                                    anchors.centerIn: parent
                                                    anchors.verticalCenterOffset: -4
                                                    width: 144; height: 74
                                                    Rectangle {
                                                        anchors.fill: parent; radius: 10
                                                        color: "#1A1E2A"; border.color: "#33FFFFFF"
                                                    }
                                                    Row {
                                                        anchors.left: parent.left; anchors.leftMargin: 8
                                                        anchors.top: parent.top; anchors.topMargin: 7
                                                        spacing: 4
                                                        Kirigami.Icon { width: 8; height: 8; source: "window-close"; isMask: true; color: "#FF5F57" }
                                                        Kirigami.Icon { width: 8; height: 8; source: "window-minimize"; isMask: true; color: "#FEBC2E" }
                                                        Kirigami.Icon { width: 8; height: 8; source: "window-maximize"; isMask: true; color: "#28C840" }
                                                    }
                                                }
                                                Item {
                                                    anchors.horizontalCenter: parent.horizontalCenter
                                                    anchors.bottom: parent.bottom; anchors.bottomMargin: 8
                                                    width: 136; height: 24
                                                    Rectangle {
                                                        anchors.fill: parent; radius: 12
                                                        color: "#991A1E2A"; border.color: "#44FFFFFF"
                                                    }
                                                    Row {
                                                        anchors.centerIn: parent; spacing: 6
                                                        Kirigami.Icon { width: 13; height: 13; source: "system-file-manager"; isMask: true; color: root.accentSaffron }
                                                        Kirigami.Icon { width: 13; height: 13; source: "internet-web-browser"; isMask: true; color: root.accentIndigo }
                                                        Kirigami.Icon { width: 13; height: 13; source: "utilities-terminal"; isMask: true; color: "#93C5FD" }
                                                        Kirigami.Icon { width: 13; height: 13; source: "system-software-install"; isMask: true; color: "#22C55E" }
                                                        Kirigami.Icon { width: 13; height: 13; source: "user-trash"; isMask: true; color: "#94A3B8" }
                                                    }
                                                }
                                            }

                                            Text {
                                                Layout.fillWidth: true
                                                wrapMode: Text.WordWrap
                                                text: isHindi ? "स्टूडियो मोड (Mac Glass)" : "Studio Mode (Mac Glass)"
                                                color: "#FFFFFF"; font.family: "Inter"; font.pixelSize: 19; font.weight: Font.Bold
                                            }
                                            Text {
                                                text: isHindi
                                                      ? "स्लिम 28px ग्लोबल टॉप मेनू बार, लिक्विड ग्लास ब्लर और कस्टम G2 फ़्लोटिंग डॉक।"
                                                      : "Slim 28px global top menu bar, Liquid Glass blur, and G2 squircle floating dock."
                                                color: "#94A3B8"; font.family: "Inter"; font.pixelSize: 13; wrapMode: Text.WordWrap; Layout.fillWidth: true
                                            }
                                            Item { Layout.fillHeight: true }
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            Accessible.role: Accessible.Button
                                            Accessible.name: "Select Studio Mode (Mac-Glass layout)"
                                            onClicked: root.selectedWorkspace = "mac-glass"
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // =============================================================
                // SCREEN 4: Create Your Account (Async Loader)
                // =============================================================
                AsyncStepLoader {
                    stepIndex: 3
                    sourceComponent: Component {
                        ScrollView {
                            id: oobeAccountScroll
                            objectName: "oobeAccountScroll"
                            clip: true
                            contentWidth: availableWidth
                            ScrollBar.vertical.policy: ScrollBar.AsNeeded

                            ColumnLayout {
                                width: Math.max(200, oobeAccountScroll.availableWidth)
                                height: Math.max(oobeAccountScroll.availableHeight, implicitHeight)
                                spacing: KushagraTokens.space3

                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: isHindi ? "अपना अकाउंट बनाएं" : "Create Your Account"
                                    color: "#FFFFFF"; font.family: "Inter"; font.pixelSize: 28; font.weight: Font.Bold
                                }
                                Text {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: isHindi
                                          ? "यह सिस्टम एडमिनिस्ट्रेटर (wheel) अकाउंट होगा। सेटअप के बाद कोई असुरक्षित डिफ़ॉल्ट पासवर्ड नहीं बचेगा।"
                                          : "Creates your primary administrator (wheel) account and seals first-boot setup."
                                    color: "#CBD5E1"; font.family: "Inter"; font.pixelSize: 13
                                }

                                GridLayout {
                                    Layout.fillWidth: true
                                    columns: 2
                                    columnSpacing: KushagraTokens.space4
                                    rowSpacing: KushagraTokens.space3

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: isHindi ? "पूरा नाम (Full Name)" : "Full Name"; color: "#CBD5E1"; font.family: "Inter"; font.pixelSize: 12 }
                                        TextField {
                                            id: fullNameField
                                            Layout.fillWidth: true
                                            Accessible.name: isHindi ? "पूरा नाम" : "Full Name"
                                            text: root.accountFullName
                                            placeholderText: "e.g. Kushagra Sharma"
                                            placeholderTextColor: "#94A3B8"
                                            color: "#FFFFFF"
                                            Component.onCompleted: if (root.currentStep === 3) forceActiveFocus()
                                            background: Rectangle {
                                                radius: 8
                                                color: "#1AFFFFFF"
                                                border.color: fullNameField.activeFocus ? root.accentIndigo : "#33FFFFFF"
                                                border.width: 1
                                            }
                                            onTextEdited: {
                                                root.accountFullName = text
                                                if (!root.usernameManuallyEdited && oobeBackend) {
                                                    root.accountUsername = oobeBackend.suggestUsername(text)
                                                }
                                            }
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: isHindi ? "यूज़रनेम (Username)" : "Username"; color: "#CBD5E1"; font.family: "Inter"; font.pixelSize: 12 }
                                        TextField {
                                            id: usernameField
                                            Layout.fillWidth: true
                                            Accessible.name: isHindi ? "यूज़रनेम" : "Username"
                                            text: root.accountUsername
                                            placeholderText: "e.g. kushagra"
                                            placeholderTextColor: "#94A3B8"
                                            color: "#FFFFFF"
                                            background: Rectangle {
                                                radius: 8
                                                color: "#1AFFFFFF"
                                                border.color: root.currentUsernameError.length > 0 ? "#EF4444" : (usernameField.activeFocus ? root.accentIndigo : "#33FFFFFF")
                                                border.width: 1
                                            }
                                            onTextEdited: {
                                                root.usernameManuallyEdited = true
                                                root.accountUsername = text
                                                if (oobeBackend) oobeBackend.clearSetupError()
                                            }
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: isHindi ? "पासवर्ड (कम से कम 8 अक्षर)" : "Password (min 8 chars)"; color: "#CBD5E1"; font.family: "Inter"; font.pixelSize: 12 }
                                        TextField {
                                            id: passwordField
                                            Layout.fillWidth: true
                                            Accessible.name: isHindi ? "पासवर्ड" : "Password"
                                            text: root.accountPassword
                                            echoMode: root.showPassword ? TextInput.Normal : TextInput.Password
                                            color: "#FFFFFF"
                                            background: Rectangle {
                                                radius: 8
                                                color: "#1AFFFFFF"
                                                border.color: (root.accountPassword.length > 0 && !root.passwordStatus.valid)
                                                    ? "#EF4444"
                                                    : (passwordField.activeFocus ? root.accentIndigo : "#33FFFFFF")
                                                border.width: 1
                                            }
                                            onTextEdited: {
                                                root.accountPassword = text
                                                if (oobeBackend) oobeBackend.clearSetupError()
                                            }
                                        }
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Text { Layout.fillWidth: true; wrapMode: Text.WordWrap; text: isHindi ? "पासवर्ड दोहराएं" : "Confirm Password"; color: "#CBD5E1"; font.family: "Inter"; font.pixelSize: 12 }
                                        TextField {
                                            id: confirmField
                                            Layout.fillWidth: true
                                            Accessible.name: isHindi ? "पासवर्ड दोहराएं" : "Confirm Password"
                                            text: root.accountConfirmPassword
                                            echoMode: root.showPassword ? TextInput.Normal : TextInput.Password
                                            color: "#FFFFFF"
                                            background: Rectangle {
                                                radius: 8
                                                color: "#1AFFFFFF"
                                                border.color: (root.accountConfirmPassword.length > 0 && root.accountConfirmPassword !== root.accountPassword)
                                                    ? "#EF4444"
                                                    : (confirmField.activeFocus ? root.accentIndigo : "#33FFFFFF")
                                                border.width: 1
                                            }
                                            onTextEdited: {
                                                root.accountConfirmPassword = text
                                                if (oobeBackend) oobeBackend.clearSetupError()
                                            }
                                        }
                                    }
                                }

                                // Live Password Strength & Policy Indicator (FESCo #3589 PAM Compliance)
                                Item {
                                    objectName: "passwordStrengthCard"
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: strengthCol.implicitHeight + 16

                                    Rectangle {
                                        anchors.fill: parent
                                        z: -1
                                        radius: 10
                                        color: "#14FFFFFF"
                                        border.color: root.accountPassword.length === 0 ? "#22FFFFFF" : root.strengthColor(root.passwordStatus.level)
                                        border.width: 1
                                    }

                                    ColumnLayout {
                                        id: strengthCol
                                        anchors.fill: parent
                                        anchors.margins: 8
                                        spacing: 6

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 10

                                            Text {
                                                text: isHindi ? "पासवर्ड मज़बूती:" : "Password strength:"
                                                color: "#94A3B8"
                                                font.family: "Inter"
                                                font.pixelSize: 11
                                            }

                                            Rectangle {
                                                Layout.fillWidth: true
                                                Layout.preferredHeight: 6
                                                radius: 3
                                                color: "#22FFFFFF"
                                                clip: true

                                                Rectangle {
                                                    height: parent.height
                                                    radius: 3
                                                    width: root.accountPassword.length === 0
                                                           ? 0
                                                           : parent.width * Math.max(0.12, Math.min(1.0, (root.passwordStatus.score || 0) / 100.0))
                                                    color: root.strengthColor(root.passwordStatus.level)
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

                                            Text {
                                                text: root.accountPassword.length === 0
                                                      ? (isHindi ? "8+ अक्षर दर्ज करें" : "Enter 8+ chars")
                                                      : (isHindi ? (root.passwordStatus.labelHi || "") : (root.passwordStatus.label || ""))
                                                color: root.accountPassword.length === 0 ? "#94A3B8" : root.strengthColor(root.passwordStatus.level)
                                                font.family: "Inter"
                                                font.pixelSize: 11
                                                font.weight: Font.Bold
                                            }
                                        }

                                        Flow {
                                            Layout.fillWidth: true
                                            spacing: 14

                                            Text {
                                                property bool ok: Boolean(root.passwordStatus.checks && root.passwordStatus.checks.minLength)
                                                text: (ok ? "[OK] " : "- ") + (isHindi ? "8+ अक्षर" : "8+ chars")
                                                color: root.accountPassword.length === 0 ? "#94A3B8" : (ok ? "#4ADE80" : "#FCA5A5")
                                                font.family: "Inter"
                                                font.pixelSize: 11
                                            }
                                            Text {
                                                property bool ok: Boolean(root.passwordStatus.checks && root.passwordStatus.checks.mixedClasses)
                                                text: (ok ? "[OK] " : "- ") + (isHindi ? "मिश्रित श्रेणियाँ (अक्षर/अंक/प्रतीक)" : "Mixed classes")
                                                color: root.accountPassword.length === 0 ? "#94A3B8" : (ok ? "#4ADE80" : "#FCA5A5")
                                                font.family: "Inter"
                                                font.pixelSize: 11
                                            }
                                            Text {
                                                property bool ok: Boolean(root.passwordStatus.checks && root.passwordStatus.checks.noForbiddenChars)
                                                text: (ok ? "[OK] " : "[!] ") + (isHindi ? "':' या कंट्रोल अक्षर नहीं" : "No ':' / control chars")
                                                color: root.accountPassword.length === 0 ? "#94A3B8" : (ok ? "#4ADE80" : "#FCA5A5")
                                                font.family: "Inter"
                                                font.pixelSize: 11
                                            }
                                            Text {
                                                property bool ok: Boolean(
                                                    root.passwordStatus.checks
                                                    && root.passwordStatus.checks.notUsername
                                                    && root.passwordStatus.checks.notDictionary
                                                )
                                                text: (ok ? "[OK] " : "- ") + (isHindi ? "यूज़रनेम/सामान्य शब्द नहीं" : "Not username / common word")
                                                color: root.accountPassword.length === 0 ? "#94A3B8" : (ok ? "#4ADE80" : "#FCA5A5")
                                                font.family: "Inter"
                                                font.pixelSize: 11
                                            }
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 24
                                    GlassCheckBox {
                                        checked: root.showPassword
                                        text: isHindi ? "पासवर्ड दिखाएं" : "Show password"
                                        onToggled: root.showPassword = checked
                                    }
                                    Item { Layout.fillWidth: true }
                                    GlassSwitch {
                                        id: autoLoginSwitch
                                        checked: root.autoLoginEnabled
                                        text: isHindi ? "बूट पर ऑटो-लॉगिन चालू रखें" : "Auto-login on boot"
                                        onToggled: root.autoLoginEnabled = checked
                                    }
                                }

                                Rectangle {
                                    objectName: "accountErrorBanner"
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: Math.max(38, accountErrorLabel.implicitHeight + 14)
                                    radius: 10
                                    visible: Boolean(oobeBackend && oobeBackend.setupError.length > 0)
                                          || root.currentUsernameError.length > 0
                                          || (root.accountPassword.length > 0 && !root.passwordStatus.valid)
                                          || (root.accountConfirmPassword.length > 0 && root.accountConfirmPassword !== root.accountPassword)
                                    color: "#33EF4444"
                                    border.color: "#EF4444"
                                    Text {
                                        id: accountErrorLabel
                                        anchors.verticalCenter: parent.verticalCenter
                                        anchors.left: parent.left; anchors.right: parent.right
                                        anchors.leftMargin: 12; anchors.rightMargin: 12
                                        wrapMode: Text.WordWrap
                                        color: "#FCA5A5"; font.family: "Inter"; font.pixelSize: 12
                                        text: {
                                            if (oobeBackend && oobeBackend.setupError.length > 0) {
                                                return oobeBackend.setupError
                                            }
                                            if (root.currentUsernameError.length > 0) {
                                                return root.currentUsernameError
                                            }
                                            if (root.accountPassword.length > 0 && !root.passwordStatus.valid) {
                                                return isHindi ? (root.passwordStatus.errorHi || root.passwordStatus.error || "") : (root.passwordStatus.error || "")
                                            }
                                            if (root.accountConfirmPassword.length > 0 && root.accountConfirmPassword !== root.accountPassword) {
                                                return isHindi ? "दोनों पासवर्ड मेल नहीं खा रहे हैं।" : "Passwords do not match."
                                            }
                                            return ""
                                        }
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    visible: Boolean(oobeBackend && oobeBackend.applyBusy) || root.setupDoneBanner
                                    spacing: 12
                                    BusyIndicator { running: true; Layout.preferredWidth: 28; Layout.preferredHeight: 28 }
                                    Text {
                                        Layout.fillWidth: true
                                        wrapMode: Text.WordWrap
                                        text: root.setupDoneBanner
                                              ? (isHindi ? "सेटअप पूरा हुआ! आपका Kushagra OS डेस्कटॉप शुरू हो रहा है..." : "Setup complete! Transitioning into your Kushagra OS desktop...")
                                              : (isHindi ? "आपका अकाउंट और डेस्कटॉप तैयार किया जा रहा है..." : "Creating account & preparing your Plasma 6 desktop...")
                                        color: root.setupDoneBanner ? "#4ADE80" : root.accentIndigo
                                        font.family: "Inter"
                                        font.pixelSize: 14
                                    }
                                }

                                Item { Layout.fillHeight: true }
                            }
                        }
                    }
                }
            }

            Rectangle { Layout.fillWidth: true; height: 1; color: "#1FFFFFFF" }

            // Bottom Navigation Bar
            RowLayout {
                Layout.fillWidth: true
                spacing: KushagraTokens.space3

                GlassButton {
                    visible: root.currentStep > 0 && !(oobeBackend && oobeBackend.applyBusy) && !root.setupDoneBanner
                    focusPolicy: Qt.NoFocus
                    text: isHindi ? "पीछे" : "Back"
                    onClicked: if (root.currentStep > 0) root.currentStep -= 1
                }

                Item { Layout.fillWidth: true }

                GlassButton {
                    visible: root.currentStep === 1 && !(oobeBackend && oobeBackend.applyBusy)
                    text: isHindi ? "अभी छोड़ें (Skip)" : "Skip for now"
                    onClicked: root.currentStep = 2
                }

                GlassButton {
                    visible: root.currentStep < 3
                    enabled: root.currentStep < 3
                    focusPolicy: Qt.NoFocus
                    text: isHindi ? "आगे बढ़ें" : "Continue"
                    highlighted: true
                    onClicked: {
                        if (root.currentStep < 3) {
                            root.currentStep += 1
                            if (root.currentStep === 1 && oobeBackend && oobeBackend.wifiList.length === 0) {
                                oobeBackend.scanWifi()
                            }
                        }
                    }
                }

                GlassButton {
                    visible: root.currentStep === 3
                    highlighted: true
                    enabled: root.isAccountReady
                    text: isHindi ? "सेटअप पूरा करें" : "Complete Setup"
                    onClicked: {
                        if (oobeBackend) {
                            oobeBackend.finishSetup(
                                root.accountFullName,
                                root.accountUsername,
                                root.accountPassword,
                                root.autoLoginEnabled,
                                root.selectedWorkspace,
                                root.selectedLanguage
                            )
                        }
                    }
                }
            }
        }
    }
}
