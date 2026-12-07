import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support
import "ThemeTokens.js" as Tokens

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: 26
    Layout.preferredWidth: 26
    Layout.maximumWidth: 28

    property int glassLevel: 50
    property int pendingGlassLevel: 50
    property bool circadianEnabled: false
    property string activeTier: "tier2"
    property bool soundMuted: false
    property int cmdSeq: 0

    SystemPalette {
        id: sysPal
        colorGroup: SystemPalette.Active
    }

    readonly property bool lightSurface: (sysPal.window.hslLightness >= 0.5)
    readonly property var pal: Tokens.palette(lightSurface)
    readonly property color fgColor: pal.ink
    readonly property int effectiveOpacityPct: Tokens.apcaOpacityPercent(lightSurface, glassLevel)
    readonly property int minFloorPct: lightSurface ? Tokens.GLASS.lightFloorPct : Tokens.GLASS.deepFloorPct

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            if (source.indexOf("# ccprobe=") !== -1) {
                const raw = String(data["stdout"] || "").trim();
                const parts = raw.split("|");
                if (parts.length >= 1) {
                    const parsed = parseInt(parts[0].trim(), 10);
                    if (!isNaN(parsed)) {
                        root.glassLevel = Math.max(0, Math.min(100, parsed));
                    }
                }
                if (parts.length >= 2) {
                    const t = parts[1].trim();
                    if (t === "tier1" || t === "tier2" || t === "tier3") {
                        root.activeTier = t;
                    }
                }
                if (parts.length >= 3) {
                    root.circadianEnabled = (parts[2].trim() === "on");
                }
                if (parts.length >= 4) {
                    const se = parts[3].trim().toLowerCase();
                    root.soundMuted = (se === "false" || se === "0" || se === "off");
                }
            }
            disconnectSource(source);
        }
    }

    Timer {
        id: glassApplyDebounce
        interval: 120
        repeat: false
        onTriggered: root.commitGlassLevel(root.pendingGlassLevel)
    }

    function nextSeq() {
        root.cmdSeq = (root.cmdSeq + 1) % 100000;
        return root.cmdSeq;
    }

    function runDetached(cmd) {
        execSource.connectSource("nohup " + cmd + " >/dev/null 2>&1 & # kseq=" + root.nextSeq());
    }

    function refreshControlState() {
        const probeCmd = "sh -c '"
            + "g=$(/usr/bin/kushagra-liquid-glass --get 2>/dev/null || echo 50);"
            + "t=\"\";"
            + "tf=\"${XDG_STATE_HOME:-$HOME/.local/state}/kushagra-glass-tier\";"
            + "pf=\"${XDG_CONFIG_HOME:-$HOME/.config}/kushagra-glass-prefs\";"
            + "if [ -r \"$tf\" ]; then t=$(awk -F= \"/^tier=/{print \\$2; exit}\" \"$tf\" 2>/dev/null); fi;"
            + "if [ -z \"$t\" ] && [ -r \"$pf\" ]; then t=$(awk -F= \"/^ActiveTier=/{print \\$2; exit}\" \"$pf\" 2>/dev/null); fi;"
            + "[ \"$t\" = \"tier1\" ] || [ \"$t\" = \"tier2\" ] || [ \"$t\" = \"tier3\" ] || t=\"tier2\";"
            + "c=\"off\";"
            + "af=\"${XDG_CONFIG_HOME:-$HOME/.config}/kushagra/ui-appearance.conf\";"
            + "cf=\"${XDG_CONFIG_HOME:-$HOME/.config}/kushagra/circadian\";"
            + "if [ -r \"$cf\" ]; then cv=$(tr -d \"[:space:]\" < \"$cf\" | tr \"[:upper:]\" \"[:lower:]\"); case \"$cv\" in on|true|1|yes) c=\"on\" ;; esac; fi;"
            + "if [ \"$c\" = \"off\" ] && [ -r \"$af\" ]; then cv=$(awk -F= \"/^(Circadian|CircadianSchedule)=/{print tolower(\\$2); exit}\" \"$af\" 2>/dev/null); case \"$cv\" in on|true|1|yes) c=\"on\" ;; esac; fi;"
            + "se=$(/usr/bin/kreadconfig6 --file kdeglobals --group Sounds --key Enable --default true 2>/dev/null || echo true);"
            + "printf \"%s|%s|%s|%s\" \"$g\" \"$t\" \"$c\" \"$se\""
            + "' # ccprobe=" + root.nextSeq();
        execSource.connectSource(probeCmd);
    }

    function commitGlassLevel(val) {
        const v = Math.max(0, Math.min(100, Math.round(val)));
        root.glassLevel = v;
        root.runDetached("/usr/bin/kushagra-liquid-glass " + v);
    }

    function scheduleGlassLevel(val) {
        const v = Math.max(0, Math.min(100, Math.round(val)));
        root.glassLevel = v;
        root.pendingGlassLevel = v;
        glassApplyDebounce.restart();
    }

    function setThemeMode(mode) {
        ccPopup.visible = false;
        root.runDetached("/usr/bin/kushagra-ui-mode theme " + mode);
    }

    function setCircadian(enabled) {
        root.circadianEnabled = enabled;
        root.runDetached("/usr/bin/kushagra-ui-mode circadian " + (enabled ? "on" : "off"));
    }

    function setGlassTier(tier) {
        root.activeTier = tier;
        root.runDetached("/usr/bin/kushagra-glass-toggle --tier " + tier);
    }

    function setSoundMuted(muted) {
        root.soundMuted = muted;
        const enableVal = muted ? "false" : "true";
        root.runDetached("/usr/bin/kwriteconfig6 --notify --file kdeglobals --group Sounds --key Enable --type bool " + enableVal);
    }

    Component.onCompleted: root.refreshControlState()

    PlasmaCore.AppletPopup {
        id: ccPopup
        popupDirection: Qt.BottomEdge
        floating: true
        removeBorderStrategy: PlasmaCore.AppletPopup.AtScreenEdges | PlasmaCore.AppletPopup.AtPanelEdges
        hideOnWindowDeactivate: true
        visualParent: hit
        backgroundHints: PlasmaCore.AppletPopup.StandardBackground
        visible: false
        onVisibleChanged: if (visible) root.refreshControlState()

        mainItem: Item {
            implicitWidth: 316
            implicitHeight: ccCol.implicitHeight + 24
            focus: true
            Keys.onEscapePressed: ccPopup.visible = false

            ColumnLayout {
                id: ccCol
                anchors.fill: parent
                anchors.margins: 12
                spacing: 9

                // Header
                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: "Control Center"
                        color: root.pal.ink
                        font.family: "Inter"
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                        Layout.fillWidth: true
                    }
                    Text {
                        text: root.lightSurface ? "Light Mode" : "Deep Mode"
                        color: root.pal.accent
                        font.family: "Inter"
                        font.pixelSize: 11
                        font.weight: Font.Medium
                    }
                }

                // 1. One-click Light / Deep Mode Switcher
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    Repeater {
                        model: [
                            { mode: "light", label: "Light", icon: "weather-clear",       active: root.lightSurface },
                            { mode: "deep",  label: "Deep",  icon: "weather-clear-night", active: !root.lightSurface }
                        ]
                        delegate: MouseArea {
                            id: themeTile
                            required property var modelData
                            Layout.fillWidth: true
                            height: 36
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.role: Accessible.Button
                            Accessible.name: "Switch to " + modelData.label + " Mode"
                            onClicked: root.setThemeMode(modelData.mode)

                            Rectangle {
                                anchors.fill: parent
                                radius: Tokens.RADII.md
                                color: themeTile.modelData.active
                                    ? root.pal.accent
                                    : (themeTile.containsMouse ? root.pal.cardHover : root.pal.cardBg)
                                border.width: 1
                                border.color: themeTile.modelData.active ? root.pal.accentSoft : root.pal.cardBorder
                            }

                            RowLayout {
                                anchors.centerIn: parent
                                spacing: 6
                                Kirigami.Icon {
                                    Layout.preferredWidth: 15
                                    Layout.preferredHeight: 15
                                    source: themeTile.modelData.icon
                                    isMask: true
                                    color: themeTile.modelData.active ? root.pal.onAccent : root.pal.ink
                                }
                                Text {
                                    text: themeTile.modelData.label
                                    color: themeTile.modelData.active ? root.pal.onAccent : root.pal.ink
                                    font.family: "Inter"
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                            }
                        }
                    }
                }

                // 2. Auto Circadian Schedule Toggle
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 42
                    radius: Tokens.RADII.md
                    color: root.pal.cardBg
                    border.width: 1
                    border.color: root.pal.cardBorder

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 8
                        spacing: 8

                        Kirigami.Icon {
                            Layout.preferredWidth: 16
                            Layout.preferredHeight: 16
                            source: "appointment-recurring"
                            isMask: true
                            color: root.circadianEnabled ? root.pal.saffron : root.pal.inkMuted
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            Text {
                                text: "Auto Circadian"
                                color: root.pal.ink
                                font.family: "Inter"
                                font.pixelSize: 12
                                font.weight: Font.Medium
                            }
                            Text {
                                text: "Sunrise Light · Sunset Deep"
                                color: root.pal.inkMuted
                                font.family: "Inter"
                                font.pixelSize: 10
                            }
                        }

                        QQC2.Switch {
                            id: circadianSwitch
                            checked: root.circadianEnabled
                            Accessible.name: "Auto Circadian Light and Deep schedule"
                            onToggled: root.setCircadian(checked)
                        }
                    }
                }

                // 3. Liquid Glass Clarity Slider (clamped at 66% Deep / 72% Light floor)
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: glassCol.implicitHeight + 20
                    radius: Tokens.RADII.md
                    color: root.pal.cardBg
                    border.width: 1
                    border.color: root.pal.cardBorder

                    ColumnLayout {
                        id: glassCol
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: "Liquid Glass Clarity"
                                color: root.pal.ink
                                font.family: "Inter"
                                font.pixelSize: 12
                                font.weight: Font.Medium
                                Layout.fillWidth: true
                            }
                            Text {
                                text: root.effectiveOpacityPct + "% (min " + root.minFloorPct + "%)"
                                color: root.pal.inkMuted
                                font.family: "Inter"
                                font.pixelSize: 10
                                font.features: ({ "tnum": 1 })
                            }
                        }

                        QQC2.Slider {
                            id: glassSlider
                            Layout.fillWidth: true
                            from: 0
                            to: 100
                            stepSize: 1
                            value: root.glassLevel
                            Accessible.name: "Liquid Glass Clarity Slider"
                            onMoved: root.scheduleGlassLevel(value)
                            onPressedChanged: {
                                if (!pressed) {
                                    glassApplyDebounce.stop();
                                    root.commitGlassLevel(value);
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 5

                            Repeater {
                                model: [
                                    { label: "Clear", val: 0 },
                                    { label: "Balanced", val: 50 },
                                    { label: "Tinted", val: 100 }
                                ]
                                delegate: MouseArea {
                                    id: presetBtn
                                    required property var modelData
                                    readonly property bool activePreset: Math.abs(root.glassLevel - modelData.val) <= 10
                                    Layout.fillWidth: true
                                    height: 26
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.Button
                                    Accessible.name: "Liquid Glass " + modelData.label
                                    onClicked: {
                                        glassApplyDebounce.stop();
                                        root.commitGlassLevel(modelData.val);
                                    }

                                    Rectangle {
                                        anchors.fill: parent
                                        radius: Tokens.RADII.sm
                                        color: presetBtn.activePreset
                                            ? root.pal.accent
                                            : (presetBtn.containsMouse ? root.pal.pillHover : root.pal.pillBg)
                                        border.width: presetBtn.activePreset ? 0 : 1
                                        border.color: root.pal.pillBorder
                                    }
                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData.label
                                        color: presetBtn.activePreset ? root.pal.onAccent : root.pal.ink
                                        font.family: "Inter"
                                        font.pixelSize: 11
                                        font.weight: Font.Medium
                                    }
                                }
                            }
                        }
                    }
                }

                // 4. GPU Glass Tier Selector (tier1 / tier2 / tier3)
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        text: "GPU Glass Tier"
                        color: root.pal.inkMuted
                        font.family: "Inter"
                        font.pixelSize: 10
                        font.weight: Font.DemiBold
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 5

                        Repeater {
                            model: [
                                { id: "tier1", label: "Tier 1 · FP16",   a11y: "GPU Glass Tier 1 Full Refraction FP16" },
                                { id: "tier2", label: "Tier 2 · RGBA8",  a11y: "GPU Glass Tier 2 Balanced Frost RGBA8" },
                                { id: "tier3", label: "Tier 3 · Opaque", a11y: "GPU Glass Tier 3 Crisp Mica Opaque" }
                            ]
                            delegate: MouseArea {
                                id: tierBtn
                                required property var modelData
                                readonly property bool isSel: root.activeTier === modelData.id
                                Layout.fillWidth: true
                                height: 28
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                Accessible.role: Accessible.Button
                                Accessible.name: modelData.a11y
                                onClicked: root.setGlassTier(modelData.id)

                                Rectangle {
                                    anchors.fill: parent
                                    radius: Tokens.RADII.sm
                                    color: tierBtn.isSel
                                        ? root.pal.pillActiveBg
                                        : (tierBtn.containsMouse ? root.pal.cardHover : root.pal.cardBg)
                                    border.width: 1
                                    border.color: tierBtn.isSel ? root.pal.pillActiveBorder : root.pal.cardBorder
                                }

                                Text {
                                    anchors.centerIn: parent
                                    width: parent.width - 6
                                    horizontalAlignment: Text.AlignHCenter
                                    elide: Text.ElideRight
                                    text: tierBtn.modelData.label
                                    color: tierBtn.isSel ? root.pal.accent : root.pal.ink
                                    font.family: "Inter"
                                    font.pixelSize: 10
                                    font.weight: tierBtn.isSel ? Font.DemiBold : Font.Medium
                                }
                            }
                        }
                    }
                }

                // 5. Sound Theme Global Mute Toggle
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 38
                    radius: Tokens.RADII.md
                    color: root.pal.cardBg
                    border.width: 1
                    border.color: root.pal.cardBorder

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 8
                        spacing: 8

                        Kirigami.Icon {
                            Layout.preferredWidth: 16
                            Layout.preferredHeight: 16
                            source: root.soundMuted ? "audio-volume-muted" : "audio-volume-high"
                            isMask: true
                            color: root.soundMuted ? root.pal.saffron : root.pal.ink
                        }

                        Text {
                            Layout.fillWidth: true
                            text: "Mute System Sound Theme"
                            color: root.pal.ink
                            font.family: "Inter"
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            elide: Text.ElideRight
                        }

                        QQC2.Switch {
                            id: soundMuteSwitch
                            checked: root.soundMuted
                            Accessible.name: "Sound Theme Global Mute"
                            onToggled: root.setSoundMuted(checked)
                        }
                    }
                }

                // 6. Quick Actions + Kushagra Control Center Link
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    Repeater {
                        model: [
                            { label: "Overview",  icon: "preferences-system-windows", cmd: "/usr/bin/dbus-send --session --type=method_call --dest=org.kde.kglobalaccel /component/kwin org.kde.kglobalaccel.Component.invokeShortcut string:Overview" },
                            { label: "AI साथी",   icon: "k-ai-assistant",             cmd: "/usr/bin/k-ai-drawer" }
                        ]
                        delegate: MouseArea {
                            id: qTile
                            required property var modelData
                            Layout.fillWidth: true
                            height: 34
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            Accessible.role: Accessible.Button
                            Accessible.name: modelData.label
                            onClicked: {
                                ccPopup.visible = false;
                                root.runDetached(modelData.cmd);
                            }

                            Rectangle {
                                anchors.fill: parent
                                radius: Tokens.RADII.sm
                                color: qTile.containsMouse ? root.pal.cardHover : root.pal.cardBg
                                border.width: 1
                                border.color: root.pal.cardBorder
                            }

                            RowLayout {
                                anchors.centerIn: parent
                                spacing: 6
                                Kirigami.Icon {
                                    Layout.preferredWidth: 15
                                    Layout.preferredHeight: 15
                                    source: qTile.modelData.icon
                                    isMask: qTile.modelData.icon !== "k-ai-assistant"
                                    color: root.pal.ink
                                }
                                Text {
                                    text: qTile.modelData.label
                                    color: root.pal.ink
                                    font.family: "Inter"
                                    font.pixelSize: 11
                                    font.weight: Font.Medium
                                }
                            }
                        }
                    }
                }

                MouseArea {
                    id: fullBtn
                    Layout.fillWidth: true
                    height: 34
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: "Open Kushagra Control Center"
                    onClicked: {
                        ccPopup.visible = false;
                        root.runDetached("/usr/bin/kushagra-control-center");
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: Tokens.RADII.sm
                        color: fullBtn.containsMouse ? root.pal.cardHover : root.pal.cardBg
                        border.width: 1
                        border.color: root.pal.cardBorder
                    }

                    Text {
                        anchors.centerIn: parent
                        text: "Kushagra Control Center..."
                        color: root.pal.ink
                        font.family: "Inter"
                        font.pixelSize: 12
                        font.weight: Font.Medium
                    }
                }
            }
        }
    }

    MouseArea {
        id: hit
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "Control Center"
        onClicked: ccPopup.visible = !ccPopup.visible

        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            z: -1
            mainText: "Control Center"
            subText: "Light/Deep Mode, Circadian, Liquid Glass & Sound Mute"
        }

        Rectangle {
            anchors.centerIn: parent
            width: 24
            height: 24
            radius: 6
            color: (hit.containsMouse || ccPopup.visible) ? root.pal.pillHover : root.pal.transparent
        }

        Kirigami.Icon {
            anchors.centerIn: parent
            width: 16
            height: 16
            source: Qt.resolvedUrl("sliders.svg")
            isMask: true
            color: root.fgColor
        }
    }
}
