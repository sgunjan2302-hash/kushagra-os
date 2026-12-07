import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../ui"

Window {
    id: root
    visible: false
    width: 430
    height: 760
    minimumWidth: 340
    minimumHeight: 440
    flags: Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    title: "Ai साथी"

    property bool isHindi: kaiBackend.isHindi
    property bool isLight: kaiBackend.isLightTheme
    property bool showKeyModal: false
    property bool showApiKeyText: false
    property string suggestMode: ""
    property var suggestItems: []
    property int suggestIndex: 0

    readonly property color textPrimary: isLight ? KushagraTokens.lightMicaText : KushagraTokens.deepMicaText
    readonly property color textSecondary: isLight ? KushagraTokens.lightSecondaryText : KushagraTokens.deepSecondaryText
    readonly property color textMuted: isLight ? "#475569" : KushagraTokens.deepSecondaryText
    readonly property color frameBg: isLight
        ? Qt.rgba(KushagraTokens.lightChromeGlassBg.r, KushagraTokens.lightChromeGlassBg.g, KushagraTokens.lightChromeGlassBg.b, 0.94)
        : Qt.rgba(KushagraTokens.deepChromeGlassBg.r, KushagraTokens.deepChromeGlassBg.g, KushagraTokens.deepChromeGlassBg.b, 0.92)
    readonly property color frameBorder: KushagraTokens.hairlineColor(!isLight)
    readonly property color panelBg: isLight ? KushagraTokens.lightViewBg : KushagraTokens.deepHeaderBg
    readonly property color cardSurface: isLight ? "#0C0F172A" : "#14FFFFFF"
    readonly property color cardBorder: isLight ? "#220F172A" : "#2DFFFFFF"
    readonly property color modalBg: isLight ? KushagraTokens.lightViewBg : KushagraTokens.deepMicaWindowBg
    readonly property color accentColor: isLight ? KushagraTokens.lightAccent : KushagraTokens.deepAccent
    readonly property color bronzeColor: isLight ? KushagraTokens.lightBronze : KushagraTokens.deepBronze

    onVisibleChanged: {
        if (visible) {
            enterAnim.restart()
        }
    }

    Shortcut {
        sequence: "Escape"
        onActivated: {
            if (root.suggestMode.length > 0) {
                root.suggestMode = ""
                root.suggestItems = []
            } else if (root.showKeyModal) {
                root.showKeyModal = false
            } else {
                Qt.quit()
            }
        }
    }

    palette.windowText: root.textPrimary
    palette.text: root.textPrimary
    palette.buttonText: root.textPrimary
    palette.button: root.isLight ? "#E2E8F0" : "#1E293B"
    palette.base: root.isLight ? "#FFFFFF" : "#0F172A"

    readonly property var slashCatalog: [
        { "insert": "/study", "label": "/study [on|off]", "desc": "Toggle Offline Socratic Tutor (Study Mode)" },
        { "insert": "/health", "label": "/health", "desc": "System health diagnostics" },
        { "insert": "/glass ", "label": "/glass [status|on|off]", "desc": "Toggle or inspect Liquid Glass" },
        { "insert": "/win11", "label": "/win11", "desc": "Switch desktop to Windows 11 layout" },
        { "insert": "/macglass", "label": "/macglass", "desc": "Switch desktop to Mac Glass layout" },
        { "insert": "/docs", "label": "/docs", "desc": "Enable Ask My Docs & list ~/Documents" },
        { "insert": "/rag_reindex incremental", "label": "/rag_reindex incremental", "desc": "Update local RAG document index" },
        { "insert": "/voice_model_pull recommended", "label": "/voice_model_pull recommended", "desc": "Install offline Hindi/English voice" },
        { "insert": "/dns status", "label": "/dns status", "desc": "Inspect Quad9 encrypted DNS" }
    ]

    function updateSuggestPopup(txt) {
        var beforeCursor = (txt || "").slice(0, promptInput.cursorPosition);
        if (beforeCursor.indexOf("/") === 0 && beforeCursor.indexOf(" ") === -1) {
            var q = beforeCursor.toLowerCase();
            var hits = [];
            for (var i = 0; i < root.slashCatalog.length; i++) {
                var item = root.slashCatalog[i];
                if (item.insert.toLowerCase().indexOf(q) === 0 || item.label.toLowerCase().indexOf(q) !== -1) {
                    hits.push({ "kind": "slash", "insert": item.insert, "label": item.label, "desc": item.desc, "path": "" });
                }
            }
            root.suggestMode = hits.length > 0 ? "slash" : "";
            root.suggestItems = hits;
            root.suggestIndex = 0;
            return;
        }
        var atMatch = beforeCursor.match(/(?:^|\s)@([^\s]*)$/);
        if (atMatch) {
            var dq = atMatch[1] || "";
            var docs = kaiBackend.listLocalDocs(dq);
            var out = [];
            for (var j = 0; j < docs.length; j++) {
                out.push({ "kind": "at", "insert": "", "icon": "text-x-generic", "label": docs[j].name, "desc": docs[j].rel, "path": docs[j].path });
            }
            root.suggestMode = out.length > 0 ? "at" : "";
            root.suggestItems = out;
            root.suggestIndex = 0;
            return;
        }
        root.suggestMode = "";
        root.suggestItems = [];
    }

    function applySuggestion(idx) {
        if (idx < 0 || idx >= root.suggestItems.length) return;
        var item = root.suggestItems[idx];
        var curPos = promptInput.cursorPosition;
        var fullTxt = promptInput.text;
        var before = fullTxt.slice(0, curPos);
        var after = fullTxt.slice(curPos);
        if (item.kind === "slash") {
            promptInput.text = item.insert + after;
            promptInput.cursorPosition = item.insert.length;
        } else {
            kaiBackend.attachDocument(item.path);
            var replaced = before.replace(/(?:^|\s)@([^\s]*)$/, function(m) {
                return m.charAt(0) === "@" ? "" : " ";
            });
            promptInput.text = replaced + after;
            promptInput.cursorPosition = replaced.length;
        }
        root.suggestMode = "";
        root.suggestItems = [];
        promptInput.forceActiveFocus();
    }

    component GlassButton: Button {
        id: btnControl
        property string iconName: ""
        property color iconColor: btnControl.highlighted ? "#FFFFFF" : root.textPrimary
        implicitHeight: 36
        leftPadding: KushagraTokens.space3
        rightPadding: KushagraTokens.space3
        topPadding: KushagraTokens.space1
        bottomPadding: KushagraTokens.space1
        hoverEnabled: true
        Accessible.name: btnControl.text.length > 0 ? btnControl.text : btnControl.iconName

        background: Rectangle {
            radius: KushagraTokens.radiusSm
            color: {
                if (!btnControl.enabled) {
                    return btnControl.highlighted ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.35) : (root.isLight ? "#0C0F172A" : "#10FFFFFF")
                }
                if (btnControl.highlighted) {
                    return btnControl.down ? KushagraTokens.lightAccentPressed : (btnControl.hovered ? (root.isLight ? KushagraTokens.lightAccentHover : KushagraTokens.deepAccentHover) : root.accentColor)
                }
                if (root.isLight) {
                    return btnControl.down ? "#240F172A" : (btnControl.hovered ? "#180F172A" : "#0D0F172A")
                }
                return btnControl.down ? "#30FFFFFF" : (btnControl.hovered ? "#24FFFFFF" : "#15FFFFFF")
            }
            border.color: {
                if (!btnControl.enabled) return root.isLight ? "#180F172A" : "#20FFFFFF"
                if (btnControl.highlighted) return btnControl.activeFocus ? root.textPrimary : root.accentColor
                return btnControl.activeFocus ? root.accentColor : (root.isLight ? "#280F172A" : "#30FFFFFF")
            }
            border.width: 1
        }

        contentItem: RowLayout {
            spacing: btnControl.text.length > 0 && btnControl.iconName.length > 0 ? KushagraTokens.space1 : 0
            Item { Layout.fillWidth: btnControl.text.length === 0 }
            Kirigami.Icon {
                visible: btnControl.iconName.length > 0
                source: btnControl.iconName
                isMask: true
                color: !btnControl.enabled ? root.textMuted : btnControl.iconColor
                Layout.preferredWidth: 14
                Layout.preferredHeight: 14
                Layout.alignment: Qt.AlignVCenter
            }
            Text {
                visible: btnControl.text.length > 0
                Layout.fillWidth: btnControl.text.length > 0
                text: btnControl.text
                font.family: "Inter"
                font.pixelSize: 12
                font.weight: btnControl.highlighted ? Font.Bold : Font.Medium
                color: {
                    if (!btnControl.enabled) return root.textMuted
                    return btnControl.highlighted ? "#FFFFFF" : root.textPrimary
                }
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }
            Item { Layout.fillWidth: btnControl.text.length === 0 }
        }
    }

    ListModel {
        id: chatModel
    }

    function findMessageIndex(msgId) {
        for (var i = chatModel.count - 1; i >= 0; i--) {
            if (chatModel.get(i).msgId === msgId) {
                return i
            }
        }
        return -1
    }

    function parseCitations(rawJson) {
        if (!rawJson || rawJson.length === 0) return []
        try {
            var parsed = JSON.parse(rawJson)
            return Array.isArray(parsed) ? parsed : []
        } catch (e) {
            return []
        }
    }

    function scrollToBottom() {
        Qt.callLater(function() {
            if (chatView.count > 0) {
                chatView.positionViewAtEnd()
            }
        })
    }

    Connections {
        target: kaiBackend

        function onMessageAdded(msg) {
            chatModel.append({
                "msgId": msg.msgId || "",
                "role": msg.role || "system",
                "msgType": msg.msgType || "chat",
                "text": msg.text || "",
                "streaming": Boolean(msg.streaming),
                "actionId": msg.actionId || "",
                "actionTitle": msg.actionTitle || "",
                "actionDesc": msg.actionDesc || "",
                "argsPretty": msg.argsPretty || "{}",
                "requiresPolkit": Boolean(msg.requiresPolkit),
                "cardStatus": msg.cardStatus || "",
                "cardOutput": msg.cardOutput || "",
                "cardOk": msg.cardOk === undefined ? true : Boolean(msg.cardOk),
                "citationsJson": msg.citationsJson || "[]"
            })
            root.scrollToBottom()
        }

        function onMessageUpdated(msgId, newText, streaming) {
            var idx = root.findMessageIndex(msgId)
            if (idx >= 0) {
                chatModel.setProperty(idx, "text", newText)
                chatModel.setProperty(idx, "streaming", streaming)
                root.scrollToBottom()
            }
        }

        function onMessageCitationsUpdated(msgId, citationsJson) {
            var idx = root.findMessageIndex(msgId)
            if (idx >= 0) {
                chatModel.setProperty(idx, "citationsJson", citationsJson)
                root.scrollToBottom()
            }
        }

        function onActionCardUpdated(cardId, status, output, ok) {
            var idx = root.findMessageIndex(cardId)
            if (idx >= 0) {
                chatModel.setProperty(idx, "cardStatus", status)
                chatModel.setProperty(idx, "cardOutput", output)
                chatModel.setProperty(idx, "cardOk", ok)
                root.scrollToBottom()
            }
        }

        function onMessagesCleared() {
            chatModel.clear()
        }

        function onVoiceTranscriptReady(text) {
            if (text && text.length > 0) {
                if (promptInput.text.trim().length > 0) {
                    promptInput.text = promptInput.text.trim() + " " + text
                } else {
                    promptInput.text = text
                }
                promptInput.forceActiveFocus()
            }
        }

        function onShowTriggered() {
            enterAnim.restart()
        }
    }

    // Main frosted-glass side drawer surface (Item wrapper avoids 3-level nested card Rectangles)
    Item {
        id: glassFrame
        anchors.fill: parent
        clip: true
        transform: Translate {
            id: drawerSlide
            x: 0
        }

        ParallelAnimation {
            id: enterAnim
            SpringAnimation {
                target: drawerSlide
                property: "x"
                from: KushagraMotion.reducedMotion ? 0 : 24
                to: 0
                spring: KushagraMotion.spatialOverviewSpring
                damping: KushagraMotion.spatialOverviewDamping
                epsilon: KushagraMotion.pixelEpsilon
            }
            NumberAnimation {
                target: glassFrame
                property: "opacity"
                from: KushagraMotion.reducedMotion ? 1.0 : 0.25
                to: 1.0
                duration: KushagraMotion.effectiveDuration(180)
                easing.type: Easing.OutCubic
            }
        }

        Rectangle {
            anchors.fill: parent
            z: -1
            radius: KushagraTokens.radiusLg
            color: root.frameBg
            border.color: root.frameBorder
            border.width: 1
        }

        // Top Indigo-Sapphire to Saffron architectural hairline
        Rectangle {
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 2
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: root.accentColor }
                GradientStop { position: 0.65; color: KushagraTokens.lightAccentSoft }
                GradientStop { position: 1.0; color: root.bronzeColor }
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: KushagraTokens.space3
            spacing: KushagraTokens.space2

            // Header bar with Wayland drag handle, language toggle, KWallet key & close
            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Item {
                    Layout.fillWidth: true
                    implicitHeight: 32

                    DragHandler {
                        target: null
                        onActiveChanged: if (active) root.startSystemMove()
                    }

                    RowLayout {
                        anchors.fill: parent
                        spacing: 8

                        Image {
                            source: kushagraLogoUrl
                            sourceSize.width: 24
                            sourceSize.height: 24
                            fillMode: Image.PreserveAspectFit
                            visible: status === Image.Ready
                        }

                        ColumnLayout {
                            spacing: 0
                            Text {
                                text: "Ai साथी"
                                color: root.textPrimary
                                font.pixelSize: 15
                                font.weight: Font.Bold
                            }
                            Text {
                                text: isPreviewMode ? "Kushagra OS • Preview" : "Kushagra OS • Wayland"
                                color: root.textMuted
                                font.pixelSize: 10
                            }
                        }

                        Item { Layout.fillWidth: true }
                    }
                }

                GlassButton {
                    text: root.isHindi ? "EN" : "हिन्दी"
                    Accessible.name: root.isHindi ? "Switch to English" : "हिन्दी में बदलें"
                    implicitHeight: 28
                    leftPadding: 10
                    rightPadding: 10
                    onClicked: kaiBackend.setHindi(!root.isHindi)
                }

                GlassButton {
                    text: root.isHindi ? "API की" : "API Key"
                    Accessible.name: root.isHindi ? "Cloud API Key settings" : "Cloud API Key settings"
                    implicitHeight: 28
                    leftPadding: 10
                    rightPadding: 10
                    onClicked: root.showKeyModal = true
                }

                MouseArea {
                    id: closeDrawerBtn
                    implicitWidth: 26
                    implicitHeight: 26
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: root.isHindi ? "Ai साथी बंद करें" : "Close Ai साथी"
                    onClicked: Qt.quit()

                    Rectangle {
                        anchors.fill: parent
                        radius: 8
                        color: closeDrawerBtn.containsMouse ? "#FF5F57" : root.cardSurface
                        border.width: 1
                        border.color: closeDrawerBtn.containsMouse ? Qt.rgba(0, 0, 0, 0.14) : root.cardBorder
                    }

                    Kirigami.Icon {
                        anchors.centerIn: parent
                        width: 13
                        height: 13
                        source: "window-close"
                        isMask: true
                        color: closeDrawerBtn.containsMouse ? "#3B0000" : root.textSecondary
                    }
                }
            }

            // Live Model Tier Badge + Engine / Voice / RAG status strip
            Item {
                Layout.fillWidth: true
                implicitHeight: statusCol.implicitHeight + KushagraTokens.space4

                Rectangle {
                    anchors.fill: parent
                    z: -1
                    radius: KushagraTokens.radiusMd
                    color: root.panelBg
                    border.color: root.cardBorder
                    border.width: 1
                }

                ColumnLayout {
                    id: statusCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: KushagraTokens.space2
                    spacing: KushagraTokens.space1

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: KushagraTokens.space1

                        // Tier Badge
                        Rectangle {
                            radius: KushagraTokens.radiusSm
                            implicitHeight: 24
                            implicitWidth: tierLbl.implicitWidth + KushagraTokens.space4
                            color: {
                                if (kaiBackend.tierNum === 1) return Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.16)
                                if (kaiBackend.tierNum === 2) return "#2215803D"
                                if (kaiBackend.tierNum === 3) return Qt.rgba(root.bronzeColor.r, root.bronzeColor.g, root.bronzeColor.b, 0.18)
                                return root.cardSurface
                            }
                            border.color: {
                                if (kaiBackend.tierNum === 1) return root.accentColor
                                if (kaiBackend.tierNum === 2) return "#22C55E"
                                if (kaiBackend.tierNum === 3) return root.bronzeColor
                                return "#64748B"
                            }
                            border.width: 1

                            Text {
                                id: tierLbl
                                anchors.centerIn: parent
                                text: kaiBackend.tierBadge
                                color: root.textPrimary
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                            }
                        }

                        // Engine & Idle RAM Badge
                        Rectangle {
                            Layout.fillWidth: true
                            radius: KushagraTokens.radiusSm
                            implicitHeight: 24
                            color: root.cardSurface
                            border.color: kaiBackend.engineOnline ? "#4422C55E" : "#44F59E0B"
                            border.width: 1

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: KushagraTokens.space2
                                anchors.rightMargin: KushagraTokens.space2
                                spacing: KushagraTokens.space1

                                Kirigami.Icon {
                                    Layout.preferredWidth: 10
                                    Layout.preferredHeight: 10
                                    source: kaiBackend.engineOnline ? "state-ok" : "state-warning"
                                    isMask: true
                                    color: kaiBackend.engineOnline ? "#22C55E" : "#F59E0B"
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: kaiBackend.engineStatusText
                                    color: root.textSecondary
                                    font.pixelSize: 11
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        GlassButton {
                            iconName: "view-refresh"
                            text: ""
                            Accessible.name: root.isHindi ? "इंजन स्थिति ताज़ा करें" : "Refresh engine status"
                            implicitWidth: 26
                            implicitHeight: 24
                            leftPadding: 0
                            rightPadding: 0
                            onClicked: kaiBackend.refreshStatus()
                        }
                    }

                    // Voice & Local RAG Compact Status Pills
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Rectangle {
                            Layout.fillWidth: true
                            radius: 7
                            implicitHeight: 22
                            color: root.cardSurface
                            border.color: kaiBackend.voiceOnline ? (kaiBackend.voiceAsrReady ? "#4422C55E" : "#44F59E0B") : root.cardBorder
                            border.width: 1

                            Text {
                                anchors.fill: parent
                                anchors.leftMargin: 7
                                anchors.rightMargin: 7
                                verticalAlignment: Text.AlignVCenter
                                text: kaiBackend.voiceStatusText
                                color: kaiBackend.voiceOnline ? root.textSecondary : root.textMuted
                                font.pixelSize: 10
                                elide: Text.ElideRight
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            radius: 7
                            implicitHeight: 22
                            color: root.cardSurface
                            border.color: kaiBackend.ragOnline ? "#4438BDF8" : root.cardBorder
                            border.width: 1

                            Text {
                                anchors.fill: parent
                                anchors.leftMargin: 7
                                anchors.rightMargin: 7
                                verticalAlignment: Text.AlignVCenter
                                text: kaiBackend.ragStatusText
                                color: kaiBackend.ragOnline ? root.textSecondary : root.textMuted
                                font.pixelSize: 10
                                elide: Text.ElideRight
                            }
                        }
                    }

                    // Hardware summary / offline engine quick action
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6
                        visible: kaiBackend.tierDetail.length > 0 || !kaiBackend.engineOnline

                        Text {
                            Layout.fillWidth: true
                            text: kaiBackend.engineOnline
                                  ? kaiBackend.tierDetail
                                  : (root.isHindi
                                     ? "स्थानीय इंजन बंद है — 'Start' दबाएं या Cloud Key सेट करें"
                                     : "Local engine offline — start service or add Cloud API key")
                            color: kaiBackend.engineOnline ? root.textMuted : (root.isLight ? "#B45309" : "#FBBF24")
                            font.pixelSize: 10
                            elide: Text.ElideRight
                        }

                        GlassButton {
                            visible: !kaiBackend.engineOnline
                            text: root.isHindi ? "शुरू करें" : "Start"
                            implicitHeight: 22
                            leftPadding: 8
                            rightPadding: 8
                            onClicked: kaiBackend.startEngineService()
                        }
                    }
                }
            }

            // Chat & Action Confirmation Card Stream
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                Rectangle {
                    anchors.fill: parent
                    z: -1
                    radius: KushagraTokens.radiusMd
                    color: root.isLight ? "#B8FFFFFF" : "#0CFFFFFF"
                    border.color: root.cardBorder
                    border.width: 1
                }

                // Empty welcome state
                ColumnLayout {
                    anchors.centerIn: parent
                    width: parent.width - 48
                    spacing: 10
                    visible: chatModel.count === 0

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: root.isHindi
                              ? "नमस्ते! मैं Ai साथी हूँ।"
                              : "Namaste! I am Ai साथी."
                        color: root.textPrimary
                        font.pixelSize: 17
                        font.weight: Font.Bold
                    }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap
                        text: root.isHindi
                              ? "हिन्दी, Hinglish या English में लिखें। `@` से दस्तावेज़ जोड़ें या `/` से कमांड चुनें।"
                              : "Ask in English, Hindi, or Hinglish. Type `@` to attach a doc or `/` for quick commands."
                        color: root.textMuted
                        font.pixelSize: 12
                    }

                    Flow {
                        Layout.fillWidth: true
                        Layout.topMargin: 4
                        spacing: 6

                        Repeater {
                            model: root.isHindi
                                   ? ["सिस्टम हेल्थ जांचें", "Mac Glass लेआउट लगाएं", "ऑफ़लाइन वॉइस मदद"]
                                   : ["Run system health check", "Switch to Mac Glass layout", "How do Spaces work?"]
                            delegate: Button {
                                required property string modelData
                                implicitHeight: 26
                                leftPadding: 10
                                rightPadding: 10
                                hoverEnabled: true
                                text: modelData
                                Accessible.name: modelData
                                onClicked: kaiBackend.submitMessage(modelData)
                                background: Rectangle {
                                    radius: 13
                                    color: parent.hovered ? "#28FF9933" : root.cardSurface
                                    border.color: parent.hovered ? root.accentColor : root.cardBorder
                                }
                                contentItem: Text {
                                    text: parent.text
                                    color: root.textSecondary
                                    font.pixelSize: 11
                                    verticalAlignment: Text.AlignVCenter
                                }
                            }
                        }
                    }
                }

                ListView {
                    id: chatView
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 10
                    model: chatModel
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    delegate: Item {
                        id: rowDelegate
                        width: ListView.view ? ListView.view.width : 360
                        implicitHeight: {
                            if (model.msgType === "action_card") return actionCardRect.implicitHeight
                            if (model.msgType === "notice") return noticeRect.implicitHeight
                            return bubbleRect.implicitHeight
                        }

                        // 1. Standard User / Assistant Chat Bubble (+ Page-Cited RAG Chips & Speak Button)
                        Rectangle {
                            id: bubbleRect
                            visible: model.msgType === "chat"
                            property var citedSources: root.parseCitations(model.citationsJson)
                            width: Math.min(rowDelegate.width - 24, Math.max(165, Math.max(naturalWidthProbe.implicitWidth + 28, citedSources.length > 0 ? 290 : 0)))
                            anchors.right: model.role === "user" ? parent.right : undefined
                            anchors.rightMargin: model.role === "user" ? 10 : 0
                            anchors.left: model.role !== "user" ? parent.left : undefined
                            implicitHeight: msgCol.implicitHeight + 18
                            radius: 12
                            color: model.role === "user"
                                ? (root.isLight ? "#22FF9933" : "#2BFF9933")
                                : (root.isLight ? "#EEFFFFFF" : "#18FFFFFF")
                            border.color: model.role === "user" ? "#66FF9933" : root.cardBorder
                            border.width: 1

                            Text {
                                id: naturalWidthProbe
                                visible: false
                                text: model.text
                                font.pixelSize: 13
                            }

                            ColumnLayout {
                                id: msgCol
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: 9
                                spacing: 5

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6

                                    Text {
                                        Layout.fillWidth: true
                                        text: model.role === "user"
                                              ? (root.isHindi ? "आप" : "You")
                                              : (model.streaming ? "Ai साथी • ..." : "Ai साथी")
                                        color: model.role === "user"
                                            ? (root.isLight ? "#9A3412" : "#FFBD73")
                                            : (root.isLight ? "#047857" : "#34D399")
                                        font.pixelSize: 10
                                        font.weight: Font.Bold
                                    }

                                    GlassButton {
                                        id: copyMsgBtn
                                        property bool copied: false
                                        visible: !model.streaming && model.text.length > 0
                                        iconName: copied ? "dialog-ok-apply" : "edit-copy"
                                        text: ""
                                        Accessible.name: copied ? "Copied message" : "Copy message"
                                        implicitHeight: 20
                                        implicitWidth: 28
                                        leftPadding: 2
                                        rightPadding: 2
                                        topPadding: 0
                                        bottomPadding: 0
                                        onClicked: {
                                            if (kaiBackend.copyToClipboard(model.text)) {
                                                copyMsgBtn.copied = true
                                                copyResetTimer.restart()
                                            }
                                        }
                                        Timer {
                                            id: copyResetTimer
                                            interval: 1400
                                            onTriggered: copyMsgBtn.copied = false
                                        }
                                    }

                                    GlassButton {
                                        visible: model.role === "assistant" && !model.streaming && model.text.length > 0
                                        enabled: !kaiBackend.ttsSpeaking
                                        iconName: "audio-volume-high"
                                        text: kaiBackend.ttsSpeaking ? "..." : ""
                                        Accessible.name: root.isHindi ? "उत्तर बोलकर सुनें" : "Read response aloud"
                                        implicitHeight: 20
                                        implicitWidth: kaiBackend.ttsSpeaking ? 36 : 28
                                        leftPadding: 2
                                        rightPadding: 2
                                        topPadding: 0
                                        bottomPadding: 0
                                        onClicked: kaiBackend.speakText(model.text)
                                    }
                                }

                                TextEdit {
                                    id: msgEdit
                                    Layout.fillWidth: true
                                    readOnly: true
                                    cursorVisible: false
                                    selectByMouse: true
                                    wrapMode: TextEdit.Wrap
                                    textFormat: (model.role === "assistant" && !model.streaming) ? TextEdit.MarkdownText : TextEdit.PlainText
                                    text: model.text
                                    color: root.textPrimary
                                    selectionColor: "#66FF9933"
                                    font.pixelSize: 13
                                }

                                // Page-Cited RAG Chips (`filename.pdf · p.N`)
                                Flow {
                                    visible: bubbleRect.citedSources.length > 0
                                    Layout.fillWidth: true
                                    spacing: 5

                                    Repeater {
                                        model: bubbleRect.citedSources

                                        delegate: Button {
                                            required property var modelData
                                            implicitHeight: 22
                                            leftPadding: 8
                                            rightPadding: 8
                                            topPadding: 2
                                            bottomPadding: 2
                                            hoverEnabled: true
                                            text: modelData.label || (modelData.filename + " · p." + modelData.page)
                                            Accessible.name: "Open cited document " + text
                                            onClicked: kaiBackend.openRagSource(modelData.path || "")
                                            background: Rectangle {
                                                radius: 11
                                                color: parent.hovered ? "#3338BDF8" : "#1C38BDF8"
                                                border.color: parent.hovered ? "#38BDF8" : "#5538BDF8"
                                                border.width: 1
                                            }
                                            contentItem: RowLayout {
                                                spacing: 4
                                                Kirigami.Icon {
                                                    Layout.preferredWidth: 11
                                                    Layout.preferredHeight: 11
                                                    source: "text-x-generic"
                                                    isMask: true
                                                    color: "#BAE6FD"
                                                }
                                                Text {
                                                    text: parent.parent.text
                                                    color: "#BAE6FD"
                                                    font.pixelSize: 10
                                                    font.weight: Font.Medium
                                                    verticalAlignment: Text.AlignVCenter
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        // 2. System / Validation Notice
                        Rectangle {
                            id: noticeRect
                            visible: model.msgType === "notice"
                            width: rowDelegate.width
                            implicitHeight: noticeTxt.implicitHeight + 16
                            radius: 10
                            color: model.cardOk ? (root.isLight ? "#1F16A34A" : "#1A138808") : (root.isLight ? "#20DC2626" : "#22EF4444")
                            border.color: model.cardOk ? "#5522C55E" : "#66EF4444"
                            border.width: 1

                            Text {
                                id: noticeTxt
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: 8
                                wrapMode: Text.WordWrap
                                text: model.text
                                color: model.cardOk ? (root.isLight ? "#14532D" : "#BBF7D0") : (root.isLight ? "#7F1D1D" : "#FECACA")
                                font.pixelSize: 11
                            }
                        }

                        // 3. Interactive Action Confirmation Card (Approve & Run / Cancel)
                        Rectangle {
                            id: actionCardRect
                            visible: model.msgType === "action_card"
                            width: rowDelegate.width
                            implicitHeight: cardCol.implicitHeight + 22
                            radius: 13
                            color: root.panelBg
                            border.color: {
                                if (model.cardStatus === "completed") return "#22C55E"
                                if (model.cardStatus === "failed") return "#EF4444"
                                if (model.cardStatus === "cancelled") return "#475569"
                                return "#FF9933"
                            }
                            border.width: 1.5

                            ColumnLayout {
                                id: cardCol
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: 11
                                spacing: 8

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6

                                    Rectangle {
                                        radius: 6
                                        implicitHeight: 20
                                        implicitWidth: badgeLbl.implicitWidth + 12
                                        color: "#26FF9933"
                                        border.color: "#88FF9933"
                                        border.width: 1

                                        Text {
                                            id: badgeLbl
                                            anchors.centerIn: parent
                                            text: root.isHindi ? "कार्रवाई पुष्टि" : "ACTION CONFIRMATION"
                                            color: root.isLight ? "#9A3412" : "#FFBD73"
                                            font.pixelSize: 10
                                            font.weight: Font.Bold
                                        }
                                    }

                                    Item { Layout.fillWidth: true }

                                    Rectangle {
                                        radius: 6
                                        implicitHeight: 20
                                        implicitWidth: stLbl.implicitWidth + 12
                                        color: {
                                            if (model.cardStatus === "completed") return "#2622C55E"
                                            if (model.cardStatus === "failed") return "#26EF4444"
                                            if (model.cardStatus === "running") return "#2638BDF8"
                                            if (model.cardStatus === "cancelled") return "#2264748B"
                                            return "#22F59E0B"
                                        }

                                        Text {
                                            id: stLbl
                                            anchors.centerIn: parent
                                            text: {
                                                if (model.cardStatus === "running") return root.isHindi ? "चल रहा है..." : "Running..."
                                                if (model.cardStatus === "completed") return root.isHindi ? "पूर्ण" : "Completed"
                                                if (model.cardStatus === "failed") return root.isHindi ? "विफल" : "Failed"
                                                if (model.cardStatus === "cancelled") return root.isHindi ? "रद्द" : "Cancelled"
                                                return root.isHindi ? "अनुमति प्रतीक्षित" : "Needs Approval"
                                            }
                                            color: root.textPrimary
                                            font.pixelSize: 10
                                            font.weight: Font.DemiBold
                                        }
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: "/" + model.actionId + "  —  " + model.actionTitle
                                    color: root.textPrimary
                                    font.pixelSize: 13
                                    font.weight: Font.Bold
                                    wrapMode: Text.WordWrap
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: model.actionDesc
                                    color: root.textSecondary
                                    font.pixelSize: 11
                                    wrapMode: Text.WordWrap
                                }

                                Rectangle {
                                    Layout.fillWidth: true
                                    implicitHeight: argsTxt.implicitHeight + 12
                                    radius: 8
                                    color: root.cardSurface
                                    border.color: root.cardBorder

                                    TextEdit {
                                        id: argsTxt
                                        anchors.left: parent.left
                                        anchors.right: parent.right
                                        anchors.top: parent.top
                                        anchors.margins: 6
                                        readOnly: true
                                        selectByMouse: true
                                        wrapMode: TextEdit.Wrap
                                        text: model.argsPretty
                                        color: root.textSecondary
                                        font.pixelSize: 11
                                        font.family: "monospace"
                                    }
                                }

                                Text {
                                    visible: model.requiresPolkit
                                    Layout.fillWidth: true
                                    text: root.isHindi
                                          ? "सुरक्षा: यह क्रिया Polkit अनुमति मांग सकती है (k-ai-broker --approved)।"
                                          : "Security: May prompt via Polkit (executed via k-ai-broker --approved)."
                                    color: root.isLight ? "#B45309" : "#FBBF24"
                                    font.pixelSize: 10
                                    wrapMode: Text.WordWrap
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8
                                    visible: model.cardStatus === "pending"

                                    GlassButton {
                                        Layout.fillWidth: true
                                        highlighted: true
                                        text: root.isHindi ? "स्वीकृत करें व चलाएं" : "Approve & Run"
                                        onClicked: kaiBackend.approveAction(model.msgId)
                                    }

                                    GlassButton {
                                        Layout.fillWidth: true
                                        text: root.isHindi ? "रद्द करें" : "Cancel"
                                        onClicked: kaiBackend.cancelAction(model.msgId)
                                    }
                                }

                                Rectangle {
                                    visible: model.cardOutput.length > 0
                                    Layout.fillWidth: true
                                    implicitHeight: outTxt.implicitHeight + 12
                                    radius: 8
                                    color: model.cardOk ? (root.isLight ? "#1816A34A" : "#1622C55E") : (root.isLight ? "#18DC2626" : "#1CEF4444")
                                    border.color: model.cardOk ? "#4422C55E" : "#55EF4444"

                                    TextEdit {
                                        id: outTxt
                                        anchors.left: parent.left
                                        anchors.right: cardCopyBtn.left
                                        anchors.top: parent.top
                                        anchors.margins: 6
                                        readOnly: true
                                        selectByMouse: true
                                        wrapMode: TextEdit.Wrap
                                        text: model.cardOutput
                                        color: model.cardOk ? (root.isLight ? "#14532D" : "#DCFCE7") : (root.isLight ? "#7F1D1D" : "#FEE2E2")
                                        font.pixelSize: 11
                                        font.family: "monospace"
                                    }

                                    GlassButton {
                                        id: cardCopyBtn
                                        property bool copied: false
                                        anchors.top: parent.top
                                        anchors.right: parent.right
                                        anchors.margins: 4
                                        iconName: copied ? "dialog-ok-apply" : "edit-copy"
                                        text: ""
                                        Accessible.name: copied ? "Copied command output" : "Copy command output"
                                        implicitWidth: 26
                                        implicitHeight: 22
                                        leftPadding: 0
                                        rightPadding: 0
                                        onClicked: {
                                            if (kaiBackend.copyToClipboard(model.cardOutput)) {
                                                cardCopyBtn.copied = true
                                                cardCopyTimer.restart()
                                            }
                                        }
                                        Timer {
                                            id: cardCopyTimer
                                            interval: 1400
                                            onTriggered: cardCopyBtn.copied = false
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Voice, RAG & Study Mode Toggles ("Ask My Docs", "Study Mode", Voice Lang, TTS Read-Aloud)
            Flow {
                Layout.fillWidth: true
                spacing: 6

                Button {
                    id: askDocsBtn
                    implicitHeight: 26
                    leftPadding: 10
                    rightPadding: 10
                    hoverEnabled: true
                    text: root.isHindi ? "मेरे दस्तावेज़ (RAG)" : "Ask My Docs"
                    Accessible.name: text
                    onClicked: kaiBackend.setAskMyDocs(!kaiBackend.askMyDocs)
                    background: Rectangle {
                        radius: 13
                        color: kaiBackend.askMyDocs ? "#3338BDF8" : (askDocsBtn.hovered ? (root.isLight ? "#180F172A" : "#22FFFFFF") : root.cardSurface)
                        border.color: kaiBackend.askMyDocs ? "#38BDF8" : root.cardBorder
                        border.width: 1
                    }
                    contentItem: RowLayout {
                        spacing: 5
                        Kirigami.Icon {
                            Layout.preferredWidth: 12
                            Layout.preferredHeight: 12
                            source: kaiBackend.askMyDocs ? "dialog-ok-apply" : "document-open"
                            isMask: true
                            color: kaiBackend.askMyDocs ? (root.isLight ? "#0369A1" : "#BAE6FD") : root.textSecondary
                        }
                        Text {
                            text: askDocsBtn.text
                            color: kaiBackend.askMyDocs ? (root.isLight ? "#0369A1" : "#BAE6FD") : root.textSecondary
                            font.pixelSize: 11
                            font.weight: kaiBackend.askMyDocs ? Font.Bold : Font.Medium
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }

                Button {
                    id: studyModeBtn
                    implicitHeight: 26
                    leftPadding: 10
                    rightPadding: 10
                    hoverEnabled: true
                    text: root.isHindi ? "अध्ययन मोड" : "Study Mode"
                    Accessible.name: root.isHindi ? "अध्ययन मोड (Socratic Tutor) बदलें" : "Toggle Study Mode (Offline Socratic Tutor)"
                    onClicked: kaiBackend.setStudyMode(!kaiBackend.studyMode)
                    background: Rectangle {
                        radius: 13
                        color: kaiBackend.studyMode ? "#33FF9933" : (studyModeBtn.hovered ? (root.isLight ? "#180F172A" : "#22FFFFFF") : root.cardSurface)
                        border.color: kaiBackend.studyMode ? root.accentColor : root.cardBorder
                        border.width: 1
                    }
                    contentItem: RowLayout {
                        spacing: 5
                        Kirigami.Icon {
                            Layout.preferredWidth: 12
                            Layout.preferredHeight: 12
                            source: "help-contents"
                            isMask: true
                            color: kaiBackend.studyMode ? (root.isLight ? "#9A3412" : "#FFBD73") : root.textSecondary
                        }
                        Text {
                            text: studyModeBtn.text
                            color: kaiBackend.studyMode ? (root.isLight ? "#9A3412" : "#FFBD73") : root.textSecondary
                            font.pixelSize: 11
                            font.weight: kaiBackend.studyMode ? Font.Bold : Font.Medium
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }

                Button {
                    id: ttsToggleBtn
                    implicitHeight: 26
                    leftPadding: 10
                    rightPadding: 10
                    hoverEnabled: true
                    text: root.isHindi ? "बोलकर सुनें" : "Read Aloud"
                    Accessible.name: text
                    onClicked: kaiBackend.setTtsAutoRead(!kaiBackend.ttsAutoRead)
                    background: Rectangle {
                        radius: 13
                        color: kaiBackend.ttsAutoRead ? "#2E22C55E" : (ttsToggleBtn.hovered ? (root.isLight ? "#180F172A" : "#22FFFFFF") : root.cardSurface)
                        border.color: kaiBackend.ttsAutoRead ? "#22C55E" : root.cardBorder
                        border.width: 1
                    }
                    contentItem: RowLayout {
                        spacing: 5
                        Kirigami.Icon {
                            Layout.preferredWidth: 12
                            Layout.preferredHeight: 12
                            source: kaiBackend.ttsAutoRead ? "audio-volume-high" : "audio-volume-muted"
                            isMask: true
                            color: kaiBackend.ttsAutoRead ? (root.isLight ? "#15803D" : "#BBF7D0") : root.textSecondary
                        }
                        Text {
                            text: ttsToggleBtn.text
                            color: kaiBackend.ttsAutoRead ? (root.isLight ? "#15803D" : "#BBF7D0") : root.textSecondary
                            font.pixelSize: 11
                            font.weight: kaiBackend.ttsAutoRead ? Font.Bold : Font.Medium
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }

                Button {
                    id: voiceLangBtn
                    implicitHeight: 26
                    leftPadding: 9
                    rightPadding: 9
                    hoverEnabled: true
                    text: kaiBackend.voiceLang.toUpperCase()
                    Accessible.name: "Cycle voice recognition language (" + text + ")"
                    onClicked: kaiBackend.cycleVoiceLang()
                    background: Rectangle {
                        radius: 13
                        color: voiceLangBtn.hovered ? (root.isLight ? "#180F172A" : "#22FFFFFF") : root.cardSurface
                        border.color: root.cardBorder
                        border.width: 1
                    }
                    contentItem: RowLayout {
                        spacing: 5
                        Kirigami.Icon {
                            Layout.preferredWidth: 12
                            Layout.preferredHeight: 12
                            source: "preferences-desktop-locale"
                            isMask: true
                            color: root.textSecondary
                        }
                        Text {
                            text: voiceLangBtn.text
                            color: root.textSecondary
                            font.pixelSize: 10
                            font.weight: Font.Medium
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }
            }

            // Quick Slash Command Chips (clean wrapping flow — zero clipped edge overflow)
            Flow {
                id: chipsRow
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: [
                        "/study",
                        "/health",
                        "/glass status",
                        "/macglass",
                        "/win11",
                        "/docs",
                        "/dns status",
                        "/scan"
                    ]

                    delegate: Button {
                        required property string modelData
                        implicitHeight: 25
                        leftPadding: 10
                        rightPadding: 10
                        hoverEnabled: true
                        text: modelData
                        Accessible.name: "Quick command " + modelData
                        onClicked: {
                            if (modelData !== "/scan" && modelData !== "/convert") {
                                kaiBackend.submitMessage(modelData)
                            } else {
                                promptInput.text = modelData + " ~/"
                                promptInput.forceActiveFocus()
                            }
                        }
                        background: Rectangle {
                            radius: 12.5
                            color: parent.hovered ? "#28FF9933" : root.cardSurface
                            border.color: parent.hovered ? root.accentColor : root.cardBorder
                        }
                        contentItem: Text {
                            text: parent.text
                            color: root.textSecondary
                            font.pixelSize: 11
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }
            }

            // Live Hindi/Hinglish Voice Recording + Animated Equalizer Banner
            Rectangle {
                visible: kaiBackend.voiceRecording || kaiBackend.voiceBusy || kaiBackend.voiceTranscriptPreview.length > 0
                Layout.fillWidth: true
                implicitHeight: 34
                radius: 9
                color: kaiBackend.voiceRecording ? "#2AEF4444" : "#22FF9933"
                border.color: kaiBackend.voiceRecording ? "#EF4444" : "#66FF9933"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 6
                    spacing: 8

                    Row {
                        id: voiceEqRow
                        visible: kaiBackend.voiceRecording
                        spacing: 2
                        Layout.alignment: Qt.AlignVCenter

                        Repeater {
                            model: [0.55, 0.90, 1.0, 0.78, 0.48]
                            delegate: Rectangle {
                                required property real modelData
                                anchors.bottom: parent.bottom
                                width: 3
                                radius: 1.5
                                color: "#EF4444"
                                height: 6 + Math.round(14 * Math.max(0.10, kaiBackend.voiceLevel * modelData))
                                Behavior on height {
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

                    Rectangle {
                        visible: !kaiBackend.voiceRecording
                        width: 8
                        height: 8
                        radius: 4
                        color: "#FF9933"
                    }

                    Text {
                        Layout.fillWidth: true
                        text: kaiBackend.voiceTranscriptPreview
                        color: root.textPrimary
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }

                    GlassButton {
                        visible: !kaiBackend.voiceRecording && !kaiBackend.voiceBusy
                        iconName: "window-close"
                        text: ""
                        Accessible.name: "Dismiss voice transcript"
                        implicitWidth: 24
                        implicitHeight: 22
                        leftPadding: 0
                        rightPadding: 0
                        onClicked: kaiBackend.clearVoicePreview()
                    }
                }
            }

            // Attached @Documents Chips Row
            Flow {
                visible: kaiBackend.attachedDocs.length > 0
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: kaiBackend.attachedDocs
                    delegate: Rectangle {
                        required property var modelData
                        implicitHeight: 24
                        implicitWidth: docRow.implicitWidth + 14
                        radius: 12
                        color: root.isLight ? "#1E0284C7" : "#2638BDF8"
                        border.color: "#5538BDF8"
                        border.width: 1

                        RowLayout {
                            id: docRow
                            anchors.centerIn: parent
                            spacing: 5
                            Kirigami.Icon {
                                Layout.preferredWidth: 12
                                Layout.preferredHeight: 12
                                source: "text-x-generic"
                                isMask: true
                                color: root.isLight ? "#0369A1" : "#BAE6FD"
                            }
                            Text {
                                text: modelData.name || "doc"
                                color: root.isLight ? "#0369A1" : "#BAE6FD"
                                font.pixelSize: 11
                                font.weight: Font.Medium
                            }
                            MouseArea {
                                width: 14
                                height: 14
                                cursorShape: Qt.PointingHandCursor
                                Accessible.role: Accessible.Button
                                Accessible.name: "Remove attached document " + (modelData.name || "doc")
                                onClicked: kaiBackend.removeAttachedDoc(modelData.path || "")
                                Kirigami.Icon {
                                    anchors.centerIn: parent
                                    width: 10
                                    height: 10
                                    source: "window-close"
                                    isMask: true
                                    color: root.isLight ? "#0369A1" : "#BAE6FD"
                                }
                            }
                        }
                    }
                }
            }

            // Attached Context Chip (from FollowAlong or Read Screen OCR)
            Rectangle {
                visible: kaiBackend.attachedContext.length > 0
                Layout.fillWidth: true
                implicitHeight: 32
                radius: 9
                color: root.isLight ? "#1F16A34A" : "#1E138808"
                border.color: "#5522C55E"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 6
                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        text: (root.isHindi ? "संलग्न संदर्भ: " : "Context: ")
                              + kaiBackend.attachedContext.replace(/\n/g, " ")
                        color: root.isLight ? "#14532D" : "#BBF7D0"
                        font.pixelSize: 11
                        elide: Text.ElideRight
                    }

                    GlassButton {
                        iconName: "window-close"
                        text: ""
                        Accessible.name: "Clear attached context"
                        implicitWidth: 24
                        implicitHeight: 22
                        leftPadding: 0
                        rightPadding: 0
                        onClicked: kaiBackend.clearContext()
                    }
                }
            }

            // Non-clipping Slash Command (`/`) & Document (`@`) Picker Panel
            Rectangle {
                visible: root.suggestMode.length > 0 && root.suggestItems.length > 0
                Layout.fillWidth: true
                implicitHeight: Math.min(180, suggestList.contentHeight + 8)
                radius: 11
                color: root.modalBg
                border.color: root.accentColor
                border.width: 1
                clip: true

                ListView {
                    id: suggestList
                    anchors.fill: parent
                    anchors.margins: 4
                    model: root.suggestItems
                    currentIndex: root.suggestIndex
                    delegate: MouseArea {
                        required property var modelData
                        required property int index
                        width: suggestList.width
                        height: 30
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.MenuItem
                        Accessible.name: (modelData.label || "") + " " + (modelData.desc || "")
                        onEntered: root.suggestIndex = index
                        onClicked: root.applySuggestion(index)

                        Rectangle {
                            anchors.fill: parent
                            radius: 7
                            color: index === root.suggestIndex
                                ? (root.isLight ? "#22FF9933" : "#2CFF9933")
                                : "transparent"
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            spacing: 8
                            Kirigami.Icon {
                                visible: (modelData.icon || "").length > 0
                                Layout.preferredWidth: 13
                                Layout.preferredHeight: 13
                                source: modelData.icon || ""
                                isMask: true
                                color: root.textSecondary
                            }
                            Text {
                                text: modelData.label || ""
                                color: root.textPrimary
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                            }
                            Text {
                                Layout.fillWidth: true
                                text: modelData.desc || ""
                                color: root.textMuted
                                font.pixelSize: 10
                                elide: Text.ElideRight
                                horizontalAlignment: Text.AlignRight
                            }
                        }
                    }
                }
            }

            // Input TextArea Dock
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: Math.min(110, Math.max(54, promptInput.contentHeight + 16))
                radius: 12
                color: root.cardSurface
                border.color: promptInput.activeFocus ? root.accentColor : root.cardBorder
                border.width: 1

                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 8
                    clip: true

                    TextArea {
                        id: promptInput
                        Accessible.name: root.isHindi ? "Ai साथी को संदेश लिखें" : "Message Ai साथी"
                        placeholderText: root.isHindi
                            ? "संदेश लिखें, `@` से फ़ाइल या `/` से कमांड चुनें..."
                            : "Ask Ai साथी, type `@` for docs or `/` for commands..."
                        placeholderTextColor: root.textMuted
                        color: root.textPrimary
                        font.pixelSize: 13
                        wrapMode: TextArea.Wrap
                        background: Item {}
                        onTextChanged: root.updateSuggestPopup(promptInput.text)

                        Keys.onPressed: function(event) {
                            if (root.suggestMode.length > 0 && root.suggestItems.length > 0) {
                                if (event.key === Qt.Key_Down) {
                                    event.accepted = true
                                    root.suggestIndex = (root.suggestIndex + 1) % root.suggestItems.length
                                    return
                                }
                                if (event.key === Qt.Key_Up) {
                                    event.accepted = true
                                    root.suggestIndex = (root.suggestIndex - 1 + root.suggestItems.length) % root.suggestItems.length
                                    return
                                }
                                if (event.key === Qt.Key_Tab || ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && !(event.modifiers & Qt.ShiftModifier))) {
                                    event.accepted = true
                                    root.applySuggestion(root.suggestIndex)
                                    return
                                }
                            }
                            if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                                    && !(event.modifiers & Qt.ShiftModifier)) {
                                event.accepted = true
                                var txt = promptInput.text
                                promptInput.text = ""
                                root.suggestMode = ""
                                kaiBackend.submitMessage(txt)
                            }
                        }
                    }
                }
            }

            // Bottom Action Toolbar: Push-to-Talk Mic + Read Screen (OCR) + Clear + Send
            Flow {
                Layout.fillWidth: true
                spacing: 6

                Button {
                    id: pttBtn
                    implicitHeight: 34
                    leftPadding: 10
                    rightPadding: 10
                    hoverEnabled: true
                    enabled: !kaiBackend.voiceBusy && !kaiBackend.chatBusy
                    text: kaiBackend.voiceRecording
                          ? (root.isHindi ? "रोकें" : "Stop")
                          : (kaiBackend.voiceBusy
                             ? (root.isHindi ? "लिख रहा..." : "STT...")
                             : (root.isHindi ? "बोलें" : "Mic"))
                    Accessible.name: kaiBackend.voiceRecording
                        ? (root.isHindi ? "वॉइस रिकॉर्डिंग रोकें" : "Stop voice recording")
                        : (root.isHindi ? "पुश-टू-टॉक वॉइस इनपुट" : "Push to talk microphone")
                    onClicked: kaiBackend.toggleVoiceRecording()
                    background: Rectangle {
                        radius: 9
                        color: kaiBackend.voiceRecording
                               ? (pttBtn.hovered ? "#DC2626" : "#EF4444")
                               : (pttBtn.hovered ? (root.isLight ? "#180F172A" : "#24FFFFFF") : root.cardSurface)
                        border.color: kaiBackend.voiceRecording ? "#FCA5A5" : root.cardBorder
                        border.width: 1
                    }
                    contentItem: RowLayout {
                        spacing: 5
                        Kirigami.Icon {
                            Layout.preferredWidth: 13
                            Layout.preferredHeight: 13
                            source: kaiBackend.voiceRecording ? "media-playback-stop" : "microphone-sensitivity-high"
                            isMask: true
                            color: !pttBtn.enabled ? root.textMuted : (kaiBackend.voiceRecording ? "#FFFFFF" : root.textPrimary)
                        }
                        Text {
                            text: pttBtn.text
                            font.pixelSize: 12
                            font.weight: kaiBackend.voiceRecording ? Font.Bold : Font.Medium
                            color: !pttBtn.enabled ? root.textMuted : (kaiBackend.voiceRecording ? "#FFFFFF" : root.textPrimary)
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }

                GlassButton {
                    enabled: !kaiBackend.ocrBusy
                    text: kaiBackend.ocrBusy
                          ? (root.isHindi ? "OCR जारी..." : "Reading...")
                          : (root.isHindi ? "स्क्रीन OCR" : "Read Screen")
                    onClicked: kaiBackend.triggerOcr()
                }

                GlassButton {
                    text: root.isHindi ? "साफ़ करें" : "Clear"
                    onClicked: kaiBackend.clearChat()
                }

                GlassButton {
                    visible: kaiBackend.chatBusy
                    text: root.isHindi ? "रोकें" : "Stop"
                    onClicked: kaiBackend.stopGeneration()
                }

                GlassButton {
                    visible: !kaiBackend.chatBusy
                    highlighted: true
                    enabled: promptInput.text.trim().length > 0 || kaiBackend.attachedContext.length > 0 || kaiBackend.attachedDocs.length > 0
                    text: root.isHindi ? "भेजें" : "Send"
                    onClicked: {
                        var txt = promptInput.text
                        promptInput.text = ""
                        root.suggestMode = ""
                        kaiBackend.submitMessage(txt)
                    }
                }
            }
        }
    }

    // Modal Dialog: KWallet Cloud API Key Settings (`k-ai-engine set-key`) — Async Loader
    Loader {
        id: keyModalLoader
        asynchronous: true
        active: root.showKeyModal
        onLoaded: {
            if (item && root.showKeyModal) {
                item.open()
            }
        }
        sourceComponent: Component {
            Popup {
                id: keyModalOverlay
                parent: Overlay.overlay
                visible: root.showKeyModal
                modal: true
                focus: true
                closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
                anchors.centerIn: Overlay.overlay
                width: Math.min(root.width - 28, 370)
                padding: KushagraTokens.space3
                onOpened: apiKeyInput.forceActiveFocus()
                onClosed: {
                    root.showKeyModal = false
                    apiKeyInput.text = ""
                }

                Overlay.modal: Rectangle {
                    color: root.isLight ? "#660F172A" : "#B8040711"
                }

                background: Rectangle {
                    radius: KushagraTokens.radiusLg
                    color: root.modalBg
                    border.color: root.accentColor
                    border.width: 1.5
                }

                contentItem: ColumnLayout {
                    id: modalCol
                    spacing: KushagraTokens.space2

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                Layout.fillWidth: true
                                text: root.isHindi ? "क्लाउड API की (KWallet)" : "Cloud API Key (KWallet)"
                                color: root.textPrimary
                                font.pixelSize: 15
                                font.weight: Font.Bold
                            }
                            GlassButton {
                                iconName: "window-close"
                                text: ""
                                Accessible.name: "Close API key modal"
                                implicitWidth: 26
                                implicitHeight: 26
                                leftPadding: 0
                                rightPadding: 0
                                onClicked: root.showKeyModal = false
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: root.isHindi
                                  ? "आपकी API की `k-ai-engine set-key` के माध्यम से सीधे KDE Wallet (KWallet) में सुरक्षित रखी जाती है — कभी प्लेन-टेक्स्ट फ़ाइल या Git में नहीं।"
                                  : "Your key is stored strictly in KDE Wallet (KWallet) via `k-ai-engine set-key` — never saved to config files or Git."
                            color: root.textMuted
                            font.pixelSize: 11
                        }

                        ComboBox {
                            id: providerBox
                            Layout.fillWidth: true
                            Accessible.name: "Cloud AI Provider"
                            model: ["openai", "groq", "gemini", "custom"]
                            background: Rectangle {
                                radius: KushagraTokens.radiusSm
                                color: root.cardSurface
                                border.color: root.cardBorder
                            }
                            contentItem: Text {
                                leftPadding: 10
                                text: providerBox.displayText
                                color: root.textPrimary
                                font.pixelSize: 12
                                verticalAlignment: Text.AlignVCenter
                            }
                            delegate: ItemDelegate {
                                required property string modelData
                                required property int index
                                width: providerBox.width
                                height: 32
                                highlighted: providerBox.highlightedIndex === index
                                Accessible.name: modelData
                                contentItem: Text {
                                    text: modelData
                                    color: highlighted ? root.accentColor : root.textPrimary
                                    font.pixelSize: 12
                                    verticalAlignment: Text.AlignVCenter
                                }
                                background: Rectangle {
                                    color: highlighted ? Qt.rgba(root.accentColor.r, root.accentColor.g, root.accentColor.b, 0.16) : "transparent"
                                }
                            }
                            popup: Popup {
                                y: providerBox.height + 4
                                width: providerBox.width
                                implicitHeight: contentItem.implicitHeight + 8
                                padding: 4
                                contentItem: ListView {
                                    clip: true
                                    implicitHeight: contentHeight
                                    model: providerBox.popup.visible ? providerBox.delegateModel : null
                                    currentIndex: providerBox.highlightedIndex
                                }
                                background: Rectangle {
                                    radius: KushagraTokens.radiusMd
                                    color: root.modalBg
                                    border.color: root.cardBorder
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: KushagraTokens.space1
                            visible: providerBox.currentText === "custom"

                            TextField {
                                id: baseUrlInput
                                Layout.fillWidth: true
                                Accessible.name: "Custom API Base URL"
                                implicitHeight: 34
                                leftPadding: 10
                                rightPadding: 10
                                placeholderText: "https://api.example.com/v1"
                                placeholderTextColor: root.textMuted
                                color: root.textPrimary
                                font.pixelSize: 12
                                background: Rectangle {
                                    radius: KushagraTokens.radiusSm
                                    color: root.cardSurface
                                    border.color: baseUrlInput.activeFocus ? root.accentColor : root.cardBorder
                                }
                            }

                            TextField {
                                id: cloudModelInput
                                Layout.preferredWidth: 120
                                Accessible.name: "Custom Cloud Model ID"
                                implicitHeight: 34
                                leftPadding: 10
                                rightPadding: 10
                                placeholderText: "Model ID"
                                placeholderTextColor: root.textMuted
                                color: root.textPrimary
                                font.pixelSize: 12
                                background: Rectangle {
                                    radius: KushagraTokens.radiusSm
                                    color: root.cardSurface
                                    border.color: cloudModelInput.activeFocus ? root.accentColor : root.cardBorder
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: KushagraTokens.space1

                            TextField {
                                id: apiKeyInput
                                Layout.fillWidth: true
                                Accessible.name: "Cloud API Key"
                                implicitHeight: 34
                                leftPadding: 10
                                rightPadding: 10
                                echoMode: root.showApiKeyText ? TextInput.Normal : TextInput.Password
                                placeholderText: root.isHindi ? "API की पेस्ट करें..." : "Paste API key..."
                                placeholderTextColor: root.textMuted
                                color: root.textPrimary
                                font.pixelSize: 12
                                background: Rectangle {
                                    radius: KushagraTokens.radiusSm
                                    color: root.cardSurface
                                    border.color: apiKeyInput.activeFocus ? root.accentColor : root.cardBorder
                                }
                            }

                            GlassButton {
                                text: root.showApiKeyText ? (root.isHindi ? "छुपाएं" : "Hide") : (root.isHindi ? "दिखाएं" : "Show")
                                implicitHeight: 34
                                onClicked: root.showApiKeyText = !root.showApiKeyText
                            }
                        }

                        Text {
                            visible: kaiBackend.keyFeedback.length > 0
                            Layout.fillWidth: true
                            wrapMode: Text.WordWrap
                            text: kaiBackend.keyFeedback
                            color: kaiBackend.keyFeedbackOk ? (root.isLight ? "#15803D" : "#4ADE80") : (root.isLight ? "#B91C1C" : "#F87171")
                            font.pixelSize: 11
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: KushagraTokens.space2

                            GlassButton {
                                Layout.fillWidth: true
                                text: root.isHindi ? "बंद करें" : "Close"
                                onClicked: root.showKeyModal = false
                            }

                            GlassButton {
                                Layout.fillWidth: true
                                highlighted: true
                                enabled: !kaiBackend.keyBusy && apiKeyInput.text.trim().length > 0
                                text: kaiBackend.keyBusy
                                      ? (root.isHindi ? "सहेजा जा रहा..." : "Saving...")
                                      : (root.isHindi ? "KWallet में सहेजें" : "Save to KWallet")
                                onClicked: {
                                    var secret = apiKeyInput.text
                                    apiKeyInput.text = ""
                                    kaiBackend.saveApiKey(
                                        providerBox.currentText,
                                        secret,
                                        providerBox.currentText === "custom" ? baseUrlInput.text : "",
                                        providerBox.currentText === "custom" ? cloudModelInput.text : ""
                                    )
                                }
                            }
                        }
                }
            }
        }
    }
}
